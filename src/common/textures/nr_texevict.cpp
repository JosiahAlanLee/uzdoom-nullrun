// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_texevict.h"

#include <algorithm>
#include <deque>
#include <memory>
#include <unordered_map>
#include <unordered_set>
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

			template <typename Fn>
			void ForEachOwner(const void* layer, Fn&& fn) const
			{
				if (!layer) return;
				auto it = mMap.find(layer);
				if (it == mMap.end()) return;
				const Entry& e = it->second;
				if (e.firstOwner != nullptr && e.firstCount > 0)
					fn(e.firstOwner);
				if (e.extraOwners)
				{
					for (const auto& kv : *e.extraOwners)
					{
						if (kv.first != nullptr && kv.second > 0)
							fn(kv.first);
					}
				}
			}

			void Clear() { mMap.clear(); }
			size_t Size() const { return mMap.size(); }
		};

		// Per-IHardwareTexture exact GPU allocation ledger.
		// Invariant: mTotalResident == sum(mBytesByTex) == sum(mByHwTex).
		class BudgetAccounting
		{
			struct HwAlloc
			{
				const void* ownerTex = nullptr;
				uint64_t bytes = 0;
			};

			std::unordered_map<const void*, HwAlloc> mByHwTex;
			std::unordered_map<const void*, uint64_t> mBytesByTex;
			uint64_t mTotalResident = 0;

			void SubtractOwner(const void* ownerTex, uint64_t bytes)
			{
				if (!ownerTex || bytes == 0) return;
				auto oit = mBytesByTex.find(ownerTex);
				if (oit != mBytesByTex.end())
				{
					if (oit->second > bytes)
						oit->second -= bytes;
					else
						mBytesByTex.erase(oit);
				}
				mTotalResident = (mTotalResident > bytes) ? (mTotalResident - bytes) : 0;
			}

		public:
			// Sets (replaces) the exact allocated bytes for a concrete IHardwareTexture.
			// Returns positive delta bytes added (0 if replaced with equal or smaller size).
			uint64_t SetAlloc(const void* hwtex, const void* ownerTex, uint64_t newBytes)
			{
				if (!hwtex) return 0;

				uint64_t oldBytes = 0;
				auto it = mByHwTex.find(hwtex);
				if (it != mByHwTex.end())
				{
					oldBytes = it->second.bytes;
					SubtractOwner(it->second.ownerTex, oldBytes);
					if (newBytes == 0 || !ownerTex)
					{
						mByHwTex.erase(it);
						return 0;
					}
					it->second.ownerTex = ownerTex;
					it->second.bytes = newBytes;
				}
				else
				{
					if (newBytes == 0 || !ownerTex) return 0;
					mByHwTex.emplace(hwtex, HwAlloc{ ownerTex, newBytes });
				}

				mBytesByTex[ownerTex] += newBytes;
				mTotalResident += newBytes;
				return (newBytes > oldBytes) ? (newBytes - oldBytes) : 0;
			}

			// Updates allocated bytes on an already-tracked IHardwareTexture (e.g. lazy mipmap generation).
			uint64_t UpdateAllocBytes(const void* hwtex, uint64_t newBytes)
			{
				if (!hwtex) return 0;
				auto it = mByHwTex.find(hwtex);
				if (it == mByHwTex.end()) return 0;
				const void* ownerTex = it->second.ownerTex;
				return SetAlloc(hwtex, ownerTex, newBytes);
			}

			// Credits and forgets a concrete IHardwareTexture when destroyed or reset.
			uint64_t DestroyAlloc(const void* hwtex)
			{
				if (!hwtex) return 0;
				auto it = mByHwTex.find(hwtex);
				if (it == mByHwTex.end()) return 0;
				const uint64_t freed = it->second.bytes;
				SubtractOwner(it->second.ownerTex, freed);
				mByHwTex.erase(it);
				return freed;
			}

			uint64_t BytesFor(const void* ownerTex) const
			{
				if (!ownerTex) return 0;
				auto it = mBytesByTex.find(ownerTex);
				return (it != mBytesByTex.end()) ? it->second : 0;
			}

			uint64_t BytesForHw(const void* hwtex) const
			{
				if (!hwtex) return 0;
				auto it = mByHwTex.find(hwtex);
				return (it != mByHwTex.end()) ? it->second.bytes : 0;
			}

			uint64_t Total() const { return mTotalResident; }
			size_t ActiveHwCount() const { return mByHwTex.size(); }

			void Clear()
			{
				mByHwTex.clear();
				mBytesByTex.clear();
				mTotalResident = 0;
			}
		};

		// Evaluates whether a shared layer's entire user set is evictable and aged >= minAgeMs.
		// queryOwner(ownerPtr, outIsProtected, outLastUsedMs) returns false if owner is unknown/invalid.
		template <typename QueryFn>
		bool AreAllSharedUsersCold(
			const LayerUserTable& table,
			const void* layer,
			uint64_t frameNowMs,
			uint64_t minAgeMs,
			uint64_t& inOutEffectiveLastUsed,
			QueryFn&& queryOwner)
		{
			bool blocked = false;
			uint64_t newestUserMs = inOutEffectiveLastUsed;

			table.ForEachOwner(layer, [&](const void* ownerPtr)
			{
				if (blocked) return;
				bool isProtected = true;
				uint64_t ownerLastUsed = frameNowMs;
				if (!queryOwner(ownerPtr, isProtected, ownerLastUsed) || isProtected)
				{
					blocked = true;
					return;
				}
				if (ownerLastUsed == frameNowMs || frameNowMs <= ownerLastUsed || (frameNowMs - ownerLastUsed) < minAgeMs)
				{
					blocked = true;
					return;
				}
				if (ownerLastUsed > newestUserMs) newestUserMs = ownerLastUsed;
			});

			if (blocked) return false;
			inOutEffectiveLastUsed = newestUserMs;
			return true;
		}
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
	bool g_prefetchEnabled = false;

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
		bool s_inEvictor = false;

		int s_lastTexCount = 0;
		uint32_t s_rescanGen = 0;
		uint64_t s_initTimeMs = 1;
		uint64_t s_frameStartMs = 1;
		double s_frameStartF = 0.0;
		uint64_t s_lastEvictMs = 0;
		uint64_t s_lastDebugMs = 0;

		uint64_t s_prefetchBytesThisFrame = 0;
		uint64_t s_prefetchBytesThisSec = 0;
		uint64_t s_uploadBytesThisSec = 0;
		uint64_t s_freedExtBytesThisSec = 0;
		uint64_t s_evictionsThisSec = 0;
		uint64_t s_evictionsTotal = 0;
		uint64_t s_sharedEvictsThisSec = 0;
		uint64_t s_hitchesThisSec = 0;
		uint64_t s_hitchesTotal = 0;
		EvictRejectStats s_lastRejectStats{};

		std::vector<uint64_t> s_lastUsed;
		std::vector<uint8_t> s_pinned;
		std::vector<const FTexture*> s_protectedBases;
		std::unordered_set<const FTexture*> s_texManBases;
		std::deque<int> s_prefetchQueue;
		std::vector<uint8_t> s_inPrefetchQueue;

		std::vector<EvictCandidate> s_candidateScratch;
		std::vector<int> s_selectedScratch;
		std::vector<FGameTexture*> s_ownerScratch;
		std::unordered_set<const FTexture*> s_seenBasesScratch;
		TArray<FTexture*> s_layerScratch;

		detail::BudgetAccounting s_budget;
		detail::LayerUserTable s_layerUsers;

		uint64_t NowMsNonZero()
		{
			uint64_t ms = I_msTimeFS();
			return ms == 0 ? 1 : ms;
		}

		void RefreshProtectedAndBaseSet()
		{
			s_protectedBases.clear();
			s_texManBases.clear();
			const int n = TexMan.NumTextures();
			s_texManBases.reserve(static_cast<size_t>(std::max(0, n)));

			for (int i = 0; i < n; ++i)
			{
				FGameTexture* gtex = TexMan.GameByIndex(i);
				if (gtex && gtex->GetTexture())
					s_texManBases.insert(gtex->GetTexture());
			}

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
			s_texManBases.clear();
			s_prefetchQueue.clear();
			s_inPrefetchQueue.clear();
			s_budget.Clear();
			s_layerUsers.Clear();
			s_lastTexCount = 0;
			s_lastEvictMs = 0;
			s_prefetchBytesThisFrame = 0;
			s_prefetchBytesThisSec = 0;
			s_uploadBytesThisSec = 0;
			s_freedExtBytesThisSec = 0;
			s_evictionsThisSec = 0;
			s_sharedEvictsThisSec = 0;
			s_lastRejectStats = {};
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
				RefreshProtectedAndBaseSet();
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
			RefreshProtectedAndBaseSet();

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
					const uint64_t est = EstimateAllocatedBytes(ltex->GetWidth(), ltex->GetHeight(), 4, false);
					if (est == 0) continue;
					ltex->SystemTextures.Iterate([ltex, est](IHardwareTexture* hwtex)
					{
						if (hwtex && s_budget.BytesForHw(hwtex) == 0)
							s_budget.SetAlloc(hwtex, ltex, est);
					});
				}
			}

			s_needsRescan = false;
			++s_rescanGen;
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

		bool IsPinnedOrProtectedGameTex(FGameTexture* gtex, int idx)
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

			if (idx < static_cast<int>(s_pinned.size()) && s_pinned[idx] != 0)
				return true;

			return false;
		}

		bool IsNeverEvictGameTex(FGameTexture* gtex, int idx)
		{
			if (!gtex) return true;
			if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas()) return true;
			FTexture* base = gtex->GetTexture();
			if (!base || base->GetImage() == nullptr) return true;
			return IsPinnedOrProtectedGameTex(gtex, idx);
		}

		bool IsEvictableAnonymousLayer(FTexture* ltex, FTexture* base, FGameTexture* owner)
		{
			if (!ltex || ltex == base) return false;
			if (s_texManBases.count(ltex) > 0) return false; // owned by its own TexMan FGameTexture entry
			if (ltex->GetImage() == nullptr) return false;
			if (ltex->isHardwareCanvas() || ltex->isCanvas()) return false;
			if (IsProtectedBase(ltex)) return false;
			if (s_layerUsers.HasExternalUsers(ltex, owner)) return false;
			return true;
		}

		uint64_t GetLastUsedOrInit(int idx)
		{
			if (idx >= 0 && idx < static_cast<int>(s_lastUsed.size()) && s_lastUsed[idx] != 0)
				return s_lastUsed[idx];
			return s_initTimeMs;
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
			s_lastRejectStats = {};

			const uint64_t budgetBytes = BudgetBytes();
			if (budgetBytes == 0 || s_budget.Total() <= budgetBytes) return;

			const int n = TexMan.NumTextures();
			if (n <= 0) return;

			const int evictSecs = std::max(0, static_cast<int>(nr_tex_evict_secs));
			const uint64_t minAgeMs = static_cast<uint64_t>(evictSecs) * 1000ull;

			s_candidateScratch.clear();
			s_seenBasesScratch.clear();

			for (int i = 0; i < n; ++i)
			{
				FGameTexture* gtex = TexMan.GameByIndex(i);
				if (!gtex) continue;

				FTexture* base = gtex->GetTexture();
				if (base != nullptr)
				{
					if (!s_seenBasesScratch.insert(base).second) continue;
				}

				uint64_t unitBytes = base ? s_budget.BytesFor(base) : 0;

				gtex->GetLayers(s_layerScratch);
				for (unsigned j = 0; j < s_layerScratch.Size(); ++j)
				{
					FTexture* ltex = s_layerScratch[j];
					if (!IsEvictableAnonymousLayer(ltex, base, gtex)) continue;
					bool dup = false;
					for (unsigned k = 0; k < j; ++k)
					{
						if (s_layerScratch[k] == ltex) { dup = true; break; }
					}
					if (dup) continue;
					unitBytes += s_budget.BytesFor(ltex);
				}

				// Not resident in GPU memory -> not an eviction candidate.
				if (unitBytes == 0) continue;

				// Classify rejection reasons for resident textures.
				if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas())
				{
					++s_lastRejectStats.canvas;
					continue;
				}
				if (!base || base->GetImage() == nullptr)
				{
					++s_lastRejectStats.nonimg;
					continue;
				}
				if (IsPinnedOrProtectedGameTex(gtex, i))
				{
					++s_lastRejectStats.pinned;
					continue;
				}

				uint64_t effectiveLastUsed = GetLastUsedOrInit(i);

				if (s_layerUsers.HasExternalUsers(base, gtex))
				{
					const bool allCold = detail::AreAllSharedUsersCold(
						s_layerUsers,
						base,
						frameNowMs,
						minAgeMs,
						effectiveLastUsed,
						[n](const void* ownerPtr, bool& outIsProtected, uint64_t& outLastUsedMs) -> bool
						{
							FGameTexture* u = static_cast<FGameTexture*>(const_cast<void*>(ownerPtr));
							if (!u) return false;
							const int uIdx = u->GetID().GetIndex();
							if (uIdx < 0 || uIdx >= n || TexMan.GameByIndex(uIdx) != u) return false;
							outIsProtected = IsNeverEvictGameTex(u, uIdx);
							outLastUsedMs = GetLastUsedOrInit(uIdx);
							return true;
						});

					if (!allCold)
					{
						++s_lastRejectStats.shared;
						continue;
					}
				}

				if (effectiveLastUsed == frameNowMs || frameNowMs <= effectiveLastUsed || (frameNowMs - effectiveLastUsed) < minAgeMs)
				{
					++s_lastRejectStats.young;
					continue;
				}

				s_candidateScratch.push_back({ i, effectiveLastUsed, unitBytes });
			}

			if (s_candidateScratch.empty() || s_budget.Total() <= budgetBytes) return;

			s_selectedScratch.resize(MAX_EVICTIONS_PER_PASS);
			EvictPlanParams params{};
			params.totalResident = s_budget.Total();
			params.budgetBytes = budgetBytes;
			params.nowMs = frameNowMs;
			params.minAgeMs = minAgeMs;
			params.maxEvictions = MAX_EVICTIONS_PER_PASS;
			params.hysteresisPct = HYSTERESIS_PCT;

			const size_t numToEvict = PlanEvictions(
				s_candidateScratch.data(),
				s_candidateScratch.size(),
				params,
				s_selectedScratch.data());

			if (numToEvict == 0) return;

			uint64_t evictedCount = 0;
			uint64_t sharedEvictedCount = 0;
			s_inEvictor = true;

			for (size_t k = 0; k < numToEvict; ++k)
			{
				const int idx = s_selectedScratch[k];
				FGameTexture* gtex = TexMan.GameByIndex(idx);
				if (!gtex) continue;
				FTexture* base = gtex->GetTexture();
				if (!base) continue;

				// If shared across multiple materials, invalidate every referencing material's
				// Vulkan descriptors (deferred via DrawDeleteList) before freeing the texture.
				const bool hadExternalUsers = s_layerUsers.HasExternalUsers(base, gtex);
				if (hadExternalUsers)
				{
					s_ownerScratch.clear();
					s_layerUsers.ForEachOwner(base, [](const void* ownerPtr)
					{
						FGameTexture* u = static_cast<FGameTexture*>(const_cast<void*>(ownerPtr));
						if (u) s_ownerScratch.push_back(u);
					});
					for (FGameTexture* u : s_ownerScratch)
					{
						if (u != gtex) u->CleanHardwareData(false);
					}
					++sharedEvictedCount;
				}

				// Cleans Base->SystemTextures (~IHardwareTexture credits exact bytes) and
				// calls DeleteDescriptors() on all 5 FMaterials of gtex.
				gtex->CleanHardwareData(true);

				// Also clean any anonymous unshared layers not owned by another TexMan FGameTexture.
				gtex->GetLayers(s_layerScratch);
				for (unsigned j = 0; j < s_layerScratch.Size(); ++j)
				{
					FTexture* ltex = s_layerScratch[j];
					if (!IsEvictableAnonymousLayer(ltex, base, gtex)) continue;
					ltex->CleanHardwareTextures();
				}

				++evictedCount;
			}

			s_inEvictor = false;

			if (evictedCount > 0)
			{
				if (screen) screen->InvalidateCachedBindings();
				s_evictionsThisSec += evictedCount;
				s_evictionsTotal += evictedCount;
				s_sharedEvictsThisSec += sharedEvictedCount;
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

	void ChargeUploadImpl(IHardwareTexture* hwtex, FTexture* tex, int w, int h, int bpp, bool mipmapped)
	{
		if (!hwtex || !tex) return;
		EnsureInitialized(s_frameStartMs);
		const uint64_t bytes = EstimateAllocatedBytes(w, h, bpp, mipmapped);
		const uint64_t added = s_budget.SetAlloc(hwtex, tex, bytes);
		if (added > 0)
		{
			s_uploadBytesThisSec += added;
			if (s_inPrefetch)
			{
				s_prefetchBytesThisFrame += added;
				s_prefetchBytesThisSec += added;
			}
		}
	}

	void UpdateMipmappedImpl(IHardwareTexture* hwtex, int w, int h, int bpp, bool mipmapped)
	{
		if (!hwtex) return;
		const uint64_t bytes = EstimateAllocatedBytes(w, h, bpp, mipmapped);
		if (bytes == 0) return;
		const uint64_t added = s_budget.UpdateAllocBytes(hwtex, bytes);
		if (added > 0)
		{
			s_uploadBytesThisSec += added;
			if (s_inPrefetch)
			{
				s_prefetchBytesThisFrame += added;
				s_prefetchBytesThisSec += added;
			}
		}
	}

	void OnHardwareTextureDestroyImpl(IHardwareTexture* hwtex)
	{
		if (!hwtex) return;
		const uint64_t freed = s_budget.DestroyAlloc(hwtex);
		if (freed > 0 && !s_inEvictor)
		{
			s_freedExtBytesThisSec += freed;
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
		else if (g_prefetchEnabled)
		{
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
					"NR_TEXEVICT resident_mb=%.1f budget_mb=%d evictions=%llu evictions_total=%llu shared_evicts=%llu prefetch_mb=%.1f uploads_mb=%.1f freed_ext_mb=%.1f hitches=%llu hitches_total=%llu rej_shared=%llu rej_canvas=%llu rej_pinned=%llu rej_young=%llu rej_nonimg=%llu\n",
					static_cast<double>(s_budget.Total()) / (1024.0 * 1024.0),
					static_cast<int>(nr_tex_budget_mb),
					static_cast<unsigned long long>(s_evictionsThisSec),
					static_cast<unsigned long long>(s_evictionsTotal),
					static_cast<unsigned long long>(s_sharedEvictsThisSec),
					static_cast<double>(s_prefetchBytesThisSec) / (1024.0 * 1024.0),
					static_cast<double>(s_uploadBytesThisSec) / (1024.0 * 1024.0),
					static_cast<double>(s_freedExtBytesThisSec) / (1024.0 * 1024.0),
					static_cast<unsigned long long>(s_hitchesThisSec),
					static_cast<unsigned long long>(s_hitchesTotal),
					static_cast<unsigned long long>(s_lastRejectStats.shared),
					static_cast<unsigned long long>(s_lastRejectStats.canvas),
					static_cast<unsigned long long>(s_lastRejectStats.pinned),
					static_cast<unsigned long long>(s_lastRejectStats.young),
					static_cast<unsigned long long>(s_lastRejectStats.nonimg));
				s_evictionsThisSec = 0;
				s_sharedEvictsThisSec = 0;
				s_prefetchBytesThisSec = 0;
				s_uploadBytesThisSec = 0;
				s_freedExtBytesThisSec = 0;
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
		return s_budget.BytesFor(gtex->GetTexture()) > 0;
	}

	bool HasHardwareTexture(FTextureID id)
	{
		const int idx = id.GetIndex();
		if (idx <= 0 || idx >= TexMan.NumTextures()) return false;
		FGameTexture* gtex = TexMan.GameByIndex(idx);
		if (!gtex || !gtex->GetTexture()) return false;
		bool found = false;
		gtex->GetTexture()->SystemTextures.Iterate([&found](IHardwareTexture*) { found = true; });
		return found;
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
		EnsureInitialized(s_frameStartMs);
		if (idx < static_cast<int>(s_pinned.size()))
			s_pinned[idx] = pinned ? 1 : 0;
	}

	uint32_t RescanGeneration() { return s_rescanGen; }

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
		if (!g_enabled && !g_prefetchEnabled) return;
		const int idx = id.GetIndex();
		if (idx < STATIC_PROTECTED_END) return;
		EnsureTableSize();
		if (idx >= static_cast<int>(s_inPrefetchQueue.size())) return;
		if (s_inPrefetchQueue[idx]) return;
		if (g_enabled ? IsResident(id) : HasHardwareTexture(id)) return;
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
