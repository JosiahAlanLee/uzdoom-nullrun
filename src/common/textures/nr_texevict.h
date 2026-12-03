// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <cstddef>
#include <cstdint>

class FGameTexture;
class FTexture;
class FMaterial;
class FTextureID;
class IHardwareTexture;
class AActor;
struct FLevelLocals;

namespace TexEvict
{
	extern bool g_enabled;         // cached: nr_tex_budget_mb > 0 (main-thread only)
	extern bool g_debug;           // cached: nr_tex_debug > 0 (main-thread only)
	extern bool g_prefetchEnabled; // cached: nr_prefetch > 0 (main-thread only)

	inline bool Enabled() { return g_enabled; }
	inline bool PrefetchEnabled() { return g_prefetchEnabled; }

	// Exact GPU image byte size for uncompressed formats by physical dimensions, BPP, and mipmap chain.
	inline uint64_t EstimateAllocatedBytes(int w, int h, int bpp, bool mipmapped)
	{
		if (w <= 0 || h <= 0 || bpp <= 0) return 0;
		const uint64_t ubpp = static_cast<uint64_t>(bpp);
		if (!mipmapped)
			return static_cast<uint64_t>(w) * static_cast<uint64_t>(h) * ubpp;
		uint64_t total = 0;
		uint64_t cw = static_cast<uint64_t>(w);
		uint64_t ch = static_cast<uint64_t>(h);
		for (;;)
		{
			total += cw * ch * ubpp;
			if (cw == 1 && ch == 1) break;
			if (cw > 1) cw >>= 1;
			if (ch > 1) ch >>= 1;
		}
		return total;
	}

	inline uint64_t EstimateUploadBytes(int w, int h, bool indexed)
	{
		return EstimateAllocatedBytes(w, h, indexed ? 1 : 4, !indexed);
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

	struct EvictRejectStats
	{
		uint64_t shared = 0;
		uint64_t canvas = 0;
		uint64_t pinned = 0;
		uint64_t young = 0;
		uint64_t nonimg = 0;
	};

	// Pure LRU + age-gate + hysteresis planner (also exercised directly by standalone unit checks).
	size_t PlanEvictions(EvictCandidate* candidates, size_t count, const EvictPlanParams& params, int* outIndices, uint64_t* outExpectedFreed = nullptr);

	void TouchImpl(FGameTexture* tex);
	void ChargeUploadImpl(IHardwareTexture* hwtex, FTexture* tex, int w, int h, int bpp, bool mipmapped);
	void UpdateMipmappedImpl(IHardwareTexture* hwtex, int w, int h, int bpp, bool mipmapped);
	void OnHardwareTextureDestroyImpl(IHardwareTexture* hwtex);
	void OnMaterialCreateImpl(FMaterial* mat);
	void OnMaterialDeleteImpl(FMaterial* mat);
	void FrameStartImpl();
	void FrameEndImpl();

	inline void Touch(FGameTexture* tex)
	{
		if (!g_enabled || !tex) return;
		TouchImpl(tex);
	}

	inline void ChargeUpload(IHardwareTexture* hwtex, FTexture* tex, int w, int h, int bpp, bool mipmapped)
	{
		if (!g_enabled || !hwtex || !tex) return;
		ChargeUploadImpl(hwtex, tex, w, h, bpp, mipmapped);
	}

	inline void UpdateMipmapped(IHardwareTexture* hwtex, int w, int h, int bpp, bool mipmapped)
	{
		if (!g_enabled || !hwtex) return;
		UpdateMipmappedImpl(hwtex, w, h, bpp, mipmapped);
	}

	inline void OnHardwareTextureDestroy(IHardwareTexture* hwtex)
	{
		if (!g_enabled || !hwtex) return;
		OnHardwareTextureDestroyImpl(hwtex);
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
		if (!g_enabled && !g_debug && !g_prefetchEnabled) return;
		FrameStartImpl();
	}

	inline void FrameEnd()
	{
		if (!g_enabled && !g_debug && !g_prefetchEnabled) return;
		FrameEndImpl();
	}

	bool IsResident(FTextureID id);
	bool HasHardwareTexture(FTextureID id);
	bool IsPinned(FTextureID id);
	void Pin(FTextureID id, bool pinned = true);
	uint32_t RescanGeneration();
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

	// Game-side proximity / door-graph prefetch hooks (implemented in src/rendering/hwrenderer/nr_prefetch.cpp)
	void RunProximityPrefetch();
	void DoorPrefetchBegin();
	int DoorPrefetchSector(FLevelLocals* level, int secIndex);
	int DoorPrefetchActor(AActor* actor);
	int DoorPrefetchCommit(FLevelLocals* level, int playerRoom, int roomCount, bool logDebug);
	void DoorPrefetchClear();
}
