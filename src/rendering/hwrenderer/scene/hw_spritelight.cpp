/*
** hw_spritelight.cpp
**
** Light level / fog management / dynamic lights
**
**---------------------------------------------------------------------------
**
** Copyright 2002-2016 Christoph Oelckers
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include "c_dispatch.h"
#include "a_dynlight.h"
#include "p_local.h"
#include "p_effect.h"
#include "g_level.h"
#include "g_levellocals.h"
#include "actorinlines.h"
#include "hw_dynlightdata.h"
#include "hw_shadowmap.h"
#include "hw_cvars.h"
#include "hw_lighting.h"
#include "hwrenderer/scene/hw_drawinfo.h"
#include "hwrenderer/scene/hw_drawstructs.h"
#include "models.h"
#include <cmath>	// needed for std::floor on mac

template<class T>
T smoothstep(const T edge0, const T edge1, const T x)
{
	auto t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
	return t * t * (3.0 - 2.0 * t);
}

LightProbe* FindLightProbe(FLevelLocals* level, float x, float y, float z)
{
	LightProbe* foundprobe = nullptr;
	if (level->LightProbes.Size() > 0)
	{
#if 1
		double rcpCellSize = 1.0 / level->LPCellSize;
		int gridCenterX = (int)std::floor(x * rcpCellSize) - level->LPMinX;
		int gridCenterY = (int)std::floor(y * rcpCellSize) - level->LPMinY;
		int gridWidth = level->LPWidth;
		int gridHeight = level->LPHeight;
		float lastdist = 0.0f;
		for (int gridY = gridCenterY - 1; gridY <= gridCenterY + 1; gridY++)
		{
			for (int gridX = gridCenterX - 1; gridX <= gridCenterX + 1; gridX++)
			{
				if (gridX >= 0 && gridY >= 0 && gridX < gridWidth && gridY < gridHeight)
				{
					const LightProbeCell& cell = level->LPCells[gridX + (size_t)gridY * gridWidth];
					for (int i = 0; i < cell.NumProbes; i++)
					{
						LightProbe* probe = cell.FirstProbe + i;
						float dx = probe->X - x;
						float dy = probe->Y - y;
						float dz = probe->Z - z;
						float dist = dx * dx + dy * dy + dz * dz;
						if (!foundprobe || dist < lastdist)
						{
							foundprobe = probe;
							lastdist = dist;
						}
					}
				}
			}
		}
#else
		float lastdist = 0.0f;
		for (unsigned int i = 0; i < level->LightProbes.Size(); i++)
		{
			LightProbe *probe = &level->LightProbes[i];
			float dx = probe->X - x;
			float dy = probe->Y - y;
			float dz = probe->Z - z;
			float dist = dx * dx + dy * dy + dz * dz;
			if (i == 0 || dist < lastdist)
			{
				foundprobe = probe;
				lastdist = dist;
			}
		}
#endif
	}
	return foundprobe;
}

//==========================================================================
//
// Sets a single light value from all dynamic lights affecting the specified location
//
//==========================================================================

void HWDrawInfo::GetDynSpriteLight(AActor *self, float x, float y, float z, FSection *sec, int portalgroup, float *out)
{
	FDynamicLight *light;
	float frac, lr, lg, lb;
	float radius;

	out[0] = out[1] = out[2] = 0.f;

	LightProbe* probe = FindLightProbe(Level, x, y, z);
	if (probe)
	{
		out[0] = probe->Red;
		out[1] = probe->Green;
		out[2] = probe->Blue;
	}

	// Go through both light lists
	if (Level->lightlists.flat_dlist.SSize() > sec->Index())
	{
		TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Iterator it(Level->lightlists.flat_dlist[sec->Index()]);
		TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Pair *pair;
		while (it.NextPair(pair))
		{
			auto node = pair->Value.get();
			if (!node) continue;

			light=node->lightsource;
			if (light->ShouldLightActor(self))
			{
				float dist;
				FVector3 L;

				// This is a performance critical section of code where we cannot afford to let the compiler decide whether to inline the function or not.
				// This will do the calculations explicitly rather than calling one of AActor's utility functions.
				if (Level->Displacements.size > 0)
				{
					int fromgroup = light->Sector->PortalGroup;
					int togroup = portalgroup;
					if (fromgroup == togroup || fromgroup == 0 || togroup == 0) goto direct;

					DVector2 offset = Level->Displacements.getOffset(fromgroup, togroup);
					L = FVector3(x - (float)(light->X() + offset.X), y - (float)(light->Y() + offset.Y), z - (float)light->Z());
				}
				else
				{
				direct:
					L = FVector3(x - (float)light->X(), y - (float)light->Y(), z - (float)light->Z());
				}

				dist = (float)L.LengthSquared();
				radius = light->GetRadius() * NR_GetLightRadiusScale(light);

				if (dist < radius * radius)
				{
					dist = sqrtf(dist);	// only calculate the square root if we really need it.

					frac = 1.0f - (dist / radius);

					if (light->IsSpot())
					{
						L *= -1.0f / dist;
						DAngle negPitch = -light->Pitch;
						DAngle Angle = light->Yaw;
						double xyLen = negPitch.Cos();
						double spotDirX = -Angle.Cos() * xyLen;
						double spotDirY = -Angle.Sin() * xyLen;
						double spotDirZ = -negPitch.Sin();
						double cosDir = L.X * spotDirX + L.Y * spotDirY + L.Z * spotDirZ;
						frac *= (float)smoothstep(light->pSpotOuterAngle->Cos(), light->pSpotInnerAngle->Cos(), cosDir);
					}

					if (frac > 0 && ((!light->shadowmapped && !(gl_light_shadowmap_actors && !light->DontShadowmap())) || (light->GetRadius() > 0 && screen->mShadowMap.ShadowTest(light->Pos, { x, y, z }))))
					{
						lr = light->GetRed() / 255.0f;
						lg = light->GetGreen() / 255.0f;
						lb = light->GetBlue() / 255.0f;

						if (light->target && (light->target->renderflags2 & RF2_LIGHTMULTALPHA))
						{
							float alpha = (float)light->target->Alpha;
							lr *= alpha;
							lg *= alpha;
							lb *= alpha;
						}

						// Get GLDEFS intensity and Null Run Carbon world/lamp light scale
						const float nrScale = NR_GetLightColorScale(light);
						lr *= light->GetLightDefIntensity() * nrScale;
						lg *= light->GetLightDefIntensity() * nrScale;
						lb *= light->GetLightDefIntensity() * nrScale;

						if (light->IsSubtractive())
						{
							float bright = (float)FVector3(lr, lg, lb).Length();
							FVector3 lightColor(lr, lg, lb);
							lr = (bright - lr) * -1;
							lg = (bright - lg) * -1;
							lb = (bright - lb) * -1;
						}

						out[0] += lr * frac;
						out[1] += lg * frac;
						out[2] += lb * frac;
					}
				}
			}
		}
	}
}

void HWDrawInfo::GetDynSpriteLight(AActor *thing, particle_t *particle, float *out)
{
	if (thing && !(thing->renderflags2 & RF2_NODYNAMICLIGHTING))
	{
		GetDynSpriteLight(thing, (float)thing->X(), (float)thing->Y(), (float)thing->Center(), thing->section, thing->Sector->PortalGroup, out);
	}
	else if (particle && !(particle->flags & SPF_NODYNAMICLIGHTING))
	{
		GetDynSpriteLight(NULL, (float)particle->Pos.X, (float)particle->Pos.Y, (float)particle->Pos.Z, particle->subsector->section, particle->subsector->sector->PortalGroup, out);
	}
}

// static so that we build up a reserve (memory allocations stop)
// For multithread processing each worker thread needs its own copy, though.
static thread_local TArray<FDynamicLight*> addedLightsArray;

void hw_GetDynModelLight(AActor *self, FDynLightData &modellightdata, const DVector3 *samplePos, float sampleRadius, const FWeaponOwnLightRigid *ownLightRigid)
{
	modellightdata.Clear();

	if (self)
	{
		auto &addedLights = addedLightsArray;	// avoid going through the thread local storage for each use.

		addedLights.Clear();

		float x = float(samplePos ? samplePos->X : self->X());
		float y = float(samplePos ? samplePos->Y : self->Y());
		float z = float(samplePos ? samplePos->Z : self->Center());
		float actorradius = samplePos ? sampleRadius : float(self->RenderRadius());
		float radiusSquared = actorradius * actorradius;
		dl_validcount++;

		BSPWalkCircle(self->Level, x, y, radiusSquared, [&](subsector_t *subsector) // Iterate through all subsectors potentially touched by actor
		{
			auto section = subsector->section;
			if (section->validcount == dl_validcount) return;	// already done from a previous subsector.
			section->validcount = dl_validcount;

			if (self->Level->lightlists.flat_dlist.SSize() > subsector->section->Index())
			{
				TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Iterator it(self->Level->lightlists.flat_dlist[subsector->section->Index()]);
				TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Pair *pair;
				while (it.NextPair(pair))
				{ // check all lights touching a subsector
					auto node = pair->Value.get();
					if (!node) continue;
					FDynamicLight *light = node->lightsource;
					// DONTLIGHTSELF protects the world body, not its held weapon.
					if (light->ShouldLightActor(self) || (samplePos && light->target == self && light->visibletoplayer && light->IsActive() && !((*light->pLightFlags) & LF_DONTLIGHTACTORS)))
					{
						int group = subsector->sector->PortalGroup;
						DVector3 pos = light->PosRelative(group);
						const DVector3 *overridePos = nullptr;
						const DAngle *overrideYaw = nullptr;
						const DAngle *overridePitch = nullptr;
						DAngle rigidPitch = nullAngle;
						if (ownLightRigid && light->target == self)
						{
							const double s = ownLightRigid->Yaw.Sin();
							const double c = ownLightRigid->Yaw.Cos();
							pos = DVector3(
								ownLightRigid->CameraPos.X + light->m_off.X * c + light->m_off.Y * s,
								ownLightRigid->CameraPos.Y + light->m_off.X * s - light->m_off.Y * c,
								ownLightRigid->CameraPos.Z + (light->Pos.Z - ownLightRigid->EyeZ));
							overridePos = &pos;
							if (light->IsSpot())
							{
								overrideYaw = &ownLightRigid->Yaw;
								rigidPitch = light->explicitpitch
									? light->Pitch + deltaangle(self->Angles.Pitch, ownLightRigid->Pitch)
									: ownLightRigid->Pitch;
								overridePitch = &rigidPitch;
							}
						}
						float radius = (float)(light->GetRadius() * NR_GetLightRadiusScale(light) + actorradius);
						double dx = pos.X - x;
						double dy = pos.Y - y;
						double dz = pos.Z - z;
						double distSquared = dx * dx + dy * dy + dz * dz;
						if (distSquared < radius * radius) // Light and actor touches
						{
							if (std::find(addedLights.begin(), addedLights.end(), light) == addedLights.end()) // Check if we already added this light from a different subsector
							{
								AddLightToList(modellightdata, group, light, true, overridePos, overrideYaw, overridePitch);
								addedLights.Push(light);
							}
						}
					}
				}
			}
		});
	}
}

//==========================================================================
//
// Null Run Carbon Lighting — Dynamic Light Classification & Rendered Sample
//
//==========================================================================

bool NR_IsPlayerOwnedLight(const FDynamicLight *light)
{
	if (!light) return false;
	// target is a GC-tracked TObjPtr, whose accessors are non-const
	AActor *t = const_cast<FDynamicLight *>(light)->target;
	if (!t) return false;
	if (t->player != nullptr) return true;
	AActor *m = t->master;
	if (m != nullptr && m->player != nullptr) return true;
	return false;
}

float NR_GetLightEffectiveScale(const FDynamicLight *light)
{
	if (!light) return 1.0f;
	const float sGlobal = NR_GetSmoothedLightScale(light->Level);
	float sSec = NR_GetSectorLightMul(light->Level, light->Sector);
	// Survey Station & Mandrel fallen work lamps pre-baked cave 0.35 in args[] with special2 == 350
	AActor *t = const_cast<FDynamicLight *>(light)->target;
	if (!light->owned && t && t->special2 == 350 && sSec < 0.99f)
	{
		sSec = clamp(sSec / 0.35f, 0.20f, 2.50f);
	}
	return clamp(sGlobal * sSec, 0.0f, 3.0f);
}

float NR_GetLightRadiusScale(const FDynamicLight *light)
{
	if (!light || light->IsSubtractive() || NR_IsPlayerOwnedLight(light))
		return 1.0f;
	const float s = NR_GetSmoothedLightScale(light->Level) * NR_GetSectorLightMul(light->Level, light->Sector);
	if (s >= 1.0f) return 1.0f;
	return 0.86f + 0.14f * clamp(s, 0.0f, 1.0f);
}

float NR_GetLightColorScale(const FDynamicLight *light)
{
	if (!light || light->IsSubtractive())
		return 1.0f;
	if (NR_IsPlayerOwnedLight(light))
		return clamp((float)nr_lamp_brightness, 0.25f, 2.00f);
	const float s = NR_GetLightEffectiveScale(light);
	if (s <= 0.0f) return 0.0f;
	// Compensate 2D pool radius tightening so integrated screen flux scales linearly with nr_light_scale
	return (s < 1.0f) ? std::pow(s, 0.82f) : s;
}

double NR_SampleRenderedLight(AActor *self, double x, double y, double z)
{
	if (!self || !self->Level) return 0.0;
	FLevelLocals *Level = self->Level;
	subsector_t *sub = Level->PointInRenderSubsector(DVector2(x, y));
	if (!sub || !sub->sector || !sub->section) return 0.0;
	sector_t *sector = sub->sector;
	FSection *sec = sub->section;
	const int portalgroup = sector->PortalGroup;

	// 1. Sector ambient matching gl_lightmode = 1 (R_ZDoomColormap) + low-scale floor
	const float sGlobal = NR_GetSmoothedLightScale(Level);
	const float L = clamp(float(sector->lightlevel) * sGlobal, 0.0f, 255.0f);
	const float cmap = clamp((2.0f - (L + 12.0f) / 128.0f) * 31.0f, 0.0f, 31.0f) / 32.0f;
	float secAmbient = 1.0f - cmap;
	if (sGlobal < 0.5f)
	{
		const float minVis = clamp((float)nr_min_visibility, 0.0f, 1.0f);
		const float floorScale = (minVis * 0.30f) + (1.0f - minVis * 0.30f) * clamp(sGlobal / 0.5f, 0.0f, 1.0f);
		secAmbient *= floorScale;
	}
	double totalLum = double(secAmbient) * 255.0;

	// 2. All active FDynamicLights touching this section (thinkers, GLDEFS, twins, A_AttachLight Survey Lamp)
	if (Level->lightlists.flat_dlist.SSize() > sec->Index())
	{
		TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Iterator it(Level->lightlists.flat_dlist[sec->Index()]);
		TMap<FDynamicLight *, std::unique_ptr<FLightNode>>::Pair *pair;
		while (it.NextPair(pair))
		{
			auto node = pair->Value.get();
			if (!node || !node->lightsource) continue;
			FDynamicLight *light = node->lightsource;
			if (!light->IsActive() || light->IsSubtractive() || light->target == self) continue;

			double lx = light->X(), ly = light->Y(), lz = light->Z();
			bool sameGroup = true;
			if (Level->Displacements.size > 0 && light->Sector)
			{
				int fromgroup = light->Sector->PortalGroup;
				if (fromgroup != portalgroup && fromgroup != 0 && portalgroup != 0)
				{
					DVector2 offset = Level->Displacements.getOffset(fromgroup, portalgroup);
					lx += offset.X;
					ly += offset.Y;
					sameGroup = false;
				}
			}

			const float radius = light->GetRadius() * NR_GetLightRadiusScale(light);
			if (radius <= 0.0f) continue;

			FVector3 diff(float(x - lx), float(y - ly), float(z - lz));
			const float dist2 = (float)diff.LengthSquared();
			if (dist2 >= radius * radius) continue;

			const float dist = std::sqrt(dist2);
			float frac = 1.0f - (dist / radius);

			if (light->IsSpot() && dist > 1.0e-4f)
			{
				FVector3 dir = diff * (-1.0f / dist);
				DAngle negPitch = -light->Pitch;
				DAngle Angle = light->Yaw;
				double xyLen = negPitch.Cos();
				double spotDirX = -Angle.Cos() * xyLen;
				double spotDirY = -Angle.Sin() * xyLen;
				double spotDirZ = -negPitch.Sin();
				double cosDir = dir.X * spotDirX + dir.Y * spotDirY + dir.Z * spotDirZ;
				frac *= (float)smoothstep(light->pSpotOuterAngle->Cos(), light->pSpotInnerAngle->Cos(), cosDir);
			}
			if (frac <= 0.001f) continue;

			// 3D wall + bounded pillar/prop column occlusion via level AABB tree & shadow casters
			if (sameGroup && screen && screen->mShadowMap.Enabled() && !light->DontShadowmap())
			{
				if (!screen->mShadowMap.ShadowTest(light->Pos, DVector3(x, y, z)))
					continue;
			}

			float lr = float(light->GetRed());
			float lg = float(light->GetGreen());
			float lb = float(light->GetBlue());
			if (light->target && (light->target->renderflags2 & RF2_LIGHTMULTALPHA))
			{
				const float a = float(light->target->Alpha);
				lr *= a; lg *= a; lb *= a;
			}
			float scale = float(light->GetLightDefIntensity()) * NR_GetLightColorScale(light);
			if (NR_IsPlayerOwnedLight(light))
				scale *= 1.65f; // Strong repulsion weight inside the player's Survey Lamp beam

			const float lum = (0.2126f * lr + 0.7152f * lg + 0.0722f * lb) * scale;
			totalLum += double(lum * frac);
		}
	}
	return clamp(totalLum, 0.0, 500.0);
}
