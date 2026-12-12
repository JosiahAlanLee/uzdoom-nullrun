/*
** hw_shadowmap.h
**
** 1D dynamic shadow maps (API independent part)
**
**---------------------------------------------------------------------------
**
** Copyright 2017 Magnus Norddahl
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#pragma once

#include "hw_aabbtree.h"
#include "stats.h"
#include <cstdint>
#include <memory>
#include <functional>

class IDataBuffer;
class AActor;

class IShadowMap
{
public:
	IShadowMap() { }
	virtual ~IShadowMap();
	static constexpr int MAX_SILHOUETTE_LIGHTS = 8;

	// Selected lights for the 2D silhouette/model shadow atlas (point cube or spot frustum).
	struct SilhouetteLight
	{
		float Position[4] = {};   // GL world coords (X, Z_up, Y, radius), interpolated
		float DoomPos[4] = {};    // Doom coords (X, Y, Z, radius), interpolated
		float SpotRight[4] = {};  // GL right axis (xyz), w = tanHalf (>0 => single-frustum spot, <=0 => cube)
		float SpotUp[4] = {};     // GL up axis (xyz, 0)
		float SpotFwd[4] = {};    // GL forward beam axis (xyz, 0)
		float ShadowRow = -1.f;   // 1D shadowmap light index
		uint8_t TileMask = 0;     // active face mask (bits 0..5 for cube, bit 0 for spot)
	};

	// Transient input for the OpenGL model silhouette depth pass. Cleared after
	// submission; never retain actor pointers across frames or level changes.
	TArray<AActor *> ModelCasters;
	double ModelTicFrac = 0;
	bool ModelDepthReady = false;
	int ModelDepthDraws = 0;
	int ModelDepthTriangles = 0;
	int ModelAtlasFaceSize = 512;
	int ModelAtlasRows = 4;
	SilhouetteLight SilhouetteLights[MAX_SILHOUETTE_LIGHTS];
	int SilhouetteLightCount = 0;
	const void *SilhouetteSources[MAX_SILHOUETTE_LIGHTS] = {};
	int FogSilhouetteSlot[5] = { -1, -1, -1, -1, -1 };
	void ClearSilhouetteLights()
	{
		SilhouetteLightCount = 0;
		for (int i = 0; i < MAX_SILHOUETTE_LIGHTS; ++i)
			SilhouetteLights[i] = SilhouetteLight();
		for (int i = 0; i < 5; ++i)
			FogSilhouetteSlot[i] = -1;
	}
	// Packed column policy: 0 = normal, 1 = represented in the model atlas,
	// 2 = never cast a column. A successful atlas submission must not clear 2.
	void MarkModelCaster(unsigned int index)
	{
		if (index < unsigned(ActorCasterCount()) && mCasters[index * 8 + 3] == 0.0f)
			mCasters[index * 8 + 3] = 1.0f;
	}
	void SuppressModelCasterColumn(unsigned int index)
	{
		if (index < unsigned(ActorCasterCount()))
			mCasters[index * 8 + 3] = 2.0f;
	}
	void UploadCasterFlags();

	void Reset();

	// Test if a world position is in shadow relative to the specified light and returns false if it is
	bool ShadowTest(const DVector3 &lpos, const DVector3 &pos);

	static cycle_t UpdateCycles;
	static int LightsProcessed;
	static int LightsShadowmapped;

	bool PerformUpdate();
	void FinishUpdate()
	{
		UpdateCycles.Unclock();
	}

	unsigned int NodesCount() const
	{
		assert(mAABBTree);
		return mAABBTree->NodesCount();
	}

	void SetAABBTree(hwrenderer::LevelAABBTree* tree)
	{
		if (mAABBTree != tree)
		{
			mAABBTree = tree;
			mNewTree = true;
		}
	}

	void SetCollectLights(std::function<void()> func)
	{
		CollectLights = std::move(func);
	}

	void SetLight(int index, float x, float y, float z, float r)
	{
		index *= 4;
		mLights[index] = x;
		mLights[index + 1] = y;
		mLights[index + 2] = z;
		mLights[index + 3] = r;
	}

	// Actor casters (wishlist item 22a + bounded columns): two vec4s (8 floats) per actor:
	// [0..3] = (x, y, radius, columnPolicy), [4..7] = (zBottom, zTop, 0, 0).
	void SetActorCaster(int index, float x, float y, float radius, float zBottom, float zTop)
	{
		index *= 8;
		mCasters[index] = x;
		mCasters[index + 1] = y;
		mCasters[index + 2] = radius;
		mCasters[index + 3] = 0.0f;
		mCasters[index + 4] = zBottom;
		mCasters[index + 5] = zTop;
		mCasters[index + 6] = 0.0f;
		mCasters[index + 7] = 0.0f;
	}

	void SetActorCasterCount(int count)
	{
		mCasters.Resize(count * 8);
	}

	int ActorCasterCount() const
	{
		return mCasters.Size() / 8;
	}

	// Four room practicals plus one persistent player light, in Doom XYZ. Color.w is
	// the exact polar-map row; radii/colors come from the live scene lights.
	float FogPositions[5][4] = {};
	float FogColors[5][4] = {};
	float FogDistances[5] = {};
	const void *FogSources[4] = {};
	float FogWeights[5] = {};
	float FogPlayerDirection[4] = {}; // Doom XYZ, outer cone cosine
	float FogPlayerInner = 1;
	double FogLastTime = -1;
	const void *FogLevel = nullptr;
	void ClearFogLights()
	{
		for (int i = 0; i < 5; ++i)
		{
			FogDistances[i] = 1.e30f;
			for (int j = 0; j < 4; ++j) FogPositions[i][j] = FogColors[i][j] = 0;
		}
	}

	bool Enabled() const
	{
		return mAABBTree != nullptr;
	}

protected:
	// Upload the AABB-tree to the GPU
	void UploadAABBTree();
	void UploadLights();

	// Working buffer for creating the list of lights. Stored here to avoid allocating memory each frame
	TArray<float> mLights;

	// Working buffer for the list of actor casters (8 floats each, see SetActorCaster).
	TArray<float> mCasters;

	// AABB-tree of the level, used for ray tests, owned by the playsim, not the renderer.
	hwrenderer::LevelAABBTree* mAABBTree = nullptr;
	bool mNewTree = false;

	IShadowMap(const IShadowMap &) = delete;
	IShadowMap &operator=(IShadowMap &) = delete;

	// OpenGL storage buffer with the list of lights in the shadow map texture
	// These buffers need to be accessed by the OpenGL backend directly so that they can be bound.
public:
	IDataBuffer *mLightList = nullptr;

	// Storage buffer with the actor column casters (binding point LIGHTCASTERS_BINDINGPOINT).
	IDataBuffer *mCasterList = nullptr;

	// OpenGL storage buffers for the AABB tree
	IDataBuffer *mNodesBuffer = nullptr;
	IDataBuffer *mLinesBuffer = nullptr;

	std::function<void()> CollectLights = nullptr;

};
