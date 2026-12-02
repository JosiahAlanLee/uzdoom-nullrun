// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <cstddef>
#include <cstdint>

class FGameTexture;
class FTexture;
class FMaterial;
class FTextureID;

namespace TexEvict
{
	extern bool g_enabled; // cached: nr_tex_budget_mb > 0 (main-thread only)
	extern bool g_debug;   // cached: nr_tex_debug > 0 (main-thread only)

	inline bool Enabled() { return g_enabled; }

	inline uint64_t EstimateUploadBytes(int w, int h, bool indexed)
	{
		if (w <= 0 || h <= 0) return 0;
		uint64_t pixels = static_cast<uint64_t>(w) * static_cast<uint64_t>(h);
		if (indexed) return pixels;
		return (pixels * 4ull * 4ull) / 3ull;
	}

	struct EvictCandidate
	{
		int texIndex;
		uint64_t lastUsedMs;
		uint64_t residentBytes;
	};

	struct EvictPlanParams
	{
		uint64_t totalResident;
		uint64_t budgetBytes;
		uint64_t nowMs;
		uint64_t minAgeMs;
		size_t maxEvictions;
		uint32_t hysteresisPct; // e.g. 80 -> evict down to 80% of budget
	};

	// Pure LRU + age-gate + hysteresis planner (also exercised directly by standalone unit checks).
	size_t PlanEvictions(EvictCandidate* candidates, size_t count, const EvictPlanParams& params, int* outIndices, uint64_t* outExpectedFreed = nullptr);

	void TouchImpl(FGameTexture* tex);
	void ChargeUploadImpl(FTexture* tex, int w, int h, bool indexed);
	void OnMaterialCreateImpl(FMaterial* mat);
	void OnMaterialDeleteImpl(FMaterial* mat);
	void FrameStartImpl();
	void FrameEndImpl();

	inline void Touch(FGameTexture* tex)
	{
		if (!g_enabled || !tex) return;
		TouchImpl(tex);
	}

	inline void ChargeUpload(FTexture* tex, int w, int h, bool indexed)
	{
		if (!g_enabled || !tex) return;
		ChargeUploadImpl(tex, w, h, indexed);
	}

	inline void OnMaterialCreate(FMaterial* mat)
	{
		if (!g_enabled || !mat) return;
		OnMaterialCreateImpl(mat);
	}

	inline void OnMaterialDelete(FMaterial* mat)
	{
		if (!g_enabled || !mat) return;
		OnMaterialDeleteImpl(mat);
	}

	inline void FrameStart()
	{
		if (!g_enabled && !g_debug) return;
		FrameStartImpl();
	}

	inline void FrameEnd()
	{
		if (!g_enabled && !g_debug) return;
		FrameEndImpl();
	}

	bool IsResident(FTextureID id);
	bool IsPinned(FTextureID id);
	void Pin(FTextureID id, bool pinned = true);
	uint64_t TotalResidentBytes();
	uint64_t BudgetBytes();
	uint64_t UploadBudgetBytes();

	// Prefetch queue coordination (used by src/rendering/hwrenderer/nr_prefetch.cpp)
	void ClearPrefetchQueue();
	void EnqueuePrefetch(FTextureID id);
	bool PopPrefetch(FTextureID& outId);
	void BeginPrefetchUpload();
	void EndPrefetchUpload();
	uint64_t PrefetchBytesThisFrame();

	// Game-side proximity prefetch hook (implemented in src/rendering/hwrenderer/nr_prefetch.cpp)
	void RunProximityPrefetch();
}
