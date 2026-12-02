// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_texevict.h"

#include <algorithm>
#include <deque>
#include <memory>
#include <unordered_map>
#include <vector>

namespace TexEvict
{
	namespace detail
	{
		// Tracks which FGameTexture owners have active FMaterials referencing each FTexture layer.
		// Inline single-owner slot avoids secondary allocations for the common unshared case.
		class LayerUserTable
		{
			struct Entry
			{
				const void* firstOwner = nullptr;
				uint32_t firstCount = 0;
				std::unique_ptr<std::unordered_map<const void*, uint32_t>> extraOwners;
			};

			std::unordered_map<const void*, Entry> mMap;

		public:
			void Add(const void* layer, const void* owner)
			{
				if (!layer || !owner) return;
				Entry& e = mMap[layer];
				if (e.firstOwner == nullptr || e.firstOwner == owner)
				{
					e.firstOwner = owner;
					++e.firstCount;
				}
				else
				{
					if (!e.extraOwners)
						e.extraOwners = std::make_unique<std::unordered_map<const void*, uint32_t>>();
					++((*e.extraOwners)[owner]);
				}
			}

			void Remove(const void* layer, const void* owner)
			{
				if (!layer || !owner) return;
				auto it = mMap.find(layer);
				if (it == mMap.end()) return;
				Entry& e = it->second;
				if (e.firstOwner == owner)
				{
					if (e.firstCount > 1)
					{
						--e.firstCount;
					}
					else if (e.extraOwners && !e.extraOwners->empty())
					{
						auto firstExtra = e.extraOwners->begin();
						e.firstOwner = firstExtra->first;
						e.firstCount = firstExtra->second;
						e.extraOwners->erase(firstExtra);
						if (e.extraOwners->empty()) e.extraOwners.reset();
					}
					else
					{
						mMap.erase(it);
					}
				}
				else if (e.extraOwners)
				{
					auto eit = e.extraOwners->find(owner);
					if (eit != e.extraOwners->end())
					{
						if (eit->second > 1)
						{
							--eit->second;
						}
						else
						{
							e.extraOwners->erase(eit);
							if (e.extraOwners->empty()) e.extraOwners.reset();
						}
					}
				}
			}

			bool HasExternalUsers(const void* layer, const void* selfOwner) const
			{
				if (!layer) return false;
				auto it = mMap.find(layer);
				if (it == mMap.end()) return false;
				const Entry& e = it->second;
				if (e.firstOwner != nullptr && e.firstOwner != selfOwner) return true;
				if (e.extraOwners)
				{
					for (const auto& kv : *e.extraOwners)
					{
						if (kv.first != selfOwner && kv.second > 0) return true;
					}
				}
				return false;
			}

			void Clear() { mMap.clear(); }
			size_t Size() const { return mMap.size(); }
		};

		class BudgetAccounting
		{
			std::unordered_map<const void*, uint64_t> mBytesByTex;
			uint64_t mTotalResident = 0;

		public:
			uint64_t Charge(const void* tex, uint64_t bytes)
			{
				if (!tex || bytes == 0) return 0;
				mBytesByTex[tex] += bytes;
				mTotalResident += bytes;
				return bytes;
			}

			uint64_t Credit(const void* tex)
			{
				if (!tex) return 0;
				auto it = mBytesByTex.find(tex);
				if (it == mBytesByTex.end()) return 0;
				uint64_t freed = it->second;
				mTotalResident = (mTotalResident > freed) ? (mTotalResident - freed) : 0;
				mBytesByTex.erase(it);
				return freed;
			}

			uint64_t BytesFor(const void* tex) const
			{
				if (!tex) return 0;
				auto it = mBytesByTex.find(tex);
				return (it != mBytesByTex.end()) ? it->second : 0;
			}

			uint64_t Total() const { return mTotalResident; }

			void Clear()
			{
				mBytesByTex.clear();
				mTotalResident = 0;
			}
		};
	} // namespace detail

