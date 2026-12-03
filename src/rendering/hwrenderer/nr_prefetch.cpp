// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_texevict.h"

#include "actor.h"
#include "c_cvars.h"
#include "d_main.h"
#include "d_player.h"
#include "doomstat.h"
#include "g_levellocals.h"
#include "gametexture.h"
#include "hw_material.h"
#include "models.h"
#include "p_3dfloors.h"
#include "printf.h"
#include "r_data/simtexture.h"
#include "r_defs.h"
#include "r_sky.h"
#include "r_state.h"
#include "texturemanager.h"
#include "v_video.h"
#include "vm.h"

#include <algorithm>
#include <array>
#include <deque>
#include <utility>
#include <vector>

CUSTOM_CVAR(Int, nr_prefetch, 0, 0)
{
	if (self < 0)
	{
		self = 0;
		return;
	}
	const bool wasEnabled = TexEvict::g_prefetchEnabled;
	const bool nowEnabled = (self > 0);
	TexEvict::g_prefetchEnabled = nowEnabled;
	if (wasEnabled && !nowEnabled)
	{
		TexEvict::DoorPrefetchClear();
	}
}

CVAR(Int, nr_prefetch_doors, 2, 0)

namespace TexEvict
{
	namespace
	{
		constexpr int PREFETCH_BFS_RINGS = 2;
		constexpr uint32_t BFS_CADENCE_FRAMES = 10;
		constexpr int MAX_DEFERRED_MODELS_PER_FRAME = 2;

		FLevelLocals* s_lastLevel = nullptr;
		int s_lastSectorNum = -1;
		uint32_t s_frameCounter = 0;

		uint32_t s_visitGen = 0;
		std::vector<uint32_t> s_sectorVisited;
		std::vector<std::pair<sector_t*, int>> s_bfsQueue;

		// Door-graph prefetch state (active only when nr_prefetch > 0).
		struct PendingDeferredModel
		{
			int modelId = -1;
			bool hasSurfaceOverrides = false;
			std::array<FTextureID, MD3_MAX_SURFACES> surfaceSkins{};
		};

		bool s_doorGraphActive = false;
		FLevelLocals* s_doorLevel = nullptr;
		uint32_t s_doorRescanGen = 0;
		uint64_t s_doorPrefetchBytesSinceLog = 0;

		uint32_t s_stageGen = 0;
		std::vector<uint32_t> s_stageSeen;
		std::vector<int> s_stagedTex;

		uint32_t s_stageModelGen = 0;
		std::vector<uint32_t> s_stageModelSeen;
		std::vector<PendingDeferredModel> s_stagedModels;
		std::deque<PendingDeferredModel> s_pendingModels;

		// Currently pinned texture indices owned by door-graph prefetch.
		std::vector<int> s_doorPinned;
		std::vector<uint8_t> s_doorPinnedMask;

		TArray<FTextureID> s_skinScratch;

		bool IsAdjacentSector(const sector_t* curSec, const FLevelLocals* level, int prevSecNum)
		{
			if (!curSec || !level || prevSecNum < 0 || prevSecNum >= static_cast<int>(level->sectors.Size()))
				return false;
			const sector_t* prevSec = &level->sectors[prevSecNum];
			for (const line_t* ln : curSec->Lines)
			{
				if (!ln) continue;
				if (ln->frontsector == prevSec || ln->backsector == prevSec) return true;
			}
			return false;
		}

		FGameTexture* ResolvePrefetchableTexture(FTextureID rawId)
		{
			if (!rawId.isValid() || rawId == skyflatnum) return nullptr;
			FGameTexture* gtex = TexMan.GetGameTexture(rawId, true);
			if (!gtex || !gtex->isValid()) return nullptr;
			if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas()) return nullptr;
			if (gtex->GetUseType() == ETextureType::SWCanvas) return nullptr;
			FTexture* base = gtex->GetTexture();
			if (!base || base->GetImage() == nullptr) return nullptr;
			if (SimTextures::Enabled && SimTextures::ForTexture(base) != nullptr) return nullptr;
			return gtex;
		}

