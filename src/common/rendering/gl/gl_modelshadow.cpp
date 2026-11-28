// SPDX-License-Identifier: GPL-3.0-or-later
#include "gl_modelshadow.h"
#include "gl_buffers.h"
#include "gl_shaderprogram.h"
#include "gl_postprocessstate.h"
#include "hwrenderer/data/hw_modelvertexbuffer.h"
#include "hwrenderer/data/hw_shadowmap.h"
#include "hwrenderer/data/hw_bonebuffer.h"
#include "models.h"
#include "hw_models.h"
#include "model_iqm.h"
#include "actor.h"
#include "actorinlines.h"
#include "v_video.h"
#include "c_cvars.h"
#include "c_dispatch.h"
#include "printf.h"
#include "filesystem.h"
#include "d_net.h"
#include <algorithm>

// Off by default. Unsupported meshes and lights retain circle fallback.
CVAR(Bool, gl_light_shadowmap_models, false, CVAR_ARCHIVE)
EXTERN_CVAR(Bool, gl_model_dqs)
CVAR(Bool, gl_light_shadowmap_models_debug, false, 0)
// Diagnostic ablation: preserve room shadows while isolating the player source.
CVAR(Bool, gl_playerlamp_modelshadow, true, 0)
// Atlas face size in texels: 256, 512 or 1024. Read once at startup, since the
// atlas and every material shader are built around it.
CVAR(Int, gl_light_shadowmap_models_size, 512, CVAR_ARCHIVE)
// Depth margin in map units at which a surface stops shadowing itself. Scaled
// by 256/size, so a finer atlas gets a proportionally tighter margin.
CVAR(Float, gl_light_shadowmap_models_bias, 0.5f, CVAR_ARCHIVE)

int ModelShadowFaceSize()
{
	static int size = 0;
	if (size == 0)
	{
		int v = gl_light_shadowmap_models_size;
		size = v >= 1024 ? 1024 : v >= 512 ? 512 : 256;
	}
	return size;
}

float ModelShadowBias()
{
	static float bias = -1;
	if (bias < 0)
	{
		float v = gl_light_shadowmap_models_bias;
		bias = (v < .05f ? .05f : v > 4.f ? 4.f : v) * 256.f / ModelShadowFaceSize();
	}
	return bias;
}

CCMD(modelshadowstats)
{
	auto &sm = screen->mShadowMap;
	Printf(PRINT_NONOTIFY, "MODEL_SHADOW ready=%d draws=%d triangles=%d face=%d bias=%.3f\n", sm.ModelDepthReady, sm.ModelDepthDraws, sm.ModelDepthTriangles, ModelShadowFaceSize(), ModelShadowBias());
	for (int i = 0; i < 5; ++i)
		Printf(PRINT_NONOTIFY, "MODEL_SHADOW light=%d xyz=(%.2f,%.2f,%.2f) radius=%.2f row=%.0f\n", i,
			sm.FogPositions[i][0], sm.FogPositions[i][1], sm.FogPositions[i][2], sm.FogPositions[i][3], sm.FogColors[i][3]);
}