	size_t PlanEvictions(EvictCandidate* candidates, size_t count, const EvictPlanParams& params, int* outIndices, uint64_t* outExpectedFreed)
	{
		if (outExpectedFreed) *outExpectedFreed = 0;
		if (!candidates || !outIndices || count == 0 || params.budgetBytes == 0 ||
			params.totalResident <= params.budgetBytes || params.maxEvictions == 0)
		{
			return 0;
		}

		const uint64_t targetBytes = (params.hysteresisPct >= 100)
			? params.budgetBytes
			: (params.budgetBytes * static_cast<uint64_t>(params.hysteresisPct)) / 100ull;

		// Filter to eligible candidates in-place.
		size_t eligible = 0;
		for (size_t i = 0; i < count; ++i)
		{
			const EvictCandidate& c = candidates[i];
			if (c.residentBytes == 0) continue;
			if (c.lastUsedMs == params.nowMs) continue; // never evict current-frame textures
			if (params.nowMs <= c.lastUsedMs) continue;
			if ((params.nowMs - c.lastUsedMs) < params.minAgeMs) continue;
			if (eligible != i) candidates[eligible] = c;
			++eligible;
		}

		if (eligible == 0) return 0;

		std::sort(candidates, candidates + eligible, [](const EvictCandidate& a, const EvictCandidate& b)
		{
			if (a.lastUsedMs != b.lastUsedMs) return a.lastUsedMs < b.lastUsedMs;
			return a.texIndex < b.texIndex;
		});

		size_t selected = 0;
		uint64_t remaining = params.totalResident;
		uint64_t freed = 0;

		for (size_t i = 0; i < eligible && selected < params.maxEvictions && remaining > targetBytes; ++i)
		{
			outIndices[selected++] = candidates[i].texIndex;
			const uint64_t b = candidates[i].residentBytes;
			remaining = (remaining > b) ? (remaining - b) : 0;
			freed += b;
		}

		if (outExpectedFreed) *outExpectedFreed = freed;
		return selected;
	}
} // namespace TexEvict

#ifndef NR_TEXEVICT_PURE_TEST

#include "c_cvars.h"
#include "textures.h"
#include "gametexture.h"
#include "hw_material.h"
#include "i_time.h"
#include "printf.h"
#include "texturemanager.h"
#include "v_video.h"

EXTERN_CVAR(Bool, gl_precache)

namespace TexEvict
{
	bool g_enabled = false;
	bool g_debug = false;

	namespace
	{
		constexpr double HITCH_THRESHOLD_MS = 50.0;
		constexpr uint64_t EVICT_INTERVAL_MS = 1000;
		constexpr size_t MAX_EVICTIONS_PER_PASS = 256;
		constexpr uint32_t HYSTERESIS_PCT = 80;
		constexpr int STATIC_PROTECTED_END = 8; // indices 0..7 from FTextureManager::Init()

		bool s_needsRescan = false;
		bool s_frameInProgress = false;
		bool s_inPrefetch = false;

		int s_lastTexCount = 0;
		uint64_t s_initTimeMs = 1;
		uint64_t s_frameStartMs = 1;
		double s_frameStartF = 0.0;
		uint64_t s_lastEvictMs = 0;
		uint64_t s_lastDebugMs = 0;

		uint64_t s_prefetchBytesThisFrame = 0;
		uint64_t s_prefetchBytesThisSec = 0;
		uint64_t s_evictionsThisSec = 0;
		uint64_t s_evictionsTotal = 0;
		uint64_t s_hitchesThisSec = 0;
		uint64_t s_hitchesTotal = 0;

		std::vector<uint64_t> s_lastUsed;
		std::vector<uint8_t> s_pinned;
		std::vector<const FTexture*> s_protectedBases;
		std::deque<int> s_prefetchQueue;
		std::vector<uint8_t> s_inPrefetchQueue;