		void CollectTexture(FTextureID rawId)
		{
			FGameTexture* gtex = ResolvePrefetchableTexture(rawId);
			if (!gtex) return;
			EnqueuePrefetch(gtex->GetID());
		}

		void CollectSectorTextures(const sector_t* sec)
		{
			if (!sec) return;
			CollectTexture(sec->GetTexture(sector_t::floor));
			CollectTexture(sec->GetTexture(sector_t::ceiling));

			for (const line_t* ln : sec->Lines)
			{
				if (!ln) continue;
				for (int s = 0; s < 2; ++s)
				{
					const side_t* sd = ln->sidedef[s];
					if (!sd) continue;
					CollectTexture(sd->GetTexture(side_t::top));
					CollectTexture(sd->GetTexture(side_t::mid));
					CollectTexture(sd->GetTexture(side_t::bottom));
				}
			}
		}

		void RunSectorBFS(FLevelLocals* level, sector_t* startSec)
		{
			if (!level || !startSec) return;
			const size_t numSec = level->sectors.Size();
			if (numSec == 0) return;

			if (s_sectorVisited.size() != numSec)
			{
				s_sectorVisited.assign(numSec, 0);
				s_visitGen = 0;
			}
			++s_visitGen;
			if (s_visitGen == 0)
			{
				std::fill(s_sectorVisited.begin(), s_sectorVisited.end(), 0);
				s_visitGen = 1;
			}

			s_bfsQueue.clear();
			const int startIdx = startSec->Index();
			if (startIdx < 0 || static_cast<size_t>(startIdx) >= numSec) return;

			s_sectorVisited[startIdx] = s_visitGen;
			s_bfsQueue.push_back({ startSec, 0 });

			size_t head = 0;
			while (head < s_bfsQueue.size())
			{
				sector_t* sec = s_bfsQueue[head].first;
				const int depth = s_bfsQueue[head].second;
				++head;

				CollectSectorTextures(sec);

				if (depth >= PREFETCH_BFS_RINGS) continue;

				for (const line_t* ln : sec->Lines)
				{
					if (!ln) continue;
					sector_t* nb = (ln->frontsector == sec) ? ln->backsector : ln->frontsector;
					if (!nb || nb->Level != level) continue;
					const int nbIdx = nb->Index();
					if (nbIdx < 0 || static_cast<size_t>(nbIdx) >= numSec) continue;
					if (s_sectorVisited[nbIdx] == s_visitGen) continue;
					s_sectorVisited[nbIdx] = s_visitGen;
					s_bfsQueue.push_back({ nb, depth + 1 });
				}
			}
		}

		// ---- Door-graph prefetch helpers (active only when nr_prefetch > 0) ----

		int StageTexture(FTextureID rawId)
		{
			FGameTexture* gtex = ResolvePrefetchableTexture(rawId);
			if (!gtex) return 0;
			const int idx = gtex->GetID().GetIndex();
			const int n = TexMan.NumTextures();
			if (idx <= 0 || idx >= n) return 0;

			if (static_cast<int>(s_stageSeen.size()) < n)
				s_stageSeen.resize(static_cast<size_t>(n), 0);

			if (s_stageSeen[idx] == s_stageGen) return 0;
			s_stageSeen[idx] = s_stageGen;
			s_stagedTex.push_back(idx);
			return 1;
		}

		void StageDeferredModel(int modelId, const FTextureID* surfPtr)
		{
			if (modelId < 0 || modelId >= Models.SSize()) return;
			const size_t n = static_cast<size_t>(Models.Size());
			if (s_stageModelSeen.size() < n)
				s_stageModelSeen.resize(n, 0);
			if (s_stageModelSeen[modelId] == s_stageModelGen) return;
			s_stageModelSeen[modelId] = s_stageModelGen;

			PendingDeferredModel entry{};
			entry.modelId = modelId;
			if (surfPtr != nullptr)
			{
				entry.hasSurfaceOverrides = true;
				for (int s = 0; s < MD3_MAX_SURFACES; ++s)
					entry.surfaceSkins[s] = surfPtr[s];
			}
			else
			{
				entry.hasSurfaceOverrides = false;
				for (int s = 0; s < MD3_MAX_SURFACES; ++s)
					entry.surfaceSkins[s].SetNull();
			}
			s_stagedModels.push_back(entry);
		}

