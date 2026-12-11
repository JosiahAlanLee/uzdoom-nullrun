// SPDX-License-Identifier: GPL-3.0-or-later
#include "gl_modelshadow.h"
#include "gl_buffers.h"
#include "gl_shaderprogram.h"
#include "gl_postprocessstate.h"
#include "hwrenderer/data/hw_modelvertexbuffer.h"
#include "hwrenderer/data/hw_shadowmap.h"
#include "hwrenderer/data/hw_bonebuffer.h"
#include "hw_cvars.h"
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
#include <cmath>
#include <cstring>

// Legacy opt-in cvar retained for fog/contact-shadow integration.
CVAR(Bool, gl_light_shadowmap_models, false, CVAR_ARCHIVE)
EXTERN_CVAR(Bool, gl_model_dqs)
CVAR(Bool, gl_light_shadowmap_models_debug, false, 0)
// Diagnostic ablation: preserve room shadows while isolating the player source.
CVAR(Bool, gl_playerlamp_modelshadow, true, 0)
// Legacy atlas face size cvar (256, 512 or 1024); gl_light_shadowmap_silhouettes_size
// overrides this when customized.
CVAR(Int, gl_light_shadowmap_models_size, 512, CVAR_ARCHIVE)
// Depth margin in map units at which a surface stops shadowing itself. Scaled
// by 256/size, so a finer atlas gets a proportionally tighter margin.
CVAR(Float, gl_light_shadowmap_models_bias, 0.5f, CVAR_ARCHIVE)

int ModelShadowFaceSize()
{
	int v = gl_light_shadowmap_silhouettes_size;
	if (v == 512 && gl_light_shadowmap_models_size != 512)
		v = gl_light_shadowmap_models_size;
	return v >= 1024 ? 1024 : v >= 512 ? 512 : 256;
}

float ModelShadowBias()
{
	float v = gl_light_shadowmap_models_bias;
	float clamped = v < .05f ? .05f : v > 4.f ? 4.f : v;
	return clamped * 256.f / float(ModelShadowFaceSize());
}

CCMD(modelshadowstats)
{
	auto &sm = screen->mShadowMap;
	Printf(PRINT_NONOTIFY, "MODEL_SHADOW ready=%d lights=%d draws=%d triangles=%d face=%d rows=%d bias=%.3f\n",
		sm.ModelDepthReady, sm.SilhouetteLightCount, sm.ModelDepthDraws, sm.ModelDepthTriangles,
		sm.ModelAtlasFaceSize, sm.ModelAtlasRows, ModelShadowBias());
	for (int i = 0; i < sm.SilhouetteLightCount; ++i)
	{
		const auto &l = sm.SilhouetteLights[i];
		Printf(PRINT_NONOTIFY, "MODEL_SHADOW slot=%d kind=%s xyz=(%.2f,%.2f,%.2f) radius=%.2f row=%.0f mask=0x%02x\n",
			i, l.SpotRight[3] > 0.f ? "spot" : "cube",
			l.DoomPos[0], l.DoomPos[1], l.DoomPos[2], l.DoomPos[3], l.ShadowRow, unsigned(l.TileMask));
	}
}

namespace OpenGLRenderer
{
static_assert(FGLModelShadowMap::MaxSlots == IShadowMap::MAX_SILHOUETTE_LIGHTS,
	"FGLModelShadowMap::MaxSlots must match IShadowMap::MAX_SILHOUETTE_LIGHTS");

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
	// Support all model formats backed by FModelVertexBuffer (IQM, MD3, MD2/DMD,
	// OBJ, UE1, Voxel). IQM uses skeletal skinning when BoneBase >= 0; vertex-animated
	// formats (MD2/MD3/UE1) interpolate Position/Position2 via SetInterpolation().
	auto *iqm = dynamic_cast<IQMModel *>(model);
	Buffer = static_cast<FModelVertexBuffer *>(model->GetVertexBuffer(GetType()));
	Frame1 = frame1;
	Frame2 = frame2;
	BoneBase = boneBase;
	if (iqm && model->NumJoints() > 0 && BoneBase < 0 && !iqm->HasIdentityBones()) Buffer = nullptr;
	if (Frame1 == Frame2) Interpolation = 0.0f;
	HasBounds = Buffer ? model->GetModelBounds(BoundsMin, BoundsMax) : false;
}

