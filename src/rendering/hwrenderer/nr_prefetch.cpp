// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_texevict.h"

#include "actor.h"
#include "d_main.h"
#include "d_player.h"
#include "doomstat.h"
#include "g_levellocals.h"
#include "gametexture.h"
#include "hw_material.h"
#include "r_data/simtexture.h"
#include "r_defs.h"
#include "r_sky.h"
#include "texturemanager.h"
#include "v_video.h"

#include <utility>
#include <vector>

namespace TexEvict
{
	namespace
	{
		constexpr int PREFETCH_BFS_RINGS = 2;
		constexpr uint32_t BFS_CADENCE_FRAMES = 10;

		FLevelLocals* s_lastLevel = nullptr;
		int s_lastSectorNum = -1;
		uint32_t s_frameCounter = 0;

		uint32_t s_visitGen = 0;
		std::vector<uint32_t> s_sectorVisited;
		std::vector<std::pair<sector_t*, int>> s_bfsQueue;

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

		void CollectTexture(FTextureID rawId)
		{
			if (!rawId.isValid() || rawId == skyflatnum) return;
			FGameTexture* gtex = TexMan.GetGameTexture(rawId, true);
			if (!gtex || !gtex->isValid()) return;
			if (gtex->isHardwareCanvas() || gtex->isSoftwareCanvas()) return;
			if (gtex->GetUseType() == ETextureType::SWCanvas) return;
			FTexture* base = gtex->GetTexture();
			if (!base || base->GetImage() == nullptr) return;
			if (SimTextures::Enabled && SimTextures::ForTexture(base) != nullptr) return;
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
	} // anonymous namespace

	void RunProximityPrefetch()
	{
		if (!g_enabled) return;
		if (gamestate != GS_LEVEL || gametic == 0 || !screen || !V_IsHardwareRenderer())
			return;

		const uint64_t uploadBudget = UploadBudgetBytes();
		const uint64_t residentBudget = BudgetBytes();
		if (uploadBudget == 0 || residentBudget == 0) return;

		AActor* cam = players[consoleplayer].camera;
		if (!cam || !cam->Sector || !cam->Sector->Level) return;

		sector_t* curSec = cam->Sector;
		FLevelLocals* level = curSec->Level;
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
		FTextureID nextId;
		while (PrefetchBytesThisFrame() < uploadBudget && TotalResidentBytes() < residentBudget && PopPrefetch(nextId))
		{
			if (IsResident(nextId)) continue;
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

			Touch(gtex);
			BeginPrefetchUpload();
			screen->PrecacheMaterial(mat, 0);
			EndPrefetchUpload();
		}
	}
} // namespace TexEvict