		std::vector<EvictCandidate> s_candidateScratch;
		std::vector<int> s_selectedScratch;
		TArray<FTexture*> s_layerScratch;

		detail::BudgetAccounting s_budget;
		detail::LayerUserTable s_layerUsers;

		uint64_t NowMsNonZero()
		{
			uint64_t ms = I_msTimeFS();
			return ms == 0 ? 1 : ms;
		}

		bool HasHardwareTextures(FTexture* tex)
		{
			if (!tex) return false;
			bool found = false;
			tex->SystemTextures.Iterate([&found](IHardwareTexture*) { found = true; });
			return found;
		}

		size_t CountHardwareTextures(FTexture* tex)
		{
			if (!tex) return 0;
			size_t cnt = 0;
			tex->SystemTextures.Iterate([&cnt](IHardwareTexture*) { ++cnt; });
			return cnt;
		}

		void RefreshProtectedBases()
		{
			s_protectedBases.clear();
			const int n = TexMan.NumTextures();
			auto addIdx = [n](int idx)
			{
				if (idx < 0 || idx >= n) return;
				FGameTexture* gtex = TexMan.GameByIndex(idx);
				if (!gtex) return;
				const FTexture* base = gtex->GetTexture();
				if (!base) return;
				if (std::find(s_protectedBases.begin(), s_protectedBases.end(), base) == s_protectedBases.end())
					s_protectedBases.push_back(base);
			};
			for (int i = 0; i < STATIC_PROTECTED_END && i < n; ++i) addIdx(i);
			addIdx(TexMan.GetDefaultTexture().GetIndex());
			addIdx(TexMan.GetWhiteTexture().GetIndex());
			addIdx(TexMan.glPart.GetIndex());
			addIdx(TexMan.glPart2.GetIndex());
			addIdx(TexMan.mirrorTexture.GetIndex());
		}

		bool IsProtectedBase(const FTexture* tex)
		{
			if (!tex) return true;
			for (const FTexture* p : s_protectedBases)
			{
				if (p == tex) return true;
			}
			return false;
		}

		void ClearAllState()
		{
			s_lastUsed.clear();
			s_pinned.clear();
			s_protectedBases.clear();
			s_prefetchQueue.clear();
			s_inPrefetchQueue.clear();
			s_budget.Clear();
			s_layerUsers.Clear();
			s_lastTexCount = 0;
			s_lastEvictMs = 0;
			s_prefetchBytesThisFrame = 0;
			s_prefetchBytesThisSec = 0;
			s_evictionsThisSec = 0;
			s_needsRescan = false;
		}

		void RegisterMaterialLayers(FMaterial* mat)
		{
			if (!mat) return;
			FGameTexture* owner = mat->Source();
			if (!owner) return;
			for (const auto& layer : mat->GetLayerArray())
			{
				FTexture* ltex = layer.layerTexture;
				if (!ltex || ltex->GetImage() == nullptr) continue;
				if (IsProtectedBase(ltex)) continue;
				s_layerUsers.Add(ltex, owner);
			}
		}

		void UnregisterMaterialLayers(FMaterial* mat)
		{
			if (!mat) return;
			FGameTexture* owner = mat->Source();
			if (!owner) return;
			for (const auto& layer : mat->GetLayerArray())
			{
				FTexture* ltex = layer.layerTexture;
				if (!ltex || ltex->GetImage() == nullptr) continue;
				if (IsProtectedBase(ltex)) continue;
				s_layerUsers.Remove(ltex, owner);
			}
		}

		void EnsureTableSize()
		{
			const int n = TexMan.NumTextures();
			if (n <= 0) return;

			if (n < s_lastTexCount)
			{
				// TexMan.DeleteAll() / reload occurred; drop stale side tables.
				ClearAllState();
				s_needsRescan = true;
			}

			if (n != s_lastTexCount)
			{
				s_lastUsed.resize(static_cast<size_t>(n), 0);
				s_pinned.resize(static_cast<size_t>(n), 0);
				s_inPrefetchQueue.resize(static_cast<size_t>(n), 0);
				s_lastTexCount = n;
				RefreshProtectedBases();
			}
		}

