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
#include <memory>
#include <functional>

class IDataBuffer;
class AActor;

class IShadowMap
{
public:
	IShadowMap() { }
	virtual ~IShadowMap();
	// Transient input for the optional OpenGL model depth pass. Cleared after
	// submission; never retain actor pointers across frames or level changes.
	TArray<AActor *> ModelCasters;
	double ModelTicFrac = 0;
	bool ModelDepthReady = false;
	uint32_t ModelTileMask = 0;
	int ModelDepthDraws = 0;
	int ModelDepthTriangles = 0;
	void MarkModelCaster(unsigned int index)
	{
		if (index < unsigned(ActorCasterCount())) mCasters[index*4+3] = 1;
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

	// Actor column casters (wishlist item 22a): one group of four floats
	// (x, y, radius, unused) per actor, matching the GPU buffer layout.
	void SetActorCaster(int index, float x, float y, float radius)
	{
		index *= 4;
		mCasters[index] = x;
		mCasters[index + 1] = y;
		mCasters[index + 2] = radius;
		mCasters[index + 3] = 0.0f;
	}

	void SetActorCasterCount(int count)
	{
		mCasters.Resize(count * 4);
	}

	int ActorCasterCount() const
	{
		return mCasters.Size() / 4;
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

	// Working buffer for the list of actor column casters (4 floats each, see SetActorCaster).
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