void FGLModelShadowMap::DrawArrays(int start, int count)
{
	if (!Buffer || count <= 0) return;
	Draw d = {};
	d.Buffer = Buffer;
	d.Matrix = Matrix;
	d.Frame1 = Frame1;
	d.Frame2 = Frame2;
	d.BoneBase = BoneBase;
	d.Interpolation = Interpolation;
	d.Start = size_t(start);
	d.Count = count;
	d.Indexed = false;
	d.Actor = Actor;
	d.HasBounds = HasBounds;
	for (int k = 0; k < 3; ++k) { d.BoundsMin[k] = BoundsMin[k]; d.BoundsMax[k] = BoundsMax[k]; }
	Draws.Push(d);
}

void FGLModelShadowMap::DrawElements(int count, size_t offset)
{
	if (!Buffer || count <= 0) return;
	Draw d = {};
	d.Buffer = Buffer;
	d.Matrix = Matrix;
	d.Frame1 = Frame1;
	d.Frame2 = Frame2;
	d.BoneBase = BoneBase;
	d.Interpolation = Interpolation;
	d.Start = offset;
	d.Count = count;
	d.Indexed = true;
	d.Actor = Actor;
	d.HasBounds = HasBounds;
	for (int k = 0; k < 3; ++k) { d.BoundsMin[k] = BoundsMin[k]; d.BoundsMax[k] = BoundsMax[k]; }
	Draws.Push(d);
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
	Shader->Link("Model silhouette shadow depth");
	Uniform.ModelDQS = glGetUniformLocation(Shader->Handle(), "ModelDQS");
	Uniform.LightPosition = glGetUniformLocation(Shader->Handle(), "LightPosition");
	Uniform.LightRadius = glGetUniformLocation(Shader->Handle(), "LightRadius");
	Uniform.Face = glGetUniformLocation(Shader->Handle(), "Face");
	Uniform.SpotRight = glGetUniformLocation(Shader->Handle(), "SpotRight");
	Uniform.SpotUp = glGetUniformLocation(Shader->Handle(), "SpotUp");
	Uniform.SpotFwd = glGetUniformLocation(Shader->Handle(), "SpotFwd");
	Uniform.ObjectToWorld = glGetUniformLocation(Shader->Handle(), "ObjectToWorld");
	Uniform.BoneBase = glGetUniformLocation(Shader->Handle(), "BoneBase");
	Uniform.Interpolation = glGetUniformLocation(Shader->Handle(), "Interpolation");
	glGenVertexArrays(1, &VAO);
	glGenTextures(1, &Texture);
	glGenRenderbuffers(1, &Depth);
	glGenFramebuffers(1, &Framebuffer);
}