		void PerformRescan(uint64_t nowMs)
		{
			const int n = TexMan.NumTextures();
			if (n <= 0) return;

			s_budget.Clear();
			s_layerUsers.Clear();
			s_prefetchQueue.clear();
			s_lastUsed.assign(static_cast<size_t>(n), 0);
			s_pinned.assign(static_cast<size_t>(n), 0);
			s_inPrefetchQueue.assign(static_cast<size_t>(n), 0);
			s_lastTexCount = n;
			s_initTimeMs = nowMs;
			RefreshProtectedBases();

			for (int i = 0; i < n; ++i)
			{
				FGameTexture* gtex = TexMan.GameByIndex(i);
				if (!gtex) continue;
				for (int m = 0; m < 5; ++m)
				{
					FMaterial* mat = gtex->GetMaterial(m);
					if (mat) RegisterMaterialLayers(mat);
				}

				gtex->GetLayers(s_layerScratch);
				for (unsigned j = 0; j < s_layerScratch.Size(); ++j)
				{
					FTexture* ltex = s_layerScratch[j];
					if (!ltex || ltex->isHardwareCanvas()) continue;
					if (s_budget.BytesFor(ltex) > 0) continue;
					size_t cnt = CountHardwareTextures(ltex);
					if (cnt > 0)
					{
						uint64_t est = EstimateUploadBytes(ltex->GetWidth(), ltex->GetHeight(), false) * static_cast<uint64_t>(cnt);
						s_budget.Charge(ltex, est);
					}
				}
			}

			s_needsRescan = false;
		}

		bool EnsureInitialized(uint64_t nowMs)
		{
			if (s_needsRescan)
			{
				if (TexMan.NumTextures() > 0)
				{
					PerformRescan(nowMs);
					return true;
				}
				return false;
			}
			EnsureTableSize();
			return false;
		}

		bool IsNeverEvictGameTex(FGameTexture* gtex, int idx)
		{
			if (!gtex || !gtex->isValid()) return true;
			if (idx < STATIC_PROTECTED_END) return true;

			const FTextureID id = gtex->GetID();
			if (id == TexMan.GetDefaultTexture() ||
				id == TexMan.GetWhiteTexture() ||
				id == TexMan.glPart ||
				id == TexMan.glPart2 ||
				id == TexMan.mirrorTexture)
			{
				return true;
			}

			const ETextureType ut = gtex->GetUseType();
			if (ut == ETextureType::Null || ut == ETextureType::FontChar || ut >= ETextureType::Special)
				return true;

			if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas())
				return true;

			FTexture* base = gtex->GetTexture();
			if (!base || base->GetImage() == nullptr)
				return true;

			if (idx < static_cast<int>(s_pinned.size()) && s_pinned[idx] != 0)
				return true;

			return false;
		}

		bool IsEvictableUnsharedLayer(FTexture* ltex, FTexture* base, FGameTexture* owner)
		{
			if (!ltex || ltex == base) return false;
			if (ltex->GetImage() == nullptr) return false;
			if (ltex->isHardwareCanvas() || ltex->isCanvas()) return false;
			if (IsProtectedBase(ltex)) return false;
			if (s_layerUsers.HasExternalUsers(ltex, owner)) return false;
			return true;
		}

		uint64_t ReconcileTexBytes(FTexture* tex)
		{
			uint64_t bytes = s_budget.BytesFor(tex);
			if (bytes > 0 && !HasHardwareTextures(tex))
			{
				s_budget.Credit(tex);
				return 0;
			}
			return bytes;
		}

		void RunEvictionPass(uint64_t frameNowMs);
	} // anonymous namespace
} // namespace TexEvict