		int StageActorTextures(AActor* actor)
		{
			if (!actor) return 0;
			int added = 0;

			if (actor->picnum.isValid())
			{
				added += StageTexture(actor->picnum);
				return added;
			}

			FSpriteModelFrame* smf = FindModelFrame(actor, actor->sprite, actor->frame, !!(actor->flags & MF_DROPPED));
			if (smf != nullptr)
			{
				const bool isDecoupled = !!(actor->flags9 & MF9_DECOUPLEDANIMATIONS);
				DActorModelData* data = actor->modelData.ForceGet();
				int modelsAmount = smf->modelsAmount;
				if (data != nullptr && data->models.SSize() > modelsAmount)
					modelsAmount = data->models.SSize();

				for (int i = 0; i < modelsAmount; ++i)
				{
					int modelId = -1;
					if (data != nullptr && data->models.SSize() > i && data->models[i].modelID >= 0)
					{
						modelId = data->models[i].modelID;
					}
					else if (data != nullptr && data->models.SSize() > i && data->models[i].modelID == -2)
					{
						continue;
					}
					else if (i < smf->modelsAmount)
					{
						modelId = smf->modelIDs[i];
					}

					if (!isDecoupled)
					{
						int modelframe = -1;
						if (data != nullptr && data->modelFrameGenerators.SSize() > i &&
							data->modelFrameGenerators[i] >= 0 &&
							data->modelFrameGenerators[i] < smf->modelsAmount &&
							smf->modelframes[data->modelFrameGenerators[i]] >= 0)
						{
							modelframe = smf->modelframes[data->modelFrameGenerators[i]];
						}
						else if (i < smf->modelsAmount)
						{
							modelframe = smf->modelframes[i];
						}
						if (modelframe < 0) continue;
					}

					FTextureID skinId;
					skinId.SetNull();
					if (data != nullptr && data->skinIDs.SSize() > i && data->skinIDs[i].isValid())
					{
						skinId = data->skinIDs[i];
					}
					else if (i < smf->modelsAmount)
					{
						skinId = smf->skinIDs[i];
					}

					if (skinId.isValid())
					{
						added += StageTexture(skinId);
						continue;
					}

					if (modelId < 0 || modelId >= Models.SSize()) continue;
					FModel* mdl = Models[modelId];
					if (!mdl) continue;

					std::array<FTextureID, MD3_MAX_SURFACES> surfBuf{};
					const FTextureID* surfPtr = nullptr;

					if (data != nullptr && data->models.SSize() > i && data->models[i].surfaceSkinIDs.SSize() > 0)
					{
						const unsigned sz1 = smf->surfaceskinIDs.Size();
						const unsigned sz2 = data->models[i].surfaceSkinIDs.Size();
						const unsigned start = static_cast<unsigned>(i) * MD3_MAX_SURFACES;
						for (unsigned s = 0; s < MD3_MAX_SURFACES; ++s)
						{
							if (s < sz2 && data->models[i].surfaceSkinIDs[s].isValid())
								surfBuf[s] = data->models[i].surfaceSkinIDs[s];
							else if ((s + start) < sz1)
								surfBuf[s] = smf->surfaceskinIDs[s + start];
							else
								surfBuf[s].SetNull();
						}
						surfPtr = surfBuf.data();
					}
					else if ((i * MD3_MAX_SURFACES) < smf->surfaceskinIDs.SSize())
					{
						surfPtr = &smf->surfaceskinIDs[i * MD3_MAX_SURFACES];
					}

					if (mdl->NeedsDeferredLoad())
					{
						// Stage any explicit surface overrides now and pace PK3 decompression in RunProximityPrefetch().
						if (surfPtr != nullptr)
						{
							for (int s = 0; s < MD3_MAX_SURFACES; ++s)
							{
								if (surfPtr[s].isValid())
									added += StageTexture(surfPtr[s]);
							}
						}
						StageDeferredModel(modelId, surfPtr);
					}
					else
					{
						s_skinScratch.Clear();
						mdl->CollectSkins(s_skinScratch, surfPtr);
						for (unsigned k = 0; k < s_skinScratch.Size(); ++k)
						{
							added += StageTexture(s_skinScratch[k]);
						}
					}
				}
				return added;
			}

			// Non-model sprite actor.
			const unsigned spr = static_cast<unsigned>(actor->sprite);
			if (spr < sprites.Size() && actor->frame < sprites[spr].numframes)
			{
				const spriteframe_t& sf = SpriteFrames[sprites[spr].spriteframes + actor->frame];
				for (int k = 0; k < 16; ++k)
				{
					if (sf.Texture[k].isValid())
						added += StageTexture(sf.Texture[k]);
				}
			}
			return added;
		}