namespace OpenGLRenderer
{
#define FaceSize ModelShadowFaceSize()   // resolved on first use, after the config is read

FGLModelShadowMap::~FGLModelShadowMap()
{
	if (Texture) glDeleteTextures(1, &Texture);
	if (Depth) glDeleteRenderbuffers(1, &Depth);
	if (Framebuffer) glDeleteFramebuffers(1, &Framebuffer);
	if (VAO) glDeleteVertexArrays(1, &VAO);
}

IModelVertexBuffer *FGLModelShadowMap::CreateVertexBuffer(bool indexed, bool singleframe)
{
	return new FModelVertexBuffer(indexed, singleframe);
}

VSMatrix FGLModelShadowMap::GetViewToWorldMatrix()
{
	VSMatrix identity;
	identity.loadIdentity();
	return identity;
}

void FGLModelShadowMap::SetupFrame(FModel *model, unsigned frame1, unsigned frame2, unsigned, int boneBase)
{
	// Opaque IQM only in this initial pass. Other model formats need their own
	// material/alpha and vertex animation policies before replacing fallback.
	Buffer = dynamic_cast<IQMModel *>(model)
		? static_cast<FModelVertexBuffer *>(model->GetVertexBuffer(GetType())) : nullptr;
	Frame1 = frame1;
	Frame2 = frame2;
	BoneBase = boneBase;
	if (model->NumJoints() > 0 && BoneBase < 0 && !static_cast<IQMModel *>(model)->HasIdentityBones()) Buffer = nullptr;
	Interpolation = 0;
	HasBounds = Buffer ? model->GetModelBounds(BoundsMin, BoundsMax) : false;
}

void FGLModelShadowMap::DrawArrays(int start, int count)
{
	if (Buffer) Draws.Push({Buffer, Matrix, Frame1, Frame2, BoneBase, Interpolation, start, count, false, Actor,
		HasBounds, {BoundsMin[0], BoundsMin[1], BoundsMin[2]}, {BoundsMax[0], BoundsMax[1], BoundsMax[2]}, 0u});
}

void FGLModelShadowMap::DrawElements(int count, size_t offset)
{
	if (Buffer) Draws.Push({Buffer, Matrix, Frame1, Frame2, BoneBase, Interpolation, int(offset), count, true, Actor,
		HasBounds, {BoundsMin[0], BoundsMin[1], BoundsMin[2]}, {BoundsMax[0], BoundsMax[1], BoundsMax[2]}, 0u});
}

void FGLModelShadowMap::Initialize()
{
	Shader = std::make_unique<FShaderProgram>();
	FString boneDefines;
	if (!screen->mBones->GetBufferType()) boneDefines.Format("#define NUM_UBO_BONES %u\n", screen->mBones->GetBlockSize());
	FString vertexCode = GetStringFromLump(fileSystem.GetNumForFullName("shaders/glsl/modelshadow.vp"));
	vertexCode.Substitute("#include \"shaders/glsl/modelskinning.glsl\"", GetStringFromLump(fileSystem.GetNumForFullName("shaders/glsl/modelskinning.glsl")));
	Shader->Compile(FShaderProgram::Vertex, "shaders/glsl/modelshadow.vp", vertexCode, boneDefines.GetChars(), 430);
	Shader->Compile(FShaderProgram::Fragment, "shaders/glsl/modelshadow.fp", "", 430);
	Shader->Link("IQM model shadow depth");
	Uniform.ModelDQS = glGetUniformLocation(Shader->Handle(), "ModelDQS");
	Uniform.LightPosition = glGetUniformLocation(Shader->Handle(), "LightPosition");
	Uniform.LightRadius = glGetUniformLocation(Shader->Handle(), "LightRadius");
	Uniform.Face = glGetUniformLocation(Shader->Handle(), "Face");
	Uniform.ObjectToWorld = glGetUniformLocation(Shader->Handle(), "ObjectToWorld");
	Uniform.BoneBase = glGetUniformLocation(Shader->Handle(), "BoneBase");
	Uniform.Interpolation = glGetUniformLocation(Shader->Handle(), "Interpolation");
	glGenVertexArrays(1, &VAO);
	glGenTextures(1, &Texture);
	glBindTexture(GL_TEXTURE_2D, Texture);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_R32F, FaceSize*6, FaceSize*5, 0, GL_RED, GL_FLOAT, nullptr);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glGenRenderbuffers(1, &Depth);
	glBindRenderbuffer(GL_RENDERBUFFER, Depth);
	glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, FaceSize*6, FaceSize*5);
	glGenFramebuffers(1, &Framebuffer);
	glBindFramebuffer(GL_FRAMEBUFFER, Framebuffer);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, Texture, 0);
	glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, Depth);
	if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
		I_FatalError("Model shadow atlas framebuffer is incomplete");
}