CUSTOM_CVAR(Int, nr_tex_budget_mb, 0, 0)
{
	if (self < 0)
	{
		self = 0;
		return;
	}
	const bool wasEnabled = TexEvict::g_enabled;
	const bool nowEnabled = (self > 0);
	TexEvict::g_enabled = nowEnabled;

	if (nowEnabled)
	{
		if (gl_precache) gl_precache = false;
		if (!wasEnabled) TexEvict::s_needsRescan = true;
	}
	else if (wasEnabled)
	{
		TexEvict::ClearAllState();
	}
}

CVAR(Int, nr_tex_evict_secs, 30, 0)
CVAR(Int, nr_tex_upload_mb, 32, 0)

CUSTOM_CVAR(Int, nr_tex_debug, 0, 0)
{
	if (self < 0)
	{
		self = 0;
		return;
	}
	TexEvict::g_debug = (self > 0);
}

namespace TexEvict
{
	namespace
	{
		void RunEvictionPass(uint64_t frameNowMs)
		{
			const uint64_t budgetBytes = BudgetBytes();
			if (budgetBytes == 0 || s_budget.Total() <= budgetBytes) return;

			const int n = TexMan.NumTextures();
			if (n <= STATIC_PROTECTED_END) return;

			s_candidateScratch.clear();

			for (int i = STATIC_PROTECTED_END; i < n; ++i)
			{
				FGameTexture* gtex = TexMan.GameByIndex(i);
				if (IsNeverEvictGameTex(gtex, i)) continue;

				FTexture* base = gtex->GetTexture();
				if (s_layerUsers.HasExternalUsers(base, gtex)) continue; // Tier-1 shared-layer rule

				uint64_t unitBytes = ReconcileTexBytes(base);

				gtex->GetLayers(s_layerScratch);
				for (unsigned j = 0; j < s_layerScratch.Size(); ++j)
				{
					FTexture* ltex = s_layerScratch[j];
					if (!IsEvictableUnsharedLayer(ltex, base, gtex)) continue;
					// Deduplicate in case a layer pointer appears twice in GetLayers.
					bool dup = false;
					for (unsigned k = 0; k < j; ++k)
					{
						if (s_layerScratch[k] == ltex) { dup = true; break; }
					}
					if (dup) continue;
					unitBytes += ReconcileTexBytes(ltex);
				}

				if (unitBytes == 0) continue;

				const uint64_t lastUsed = (i < static_cast<int>(s_lastUsed.size()) && s_lastUsed[i] != 0)
					? s_lastUsed[i]
					: s_initTimeMs;

				s_candidateScratch.push_back({ i, lastUsed, unitBytes });
			}

			if (s_candidateScratch.empty() || s_budget.Total() <= budgetBytes) return;

			s_selectedScratch.resize(MAX_EVICTIONS_PER_PASS);
			const int evictSecs = std::max(0, static_cast<int>(nr_tex_evict_secs));
			EvictPlanParams params{};
			params.totalResident = s_budget.Total();
			params.budgetBytes = budgetBytes;
			params.nowMs = frameNowMs;
			params.minAgeMs = static_cast<uint64_t>(evictSecs) * 1000ull;
			params.maxEvictions = MAX_EVICTIONS_PER_PASS;
			params.hysteresisPct = HYSTERESIS_PCT;

			const size_t numToEvict = PlanEvictions(
				s_candidateScratch.data(),
				s_candidateScratch.size(),
				params,
				s_selectedScratch.data());

			if (numToEvict == 0) return;

			uint64_t evictedCount = 0;
			for (size_t k = 0; k < numToEvict; ++k)
			{
				const int idx = s_selectedScratch[k];
				FGameTexture* gtex = TexMan.GameByIndex(idx);
				if (!gtex) continue;
				FTexture* base = gtex->GetTexture();
				if (!base) continue;

				// Cleans Base->SystemTextures and calls DeleteDescriptors() on all 5 FMaterials.
				gtex->CleanHardwareData(true);
				s_budget.Credit(base);

				// Also evict this texture's own unshared layers as a unit (e.g. PBR maps).
				gtex->GetLayers(s_layerScratch);
				for (unsigned j = 0; j < s_layerScratch.Size(); ++j)
				{
					FTexture* ltex = s_layerScratch[j];
					if (!IsEvictableUnsharedLayer(ltex, base, gtex)) continue;
					ltex->CleanHardwareTextures();
					s_budget.Credit(ltex);
				}

				++evictedCount;
			}

			if (evictedCount > 0)
			{
				if (screen) screen->InvalidateCachedBindings();
				s_evictionsThisSec += evictedCount;
				s_evictionsTotal += evictedCount;
			}
		}
	} // anonymous namespace