		void PinDoorTextureNow(int idx)
		{
			const int n = TexMan.NumTextures();
			if (idx <= 0 || idx >= n) return;
			if (static_cast<int>(s_doorPinnedMask.size()) < n)
				s_doorPinnedMask.resize(static_cast<size_t>(n), 0);
			if (s_doorPinnedMask[idx] == 0)
			{
				s_doorPinnedMask[idx] = 1;
				s_doorPinned.push_back(idx);
			}
			if (g_enabled)
			{
				Pin(FSetTextureID(idx), true);
			}
		}

		void ReapplyDoorPins()
		{
			if (!g_enabled) return;
			for (int idx : s_doorPinned)
			{
				Pin(FSetTextureID(idx), true);
			}
			s_doorRescanGen = RescanGeneration();
		}

		void PumpDeferredModels()
		{
			int unpacked = 0;
			while (unpacked < MAX_DEFERRED_MODELS_PER_FRAME && !s_pendingModels.empty())
			{
				PendingDeferredModel entry = s_pendingModels.front();
				s_pendingModels.pop_front();
				if (entry.modelId < 0 || entry.modelId >= Models.SSize()) continue;
				FModel* mdl = Models[entry.modelId];
				if (!mdl) continue;

				const bool wasDeferred = mdl->NeedsDeferredLoad();
				s_skinScratch.Clear();
				mdl->CollectSkins(s_skinScratch, entry.hasSurfaceOverrides ? entry.surfaceSkins.data() : nullptr);
				if (wasDeferred) ++unpacked;

				for (unsigned k = 0; k < s_skinScratch.Size(); ++k)
				{
					FGameTexture* gtex = ResolvePrefetchableTexture(s_skinScratch[k]);
					if (!gtex) continue;
					const FTextureID tid = gtex->GetID();
					PinDoorTextureNow(tid.GetIndex());
					EnqueuePrefetch(tid);
				}
			}
		}