void FGLModelShadowMap::EnsureAtlas(int faceSize, int rows)
{
	rows = std::clamp(rows, 1, MaxSlots);
	GLint maxTex = 4096;
	glGetIntegerv(GL_MAX_TEXTURE_SIZE, &maxTex);
	while (faceSize > 256 && (faceSize * 6 > maxTex || faceSize * rows > maxTex))
		faceSize /= 2;

	if (faceSize == mAtlasFaceSize && rows == mAtlasRows)
		return;

	mAtlasFaceSize = faceSize;
	mAtlasRows = rows;
	std::memset(mClearedTileMask, 0, sizeof(mClearedTileMask));

	glBindTexture(GL_TEXTURE_2D, Texture);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_R32F, mAtlasFaceSize * 6, mAtlasFaceSize * mAtlasRows, 0, GL_RED, GL_FLOAT, nullptr);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);

	glBindRenderbuffer(GL_RENDERBUFFER, Depth);
	glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, mAtlasFaceSize * 6, mAtlasFaceSize * mAtlasRows);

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
	sm.ModelDepthDraws = sm.ModelDepthTriangles = 0;
	for (int i = 0; i < IShadowMap::MAX_SILHOUETTE_LIGHTS; ++i)
		sm.SilhouetteLights[i].TileMask = 0;

	const bool enabled = gl_light_shadowmap_silhouettes && (gl_light_shadowmap_actors || gl_light_shadowmap_models);
	if (!enabled || sm.SilhouetteLightCount <= 0)
	{
		sm.ModelCasters.Clear();
		return;
	}

	// Bone uploads require a mapped buffer, just as in the scene draw pass.
	// Record once before the light/face loops, avoiding redundant pose evaluation.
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
	for (const auto &draw : Draws) sm.ModelDepthTriangles += draw.Count / 3;
	static int reportedDraws = -1;
	static unsigned int debugFrames = 0;
	bool report = gl_light_shadowmap_models_debug && (reportedDraws != sm.ModelDepthDraws || (++debugFrames % 120) == 0);
	if (report)
	{
		reportedDraws = sm.ModelDepthDraws;
		Printf(PRINT_LOG, "MODEL_SHADOW submitted draws=%d triangles=%d lights=%d\n", sm.ModelDepthDraws, sm.ModelDepthTriangles, sm.SilhouetteLightCount);
		for (int i = 0; i < sm.SilhouetteLightCount; ++i)
		{
			const auto &l = sm.SilhouetteLights[i];
			Printf(PRINT_LOG, "MODEL_SHADOW slot=%d kind=%s xyz=%.3f,%.3f,%.3f radius=%.3f row=%.0f\n",
				i, l.SpotRight[3] > 0.f ? "spot" : "cube", l.DoomPos[0], l.DoomPos[1], l.DoomPos[2], l.DoomPos[3], l.ShadowRow);
		}
		if (Draws.Size())
		{
			float m[16]; Draws[0].Matrix.copy(m);
			Printf(PRINT_LOG, "MODEL_SHADOW bonebase=%d matrix_translation=%.3f,%.3f,%.3f prior_glerror=%x\n", Draws[0].BoneBase, m[12], m[13], m[14], glGetError());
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
		oldClip[i] = glIsEnabled(GL_CLIP_DISTANCE0 + i);
		glDisable(GL_CLIP_DISTANCE0 + i);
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
	int requestedRows = std::clamp(int(gl_light_shadowmap_silhouettes_lights), 1, MaxSlots);
	EnsureAtlas(ModelShadowFaceSize(), requestedRows);
	sm.ModelAtlasFaceSize = mAtlasFaceSize;
	sm.ModelAtlasRows = mAtlasRows;
	const int faceSize = mAtlasFaceSize;
	const int lightCount = std::min(sm.SilhouetteLightCount, mAtlasRows);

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

	// Precompute per-draw world-space AABB and per-light active face/frustum masks.
	uint8_t activeMask[MaxSlots] = {};
	AActor *prevCullActor = nullptr;
	FModelVertexBuffer *prevCullBuffer = nullptr;
	uint8_t prevMask[MaxSlots] = {};
	for (auto &draw : Draws)
	{
		if (draw.Actor == prevCullActor && draw.Buffer == prevCullBuffer && draw.Actor != nullptr)
		{
			for (int l = 0; l < lightCount; ++l)
			{
				draw.TileMask[l] = prevMask[l];
				activeMask[l] |= prevMask[l];
			}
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
			// Skinned models can swing limbs/antlers beyond bind-pose bounds; pad generously.
			float boneScale = draw.BoneBase >= 0 ? 1.25f : 1.0f;
			float bonePad = draw.BoneBase >= 0 ? 16.0f : 4.0f;
			float le[3] = {
				0.5f * (draw.BoundsMax[0] - draw.BoundsMin[0]) * boneScale + bonePad,
				0.5f * (draw.BoundsMax[1] - draw.BoundsMin[1]) * boneScale + bonePad,
				0.5f * (draw.BoundsMax[2] - draw.BoundsMin[2]) * boneScale + bonePad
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
			float halfH = std::max(32.0f, float(draw.Actor->Height) * 0.75f);
			float radXY = std::max(float(draw.Actor->RenderRadius()), float(draw.Actor->radius)) * 2.0f + 32.0f;
			cx = float(p.X);
			cy = float(p.Z) + halfH;
			cz = float(p.Y);
			ex = radXY;
			ey = halfH + 32.0f;
			ez = radXY;
		}

		for (int l = 0; l < lightCount; ++l)
		{
			const auto &light = sm.SilhouetteLights[l];
			uint8_t mask = 0;
			if (light.Position[3] > .25f)
			{
				double ldx = p.X - light.DoomPos[0];
				double ldy = p.Y - light.DoomPos[1];
				bool insideCore = (ldx * ldx + ldy * ldy < core * core
					&& light.DoomPos[2] >= p.Z && light.DoomPos[2] <= p.Z + draw.Actor->Height);
				if (!insideCore)
				{
					float dx = cx - light.Position[0];
					float dy = cy - light.Position[1];
					float dz = cz - light.Position[2];
					float bx = std::max(0.0f, std::fabs(dx) - ex);
					float by = std::max(0.0f, std::fabs(dy) - ey);
					float bz = std::max(0.0f, std::fabs(dz) - ez);
					if (bx * bx + by * by + bz * bz <= light.Position[3] * light.Position[3])
					{
						constexpr float kMargin = 1.03f;
						if (light.SpotRight[3] > 0.0f)
						{
							// Single-frustum spotlight SAT cull against (SpotRight, SpotUp, SpotFwd).
							const float *sr = light.SpotRight;
							const float *su = light.SpotUp;
							const float *sf = light.SpotFwd;
							float qx = dx * sr[0] + dy * sr[1] + dz * sr[2];
							float qy = dx * su[0] + dy * su[1] + dz * su[2];
							float qz = dx * sf[0] + dy * sf[1] + dz * sf[2];
							float eqx = std::fabs(sr[0]) * ex + std::fabs(sr[1]) * ey + std::fabs(sr[2]) * ez;
							float eqy = std::fabs(su[0]) * ex + std::fabs(su[1]) * ey + std::fabs(su[2]) * ez;
							float eqz = std::fabs(sf[0]) * ex + std::fabs(sf[1]) * ey + std::fabs(sf[2]) * ez;
							float qzMax = qz + eqz;
							if (qzMax > 0.0f)
							{
								float qxMin = std::max(0.0f, std::fabs(qx) - eqx);
								float qyMin = std::max(0.0f, std::fabs(qy) - eqy);
								float limit = kMargin * sr[3] * qzMax;
								if (qxMin <= limit && qyMin <= limit)
									mask = 1u;
							}
						}
						else
						{
							// 6-face omnidirectional cube frustum cull.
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

								mask |= uint8_t(1u << face);
							}
						}
					}
				}
			}
			draw.TileMask[l] = mask;
			prevMask[l] = mask;
			activeMask[l] |= mask;
		}
		prevCullActor = draw.Actor;
		prevCullBuffer = draw.Buffer;
	}

	const GLfloat clear[4] = {1.e30f, 0, 0, 0};
	const GLfloat one = 1;
	int minF = 6, maxF = -1, minL = mAtlasRows, maxL = -1;
	bool anyDirty = false;
	bool allDirty = true;
	for (int l = 0; l < mAtlasRows; ++l)
	{
		uint8_t dirty = uint8_t(activeMask[l] | (~mClearedTileMask[l] & 0x3fu));
		if (dirty != 0x3fu) allDirty = false;
		if (dirty != 0)
		{
			anyDirty = true;
			if (l < minL) minL = l;
			if (l > maxL) maxL = l;
			for (int face = 0; face < 6; ++face)
			{
				if (dirty & (1u << face))
				{
					if (face < minF) minF = face;
					if (face > maxF) maxF = face;
				}
			}
		}
		mClearedTileMask[l] = uint8_t(0x3fu & ~activeMask[l]);
		if (l < lightCount) sm.SilhouetteLights[l].TileMask = activeMask[l];
	}
	if (anyDirty)
	{
		if (allDirty)
		{
			glClearBufferfv(GL_COLOR, 0, clear);
			glClearBufferfv(GL_DEPTH, 0, &one);
		}
		else
		{
			glEnable(GL_SCISSOR_TEST);
			glScissor(minF * faceSize, minL * faceSize, (maxF - minF + 1) * faceSize, (maxL - minL + 1) * faceSize);
			glClearBufferfv(GL_COLOR, 0, clear);
			glClearBufferfv(GL_DEPTH, 0, &one);
			glDisable(GL_SCISSOR_TEST);
		}
	}

	Shader->Bind();
	static_cast<GLDataBuffer *>(screen->mBones->GetBuffer())->BindBase();
	glUniform1i(Uniform.ModelDQS, gl_model_dqs ? 1 : 0);
	int calls = 0;
	FModelVertexBuffer *lastBuffer = nullptr;
	int lastFrame1 = -1, lastFrame2 = -1;
	for (int l = 0; l < lightCount; ++l)
	{
		if (activeMask[l] == 0) continue;
		const auto &light = sm.SilhouetteLights[l];
		glUniform3f(Uniform.LightPosition, light.Position[0], light.Position[1], light.Position[2]);
		glUniform1f(Uniform.LightRadius, light.Position[3]);
		glUniform4fv(Uniform.SpotRight, 1, light.SpotRight);
		glUniform3fv(Uniform.SpotUp, 1, light.SpotUp);
		glUniform3fv(Uniform.SpotFwd, 1, light.SpotFwd);

		int faceCount = light.SpotRight[3] > 0.0f ? 1 : 6;
		for (int face = 0; face < faceCount; ++face)
		{
			uint8_t tileBit = uint8_t(1u << face);
			if (!(activeMask[l] & tileBit)) continue;
			glViewport(face * faceSize, l * faceSize, faceSize, faceSize);
			glUniform1i(Uniform.Face, face);
			AActor *lastActor = nullptr;
			int lastBoneBase = -2;
			float lastInterp = -999.0f;
			for (auto &draw : Draws)
			{
				if (!(draw.TileMask[l] & tileBit)) continue;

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
					int offsets[2] = { draw.Frame1, draw.Frame2 };
					static_cast<GLVertexBuffer *>(draw.Buffer->vertexBuffer())->Bind(offsets);
					if (draw.Indexed)
						static_cast<GLIndexBuffer *>(draw.Buffer->indexBuffer())->Bind();
					lastBuffer = draw.Buffer;
					lastFrame1 = draw.Frame1;
					lastFrame2 = draw.Frame2;
				}
				if (draw.Indexed)
				{
					glDrawElements(GL_TRIANGLES, draw.Count, GL_UNSIGNED_INT, reinterpret_cast<void *>(draw.Start));
				}
				else glDrawArrays(GL_TRIANGLES, int(draw.Start), draw.Count);
				++calls;
			}
		}
	}
	if (report)
	{
		// Explicit diagnostic only: prove actual depth writes, without a
		// permanent GPU readback stall in the gameplay path.
		TArray<float> depth;
		depth.Resize(faceSize * 6 * faceSize * mAtlasRows);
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
	for (int i = 0; i < 8; ++i) if (oldClip[i]) glEnable(GL_CLIP_DISTANCE0 + i);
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
