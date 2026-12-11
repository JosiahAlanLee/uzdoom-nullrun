// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "gl_load.h"
#include "modelrenderer.h"
#include <cstddef>
#include <cstdint>
#include <memory>

class AActor;
class IShadowMap;
class FModelVertexBuffer;

int ModelShadowFaceSize();
float ModelShadowBias();

namespace OpenGLRenderer
{
class FShaderProgram;

// 2D silhouette shadow atlas for the top N contributing lights (point cubes
// and single-frustum spotlights). All model meshes are submitted once, then
// replayed only into the active faces/frusta intersected by each caster.
class FGLModelShadowMap : public FModelRenderer
{
public:
	static constexpr int MaxSlots = 8;

	~FGLModelShadowMap();
	void Update(IShadowMap &shadowMap);
	void BindTexture(int unit);
	bool Ready = false;
	unsigned int Version = 0;

	ModelRendererType GetType() const override { return GLModelRendererType; }
	void BeginDrawModel(FRenderStyle, int, const VSMatrix &matrix, bool) override { Matrix = matrix; Interpolation = 0.0f; }
	void EndDrawModel(FRenderStyle, int) override {}
	IModelVertexBuffer *CreateVertexBuffer(bool indexed, bool singleframe) override;
	VSMatrix GetViewToWorldMatrix() override;
	void BeginDrawHUDModel(FRenderStyle, const VSMatrix &, bool, int) override {}
	void EndDrawHUDModel(FRenderStyle, int) override {}
	void SetInterpolation(double interpolation) override
	{
		Interpolation = interpolation <= 0.0 ? 0.0f : interpolation >= 1.0 ? 1.0f : float(interpolation);
	}
	void SetMaterial(FGameTexture *, bool, FTranslationID) override {}
	void DrawArrays(int start, int count) override;
	void DrawElements(int count, size_t offset) override;
	void SetupFrame(FModel *, unsigned, unsigned, unsigned, int) override;

private:
	struct Draw
	{
		FModelVertexBuffer *Buffer;
		VSMatrix Matrix;
		int Frame1, Frame2, BoneBase;
		float Interpolation;
		size_t Start;
		int Count;
		bool Indexed;
		AActor *Actor;
		bool HasBounds;
		float BoundsMin[3];
		float BoundsMax[3];
		uint8_t TileMask[MaxSlots];
	};
	void Initialize();
	void EnsureAtlas(int faceSize, int rows);
	struct { GLint ModelDQS, LightPosition, LightRadius, Face, SpotRight, SpotUp, SpotFwd, ObjectToWorld, BoneBase, Interpolation; } Uniform = {};
	GLuint Texture = 0, Depth = 0, Framebuffer = 0, VAO = 0;
	int mAtlasFaceSize = 0;
	int mAtlasRows = 0;
	std::unique_ptr<FShaderProgram> Shader;
	TArray<Draw> Draws;
	FModelVertexBuffer *Buffer = nullptr;
	VSMatrix Matrix;
	int Frame1 = 0, Frame2 = 0, BoneBase = -1;
	float Interpolation = 0;
	AActor *Actor = nullptr;
	bool HasBounds = false;
	float BoundsMin[3] = { 0.0f, 0.0f, 0.0f };
	float BoundsMax[3] = { 0.0f, 0.0f, 0.0f };
	uint8_t mClearedTileMask[MaxSlots] = {};
};
}