	void TouchImpl(FGameTexture* tex)
	{
		if (!tex) return;
		const int idx = tex->GetID().GetIndex();
		if (idx <= 0) return;
		EnsureInitialized(s_frameStartMs);
		if (idx >= static_cast<int>(s_lastUsed.size())) return;
		if (TexMan.GameByIndex(idx) != tex) return;
		s_lastUsed[idx] = s_frameStartMs;
	}

	void ChargeUploadImpl(FTexture* tex, int w, int h, bool indexed)
	{
		if (!tex) return;
		const bool didRescan = EnsureInitialized(s_frameStartMs);
		if (didRescan && s_budget.BytesFor(tex) > 0) return;
		const uint64_t bytes = EstimateUploadBytes(w, h, indexed);
		if (bytes == 0) return;
		s_budget.Charge(tex, bytes);
		if (s_inPrefetch)
		{
			s_prefetchBytesThisFrame += bytes;
			s_prefetchBytesThisSec += bytes;
		}
	}

	void OnMaterialCreateImpl(FMaterial* mat)
	{
		if (!mat) return;
		if (EnsureInitialized(s_frameStartMs)) return; // PerformRescan already registered mat
		RegisterMaterialLayers(mat);
	}

	void OnMaterialDeleteImpl(FMaterial* mat)
	{
		if (!mat) return;
		UnregisterMaterialLayers(mat);
	}

	void FrameStartImpl()
	{
		s_frameStartF = I_msTimeF();
		s_frameStartMs = NowMsNonZero();
		s_frameInProgress = true;
		s_prefetchBytesThisFrame = 0;

		if (g_enabled)
		{
			if (gl_precache) gl_precache = false;
			EnsureInitialized(s_frameStartMs);
		}
	}

	void FrameEndImpl()
	{
		if (!s_frameInProgress) return;
		s_frameInProgress = false;

		if (g_enabled)
		{
			const uint64_t nowMs = NowMsNonZero();
			if (s_lastEvictMs == 0) s_lastEvictMs = nowMs;
			if (nowMs >= s_lastEvictMs + EVICT_INTERVAL_MS)
			{
				RunEvictionPass(s_frameStartMs);
				s_lastEvictMs = nowMs;
			}
			RunProximityPrefetch();
		}

		const double frameDurMs = I_msTimeF() - s_frameStartF;
		if (frameDurMs > HITCH_THRESHOLD_MS)
		{
			++s_hitchesThisSec;
			++s_hitchesTotal;
		}

		if (g_debug)
		{
			const uint64_t dbgNowMs = NowMsNonZero();
			if (s_lastDebugMs == 0) s_lastDebugMs = dbgNowMs;
			if (dbgNowMs >= s_lastDebugMs + 1000)
			{
				Printf(static_cast<PrintFlag>(PRINT_LOG | PRINT_NONOTIFY),
					"NR_TEXEVICT resident_mb=%.1f budget_mb=%d evictions=%llu evictions_total=%llu prefetch_mb=%.1f hitches=%llu hitches_total=%llu\n",
					static_cast<double>(s_budget.Total()) / (1024.0 * 1024.0),
					static_cast<int>(nr_tex_budget_mb),
					static_cast<unsigned long long>(s_evictionsThisSec),
					static_cast<unsigned long long>(s_evictionsTotal),
					static_cast<double>(s_prefetchBytesThisSec) / (1024.0 * 1024.0),
					static_cast<unsigned long long>(s_hitchesThisSec),
					static_cast<unsigned long long>(s_hitchesTotal));
				s_evictionsThisSec = 0;
				s_prefetchBytesThisSec = 0;
				s_hitchesThisSec = 0;
				s_lastDebugMs = dbgNowMs;
			}
		}
	}