void FGLModelShadowMap::BindTexture(int unit)
{
	glActiveTexture(GL_TEXTURE0 + unit);
	glBindTexture(GL_TEXTURE_2D, Texture);
}

void FGLModelShadowMap::Update(IShadowMap &sm)
{
	Ready = sm.ModelDepthReady = false;
	sm.ModelTileMask = 0;
	sm.ModelDepthDraws = sm.ModelDepthTriangles = 0;
	if (!gl_light_shadowmap_models) { sm.ModelCasters.Clear(); return; }
	bool hasLight = false;
	for (int i = 0; i < 5; ++i) hasLight |= sm.FogPositions[i][3] > .25f;
	if (!hasLight) { sm.ModelCasters.Clear(); return; }

	// Bone uploads require a mapped buffer, just as in the scene draw pass.
	// Record once before the face loops, avoiding 30 evaluations per actor.
	Draws.Clear();
	screen->mBones->Map();
	for (auto actor : sm.ModelCasters)
	{
		if (actor->RenderStyle != DefaultRenderStyle() || actor->Alpha < 1 || !actor->state) continue;
		auto frame = FindModelFrame(actor, actor->sprite, actor->frame, !!(actor->flags & MF_DROPPED));
		if (!frame) continue;
		Actor = actor;
		double fraction = Net_ModifyObjectFrac(actor, sm.ModelTicFrac);
		AnimateModelBones(actor, sm.ModelTicFrac);
		auto p = actor->InterpolatedPosition(fraction) + actor->WorldOffset;
		p.Z += actor->GetBobOffset(fraction) - actor->Floorclip;
		RenderModel(this, float(p.X), float(p.Y), float(p.Z), frame, actor, fraction);
	}
	screen->mBones->Unmap();
	sm.ModelDepthDraws = Draws.Size();
	for (const auto &draw : Draws) sm.ModelDepthTriangles += draw.Count/3;
	static int reportedDraws = -1;
	static unsigned int debugFrames = 0;
	bool report = gl_light_shadowmap_models_debug && (reportedDraws != sm.ModelDepthDraws || (++debugFrames % 120) == 0);
	if (report)
	{
		reportedDraws = sm.ModelDepthDraws;
		Printf(PRINT_LOG, "MODEL_SHADOW submitted draws=%d triangles=%d\n", sm.ModelDepthDraws, sm.ModelDepthTriangles);
		for (int i = 0; i < 5; ++i)
			Printf(PRINT_LOG, "MODEL_SHADOW slot=%d xyz=%.3f,%.3f,%.3f radius=%.3f\n", i,
				sm.FogPositions[i][0],sm.FogPositions[i][1],sm.FogPositions[i][2],sm.FogPositions[i][3]);
		if (Draws.Size())
		{
			float m[16]; Draws[0].Matrix.copy(m);
			Printf(PRINT_LOG, "MODEL_SHADOW bonebase=%d matrix_translation=%.3f,%.3f,%.3f prior_glerror=%x\n", Draws[0].BoneBase,m[12],m[13],m[14],glGetError());
		}
	}
	Actor = nullptr;
	if (Draws.Size() == 0) { sm.ModelCasters.Clear(); return; }
	for (unsigned i = 0; i < sm.ModelCasters.Size(); ++i)
		for (const auto &draw : Draws) if (draw.Actor == sm.ModelCasters[i]) { sm.MarkModelCaster(i); break; }
	sm.ModelCasters.Clear();
	sm.UploadCasterFlags();

	FGLPostProcessState saved;
	saved.SaveTextureBindings(1);
	GLint oldFB, oldReadFB, oldVAO, oldViewport[4], oldDepthFunc, oldRB;
	GLboolean oldDepthMask, oldCull, oldClamp, oldColorMask[4];
	GLboolean oldStencil = glIsEnabled(GL_STENCIL_TEST);
	GLboolean oldOffset = glIsEnabled(GL_POLYGON_OFFSET_FILL);
	GLboolean oldClip[8];
	GLint oldBoneBuffer = 0, oldUniformBuffer = 0;
	GLint64 oldBoneStart = 0, oldBoneSize = 0;
	if (!screen->mBones->GetBufferType())
	{
		glGetIntegerv(GL_UNIFORM_BUFFER_BINDING, &oldUniformBuffer);
		glGetIntegeri_v(GL_UNIFORM_BUFFER_BINDING, 7, &oldBoneBuffer);
		glGetInteger64i_v(GL_UNIFORM_BUFFER_START, 7, &oldBoneStart);
		glGetInteger64i_v(GL_UNIFORM_BUFFER_SIZE, 7, &oldBoneSize);
	}
	GLdouble oldDepthRange[2];
	glGetDoublev(GL_DEPTH_RANGE, oldDepthRange);
	for (int i = 0; i < 8; ++i)
	{
		oldClip[i] = glIsEnabled(GL_CLIP_DISTANCE0+i);
		glDisable(GL_CLIP_DISTANCE0+i);
	}
	glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &oldFB);
	glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &oldReadFB);
	glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &oldVAO);
	glGetIntegerv(GL_VIEWPORT, oldViewport);
	glGetIntegerv(GL_DEPTH_FUNC, &oldDepthFunc);
	glGetIntegerv(GL_RENDERBUFFER_BINDING, &oldRB);
	glGetBooleanv(GL_DEPTH_WRITEMASK, &oldDepthMask);
	glGetBooleanv(GL_COLOR_WRITEMASK, oldColorMask);
	oldCull = glIsEnabled(GL_CULL_FACE);
	oldClamp = glIsEnabled(GL_DEPTH_CLAMP);
	if (!Shader) Initialize();
	glBindFramebuffer(GL_FRAMEBUFFER, Framebuffer);
	glBindVertexArray(VAO);
	glDisable(GL_BLEND);
	glDisable(GL_SCISSOR_TEST);
	glDisable(GL_CULL_FACE);
	glDisable(GL_DEPTH_CLAMP);
	glDisable(GL_STENCIL_TEST);
	glDisable(GL_POLYGON_OFFSET_FILL);
	glDepthRange(0, 1);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LESS);
	glDepthMask(GL_TRUE);
	glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);

	// Precompute per-draw world-space AABB and 30-bit (light, face) intersection mask once.
	uint32_t activeTileMask = 0;
	AActor *prevCullActor = nullptr;
	uint32_t prevActorTileMask = 0;
	for (auto &draw : Draws)
	{
		if (draw.Actor == prevCullActor && draw.Actor != nullptr)
		{
			draw.TileMask = prevActorTileMask;
			activeTileMask |= prevActorTileMask;
			continue;
		}
		double fraction = Net_ModifyObjectFrac(draw.Actor, sm.ModelTicFrac);
		auto p = draw.Actor->InterpolatedPosition(fraction) + draw.Actor->WorldOffset;
		p.Z += draw.Actor->GetBobOffset(fraction) - draw.Actor->Floorclip;
		double core = std::min(4.0, double(draw.Actor->radius) * .25);

		float cx, cy, cz, ex, ey, ez;
		if (draw.HasBounds)
		{
			float m[16];
			draw.Matrix.copy(m);
			float lc[3] = {
				0.5f * (draw.BoundsMin[0] + draw.BoundsMax[0]),
				0.5f * (draw.BoundsMin[1] + draw.BoundsMax[1]),
				0.5f * (draw.BoundsMin[2] + draw.BoundsMax[2])
			};
			float le[3] = {
				0.5f * (draw.BoundsMax[0] - draw.BoundsMin[0]) + 4.0f,
				0.5f * (draw.BoundsMax[1] - draw.BoundsMin[1]) + 4.0f,
				0.5f * (draw.BoundsMax[2] - draw.BoundsMin[2]) + 4.0f
			};
			cx = m[0]*lc[0] + m[4]*lc[1] + m[8]*lc[2]  + m[12];
			cy = m[1]*lc[0] + m[5]*lc[1] + m[9]*lc[2]  + m[13];
			cz = m[2]*lc[0] + m[6]*lc[1] + m[10]*lc[2] + m[14];
			ex = std::fabs(m[0])*le[0] + std::fabs(m[4])*le[1] + std::fabs(m[8])*le[2];
			ey = std::fabs(m[1])*le[0] + std::fabs(m[5])*le[1] + std::fabs(m[9])*le[2];
			ez = std::fabs(m[2])*le[0] + std::fabs(m[6])*le[1] + std::fabs(m[10])*le[2];
		}
		else
		{
			float halfH = std::max(16.0f, float(draw.Actor->Height) * 0.5f);
			float radXY = std::max(float(draw.Actor->RenderRadius()), float(draw.Actor->radius)) * 1.25f + 16.0f;
			cx = float(p.X);
			cy = float(p.Z) + halfH;
			cz = float(p.Y);
			ex = radXY;
			ey = halfH + 16.0f;
			ez = radXY;
		}

		uint32_t mask = 0;
		for (int l = 0; l < 5; ++l)
		{
			if (l == 4 && !gl_playerlamp_modelshadow) continue;
			auto light = sm.FogPositions[l];
			if (light[3] <= .25f) continue;
			if ((p.X-light[0])*(p.X-light[0])+(p.Y-light[1])*(p.Y-light[1]) < core*core
				&& light[2] >= p.Z && light[2] <= p.Z+draw.Actor->Height) continue;

			float dx = cx - light[0];
			float dy = cy - light[2];
			float dz = cz - light[1];
			float bx = std::max(0.0f, std::fabs(dx) - ex);
			float by = std::max(0.0f, std::fabs(dy) - ey);
			float bz = std::max(0.0f, std::fabs(dz) - ez);
			if (bx*bx + by*by + bz*bz > light[3] * light[3]) continue;

			// Exact axis-aligned box vs 90-degree cube-face frustum (with 3% PCF border margin)
			constexpr float kMargin = 1.03f;
			for (int face = 0; face < 6; ++face)
			{
				float qx, qy, qz, eqx, eqy, eqz;
				if (face == 0)      { qx = -dz; qy = -dy; qz =  dx; eqx = ez; eqy = ey; eqz = ex; }
				else if (face == 1) { qx =  dz; qy = -dy; qz = -dx; eqx = ez; eqy = ey; eqz = ex; }
				else if (face == 2) { qx =  dx; qy =  dz; qz =  dy; eqx = ex; eqy = ez; eqz = ey; }
				else if (face == 3) { qx =  dx; qy = -dz; qz = -dy; eqx = ex; eqy = ez; eqz = ey; }
				else if (face == 4) { qx =  dx; qy = -dy; qz =  dz; eqx = ex; eqy = ey; eqz = ez; }
				else                { qx = -dx; qy = -dy; qz = -dz; eqx = ex; eqy = ey; eqz = ez; }

				float qzMax = qz + eqz;
				if (qzMax <= 0.0f) continue;
				float qxMin = std::max(0.0f, std::fabs(qx) - eqx);
				float qyMin = std::max(0.0f, std::fabs(qy) - eqy);
				if (qxMin > kMargin * qzMax || qyMin > kMargin * qzMax) continue;

				mask |= (1u << (l * 6 + face));
			}
		}
		draw.TileMask = mask;
		activeTileMask |= mask;
		prevCullActor = draw.Actor;
		prevActorTileMask = mask;
	}

	const GLfloat clear[4] = {1.e30f, 0, 0, 0};
	const GLfloat one = 1;
	uint32_t dirtyTileMask = activeTileMask | (~mClearedTileMask & 0x3fffffffu);
	if (dirtyTileMask != 0)
	{
		if (dirtyTileMask == 0x3fffffffu)
		{
			glClearBufferfv(GL_COLOR, 0, clear);
			glClearBufferfv(GL_DEPTH, 0, &one);
		}
		else
		{
			int minF = 6, maxF = -1, minL = 5, maxL = -1;
			for (int l = 0; l < 5; ++l)
			{
				for (int face = 0; face < 6; ++face)
				{
					if (dirtyTileMask & (1u << (l * 6 + face)))
					{
						if (face < minF) minF = face;
						if (face > maxF) maxF = face;
						if (l < minL) minL = l;
						if (l > maxL) maxL = l;
					}
				}
			}
			glEnable(GL_SCISSOR_TEST);
			glScissor(minF * FaceSize, minL * FaceSize, (maxF - minF + 1) * FaceSize, (maxL - minL + 1) * FaceSize);
			glClearBufferfv(GL_COLOR, 0, clear);
			glClearBufferfv(GL_DEPTH, 0, &one);
			glDisable(GL_SCISSOR_TEST);
		}
	}
	mClearedTileMask = 0x3fffffffu & ~activeTileMask;
	sm.ModelTileMask = activeTileMask;

	Shader->Bind();
	static_cast<GLDataBuffer *>(screen->mBones->GetBuffer())->BindBase();
	glUniform1i(Uniform.ModelDQS, gl_model_dqs ? 1 : 0);
	int calls = 0;
	FModelVertexBuffer *lastBuffer = nullptr;
	int lastFrame1 = -1, lastFrame2 = -1;
	for (int l = 0; l < 5; ++l)
	{
		if (!(activeTileMask & (0x3fu << (l * 6)))) continue;
		auto light = sm.FogPositions[l];
		glUniform3f(Uniform.LightPosition, light[0], light[2], light[1]);
		glUniform1f(Uniform.LightRadius, light[3]);
		for (int face = 0; face < 6; ++face)
		{
			uint32_t tileBit = 1u << (l * 6 + face);
			if (!(activeTileMask & tileBit)) continue;
			glViewport(face*FaceSize, l*FaceSize, FaceSize, FaceSize);
			glUniform1i(Uniform.Face, face);
			AActor *lastActor = nullptr;
			int lastBoneBase = -2;
			float lastInterp = -999.0f;
			for (auto &draw : Draws)
			{
				if (!(draw.TileMask & tileBit)) continue;

				if (draw.Actor != lastActor || draw.BoneBase != lastBoneBase || draw.Interpolation != lastInterp || draw.Actor == nullptr)
				{
					float matrix[16]; draw.Matrix.copy(matrix);
					glUniformMatrix4fv(Uniform.ObjectToWorld, 1, GL_FALSE, matrix);
					int boneBase = draw.BoneBase;
					if (!screen->mBones->GetBufferType() && boneBase >= 0)
					{
						size_t start, size;
						boneBase = screen->mBones->GetBinding(boneBase, &start, &size);
						static_cast<GLDataBuffer *>(screen->mBones->GetBuffer())->BindRange(nullptr, start, size);
					}
					glUniform1i(Uniform.BoneBase, boneBase);
					glUniform1f(Uniform.Interpolation, draw.Interpolation);
					lastActor = draw.Actor;
					lastBoneBase = draw.BoneBase;
					lastInterp = draw.Interpolation;
				}
				if (draw.Buffer != lastBuffer || draw.Frame1 != lastFrame1 || draw.Frame2 != lastFrame2)
				{
					int offsets[2] = {draw.Frame1, draw.Frame2};
					static_cast<GLVertexBuffer *>(draw.Buffer->vertexBuffer())->Bind(offsets);
					if (draw.Indexed)
						static_cast<GLIndexBuffer *>(draw.Buffer->indexBuffer())->Bind();
					lastBuffer = draw.Buffer;
					lastFrame1 = draw.Frame1;
					lastFrame2 = draw.Frame2;
				}
				if (draw.Indexed)
				{
					glDrawElements(GL_TRIANGLES, draw.Count, GL_UNSIGNED_INT, reinterpret_cast<void *>(size_t(draw.Start)));
				}
				else glDrawArrays(GL_TRIANGLES, draw.Start, draw.Count);
				++calls;
			}
		}
	}
	if (report)
	{
		// Explicit diagnostic only: prove actual depth writes, without a
		// permanent GPU readback stall in the gameplay path.
		TArray<float> depth;
		depth.Resize(FaceSize*6*FaceSize*5);
		GLint pack, alignment, rowLength, skipRows, skipPixels;
		glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING, &pack);
		glGetIntegerv(GL_PACK_ALIGNMENT, &alignment);
		glGetIntegerv(GL_PACK_ROW_LENGTH, &rowLength);
		glGetIntegerv(GL_PACK_SKIP_ROWS, &skipRows);
		glGetIntegerv(GL_PACK_SKIP_PIXELS, &skipPixels);
		glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
		glPixelStorei(GL_PACK_ALIGNMENT, 4);
		glPixelStorei(GL_PACK_ROW_LENGTH, 0);
		glPixelStorei(GL_PACK_SKIP_ROWS, 0);
		glPixelStorei(GL_PACK_SKIP_PIXELS, 0);
		BindTexture(0);
		glGetTexImage(GL_TEXTURE_2D, 0, GL_RED, GL_FLOAT, depth.Data());
		GLenum error = glGetError();
		glBindBuffer(GL_PIXEL_PACK_BUFFER, pack);
		glPixelStorei(GL_PACK_ALIGNMENT, alignment);
		glPixelStorei(GL_PACK_ROW_LENGTH, rowLength);
		glPixelStorei(GL_PACK_SKIP_ROWS, skipRows);
		glPixelStorei(GL_PACK_SKIP_PIXELS, skipPixels);
		int covered = 0;
		float nearest = 1.e30f;
		for (auto value : depth) if (value < 1.e29f) { ++covered; nearest = std::min(nearest, value); }
		Printf(PRINT_LOG, "MODEL_SHADOW depth_texels=%d nearest=%.3f calls=%d glerror=%x\n", covered, nearest, calls, error);
	}
	glBindVertexArray(oldVAO);
	if (!screen->mBones->GetBufferType())
	{
		if (oldBoneBuffer && oldBoneSize > 0)
			glBindBufferRange(GL_UNIFORM_BUFFER, 7, oldBoneBuffer, oldBoneStart, oldBoneSize);
		else glBindBufferBase(GL_UNIFORM_BUFFER, 7, oldBoneBuffer);
		glBindBuffer(GL_UNIFORM_BUFFER, oldUniformBuffer);
	}
	glBindFramebuffer(GL_DRAW_FRAMEBUFFER, oldFB);
	glBindFramebuffer(GL_READ_FRAMEBUFFER, oldReadFB);
	glBindRenderbuffer(GL_RENDERBUFFER, oldRB);
	glViewport(oldViewport[0], oldViewport[1], oldViewport[2], oldViewport[3]);
	glDepthFunc(oldDepthFunc);
	glDepthMask(oldDepthMask);
	glDepthRange(oldDepthRange[0], oldDepthRange[1]);
	if (oldStencil) glEnable(GL_STENCIL_TEST);
	if (oldOffset) glEnable(GL_POLYGON_OFFSET_FILL);
	for (int i = 0; i < 8; ++i) if (oldClip[i]) glEnable(GL_CLIP_DISTANCE0+i);
	glColorMask(oldColorMask[0], oldColorMask[1], oldColorMask[2], oldColorMask[3]);
	if (oldCull) glEnable(GL_CULL_FACE);
	if (oldClamp) glEnable(GL_DEPTH_CLAMP);
	BindTexture(18);
	glBindSampler(18, 0);
	glActiveTexture(GL_TEXTURE0);
	Draws.Clear();
	Ready = sm.ModelDepthReady = true;
	++Version;
}
}