		void DrainPrefetchQueue(uint64_t uploadBudget, uint64_t residentBudget, bool trackDoorBytes)
		{
			uint64_t fallbackBytesThisFrame = 0;
			FTextureID nextId;
			while ((g_enabled
					? (PrefetchBytesThisFrame() < uploadBudget && TotalResidentBytes() < residentBudget)
					: (fallbackBytesThisFrame < uploadBudget))
				&& PopPrefetch(nextId))
			{
				if (g_enabled ? IsResident(nextId) : HasHardwareTexture(nextId)) continue;

				FGameTexture* gtex = TexMan.GetGameTexture(nextId, false);
				if (!gtex || !gtex->isValid()) continue;
				if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas()) continue;
				if (gtex->GetUseType() == ETextureType::SWCanvas) continue;
				FTexture* base = gtex->GetTexture();
				if (!base || base->GetImage() == nullptr) continue;
				if (SimTextures::Enabled && SimTextures::ForTexture(base) != nullptr) continue;

				int scaleflags = 0;
				if (shouldUpscale(gtex, UF_Texture)) scaleflags |= CTF_Upscale;

				FMaterial* mat = FMaterial::ValidateTexture(gtex, scaleflags, true);
				if (!mat) continue;

				if (g_enabled)
				{
					const uint64_t before = PrefetchBytesThisFrame();
					Touch(gtex);
					BeginPrefetchUpload();
					screen->PrecacheMaterial(mat, 0);
					EndPrefetchUpload();
					const uint64_t after = PrefetchBytesThisFrame();
					if (trackDoorBytes && after > before)
						s_doorPrefetchBytesSinceLog += (after - before);
					if (PrefetchBytesThisFrame() >= uploadBudget || TotalResidentBytes() >= residentBudget)
						break;
				}
				else
				{
					screen->PrecacheMaterial(mat, 0);
					const uint64_t est = EstimateUploadBytes(base->GetWidth(), base->GetHeight(), false);
					fallbackBytesThisFrame += est;
					if (trackDoorBytes)
						s_doorPrefetchBytesSinceLog += est;
					if (fallbackBytesThisFrame >= uploadBudget)
						break;
				}
			}
		}
	} // anonymous namespace

	void DoorPrefetchBegin()
	{
		if (!g_prefetchEnabled) return;
		s_stagedTex.clear();
		s_stagedModels.clear();
		++s_stageGen;
		if (s_stageGen == 0)
		{
			std::fill(s_stageSeen.begin(), s_stageSeen.end(), 0);
			s_stageGen = 1;
		}
		++s_stageModelGen;
		if (s_stageModelGen == 0)
		{
			std::fill(s_stageModelSeen.begin(), s_stageModelSeen.end(), 0);
			s_stageModelGen = 1;
		}
	}

	int DoorPrefetchSector(FLevelLocals* level, int secIndex)
	{
		if (!g_prefetchEnabled || !level) return 0;
		if (secIndex < 0 || secIndex >= static_cast<int>(level->sectors.Size())) return 0;

		const sector_t* sec = &level->sectors[secIndex];
		int added = 0;

		added += StageTexture(sec->GetTexture(sector_t::floor));
		added += StageTexture(sec->GetTexture(sector_t::ceiling));

		for (const line_t* ln : sec->Lines)
		{
			if (!ln) continue;
			for (int s = 0; s < 2; ++s)
			{
				const side_t* sd = ln->sidedef[s];
				if (!sd) continue;
				added += StageTexture(sd->GetTexture(side_t::top));
				added += StageTexture(sd->GetTexture(side_t::mid));
				added += StageTexture(sd->GetTexture(side_t::bottom));
			}
		}

		// 3D floor planes and sides, if any.
		if (sec->e != nullptr)
		{
			for (unsigned i = 0; i < sec->e->XFloor.ffloors.Size(); ++i)
			{
				const F3DFloor* ff = sec->e->XFloor.ffloors[i];
				if (!ff) continue;
				if (ff->top.texture != nullptr) added += StageTexture(*ff->top.texture);
				if (ff->bottom.texture != nullptr) added += StageTexture(*ff->bottom.texture);
				if (ff->master != nullptr && ff->master->sidedef[0] != nullptr)
					added += StageTexture(ff->master->sidedef[0]->GetTexture(side_t::mid));
			}
		}

		// Room shells (StaticArchitecture), props, cabinets, growth, and monsters linked into this sector.
		for (AActor* mo = sec->thinglist; mo != nullptr; mo = mo->snext)
		{
			added += StageActorTextures(mo);
		}

		return added;
	}

	int DoorPrefetchActor(AActor* actor)
	{
		if (!g_prefetchEnabled || !actor) return 0;
		return StageActorTextures(actor);
	}

	int DoorPrefetchCommit(FLevelLocals* level, int playerRoom, int roomCount, bool logDebug)
	{
		if (!g_prefetchEnabled) return 0;

		if (level != s_doorLevel)
		{
			DoorPrefetchClear();
			s_doorLevel = level;
		}

		const int n = TexMan.NumTextures();
		if (static_cast<int>(s_doorPinnedMask.size()) < n)
			s_doorPinnedMask.resize(static_cast<size_t>(n), 0);

		// Unpin textures that left the N-door neighborhood.
		for (int oldIdx : s_doorPinned)
		{
			const bool stillWanted = (oldIdx > 0 && oldIdx < static_cast<int>(s_stageSeen.size()) && s_stageSeen[oldIdx] == s_stageGen);
			if (!stillWanted)
			{
				if (oldIdx >= 0 && oldIdx < static_cast<int>(s_doorPinnedMask.size()))
					s_doorPinnedMask[oldIdx] = 0;
				if (g_enabled)
					Pin(FSetTextureID(oldIdx), false);
			}
		}

		// Rebuild active pin list and pin all staged textures.
		s_doorPinned.clear();
		s_doorPinned.reserve(s_stagedTex.size());
		for (int idx : s_stagedTex)
		{
			if (idx <= 0 || idx >= n) continue;
			s_doorPinnedMask[idx] = 1;
			s_doorPinned.push_back(idx);
			if (g_enabled)
				Pin(FSetTextureID(idx), true);
		}
		s_doorRescanGen = RescanGeneration();

		// Replace pending deferred models and FIFO upload queue in BFS distance order (room 0 -> 1 -> N).
		s_pendingModels.clear();
		for (const PendingDeferredModel& pm : s_stagedModels)
		{
			s_pendingModels.push_back(pm);
		}

		ClearPrefetchQueue();
		for (int idx : s_stagedTex)
		{
			EnqueuePrefetch(FSetTextureID(idx));
		}

		s_doorGraphActive = true;

		if (logDebug && g_debug)
		{
			Printf(static_cast<PrintFlag>(PRINT_LOG | PRINT_NONOTIFY),
				"NR_PREFETCH room=%d rooms=%d tex=%llu bytes=%llu\n",
				playerRoom,
				roomCount,
				static_cast<unsigned long long>(s_doorPinned.size()),
				static_cast<unsigned long long>(s_doorPrefetchBytesSinceLog));
			s_doorPrefetchBytesSinceLog = 0;
		}

		return static_cast<int>(s_stagedTex.size());
	}

	void DoorPrefetchClear()
	{
		if (g_enabled)
		{
			for (int idx : s_doorPinned)
			{
				Pin(FSetTextureID(idx), false);
			}
		}
		s_doorPinned.clear();
		std::fill(s_doorPinnedMask.begin(), s_doorPinnedMask.end(), 0);
		s_stagedTex.clear();
		s_stagedModels.clear();
		s_pendingModels.clear();
		ClearPrefetchQueue();
		s_doorGraphActive = false;
		s_doorLevel = nullptr;
		s_doorPrefetchBytesSinceLog = 0;
	}

	void RunProximityPrefetch()
	{
		if (!g_enabled && !g_prefetchEnabled) return;
		if (gamestate != GS_LEVEL || gametic == 0 || !screen || !V_IsHardwareRenderer())
			return;

		const uint64_t uploadBudget = UploadBudgetBytes();
		const uint64_t residentBudget = BudgetBytes();
		if (uploadBudget == 0) return;
		if (g_enabled && residentBudget == 0) return;

		AActor* cam = players[consoleplayer].camera;
		if (!cam || !cam->Sector || !cam->Sector->Level) return;

		sector_t* curSec = cam->Sector;
		FLevelLocals* level = curSec->Level;

		// Door-graph prefetch path (nr_prefetch > 0).
		if (g_prefetchEnabled && s_doorGraphActive)
		{
			if (level != s_doorLevel)
			{
				DoorPrefetchClear();
			}
			else
			{
				if (g_enabled && s_doorRescanGen != RescanGeneration())
				{
					ReapplyDoorPins();
				}
				PumpDeferredModels();
				DrainPrefetchQueue(uploadBudget, residentBudget, true);
				return;
			}
		}

		// Legacy C4b proximity sector BFS (unchanged behavior when nr_prefetch == 0).
		if (!g_enabled) return;

		const int curSecNum = curSec->Index();

		bool runBfs = false;
		if (level != s_lastLevel)
		{
			ClearPrefetchQueue();
			s_lastLevel = level;
			s_lastSectorNum = curSecNum;
			runBfs = true;
		}
		else if (curSecNum != s_lastSectorNum)
		{
			if (!IsAdjacentSector(curSec, level, s_lastSectorNum))
			{
				// Teleport detected: flush stale queue and immediately warm destination ring.
				ClearPrefetchQueue();
			}
			s_lastSectorNum = curSecNum;
			runBfs = true;
		}
		else if ((s_frameCounter % BFS_CADENCE_FRAMES) == 0)
		{
			runBfs = true;
		}
		++s_frameCounter;

		if (runBfs)
		{
			RunSectorBFS(level, curSec);
		}

		// Drain FIFO prefetch queue up to nr_tex_upload_mb without exceeding nr_tex_budget_mb.
		DrainPrefetchQueue(uploadBudget, residentBudget, false);
	}
} // namespace TexEvict