	bool IsResident(FTextureID id)
	{
		if (!g_enabled) return false;
		const int idx = id.GetIndex();
		if (idx <= 0 || idx >= TexMan.NumTextures()) return false;
		FGameTexture* gtex = TexMan.GameByIndex(idx);
		if (!gtex || !gtex->GetTexture()) return false;
		return ReconcileTexBytes(gtex->GetTexture()) > 0;
	}

	bool IsPinned(FTextureID id)
	{
		if (!g_enabled) return false;
		const int idx = id.GetIndex();
		if (idx < 0) return false;
		if (idx < STATIC_PROTECTED_END) return true;
		if (idx < static_cast<int>(s_pinned.size()) && s_pinned[idx] != 0) return true;
		FGameTexture* gtex = TexMan.GameByIndex(idx);
		return IsNeverEvictGameTex(gtex, idx);
	}

	void Pin(FTextureID id, bool pinned)
	{
		if (!g_enabled) return;
		const int idx = id.GetIndex();
		if (idx < 0) return;
		EnsureTableSize();
		if (idx < static_cast<int>(s_pinned.size()))
			s_pinned[idx] = pinned ? 1 : 0;
	}

	uint64_t TotalResidentBytes() { return s_budget.Total(); }

	uint64_t BudgetBytes()
	{
		const int mb = static_cast<int>(nr_tex_budget_mb);
		return (mb > 0) ? (static_cast<uint64_t>(mb) * 1024ull * 1024ull) : 0;
	}

	uint64_t UploadBudgetBytes()
	{
		const int mb = static_cast<int>(nr_tex_upload_mb);
		return (mb > 0) ? (static_cast<uint64_t>(mb) * 1024ull * 1024ull) : 0;
	}

	void ClearPrefetchQueue()
	{
		while (!s_prefetchQueue.empty())
		{
			int idx = s_prefetchQueue.front();
			s_prefetchQueue.pop_front();
			if (idx >= 0 && idx < static_cast<int>(s_inPrefetchQueue.size()))
				s_inPrefetchQueue[idx] = 0;
		}
	}

	void EnqueuePrefetch(FTextureID id)
	{
		if (!g_enabled) return;
		const int idx = id.GetIndex();
		if (idx < STATIC_PROTECTED_END) return;
		EnsureTableSize();
		if (idx >= static_cast<int>(s_inPrefetchQueue.size())) return;
		if (s_inPrefetchQueue[idx]) return;
		if (IsResident(id)) return;
		s_inPrefetchQueue[idx] = 1;
		s_prefetchQueue.push_back(idx);
	}

	bool PopPrefetch(FTextureID& outId)
	{
		if (s_prefetchQueue.empty()) return false;
		const int idx = s_prefetchQueue.front();
		s_prefetchQueue.pop_front();
		if (idx >= 0 && idx < static_cast<int>(s_inPrefetchQueue.size()))
			s_inPrefetchQueue[idx] = 0;
		outId = FSetTextureID(idx);
		return true;
	}

	void BeginPrefetchUpload() { s_inPrefetch = true; }
	void EndPrefetchUpload() { s_inPrefetch = false; }
	uint64_t PrefetchBytesThisFrame() { return s_prefetchBytesThisFrame; }
} // namespace TexEvict

#endif // NR_TEXEVICT_PURE_TEST
