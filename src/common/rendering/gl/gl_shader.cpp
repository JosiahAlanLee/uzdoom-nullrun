/*
** gl_shader.cpp
**
** GLSL shader handling
**
**---------------------------------------------------------------------------
**
** Copyright 2004-2016 Christoph Oelckers
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include "gl_system.h"
#include "c_cvars.h"
#include "v_video.h"
#include "filesystem.h"
#include "engineerrors.h"
#include "cmdlib.h"
#include "md5.h"
#include "gl_shader.h"
#include "hw_shaderpatcher.h"
#include "shaderuniforms.h"
#include "hw_viewpointuniforms.h"
#include "hw_lightbuffer.h"
#include "hw_bonebuffer.h"
#include "i_specialpaths.h"
#include "printf.h"
#include "version.h"
#include "stb_include.h"

#include "gl_interface.h"
#include "gl_debug.h"
#include "matrix.h"
#include "gl_renderer.h"
#include "gl_modelshadow.h"
#include <algorithm>
#include <map>
#include <memory>

EXTERN_CVAR(Bool, r_skipmats)

#if defined(_WIN32)
extern "C" void* zd_wglGetProcAddress(const char* name);
static void* GetGLProcAddress(const char* name) { return zd_wglGetProcAddress(name); }
#elif defined(__APPLE__)
static void* GetGLProcAddress(const char* name) { return nullptr; }
#else
extern "C" void* SDL_GL_GetProcAddress(const char* proc);
static void* GetGLProcAddress(const char* name) { return SDL_GL_GetProcAddress(name); }
#endif

namespace OpenGLRenderer
{

static void EnableParallelShaderCompile()
{
	static bool initialized = false;
	if (initialized) return;
	initialized = true;
	typedef void (APIENTRY *PFNGLMAXSHADERCOMPILERTHREADSKHRPROC)(GLuint count);
	auto pMaxThreads = reinterpret_cast<PFNGLMAXSHADERCOMPILERTHREADSKHRPROC>(GetGLProcAddress("glMaxShaderCompilerThreadsKHR"));
	if (!pMaxThreads)
		pMaxThreads = reinterpret_cast<PFNGLMAXSHADERCOMPILERTHREADSKHRPROC>(GetGLProcAddress("glMaxShaderCompilerThreadsARB"));
	if (pMaxThreads)
		pMaxThreads(0xFFFFFFFFu);
}

struct ProgramBinary
{
	uint32_t format;
	TArray<uint8_t> data;
};

static const char *ShaderMagic = "ZDSC";

static std::map<FString, std::unique_ptr<ProgramBinary>> ShaderCache; // Not a TMap because it doesn't support unique_ptr move semantics

static bool ShaderCacheDirty = false;

bool IsShaderCacheActive()
{
	static bool active = true;
	static bool firstcall = true;

	if (firstcall)
	{
		GLint numFormats = 0;
		if (glGetProgramBinary != nullptr && glProgramBinary != nullptr)
		{
			glGetIntegerv(GL_NUM_PROGRAM_BINARY_FORMATS, &numFormats);
		}
		active = (numFormats > 0);
		firstcall = false;
	}
	return active;
}

static FString CalcProgramBinaryChecksum(const FString &vertex, const FString &fragment)
{
	const GLubyte *vendor = glGetString(GL_VENDOR);
	const GLubyte *renderer = glGetString(GL_RENDERER);
	const GLubyte *version = glGetString(GL_VERSION);

	uint8_t digest[16];
	MD5Context md5;
	md5.Update(vendor, (unsigned int)strlen((const char*)vendor));
	md5.Update(renderer, (unsigned int)strlen((const char*)renderer));
	md5.Update(version, (unsigned int)strlen((const char*)version));
	md5.Update((const uint8_t *)vertex.GetChars(), (unsigned int)vertex.Len());
	md5.Update((const uint8_t *)fragment.GetChars(), (unsigned int)fragment.Len());
	md5.Final(digest);

	char hexdigest[33];
	for (int i = 0; i < 16; i++)
	{
		int v = digest[i] >> 4;
		hexdigest[i * 2] = v < 10 ? ('0' + v) : ('a' + v - 10);
		v = digest[i] & 15;
		hexdigest[i * 2 + 1] = v < 10 ? ('0' + v) : ('a' + v - 10);
	}
	hexdigest[32] = 0;
	return hexdigest;
}

static FString CreateProgramCacheName(bool create)
{
	FString path = M_GetCachePath(create);
	if (create) CreatePath(path.GetChars());
	path << "/glshadercache";
	return path;
}

static void LoadShaders()
{
	static bool loaded = false;
	if (loaded)
		return;
	loaded = true;

	try
	{
		FString path = CreateProgramCacheName(false);
		FileReader fr;
		if (!fr.OpenFile(path.GetChars()))
			I_Error("Could not open shader file");

		char magic[4];
		fr.Read(magic, 4);
		if (memcmp(magic, ShaderMagic, 4) != 0)
			I_Error("Not a shader cache file");

		uint32_t count = fr.ReadUInt32();
		if (count > 4096)
			I_Error("Too many shaders cached");

		for (uint32_t i = 0; i < count; i++)
		{
			char hexdigest[33];
			if (fr.Read(hexdigest, 32) != 32)
				I_Error("Read error");
			hexdigest[32] = 0;

			std::unique_ptr<ProgramBinary> binary(new ProgramBinary());
			binary->format = fr.ReadUInt32();
			uint32_t size = fr.ReadUInt32();
			if (size > 1024 * 1024)
				I_Error("Shader too big, probably file corruption");

			binary->data.Resize(size);
			if (fr.Read(binary->data.Data(), binary->data.Size()) != binary->data.Size())
				I_Error("Read error");

			ShaderCache[hexdigest] = std::move(binary);
		}
	}
	catch (...)
	{
		ShaderCache.clear();
	}
}

static void SaveShaders()
{
	FString path = CreateProgramCacheName(true);
	std::unique_ptr<FileWriter> fw(FileWriter::Open(path.GetChars()));
	if (fw)
	{
		uint32_t count = (uint32_t)ShaderCache.size();
		fw->Write(ShaderMagic, 4);
		fw->Write(&count, sizeof(uint32_t));
		for (const auto &it : ShaderCache)
		{
			uint32_t size = it.second->data.Size();
			fw->Write(it.first.GetChars(), 32);
			fw->Write(&it.second->format, sizeof(uint32_t));
			fw->Write(&size, sizeof(uint32_t));
			fw->Write(it.second->data.Data(), it.second->data.Size());
		}
	}
}

TArray<uint8_t> LoadCachedProgramBinary(const FString &vertex, const FString &fragment, uint32_t &binaryFormat)
{
	LoadShaders();

	auto it = ShaderCache.find(CalcProgramBinaryChecksum(vertex, fragment));
	if (it != ShaderCache.end())
	{
		binaryFormat = it->second->format;
		return it->second->data;
	}
	else
	{
		binaryFormat = 0;
		return {};
	}
}

static void FlushShaderCache()
{
	if (ShaderCacheDirty)
	{
		SaveShaders();
		ShaderCacheDirty = false;
	}
}

void SaveCachedProgramBinary(const FString &vertex, const FString &fragment, const TArray<uint8_t> &binary, uint32_t binaryFormat)
{
	auto &entry = ShaderCache[CalcProgramBinaryChecksum(vertex, fragment)];
	entry.reset(new ProgramBinary());
	entry->format = binaryFormat;
	entry->data = binary;

	ShaderCacheDirty = true;
}

FString ProcessShaderError(const char * shaderError, TArray<FString> &filenames_for_error)
{
	//ugh, intel, amd and nvidia handle things differently so this has to be a mess
	enum
	{
		READING_LUMP,
		READING_LINE_COLON,
		READING_LINE_PARENTHESES,
		SKIP_TO_NEWLINE,
	};

	FString err(shaderError);
	size_t cur = 0;
	size_t state_start = 0;

	size_t line_start = 0;
	size_t num_end = 0;

	int state = READING_LUMP;

	int64_t lump_num = 0;

	while(cur < err.Len())
	{
		if(state != SKIP_TO_NEWLINE)
		{
			while(err[cur] >= '0' && err[cur] <= '9')
			{
				cur++;
			}

			if(cur == state_start)
			{
				state = SKIP_TO_NEWLINE;
			}
			else if(state == READING_LUMP && (err[cur] == '(' || err[cur] == ':'))
			{
				FString lump_num_str = err.Mid(state_start, cur - state_start);
				lump_num = lump_num_str.ToLong();
				line_start = state_start;
				state = (err[cur] == ':') ? READING_LINE_COLON : READING_LINE_PARENTHESES;
				cur++;
				state_start = cur;
			}
			else if((state == READING_LINE_COLON && err[cur] == ':') || (state == READING_LINE_PARENTHESES && err[cur] == ')'))
			{
				FString line_num_str = err.Mid(state_start, cur - state_start);

				if(state == READING_LINE_PARENTHESES)
				{
					cur+= 3; // skip ") :"
				}
				else
				{
					cur++; // skip ":"
				}

				int64_t old_len = cur - line_start;
				FString new_err = "File '" + filenames_for_error[lump_num - 1] + "', Line " + line_num_str + ": ";

				int64_t diff = new_err.Len() - old_len;

				err = err.Left(line_start) + new_err + err.Mid(line_start + old_len);

				cur += diff;
				state = SKIP_TO_NEWLINE;
			}
			else
			{ // couldn't find a valid num, skip line
				state = SKIP_TO_NEWLINE;
			}
		}
		//not 'else if' to allow this to run immediately after
		if(state == SKIP_TO_NEWLINE)
		{
			if(err[cur] == '\n' || err[cur] == '\r')
			{
				while(cur < err.Len() && (err[cur] == '\n' || err[cur] == '\r'))
				{
					cur++;
				}
				state_start = cur;
				state = READING_LUMP;
			}
			else
			{
				cur++;
			}
		}
	}
	return err;
}

bool FShader::StartLoad(const char * name, const char * vert_prog_lump, const char * frag_prog_lump, const char * proc_prog_lump, const char * light_fragprog, const char * defines)
{

	FString i_data = R"(
		// these settings are actually pointless but there seem to be some old ATI drivers that fail to compile the shader without setting the precision here.
		precision highp int;
		precision highp float;

		#define NR_PLATE_UNIFORMS 1
		// This must match the HWViewpointUniforms struct
		layout(std140) uniform ViewpointUBO {
			mat4 ProjectionMatrix;
			mat4 ViewMatrix;
			mat4 NormalViewMatrix;

			vec4 uCameraPos;
			vec4 uNrClock;
			vec4 uNrClockExt;
            vec4 uNrPlate;
            vec4 uNrPlateModes;
            vec4 uNrEnvironment;
			vec4 uClipLine;

			float uGlobVis;			// uGlobVis = R_GetGlobVis(r_visibility) / 32.0
			int uPalLightLevels;
			int uViewHeight;		// Software fuzz scaling
			float uClipHeight;
			float uClipHeightDirection;
			int uShadowmapFilter;

			int uLightBlendMode;

			float uThickFogDistance;
			float uThickFogMultiplier;
			int uBoundedCasterCount;
		};

		uniform int uTextureMode;
		uniform vec2 uClipSplit;
		uniform float uAlphaThreshold;

		// colors
		uniform vec4 uObjectColor;
		uniform vec4 uObjectColor2;
		uniform vec4 uDynLightColor;
		uniform vec4 uAddColor;
		uniform vec4 uTextureBlendColor;
		uniform vec4 uTextureModulateColor;
		uniform vec4 uTextureAddColor;
		uniform vec4 uFogColor;
		uniform float uDesaturationFactor;
		uniform float uInterpolationFactor;

		// Glowing walls stuff
		uniform vec4 uGlowTopPlane;
		uniform vec4 uGlowTopColor;
		uniform vec4 uGlowBottomPlane;
		uniform vec4 uGlowBottomColor;

		uniform vec4 uGradientTopPlane;
		uniform vec4 uGradientBottomPlane;

		uniform vec4 uSplitTopPlane;
		uniform vec4 uSplitBottomPlane;

		uniform vec4 uDetailParms;
		// Lighting + Fog
		uniform vec4 uLightAttr;
		#define uLightLevel uLightAttr.a
		#define uFogDensity uLightAttr.b
		#define uLightFactor uLightAttr.g
		#define uLightDist uLightAttr.r
		uniform int uFogEnabled;

		// dynamic lights
		uniform int uLightIndex;

		// bone animation
		uniform int uBoneIndexBase;
		uniform int uModelFeatures;

		// Blinn glossiness and specular level
		uniform vec2 uSpecularMaterial;

		// matrices
		uniform mat4 ModelMatrix;
		uniform mat4 NormalModelMatrix;
		uniform mat4 TextureMatrix;

		// light buffers
		#ifdef SHADER_STORAGE_LIGHTS
		layout(std430, binding = 1) buffer LightBufferSSO
		{
			vec4 lights[];
		};
		#elif defined NUM_UBO_LIGHTS
		uniform LightBufferUBO
		{
			vec4 lights[NUM_UBO_LIGHTS];
		};
		#endif

		// bone matrix buffers
		#ifdef SHADER_STORAGE_BONES
		layout(std430, binding = 7) buffer BoneBufferSSO
		{
			mat4 bones[];
		};
		#elif defined NUM_UBO_BONES
		uniform BoneBufferUBO
		{
			mat4 bones[NUM_UBO_BONES];
		};
		#endif

		// actor shadow caster buffer (bounded columns)
		#ifdef SUPPORTS_SHADOWMAPS
		layout(std430, binding = 8) readonly buffer LightActorCasterSSO
		{
			vec4 actorCasters[];
		};
		#endif

		// textures
		uniform sampler2D tex;
		uniform sampler2D ShadowMap;
		uniform sampler2DArray LightMap;
		uniform sampler2D texture2;
		uniform sampler2D texture3;
		uniform sampler2D texture4;
		uniform sampler2D texture5;
		uniform sampler2D texture6;
		uniform sampler2D texture7;
		uniform sampler2D texture8;
		uniform sampler2D texture9;
		uniform sampler2D texture10;
		uniform sampler2D texture11;
		uniform sampler2D texture12;

		// timer data
		uniform float timer;
        uniform vec4 nrPlateRoom;
        uniform vec4 nrPlateTint;
		uniform vec4 uFlipbook;
		uniform vec4 uMaterialParams;

		// material types
		#if defined(SPECULAR)
		#define normaltexture texture2
		#define speculartexture texture3
		#define brighttexture texture4
		#define detailtexture texture5
		#define glowtexture texture6
		#elif defined(PBR)
		#define normaltexture texture2
		#define metallictexture texture3
		#define roughnesstexture texture4
		#define aotexture texture5
		#define brighttexture texture6
		#define detailtexture texture7
		#define glowtexture texture8
		#else
		#define brighttexture texture2
		#define detailtexture texture3
		#define glowtexture texture4
		#endif

	)";


#ifdef __APPLE__
	// The noise functions are completely broken in macOS OpenGL drivers
	// Garbage values are returned, and their infrequent usage causes extreme slowdown
	// Also, these functions must return zeroes since GLSL 4.4
	i_data += "#define noise1(unused) 0.0\n";
	i_data += "#define noise2(unused) vec2(0)\n";
	i_data += "#define noise3(unused) vec3(0)\n";
	i_data += "#define noise4(unused) vec4(0)\n";
#endif // __APPLE__

#ifdef NPOT_EMULATION
	i_data += "#define NPOT_EMULATION\nuniform vec2 uNpotEmulation;\n";
#endif

	int vp_lump = fileSystem.CheckNumForFullName(vert_prog_lump, 0);
	if (vp_lump == -1) I_Error("Unable to load '%s'", vert_prog_lump);

	int fp_lump = fileSystem.CheckNumForFullName(frag_prog_lump, 0);
	if (fp_lump == -1) I_Error("Unable to load '%s'", frag_prog_lump);



//
// The following code uses GetChars on the strings to get rid of terminating 0 characters. Do not remove or the code may break!
//
	FString vp_comb;

	assert(screen->mLights != NULL);
	assert(screen->mBones != NULL);


	if ((gl.flags & RFL_SHADER_STORAGE_BUFFER) && screen->allowSSBO())
		vp_comb << "#version 430 core\n#define SUPPORTS_SHADOWMAPS\n";
	else
		vp_comb << "#version 330 core\n";

	bool lightbuffertype = screen->mLights->GetBufferType();
	if (!lightbuffertype)
		vp_comb.AppendFormat("#define NUM_UBO_LIGHTS %d\n#define NUM_UBO_BONES %d\n", screen->mLights->GetBlockSize(), screen->mBones->GetBlockSize());
	else
		vp_comb << "#define SHADER_STORAGE_LIGHTS\n#define SHADER_STORAGE_BONES\n";

	FString fp_comb = vp_comb;
	vp_comb << defines << i_data.GetChars();
	fp_comb << "$placeholder$\n" << defines << i_data.GetChars();
	if (mHasModelShadows)
	{
		fp_comb << "uniform int ModelShadowCount;\n"
			"uniform vec4 ModelShadowParams;\n"
			"uniform sampler2D ModelShadowAtlas;\n"
			"uniform vec4 ModelShadowPositions[8];\n"
			"uniform float ModelShadowRows[8];\n"
			"uniform int ModelShadowTileMasks[8];\n"
			"uniform vec4 ModelShadowSpotRight[8];\n"
			"uniform vec4 ModelShadowSpotUp[8];\n"
			"uniform vec4 ModelShadowSpotFwd[8];\n";
		fp_comb << GetStringFromLump(fileSystem.CheckNumForFullName("shaders/glsl/modelshadow_sample.glsl"));
	}

	vp_comb << "#line 1\n";
	fp_comb << "#line 1\n";

	FString vertexCode = GetStringFromLump(vp_lump);
	vertexCode.Substitute("#include \"shaders/glsl/modelskinning.glsl\"", GetStringFromLump(fileSystem.GetNumForFullName("shaders/glsl/modelskinning.glsl")));
	vp_comb << RemoveLayoutLocationDecl(vertexCode, "out").GetChars() << "\n";
	FString fragment = GetStringFromLump(fp_lump);
	if (mHasModelShadows)
	{
		FString helper = R"(float modelShadowAttenuation(vec4 lightpos, float shadowIndex, out bool hasSlot)
{
    hasSlot = false;
    if (ModelShadowCount <= 0) return 1.0;
    for (int i = 0; i < ModelShadowCount; ++i)
    {
        if (abs(ModelShadowRows[i] - shadowIndex) < 0.1)
        {
            hasSlot = true;
            vec3 lpos = ModelShadowPositions[i].xyz;
            // Use the exact interpolated shadow-pass light position when in the same portal group.
            vec3 d = (dot(lightpos.xyz - lpos, lightpos.xyz - lpos) > 16384.0)
                ? (pixelpos.xyz - lightpos.xyz)
                : (pixelpos.xyz - lpos);
            return sampleModelShadowSlot(ModelShadowAtlas, d, i, ModelShadowTileMasks[i],
                ModelShadowSpotRight[i], ModelShadowSpotUp[i].xyz, ModelShadowSpotFwd[i].xyz, ModelShadowParams);
        }
    }
    return 1.0;
}

)";
		fragment.Substitute("#ifdef SUPPORTS_RAYTRACING", (helper + "#ifdef SUPPORTS_RAYTRACING").GetChars());
		fragment.Substitute("return wallShadow * actorColumnAttenuation(lightpos, false);",
			"bool hasModelSlot = false;\n\tfloat modelShadow = modelShadowAttenuation(lightpos, shadowIndex, hasModelSlot);\n\tif (modelShadow <= 0.0) return 0.0;\n\treturn wallShadow * modelShadow * actorColumnAttenuation(lightpos, hasModelSlot);");
	}
	fp_comb << RemoveLayoutLocationDecl(fragment, "in").GetChars() << "\n";
	FString placeholder = "\n";
	TArray<FString> filenames_for_error;

	if (proc_prog_lump != NULL)
	{
		fp_comb << "#line 1\n";

		if (*proc_prog_lump != '#')
		{
			FString lump_filename(proc_prog_lump);
			FString pp_data;
			int pp_lump = fileSystem.CheckNumForFullName(proc_prog_lump, 0);	// if it's a core shader, ignore overrides by user mods.
			if (pp_lump == -1)
			{
				pp_lump = fileSystem.CheckNumForFullName(proc_prog_lump);
				if (pp_lump == -1)
				{
					I_Error("Unable to load '%s'", proc_prog_lump);
				}
				else
				{
					FString error = "";

					pp_data = stb_include_string(GetStringFromLump(pp_lump), lump_filename, filenames_for_error, error);

					if(!error.IsEmpty())
					{
						I_Error("Unable to load '%s': %s", proc_prog_lump, error.GetChars());
					}
				}
			}
			else
			{ // skip includes processing for code shaders
				pp_data = GetStringFromLump(pp_lump);
				filenames_for_error.Push(lump_filename);
			}

			if (pp_data.IndexOf("ProcessMaterial") < 0 && pp_data.IndexOf("SetupMaterial") < 0)
			{
				// this looks like an old custom hardware shader.

				if (pp_data.IndexOf("GetTexCoord") >= 0)
				{
					int pl_lump = fileSystem.CheckNumForFullName("shaders/glsl/func_defaultmat2.fp", 0);
					if (pl_lump == -1) I_Error("Unable to load '%s'", "shaders/glsl/func_defaultmat2.fp");
					fp_comb << "\n" << GetStringFromLump(pl_lump);
				}
				else
				{
					int pl_lump = fileSystem.CheckNumForFullName("shaders/glsl/func_defaultmat.fp", 0);
					if (pl_lump == -1) I_Error("Unable to load '%s'", "shaders/glsl/func_defaultmat.fp");
					fp_comb << "\n" << GetStringFromLump(pl_lump);

					if (pp_data.IndexOf("ProcessTexel") < 0)
					{
						// this looks like an even older custom hardware shader.
						// We need to replace the ProcessTexel call to make it work.

						fp_comb.Substitute("material.Base = ProcessTexel();", "material.Base = Process(vec4(1.0));");
					}
				}

				if (pp_data.IndexOf("ProcessLight") >= 0)
				{
					// The ProcessLight signatured changed. Forward to the old one.
					fp_comb << "\nvec4 ProcessLight(vec4 color);\n";
					fp_comb << "\nvec4 ProcessLight(Material material, vec4 color) { return ProcessLight(color); }\n";
				}
			}

			fp_comb << RemoveLegacyUserUniforms(pp_data).GetChars();
			fp_comb.Substitute("gl_TexCoord[0]", "vTexCoord");	// fix old custom shaders.

			if (pp_data.IndexOf("ProcessLight") < 0)
			{
				int pl_lump = fileSystem.CheckNumForFullName("shaders/glsl/func_defaultlight.fp", 0);
				if (pl_lump == -1) I_Error("Unable to load '%s'", "shaders/glsl/func_defaultlight.fp");
				fp_comb << "\n" << GetStringFromLump(pl_lump);
			}

			// ProcessMaterial must be considered broken because it requires the user to fill in data they possibly cannot know all about.
			if (pp_data.IndexOf("ProcessMaterial") >= 0 && pp_data.IndexOf("SetupMaterial") < 0)
			{
				// This reactivates the old logic and disables all features that cannot be supported with that method.
				placeholder << "#define LEGACY_USER_SHADER\n";
			}
		}
		else
		{
			// Proc_prog_lump is not a lump name but the source itself (from generated shaders)
			fp_comb << proc_prog_lump + 1;
		}
	}
	fp_comb.Substitute("$placeholder$", placeholder);

	if (light_fragprog)
	{
		int pp_lump = fileSystem.CheckNumForFullName(light_fragprog, 0);
		if (pp_lump == -1) I_Error("Unable to load '%s'", light_fragprog);
		fp_comb << GetStringFromLump(pp_lump) << "\n";
	}

	if (gl.flags & RFL_NO_CLIP_PLANES)
	{
		// On ATI's GL3 drivers we have to disable gl_ClipDistance because it's hopelessly broken.
		// This will cause some glitches and regressions but is the only way to avoid total display garbage.
		vp_comb.Substitute("gl_ClipDistance", "//");
	}

	hShader = glCreateProgram();
	FGLDebug::LabelObject(GL_PROGRAM, hShader, name);

	uint32_t binaryFormat = 0;
	TArray<uint8_t> binary;
	if (IsShaderCacheActive())
		binary = LoadCachedProgramBinary(vp_comb, fp_comb, binaryFormat);

	bool linked = false;
	if (binary.Size() > 0 && glProgramBinary)
	{
		glProgramBinary(hShader, binaryFormat, binary.Data(), binary.Size());
		GLint status = 0;
		glGetProgramiv(hShader, GL_LINK_STATUS, &status);
		linked = (status == GL_TRUE);
	}

	if (!linked)
	{
		hVertProg = glCreateShader(GL_VERTEX_SHADER);
		hFragProg = glCreateShader(GL_FRAGMENT_SHADER);

		FGLDebug::LabelObject(GL_SHADER, hVertProg, vert_prog_lump);
		FGLDebug::LabelObject(GL_SHADER, hFragProg, frag_prog_lump);

		int vp_size = (int)vp_comb.Len();
		int fp_size = (int)fp_comb.Len();

		const char *vp_ptr = vp_comb.GetChars();
		const char *fp_ptr = fp_comb.GetChars();

		glShaderSource(hVertProg, 1, &vp_ptr, &vp_size);
		glShaderSource(hFragProg, 1, &fp_ptr, &fp_size);

		glCompileShader(hVertProg);
		glCompileShader(hFragProg);

		glAttachShader(hShader, hVertProg);
		glAttachShader(hShader, hFragProg);
		if (glProgramParameteri && IsShaderCacheActive())
			glProgramParameteri(hShader, GL_PROGRAM_BINARY_RETRIEVABLE_HINT, GL_TRUE);

		glLinkProgram(hShader);
	}
	else
	{
		hVertProg = 0;
		hFragProg = 0;
	}

	mPending = new PendingLoadState();
	mPending->name = name;
	mPending->vp_comb = std::move(vp_comb);
	mPending->fp_comb = std::move(fp_comb);
	mPending->filenames_for_error = std::move(filenames_for_error);
	mPending->linkedFromBinary = linked;
	mPending->lightbuffertype = lightbuffertype;
	return true;
}

bool FShader::FinishLoad()
{
	if (!mPending)
		return hShader != 0;

	PendingLoadState *pending = mPending;
	mPending = nullptr;
	bool lightbuffertype = pending->lightbuffertype;

	if (!pending->linkedFromBinary)
	{
		GLint status = 0;
		glGetProgramiv(hShader, GL_LINK_STATUS, &status);
		if (status == GL_FALSE)
		{
			FString error;
			bool errored = false;
			if (glGetShaderiv(hVertProg, GL_COMPILE_STATUS, &status); status == GL_FALSE)
			{
				TArray<char> buffer;
				GLint info_log_length = 1;
				glGetShaderiv(hVertProg, GL_INFO_LOG_LENGTH, &info_log_length);
				buffer.Resize(info_log_length + 1);
				glGetShaderInfoLog(hVertProg, info_log_length + 1, NULL, buffer.Data());
				if (*buffer.Data())
					error << "Vertex shader:\n" << ProcessShaderError(buffer.Data(), pending->filenames_for_error) << "\n";
				errored = true;
			}
			if (glGetShaderiv(hFragProg, GL_COMPILE_STATUS, &status); status == GL_FALSE)
			{
				TArray<char> buffer;
				GLint info_log_length = 1;
				glGetShaderiv(hFragProg, GL_INFO_LOG_LENGTH, &info_log_length);
				buffer.Resize(info_log_length + 1);
				glGetShaderInfoLog(hFragProg, info_log_length + 1, NULL, buffer.Data());
				if (*buffer.Data())
					error << "Fragment shader:\n" << ProcessShaderError(buffer.Data(), pending->filenames_for_error) << "\n";
				errored = true;
			}
			if (errored)
			{
				FString shaderName = pending->name;
				delete pending;
				I_Error("Errors Compiliong Shader '%s':\n%s\n", shaderName.GetChars(), error.GetChars());
			}

			TArray<char> buffer;
			GLint info_log_length = 1;
			glGetProgramiv(hShader, GL_INFO_LOG_LENGTH, &info_log_length);
			buffer.Resize(info_log_length + 1);
			glGetProgramInfoLog(hShader, info_log_length + 1, NULL, buffer.Data());
			if (*buffer.Data())
				error << "Linking:\n" << buffer.Data() << "\n";

			FString shaderName = pending->name;
			delete pending;
			I_Error("Errors Linking Shader '%s':\n%s\n", shaderName.GetChars(), error.GetChars());
		}
		else if (glProgramBinary && IsShaderCacheActive())
		{
			int binaryLength = 0;
			glGetProgramiv(hShader, GL_PROGRAM_BINARY_LENGTH, &binaryLength);
			if (binaryLength > 0)
			{
				TArray<uint8_t> binary;
				uint32_t binaryFormat = 0;
				binary.Resize(binaryLength);
				glGetProgramBinary(hShader, binary.Size(), &binaryLength, &binaryFormat, binary.Data());
				binary.Resize(binaryLength);
				SaveCachedProgramBinary(pending->vp_comb, pending->fp_comb, binary, binaryFormat);
			}
		}
	}
	delete pending;

	muDesaturation.Init(hShader, "uDesaturationFactor");
	muFogEnabled.Init(hShader, "uFogEnabled");
	muTextureMode.Init(hShader, "uTextureMode");
	muLightParms.Init(hShader, "uLightAttr");
	muClipSplit.Init(hShader, "uClipSplit");
	muLightIndex.Init(hShader, "uLightIndex");
	muBoneIndexBase.Init(hShader, "uBoneIndexBase");
	muModelFeatures.Init(hShader, "uModelFeatures");
	muFogColor.Init(hShader, "uFogColor");
	muDynLightColor.Init(hShader, "uDynLightColor");
	muObjectColor.Init(hShader, "uObjectColor");
	muObjectColor2.Init(hShader, "uObjectColor2");
	muGlowBottomColor.Init(hShader, "uGlowBottomColor");
	muGlowTopColor.Init(hShader, "uGlowTopColor");
	muGlowBottomPlane.Init(hShader, "uGlowBottomPlane");
	muGlowTopPlane.Init(hShader, "uGlowTopPlane");
	muGradientBottomPlane.Init(hShader, "uGradientBottomPlane");
	muGradientTopPlane.Init(hShader, "uGradientTopPlane");
	muSplitBottomPlane.Init(hShader, "uSplitBottomPlane");
	muSplitTopPlane.Init(hShader, "uSplitTopPlane");
	muDetailParms.Init(hShader, "uDetailParms");
#ifdef NPOT_EMULATION
	muNpotEmulation.Init(hShader, "uNpotEmulation");
#endif
	muInterpolationFactor.Init(hShader, "uInterpolationFactor");
	muAlphaThreshold.Init(hShader, "uAlphaThreshold");
	muSpecularMaterial.Init(hShader, "uSpecularMaterial");
	muAddColor.Init(hShader, "uAddColor");
	muTextureAddColor.Init(hShader, "uTextureAddColor");
	muTextureModulateColor.Init(hShader, "uTextureModulateColor");
	muTextureBlendColor.Init(hShader, "uTextureBlendColor");
	muTimer.Init(hShader, "timer");
    muNrPlateRoom.Init(hShader,"nrPlateRoom");
    muNrPlateTint.Init(hShader,"nrPlateTint");
	muFlipbook.Init(hShader, "uFlipbook");
	muMaterialParams.Init(hShader, "uMaterialParams");

	lights_index = glGetUniformLocation(hShader, "lights");
	modelmatrix_index = glGetUniformLocation(hShader, "ModelMatrix");
	texturematrix_index = glGetUniformLocation(hShader, "TextureMatrix");
	normalmodelmatrix_index = glGetUniformLocation(hShader, "NormalModelMatrix");

	if (!lightbuffertype)
	{
		int tempindex = glGetUniformBlockIndex(hShader, "LightBufferUBO");
		if (tempindex != -1) glUniformBlockBinding(hShader, tempindex, LIGHTBUF_BINDINGPOINT);

		tempindex = glGetUniformBlockIndex(hShader, "BoneBufferUBO");
		if (tempindex != -1) glUniformBlockBinding(hShader, tempindex, BONEBUF_BINDINGPOINT);
	}
	int tempindex = glGetUniformBlockIndex(hShader, "ViewpointUBO");
	if (tempindex != -1) glUniformBlockBinding(hShader, tempindex, VIEWPOINT_BINDINGPOINT);

	glUseProgram(hShader);

	// set up other texture units (if needed by the shader)
	for (int i = 2; i<16; i++)
	{
		char stringbuf[20];
		mysnprintf(stringbuf, 20, "texture%d", i);
		tempindex = glGetUniformLocation(hShader, stringbuf);
		if (tempindex != -1) glUniform1i(tempindex, i - 1);
	}

	int shadowmapindex = glGetUniformLocation(hShader, "ShadowMap");
	if (shadowmapindex != -1) glUniform1i(shadowmapindex, 16);
	int modelmapindex = glGetUniformLocation(hShader, "ModelShadowAtlas");
	if (modelmapindex != -1) glUniform1i(modelmapindex, 18);
	mModelShadowCount = glGetUniformLocation(hShader, "ModelShadowCount");
	mModelShadowParams = glGetUniformLocation(hShader, "ModelShadowParams");
	mModelShadowPositions = glGetUniformLocation(hShader, "ModelShadowPositions");
	mModelShadowRows = glGetUniformLocation(hShader, "ModelShadowRows");
	mModelShadowTileMasks = glGetUniformLocation(hShader, "ModelShadowTileMasks");
	mModelShadowSpotRight = glGetUniformLocation(hShader, "ModelShadowSpotRight");
	mModelShadowSpotUp = glGetUniformLocation(hShader, "ModelShadowSpotUp");
	mModelShadowSpotFwd = glGetUniformLocation(hShader, "ModelShadowSpotFwd");

	int lightmapindex = glGetUniformLocation(hShader, "LightMap");
	if (lightmapindex != -1) glUniform1i(lightmapindex, 17);

	glUseProgram(0);
    // Loading-screen draws can have cached a material shader while incremental
    // compilation temporarily binds other programs. Keep the manager's cache
    // in sync with the actual unbound program, even with no custom materials.
    GLRenderer->mShaderManager->SetActiveShader(nullptr);
	return true;
}

bool FShader::Load(const char * name, const char * vert_prog_lump, const char * frag_prog_lump, const char * proc_prog_lump, const char * light_fragprog, const char * defines)
{
	if (!StartLoad(name, vert_prog_lump, frag_prog_lump, proc_prog_lump, light_fragprog, defines))
		return false;
	return FinishLoad();
}

//==========================================================================
//
//
//
//==========================================================================

FShader::~FShader()
{
	if (mPending) delete mPending;
	glDeleteProgram(hShader);
	if (hVertProg != 0)
		glDeleteShader(hVertProg);
	if (hFragProg != 0)
		glDeleteShader(hFragProg);
}


//==========================================================================
//
//
//
//==========================================================================

bool FShader::Bind()
{
	GLRenderer->mShaderManager->SetActiveShader(this);
	auto &sm = screen->mShadowMap;
	int count = (sm.Enabled() && sm.ModelDepthReady && GLRenderer->mModelShadowMap)
		? std::min(sm.SilhouetteLightCount, IShadowMap::MAX_SILHOUETTE_LIGHTS) : 0;
	if (mModelShadowCount >= 0 && count != mModelShadowLastCount)
	{
		glUniform1i(mModelShadowCount, count);
		mModelShadowLastCount = count;
	}
	if (mModelShadowCount >= 0 && count > 0 && mModelShadowVersion != GLRenderer->mModelShadowMap->Version)
	{
		mModelShadowVersion = GLRenderer->mModelShadowMap->Version;
		float bias = ModelShadowBias();
		if (mModelShadowParams >= 0)
			glUniform4f(mModelShadowParams, float(sm.ModelAtlasFaceSize), bias, bias * 4.f, float(sm.ModelAtlasRows));
		float positions[IShadowMap::MAX_SILHOUETTE_LIGHTS * 4] = {};
		float rows[IShadowMap::MAX_SILHOUETTE_LIGHTS] = {};
		int masks[IShadowMap::MAX_SILHOUETTE_LIGHTS] = {};
		float spotRight[IShadowMap::MAX_SILHOUETTE_LIGHTS * 4] = {};
		float spotUp[IShadowMap::MAX_SILHOUETTE_LIGHTS * 4] = {};
		float spotFwd[IShadowMap::MAX_SILHOUETTE_LIGHTS * 4] = {};
		for (int i = 0; i < count; ++i)
		{
			const auto &sl = sm.SilhouetteLights[i];
			for (int k = 0; k < 4; ++k)
			{
				positions[i * 4 + k] = sl.Position[k];
				spotRight[i * 4 + k] = sl.SpotRight[k];
				spotUp[i * 4 + k] = sl.SpotUp[k];
				spotFwd[i * 4 + k] = sl.SpotFwd[k];
			}
			rows[i] = sl.ShadowRow;
			masks[i] = int(sl.TileMask);
		}
		if (mModelShadowPositions >= 0) glUniform4fv(mModelShadowPositions, count, positions);
		if (mModelShadowRows >= 0) glUniform1fv(mModelShadowRows, count, rows);
		if (mModelShadowTileMasks >= 0) glUniform1iv(mModelShadowTileMasks, count, masks);
		if (mModelShadowSpotRight >= 0) glUniform4fv(mModelShadowSpotRight, count, spotRight);
		if (mModelShadowSpotUp >= 0) glUniform4fv(mModelShadowSpotUp, count, spotUp);
		if (mModelShadowSpotFwd >= 0) glUniform4fv(mModelShadowSpotFwd, count, spotFwd);
	}
	return true;
}

//==========================================================================
//
// Since all shaders are REQUIRED, any error here needs to be fatal
//
//==========================================================================

FShader *FShaderCollection::StartCompile(const char *ShaderName, const char *ShaderPath, const char *LightModePath, const char *shaderdefines, bool usediscard, EPassType passType)
{
	FString defines;
	if (shaderdefines) defines += shaderdefines;
	// this can't be in the shader code due to ATI strangeness.
	if (!usediscard) defines += "#define NO_ALPHATEST\n";
	if (passType == GBUFFER_PASS) defines += "#define GBUFFER_PASS\n";

	FShader *shader = NULL;
	try
	{
		shader = new FShader(ShaderName, mModelShadows);
		if (!shader->StartLoad(ShaderName, "shaders/glsl/main.vp", "shaders/glsl/main.fp", ShaderPath, LightModePath, defines.GetChars()))
		{
			I_FatalError("Unable to load shader %s\n", ShaderName);
		}
	}
	catch(CRecoverableError &err)
	{
		if (shader != NULL) delete shader;
		shader = NULL;
		I_FatalError("Unable to load shader %s:\n%s\n", ShaderName, err.GetMessage());
	}
	return shader;
}

FShader *FShaderCollection::Compile (const char *ShaderName, const char *ShaderPath, const char *LightModePath, const char *shaderdefines, bool usediscard, EPassType passType)
{
	FShader *shader = StartCompile(ShaderName, ShaderPath, LightModePath, shaderdefines, usediscard, passType);
	if (shader)
	{
		try
		{
			if (!shader->FinishLoad())
			{
				I_FatalError("Unable to load shader %s\n", ShaderName);
			}
		}
		catch(CRecoverableError &err)
		{
			delete shader;
			I_FatalError("Unable to load shader %s:\n%s\n", ShaderName, err.GetMessage());
		}
	}
	return shader;
}

//==========================================================================
//
//
//
//==========================================================================

FShaderManager::FShaderManager()
{
	EnableParallelShaderCompile();
	for (int passType = 0; passType < MAX_PASS_TYPES; passType++)
	{
		mPassShaders.Push(new FShaderCollection((EPassType)passType, true));
		mModelPassShaders.Push(nullptr);
	}
}

bool FShaderManager::CompileNextShader()
{
	if (mBootstrapStep == 0)
	{
		mPassShaders[NORMAL_PASS]->QueueMaterialShader(SHADER_Default);
		mPassShaders[NORMAL_PASS]->QueueMaterialShader(SHADER_NoTexture);
		mBootstrapStep = 1;
		return false;
	}
	if (mBootstrapStep == 1)
	{
		mPassShaders[NORMAL_PASS]->FinishQueuedShaders();
		mBootstrapStep = 2;
		return true;
	}
	if (mCompilePass >= 0 && mCompilePass < (int)mPassShaders.Size())
	{
		if (mPassShaders[mCompilePass]->CompileNextShader())
		{
			mCompilePass++;
			if (mCompilePass >= MAX_PASS_TYPES)
			{
				mCompilePass = -1;
			}
		}
	}
	return true;
}

FShaderManager::~FShaderManager()
{
	glUseProgram(0);
	mActiveShader = NULL;

	FlushShaderCache();
	for (auto collection : mPassShaders)
		delete collection;
	for (auto collection : mModelPassShaders)
		delete collection;
}

FShaderCollection *FShaderManager::GetCollection(EPassType passType)
{
	return mPassShaders[passType];
}

void FShaderManager::SetActiveShader(FShader *sh)
{
	if (mActiveShader != sh)
	{
		glUseProgram(sh!= NULL? sh->GetHandle() : 0);
		mActiveShader = sh;
	}
}

void FShaderManager::EnsureMaterialShader(unsigned int eff, EPassType passType)
{
	if ((r_skipmats && eff >= 3 && eff <= 4))
		eff = 0;
	if (passType < mPassShaders.Size())
		GetCollection(passType)->Get(eff, true);
}

void FShaderManager::QueueMaterialShader(unsigned int eff, EPassType passType)
{
	if ((r_skipmats && eff >= 3 && eff <= 4))
		eff = 0;
	if (passType < mPassShaders.Size())
		GetCollection(passType)->QueueMaterialShader(eff);
}

void FShaderManager::FinishQueuedShaders()
{
	for (auto collection : mPassShaders)
	{
		if (collection)
			collection->FinishQueuedShaders();
	}
}

FShader *FShaderManager::BindEffect(int effect, EPassType passType)
{
	if (passType < mPassShaders.Size())
		return GetCollection(passType)->BindEffect(effect);
	else
		return nullptr;
}

FShader *FShaderManager::Get(unsigned int eff, bool alphateston, EPassType passType)
{
	if ((r_skipmats && eff >= 3 && eff <= 4))
		eff = 0;

	if (passType < mPassShaders.Size())
		return GetCollection(passType)->Get(eff, alphateston);
	else
		return nullptr;
}

//==========================================================================
//
//
//
//==========================================================================

FShaderCollection::FShaderCollection(EPassType passType, bool modelShadows)
{
	mPassType = passType;
	mModelShadows = modelShadows;
	mMaterialShaders.Clear();
	for (int i = 0; i < MAX_EFFECTS; i++)
	{
		mEffectShaders[i] = NULL;
	}
}

//==========================================================================
//
//
//
//==========================================================================

FShaderCollection::~FShaderCollection()
{
	Clean();
}

void FShaderCollection::EnsureMaterialSize()
{
	unsigned int needed = FIRST_USER_SHADER + usershaders.Size();
	while (mMaterialShaders.Size() < needed)
	{
		mMaterialShaders.Push(nullptr);
	}
}

void FShaderCollection::QueueMaterialShader(unsigned int eff)
{
	EnsureMaterialSize();
	if (eff >= mMaterialShaders.Size() || mMaterialShaders[eff] != nullptr)
		return;

	FShader *shc = nullptr;
	if (eff < FIRST_USER_SHADER)
	{
		shc = StartCompile(defaultshaders[eff].ShaderName, defaultshaders[eff].gettexelfunc, defaultshaders[eff].lightfunc, defaultshaders[eff].Defines, true, mPassType);
	}
	else
	{
		unsigned int i = eff - FIRST_USER_SHADER;
		FString name = ExtractFileBase(usershaders[i].shader.GetChars());
		FString defines = defaultshaders[usershaders[i].shaderType].Defines + usershaders[i].defines;
		shc = StartCompile(name.GetChars(), usershaders[i].shader.GetChars(), defaultshaders[usershaders[i].shaderType].lightfunc, defines.GetChars(), true, mPassType);
	}
	mMaterialShaders[eff] = shc;
	mHasPending = true;
}

void FShaderCollection::FinishQueuedShaders()
{
	if (!mHasPending)
		return;
	mHasPending = false;
	for (unsigned int i = 0; i < mMaterialShaders.Size(); i++)
	{
		if (mMaterialShaders[i] != nullptr && mMaterialShaders[i]->IsPending())
		{
			try
			{
				mMaterialShaders[i]->FinishLoad();
			}
			catch (CRecoverableError &err)
			{
				I_FatalError("Unable to load shader:\n%s\n", err.GetMessage());
			}
		}
	}
	FlushShaderCache();
}

FShader *FShaderCollection::CompileMaterialShader(unsigned int eff)
{
	EnsureMaterialSize();
	if (eff >= mMaterialShaders.Size())
		return nullptr;
	if (mMaterialShaders[eff] != nullptr)
	{
		if (mMaterialShaders[eff]->IsPending())
			FinishQueuedShaders();
		return mMaterialShaders[eff];
	}

	FShader *shc = nullptr;
	if (eff < FIRST_USER_SHADER)
	{
		shc = Compile(defaultshaders[eff].ShaderName, defaultshaders[eff].gettexelfunc, defaultshaders[eff].lightfunc, defaultshaders[eff].Defines, true, mPassType);
	}
	else
	{
		unsigned int i = eff - FIRST_USER_SHADER;
		FString name = ExtractFileBase(usershaders[i].shader.GetChars());
		FString defines = defaultshaders[usershaders[i].shaderType].Defines + usershaders[i].defines;
		shc = Compile(name.GetChars(), usershaders[i].shader.GetChars(), defaultshaders[usershaders[i].shaderType].lightfunc, defines.GetChars(), true, mPassType);
	}
	mMaterialShaders[eff] = shc;
	FlushShaderCache();
	return shc;
}

FShader *FShaderCollection::CompileEffectShader(int effect)
{
	if (effect < 0 || effect >= MAX_EFFECTS)
		return nullptr;
	if (mEffectShaders[effect] != nullptr)
		return mEffectShaders[effect];

	FShader *eff = new FShader(effectshaders[effect].ShaderName, mModelShadows);
	if (!eff->Load(effectshaders[effect].ShaderName, effectshaders[effect].vp, effectshaders[effect].fp1,
					effectshaders[effect].fp2, effectshaders[effect].fp3, effectshaders[effect].defines))
	{
		delete eff;
		return nullptr;
	}
	mEffectShaders[effect] = eff;
	FlushShaderCache();
	return eff;
}

//==========================================================================
//
//
//
//==========================================================================

bool FShaderCollection::CompileNextShader()
{
	EnsureMaterialSize();
	while (mCompileState == 0)
	{
		if (mCompileIndex >= (int)mMaterialShaders.Size())
		{
			mCompileIndex = 0;
			mCompileState = 1;
			break;
		}
		int idx = mCompileIndex++;
		if (mMaterialShaders[idx] == nullptr)
		{
			CompileMaterialShader(idx);
			return false;
		}
	}
	while (mCompileState == 1)
	{
		if (mCompileIndex >= MAX_EFFECTS)
		{
			mCompileState = 2;
			FlushShaderCache();
			return true;
		}
		int idx = mCompileIndex++;
		if (mEffectShaders[idx] == nullptr)
		{
			CompileEffectShader(idx);
			return false;
		}
	}
	return true;
}

//==========================================================================
//
//
//
//==========================================================================

void FShaderCollection::Clean()
{
	for (unsigned int i = 0; i < mMaterialShaders.Size(); i++)
	{
		if (mMaterialShaders[i] != NULL) delete mMaterialShaders[i];
	}
	for (int i = 0; i < MAX_EFFECTS; i++)
	{
		if (mEffectShaders[i] != NULL) delete mEffectShaders[i];
		mEffectShaders[i] = NULL;
	}
	mMaterialShaders.Clear();
}

//==========================================================================
//
//
//
//==========================================================================

int FShaderCollection::Find(const char * shn)
{
	FName sfn = shn;

	for(unsigned int i=0;i<mMaterialShaders.Size();i++)
	{
		if (mMaterialShaders[i] != NULL && mMaterialShaders[i]->mName == sfn)
		{
			return i;
		}
	}
	return -1;
}


//==========================================================================
//
//
//
//==========================================================================

FShader *FShaderCollection::BindEffect(int effect)
{
	if (effect >= 0 && effect < MAX_EFFECTS)
	{
		if (mEffectShaders[effect] == NULL)
		{
			CompileEffectShader(effect);
		}
		if (mEffectShaders[effect] != NULL)
		{
			mEffectShaders[effect]->Bind();
			return mEffectShaders[effect];
		}
	}
	return NULL;
}


//==========================================================================
//
//
//
//==========================================================================

void gl_DestroyUserShaders()
{
	// todo
}
}

#define GPU_MEMORY_INFO_DEDICATED_VIDMEM_NVX 0x9047
#define GPU_MEMORY_INFO_TOTAL_AVAILABLE_MEMORY_NVX 0x9048
#define GPU_MEMORY_INFO_CURRENT_AVAILABLE_VIDMEM_NVX 0x9049
#define GPU_MEMORY_INFO_EVICTION_COUNT_NVX 0x904A
#define GPU_MEMORY_INFO_EVICTED_MEMORY_NVX 0x904B

#define VBO_FREE_MEMORY_ATI 0x87FB
#define TEXTURE_FREE_MEMORY_ATI 0x87FC
#define RENDERBUFFER_FREE_MEMORY_ATI 0x87FD

static FString FormatKB(int kb)
{
	int gb = kb / (1024 * 1024);
	kb -= gb * (1024 * 1024);
	int mb = kb / 1024;
	kb -= mb * 1024;
	FString tmp = "";
	tmp.Format("%d GB %d MB %d KB", gb, mb, kb);
	return tmp;
}

void PrintVRAM_NV(FString &out)
{
	int dedicatedMemoryNVidia = -1;
	glGetIntegerv(GPU_MEMORY_INFO_DEDICATED_VIDMEM_NVX, &dedicatedMemoryNVidia);
	int totalMemoryNVidia = -1;
	glGetIntegerv(GPU_MEMORY_INFO_TOTAL_AVAILABLE_MEMORY_NVX, &totalMemoryNVidia);
	int freeMemoryNVidia = -1;
	glGetIntegerv(GPU_MEMORY_INFO_CURRENT_AVAILABLE_VIDMEM_NVX, &freeMemoryNVidia);
	int evictionCountNVidia = -1;
	glGetIntegerv(GPU_MEMORY_INFO_EVICTION_COUNT_NVX, &evictionCountNVidia);
	int evictedMemoryNVidia = -1;
	glGetIntegerv(GPU_MEMORY_INFO_EVICTED_MEMORY_NVX, &evictedMemoryNVidia);

	out.AppendFormat("Dedicated VRAM: %s\n", FormatKB(dedicatedMemoryNVidia).GetChars());
	out.AppendFormat("Total VRAM: %s\n", FormatKB(totalMemoryNVidia).GetChars());
	out.AppendFormat("Free VRAM: %s\n", FormatKB(freeMemoryNVidia).GetChars());
	out.AppendFormat("Eviction Count: %d\n", evictionCountNVidia);
	out.AppendFormat("Evicted Memory: %s", FormatKB(evictedMemoryNVidia).GetChars());
}

void PrintVRAM_ATI(FString &out)
{
	struct gpu_memory_info_t
	{
		int total_free = -1;
		int largest_block = -1;
		int total_aux_free = -1;
		int largest_aux_block = -1;
	};

	gpu_memory_info_t texture_free_memory;

	glGetIntegerv(TEXTURE_FREE_MEMORY_ATI, &texture_free_memory.total_free);

	out.AppendFormat("VRAM:\n");
	out.AppendFormat("    Total Free: %s\n", FormatKB(texture_free_memory.total_free).GetChars());
	out.AppendFormat("    Largest Free Block: %s\n", FormatKB(texture_free_memory.largest_block).GetChars());
	out.AppendFormat("    Total Aux. Free: %s\n", FormatKB(texture_free_memory.total_aux_free).GetChars());
	out.AppendFormat("    Largest Free Aux. Block: %s\n", FormatKB(texture_free_memory.largest_aux_block).GetChars());
}