// ---- ZScript natives on LevelLocals (nr_prefetch) ----

static void NRPrefetchBeginNative(FLevelLocals*)
{
	TexEvict::DoorPrefetchBegin();
}

DEFINE_ACTION_FUNCTION_NATIVE(FLevelLocals, NRPrefetchBegin, NRPrefetchBeginNative)
{
	PARAM_SELF_STRUCT_PROLOGUE(FLevelLocals);
	NRPrefetchBeginNative(self);
	return 0;
}

static int NRPrefetchSectorNative(FLevelLocals* self, int secIndex)
{
	return TexEvict::DoorPrefetchSector(self, secIndex);
}

DEFINE_ACTION_FUNCTION_NATIVE(FLevelLocals, NRPrefetchSector, NRPrefetchSectorNative)
{
	PARAM_SELF_STRUCT_PROLOGUE(FLevelLocals);
	PARAM_INT(secIndex);
	ACTION_RETURN_INT(NRPrefetchSectorNative(self, secIndex));
}

static int NRPrefetchModelNative(FLevelLocals*, AActor* mo)
{
	return TexEvict::DoorPrefetchActor(mo);
}

DEFINE_ACTION_FUNCTION_NATIVE(FLevelLocals, NRPrefetchModel, NRPrefetchModelNative)
{
	PARAM_SELF_STRUCT_PROLOGUE(FLevelLocals);
	PARAM_OBJECT(mo, AActor);
	ACTION_RETURN_INT(NRPrefetchModelNative(self, mo));
}

static int NRPrefetchCommitNative(FLevelLocals* self, int playerRoom, int roomCount, int logDebug)
{
	return TexEvict::DoorPrefetchCommit(self, playerRoom, roomCount, logDebug != 0);
}

DEFINE_ACTION_FUNCTION_NATIVE(FLevelLocals, NRPrefetchCommit, NRPrefetchCommitNative)
{
	PARAM_SELF_STRUCT_PROLOGUE(FLevelLocals);
	PARAM_INT(playerRoom);
	PARAM_INT(roomCount);
	PARAM_INT(logDebug);
	ACTION_RETURN_INT(NRPrefetchCommitNative(self, playerRoom, roomCount, logDebug));
}

static void NRPrefetchClearNative(FLevelLocals*)
{
	TexEvict::DoorPrefetchClear();
}

DEFINE_ACTION_FUNCTION_NATIVE(FLevelLocals, NRPrefetchClear, NRPrefetchClearNative)
{
	PARAM_SELF_STRUCT_PROLOGUE(FLevelLocals);
	NRPrefetchClearNative(self);
	return 0;
}
