/*
** hw_entrypoint.cpp
**
** manages the rendering of the player's view
**
**---------------------------------------------------------------------------
**
** Copyright 2004-2016 Christoph Oelckers
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include "gi.h"
#include "r_defs.h"
#include "p_3dfloors.h"
#include "g_levellocals.h"
#include "a_dynlight.h"
#include "m_png.h"
#include "doomstat.h"
#include "r_data/r_interpolate.h"
#include "r_utility.h"
#include "d_player.h"
#include "i_time.h"
#include "swrenderer/r_swscene.h"
#include "swrenderer/r_renderer.h"
#include "hw_dynlightdata.h"
#include "hw_clock.h"
#include "flatvertices.h"
#include "v_palette.h"
#include "d_main.h"
#include "g_cvars.h"
#include "v_draw.h"
#include "texturemanager.h"

#include <algorithm>
#include <cmath>
#include <unordered_set>

#include "hw_lightbuffer.h"
#include "hw_bonebuffer.h"
#include "hw_models.h"
#include "hw_cvars.h"
#include "models.h"
#include "actorinlines.h"
#include "d_net.h"
#include "hwrenderer/data/hw_viewpointbuffer.h"
#include "hwrenderer/scene/hw_fakeflat.h"
#include "hwrenderer/scene/hw_clipper.h"
#include "hwrenderer/scene/hw_portal.h"
#include "hw_vrmodes.h"
#include "hwrenderer/postprocessing/hw_postprocess.h"
#include "hwrenderer/postprocessing/hw_postprocessshader.h"
#include <vector>

EXTERN_CVAR(Bool, cl_capfps)
EXTERN_CVAR(Bool, gl_light_shadowmap_models)
EXTERN_CVAR(Bool, gl_playerlamp_modelshadow)

static bool UseSilhouetteShadows()
{
	return gl_light_shadowmap_silhouettes && !screen->IsVulkan() && (gl_light_shadowmap_actors || gl_light_shadowmap_models);
}
extern bool NoInterpolateView;

// Camera immersion is a render-local read-only hook for the Pd director. It
// deliberately follows the interpolated eye, rather than the actor's feet.
CVAR(Float, gl_water_immersion, 0.0f, CVAR_NOSET)
CVAR(Int, gl_water_volumes, 0, CVAR_NOSET)
CVAR(Bool, gl_water_overflow, false, CVAR_NOSET)
// 12-12 (owner: the mobs 'still have the cylinder, and it's really obvious'): a caster with a model
// never casts the cylinder column. Lights with a silhouette slot shade it by its real shape;
// other lights give it no actor shadow. 1 restores the columns for models not in the atlas.
CVAR(Bool, gl_light_shadowmap_model_columns, false, CVAR_ARCHIVE | CVAR_GLOBALCONFIG)

static void SetWaterState(float immersion, int volumes, bool overflow)
{
	gl_water_immersion->ForceSet(UCVarValue(immersion), CVAR_Float);
	gl_water_volumes->ForceSet(UCVarValue(volumes), CVAR_Int);
	gl_water_overflow->ForceSet(UCVarValue(overflow), CVAR_Bool);
}

static void CollectWater(FLevelLocals *Level, const DVector3 &eye)
{
	std::vector<float> data;
	int count = 0;
	float immersion = 0;
	bool overflow = false;
	auto row = [&](double x, double y, double z, double w) {
		data.insert(data.end(), { float(x), float(y), float(z), float(w) });
	};
	for (auto &sub : Level->subsectors)
	{
		if (sub.numlines < 3 || (sub.flags & (SSECF_DEGENERATE | SSECF_POLYORG | SSECF_HOLE))) continue;
		auto sector = sub.sector;
		std::vector<std::pair<const secplane_t*, const secplane_t*>> liquids;
		for (auto rover : sector->e->XFloor.ffloors)
		{
			// Dynamic fragments duplicate the original prism; do not absorb twice.
			if ((rover->flags & (FF_EXISTS | FF_SWIMMABLE)) != (FF_EXISTS | FF_SWIMMABLE) ||
				(rover->flags & (FF_SOLID | FF_DYNAMIC))) continue;
			liquids.emplace_back(rover->top.plane, rover->bottom.plane);
		}
		auto hsec = sector->GetHeightSec();
		if (hsec && (hsec->MoreFlags & SECMF_UNDERWATERMASK))
			liquids.emplace_back(&hsec->floorplane, &sector->floorplane);
		else if (sector->MoreFlags & SECMF_UNDERWATER)
			liquids.emplace_back(&sector->ceilingplane, &sector->floorplane);
		if (liquids.empty()) continue;
		DVector2 center(0, 0);
		for (unsigned i = 0; i < sub.numlines; ++i) center += sub.firstline[i].v1->fPos();
		center /= double(sub.numlines);
		for (auto liquid : liquids)
		{
			auto top = liquid.first;
			auto bottom = liquid.second;
			if (top->ZatPoint(center) <= bottom->ZatPoint(center)) continue;
			// A whole-frame fallback avoids rendering only part of an oversized pool.
			if (++count > 256 || sub.numlines > 128 || data.size()/4 + sub.numlines + 3 > 16384)
			{ data.clear(); count = 0; overflow = true; goto finished; }
			row(sub.numlines + 2, 0, 0, 0); // plane count followed by top, bottom, sides
			auto plane = [&](const secplane_t *p, double sign) {
				const auto &n = p->Normal();
				double k = n.Z * sign < 0 ? -1 : 1;
				row(k*n.X, k*n.Z, k*n.Y, k*p->fD());
			};
			// All planes face out: inside is dot(plane, vec4(point,1)) <= 0.
			plane(top, 1);
			plane(bottom, -1);
			bool inside = eye.Z <= top->ZatPoint(eye) && eye.Z >= bottom->ZatPoint(eye);
			for (unsigned i = 0; i < sub.numlines; ++i)
			{
				auto a = sub.firstline[i].v1->fPos();
				auto b = sub.firstline[i].v2->fPos();
				auto edge = b - a;
				DVector2 n(edge.Y, -edge.X);
				double length = n.Length();
				if (length > 0) n /= length;
				if (((center - a) | n) > 0) n = -n;
				double d = -(n | a);
				row(n.X, 0, n.Y, d);
				if ((n | DVector2(eye.X, eye.Y)) + d > 0.01) inside = false;
			}
			if (inside) immersion = std::max(immersion, float(clamp((top->ZatPoint(eye) - eye.Z) / 8.0, 0.0, 1.0)));
		}
	}
finished:
	SetWaterState(count ? immersion : 0, count, overflow);
	hw_postprocess.water.SetVolumes(data, count, FVector4(float(eye.X), float(eye.Z), float(eye.Y), immersion));
}


static SWSceneDrawer *swdrawer;

void CleanSWDrawer()
{
	if (swdrawer) delete swdrawer;
	swdrawer = nullptr;
}

#include "g_levellocals.h"
#include "a_dynlight.h"


//===========================================================================
//
// Actor column casters (wishlist item 22a)
//
// The 1D shadow map is a 2D, z-less distance map built from level lines. To
// let actors cast shadows into it ("see the shadow before the creature") we
// gather up to 32 actors nearest the camera and fold each one into the map
// as a circle column: the far ray/circle intersection is stored, so the
// caster's own surface stays lit while everything behind the column is
// shadowed (see LevelAABBTree::RayTest and shadowmap.fp).
//
// Actors are found through the blockmap (actors are linked into blockmap
// blocks, not subsectors), within gl_light_shadowmap_actorsdist map units
// around the camera. Positions use the same tic-fraction interpolation as
// sprite drawing (InterpolatedPosition), so the columns glide at render
// rate instead of stepping at the playsim's 35 Hz. Only actors that may cast
// a sprite shadow participate: monsters and players by default, any other
// actor if flagged RF_CASTSPRITESHADOW, none if RF_NOSPRITESHADOW - the same
// flags that gate the native blob shadow, so decorations are excluded unless
// flagged. The camera actor itself is excluded unless
// gl_light_shadowmap_actors_self is set. The column radius is the physical
// collision radius unless gl_light_shadowmap_actors_renderradius opts into
// the render-scaled radius.
//
//===========================================================================

static bool ActorCastsShadowColumn(AActor *mo)
{
	// Architecture receives light/shadows but must never evict creature casters.
	if (mo->GetStatNum() == STAT_ARCHITECTURE) return false;
	if (mo->renderflags & (RF_FLATSPRITE | RF_WALLSPRITE | RF_INVISIBLE)) return false;
	if (mo->renderflags & RF_CASTSPRITESHADOW) return true;
	if (mo->renderflags & RF_NOSPRITESHADOW) return false;
	return (mo->flags3 & MF3_ISMONSTER) || mo->player != nullptr;
}

struct CasterCandidate
{
	AActor *actor;
	DVector3 pos;
	double dist2;
};

static DVector3 InterpolatedLightPos(const FDynamicLight *light, double ticFrac, DAngle &outYaw, DAngle &outPitch)
{
	outYaw = light->Yaw;
	outPitch = light->Pitch;
	AActor *target = light->target.Get();
	if (!target)
		return light->Pos;

	double frac = Net_ModifyObjectFrac(target, ticFrac);
	double bob = target->GetBobOffset(frac);
	bool staticTarget = (target->Pos() - target->Prev).LengthSquared() < 1e-12
		&& !(target->renderflags & RF_INTERPOLATEANGLES)
		&& fabs(bob - target->GetBobOffset()) < 1e-9;
	if (staticTarget)
		return light->Pos;

	DVector3 base = target->InterpolatedPosition(frac);
	DRotator ang = (target->renderflags & RF_INTERPOLATEANGLES) ? target->InterpolatedAngles(frac) : target->Angles;
	if (light->IsSpot())
	{
		outYaw = ang.Yaw;
		if (!light->explicitpitch)
			outPitch = ang.Pitch;
	}

	double s = ang.Yaw.Sin();
	double c = ang.Yaw.Cos();
	DVector3 p(
		base.X + light->m_off.X * c + light->m_off.Y * s,
		base.Y + light->m_off.X * s - light->m_off.Y * c,
		base.Z + light->m_off.Z + bob);
	if (!(target->flags5 & MF5_NOINTERACTION))
	{
		if (p.Z < target->floorz + 5.0) p.Z = target->floorz + 5.0;
		else if (p.Z > target->ceilingz - 5.0) p.Z = target->ceilingz - 5.0;
	}
	return p;
}

static void CollectActorShadowCasters(IShadowMap *sm, FLevelLocals *Level, AActor *camera, double ticFrac, TArray<FVector4> &modelSpheres)
{
	static const unsigned int MAX_CASTERS = 32;
	modelSpheres.Clear();

	DVector3 campos = camera->InterpolatedPosition(ticFrac);
	double camx = campos.X;
	double camy = campos.Y;

	double searchRadius = gl_light_shadowmap_actorsdist;
	FBlockmap &blockmap = Level->blockmap;
	int startX = blockmap.GetBlockX(camx);
	int startY = blockmap.GetBlockY(camy);
	int blocks = (int)ceil(searchRadius / FBlockmap::MAPBLOCKUNITS);

	TArray<CasterCandidate> candidates;
	std::unordered_set<AActor *> seen;

	// A big actor is linked into several blocks, so the same actor can show up
	// more than once; dedupe with a set.
	for (int by = startY - blocks; by <= startY + blocks; by++)
	{
		for (int bx = startX - blocks; bx <= startX + blocks; bx++)
		{
			if (!blockmap.isValidBlock(bx, by)) continue;
			for (FBlockNode *node = blockmap.blocklinks[by * blockmap.bmapwidth + bx]; node != nullptr; node = node->NextActor)
			{
				AActor *mo = node->Me;
				if (mo == nullptr || !ActorCastsShadowColumn(mo)) continue;
				if (mo == camera && !gl_light_shadowmap_actors_self) continue;
				if (!seen.insert(mo).second) continue;

				double frac = Net_ModifyObjectFrac(mo, ticFrac);
				DVector3 mopos = mo->InterpolatedPosition(frac);
				double dx = mopos.X - camx;
				double dy = mopos.Y - camy;
				double dist2 = dx * dx + dy * dy;
				if (dist2 <= searchRadius * searchRadius)
					candidates.Push({ mo, mopos, dist2 });
			}
		}
	}

	// Keep the casters nearest the camera. This is a heuristic: a caster just
	// behind the camera can displace a slightly more distant one that is
	// actually visible. Accepted for v1; the alternative (per-light caster
	// lists) costs more than it is worth at this point.
	if (candidates.Size() > MAX_CASTERS)
	{
		std::sort(candidates.Data(), candidates.Data() + candidates.Size(),
			[](const CasterCandidate &a, const CasterCandidate &b) { return a.dist2 != b.dist2 ? a.dist2 < b.dist2 : a.actor->SpawnOrder < b.actor->SpawnOrder; });
		candidates.Resize(MAX_CASTERS);
	}

	const bool useSilhouettes = UseSilhouetteShadows();
	sm->SetActorCasterCount(gl_light_shadowmap_actors ? candidates.Size() : 0);
	sm->ModelTicFrac = ticFrac;
	for (unsigned int i = 0; i < candidates.Size(); i++)
	{
		const CasterCandidate &candidate = candidates[i];
		AActor *mo = candidate.actor;
		double frac = Net_ModifyObjectFrac(mo, ticFrac);
		float zBottom = float(candidate.pos.Z + mo->GetBobOffset(frac) - mo->Floorclip);
		float zTop = zBottom + std::max(0.0f, float(mo->Height));
		if (useSilhouettes)
		{
			sm->ModelCasters.Push(mo);
			if (mo->RenderStyle == DefaultRenderStyle() && mo->Alpha >= 1.0 && mo->state != nullptr
				&& FindModelFrame(mo, mo->sprite, mo->frame, !!(mo->flags & MF_DROPPED)) != nullptr)
			{
				float reach = std::max(float(mo->RenderRadius()), float(mo->radius)) * 2.0f + std::max(32.0f, float(mo->Height) * 0.75f) + 64.0f;
				modelSpheres.Push(FVector4(float(candidate.pos.X), float(candidate.pos.Y), 0.5f * (zBottom + zTop), reach));
			}
		}
		// Floats, like the light list: the shadow map only stores relative
		// distances, and the GPU path works in floats anyway.
		float cradius = gl_light_shadowmap_actors_renderradius ? (float)mo->RenderRadius() : (float)mo->radius;
		if (gl_light_shadowmap_actors)
		{
			sm->SetActorCaster(i, (float)candidate.pos.X, (float)candidate.pos.Y, cradius, zBottom, zTop);
			if (!gl_light_shadowmap_model_columns && mo->state != nullptr
				&& FindModelFrame(mo, mo->sprite, mo->frame, !!(mo->flags & MF_DROPPED)) != nullptr)
				sm->SuppressModelCasterColumn(i);
		}
	}
}


CVAR(Bool, gl_fog_trace, false, 0)

void CollectLights(FLevelLocals* Level, AActor* camera, double ticFrac)
{
	IShadowMap* sm = &screen->mShadowMap;
	sm->ModelCasters.Clear();
	sm->ModelDepthReady = false;
	sm->ClearSilhouetteLights();
	const bool useSilhouettes = UseSilhouetteShadows();

	// Gather actor casters first so silhouette light selection only spends
	// atlas slots on lights whose radius reaches at least one model caster.
	TArray<FVector4> modelSpheres;
	if ((gl_light_shadowmap_actors || useSilhouettes) && camera != nullptr)
	{
		CollectActorShadowCasters(sm, Level, camera, ticFrac, modelSpheres);
	}
	else
	{
		sm->SetActorCasterCount(0);
	}

	int lightindex = 0;
	struct FogCandidate { const void *source; float position[4], color[4], score; };
	struct SilhouetteCandidate
	{
		const void *source;
		IShadowMap::SilhouetteLight light;
		double score;
		int lightIndex;
	};
	std::vector<FogCandidate> fogCandidates;
	std::vector<SilhouetteCandidate> silCandidates;
	DVector3 camPos = camera ? camera->InterpolatedPosition(ticFrac) : DVector3(0, 0, 0);
	DVector3 anchor = camera ? camera->Pos() : DVector3(0, 0, 0);
	bool stable = false;
	for (const auto &shader : PostProcessShaders) if (shader.FogLayer && shader.Enabled)
	{
		auto value = shader.Uniforms.CheckKey("FogLightAnchor");
		if (value && value->Type == PostProcessUniformType::Vec3)
		{
			anchor = DVector3(value->Values[0], value->Values[1], value->Values[2]);
			stable = true; break;
		}
	}
	double fogTime = (Level->maptime + ticFrac) / 35.0;
	if (sm->FogLevel != Level || fogTime < sm->FogLastTime)
	{
		for (int j=0;j<4;++j) { sm->FogSources[j]=nullptr; sm->FogWeights[j]=0; }
		for (int j=0;j<IShadowMap::MAX_SILHOUETTE_LIGHTS;++j) sm->SilhouetteSources[j]=nullptr;
		sm->FogLastTime = -1; sm->FogLevel = Level;
	}
	double dt = sm->FogLastTime < 0 ? 1.0/60.0 : std::max(0.0, std::min(.05, fogTime-sm->FogLastTime));
	sm->FogLastTime = fogTime;
	sm->ClearFogLights();
	sm->FogWeights[4] = 0;
	sm->FogPlayerDirection[3] = -1;

	// Todo: this should go through the blockmap in a spiral pattern around the player so that closer lights are preferred.
	for (auto light = Level->lights; light; light = light->next)
	{
		IShadowMap::LightsProcessed++;
		// A convex room needs no wall shadow map, but still needs actor columns.
		const bool actorShadows = (gl_light_shadowmap_actors || useSilhouettes) && !light->DontShadowmap();
		if ((light->shadowmapped || actorShadows) && light->IsActive() && lightindex < 1024)
		{
			IShadowMap::LightsShadowmapped++;

			light->mShadowmapIndex = lightindex;
			sm->SetLight(lightindex, (float)light->X(), (float)light->Y(), (float)light->Z(), light->GetRadius());
			// Spot and subtractive lights need different scattering contracts.
			// Exclude carried lights and restricted lights from room fog.
			// Explicit actor contract: standalone lamp, owned by the active camera.
			// Slot four never enters the room ranking, even across room handoffs.
			bool playerLamp = light->target && light->target->GetClass()->TypeName == FName("NRPlayerLamp") && light->target->master == camera;
			if (playerLamp && light->GetRed()+light->GetGreen()+light->GetBlue()>0)
			{
				float intensity = float(light->GetLightDefIntensity()) / 255.f;
				sm->FogPositions[4][0]=float(light->X()); sm->FogPositions[4][1]=float(light->Y());
				sm->FogPositions[4][2]=float(light->Z()); sm->FogPositions[4][3]=light->GetRadius();
				sm->FogColors[4][0]=light->GetRed()*intensity; sm->FogColors[4][1]=light->GetGreen()*intensity;
				sm->FogColors[4][2]=light->GetBlue()*intensity; sm->FogColors[4][3]=float(lightindex);
				sm->FogWeights[4]=1;
				sm->FogPlayerDirection[0]=float(light->Yaw.Cos()*light->Pitch.Cos());
				sm->FogPlayerDirection[1]=float(light->Yaw.Sin()*light->Pitch.Cos());
				sm->FogPlayerDirection[2]=float(-light->Pitch.Sin());
				sm->FogPlayerDirection[3]=float(light->pSpotOuterAngle->Cos());
				sm->FogPlayerInner=float(light->pSpotInnerAngle->Cos());
			}
			if (!playerLamp && camera && light->GetRadius() > 2.f && !light->IsSpot() && !light->IsSubtractive() &&
				!light->DontLightMap() && !light->DontLightOthers() && !light->owned)
			{
				FogCandidate c = {};
				c.source = light;
				c.position[0] = float(light->X()); c.position[1] = float(light->Y()); c.position[2] = float(light->Z()); c.position[3] = light->GetRadius();
				float intensity = float(light->GetLightDefIntensity()) / 255.f;
				c.color[0] = light->GetRed()*intensity; c.color[1] = light->GetGreen()*intensity; c.color[2] = light->GetBlue()*intensity; c.color[3] = float(lightindex);
				c.score = (light->Pos - anchor).LengthSquared();
				for (int j = 0; j < 4; ++j) if (stable && sm->FogSources[j] == light) c.score *= .72f;
				fogCandidates.push_back(c);
			}

			// Silhouette shadow candidate selection: rank ALL shadow-casting lights
			// (point and spot, level-placed and actor-attached/owned) by contribution
			// near the camera, restricted to lights that reach at least one model caster.
			if (useSilhouettes && modelSpheres.Size() > 0 && camera
				&& !light->DontShadowmap() && !light->IsSubtractive()
				&& !light->DontLightMap() && !light->DontLightOthers()
				&& light->GetRadius() > 2.f
				&& (light->GetRed() + light->GetGreen() + light->GetBlue()) > 0
				&& (!playerLamp || gl_playerlamp_modelshadow))
			{
				DAngle lYaw = nullAngle, lPitch = nullAngle;
				DVector3 lpos = InterpolatedLightPos(light, ticFrac, lYaw, lPitch);
				float radius = light->GetRadius();
				bool touchesModel = false;
				for (const auto &ms : modelSpheres)
				{
					double dx = lpos.X - ms.X;
					double dy = lpos.Y - ms.Y;
					double dz = lpos.Z - ms.Z;
					double maxDist = double(radius) + double(ms.W);
					if (dx * dx + dy * dy + dz * dz <= maxDist * maxDist)
					{
						touchesModel = true;
						break;
					}
				}
				if (touchesModel)
				{
					double lum = (std::max(0, light->GetRed()) * 0.2126
						+ std::max(0, light->GetGreen()) * 0.7152
						+ std::max(0, light->GetBlue()) * 0.0722) / 255.0;
					lum *= std::max(0.0, light->GetLightDefIntensity());
					if (lum > 1e-4)
					{
						double d2 = (lpos - camPos).LengthSquared();
						double r2 = double(radius) * double(radius);
						double score = (lum * r2) / (d2 + 0.25 * r2 + 4096.0);
						for (int j = 0; j < IShadowMap::MAX_SILHOUETTE_LIGHTS; ++j)
						{
							if (sm->SilhouetteSources[j] == light)
							{
								score *= 1.35; // hysteresis prevents slot oscillation at boundaries
								break;
							}
						}

						SilhouetteCandidate sc = {};
						sc.source = light;
						sc.score = score;
						sc.lightIndex = lightindex;
						sc.light.Position[0] = float(lpos.X);
						sc.light.Position[1] = float(lpos.Z);
						sc.light.Position[2] = float(lpos.Y);
						sc.light.Position[3] = radius;
						sc.light.DoomPos[0] = float(lpos.X);
						sc.light.DoomPos[1] = float(lpos.Y);
						sc.light.DoomPos[2] = float(lpos.Z);
						sc.light.DoomPos[3] = radius;
						sc.light.ShadowRow = float(lightindex);

						if (light->IsSpot() && light->pSpotOuterAngle != nullptr)
						{
							double cosOuter = light->pSpotOuterAngle->Cos();
							if (cosOuter > 0.258819) // half-angle < 75 deg: single tight frustum
							{
								double sinOuter = sqrt(std::max(0.0, 1.0 - cosOuter * cosOuter));
								float tanHalf = float((sinOuter / cosOuter) * 1.04);
								if (tanHalf < 0.08f) tanHalf = 0.08f;

								double cosP = lPitch.Cos();
								float fx = float(lYaw.Cos() * cosP);
								float fy = float(-lPitch.Sin());
								float fz = float(lYaw.Sin() * cosP);
								float flen = sqrtf(fx * fx + fy * fy + fz * fz);
								if (flen > 1e-5f)
								{
									fx /= flen; fy /= flen; fz /= flen;
									float refx = 0.f, refy = 1.f, refz = 0.f;
									if (fabsf(fy) > 0.99f) { refx = 1.f; refy = 0.f; refz = 0.f; }
									float rx = fy * refz - fz * refy;
									float ry = fz * refx - fx * refz;
									float rz = fx * refy - fy * refx;
									float rlen = sqrtf(rx * rx + ry * ry + rz * rz);
									rx /= rlen; ry /= rlen; rz /= rlen;
									float ux = ry * fz - rz * fy;
									float uy = rz * fx - rx * fz;
									float uz = rx * fy - ry * fx;

									sc.light.SpotRight[0] = rx; sc.light.SpotRight[1] = ry; sc.light.SpotRight[2] = rz; sc.light.SpotRight[3] = tanHalf;
									sc.light.SpotUp[0]    = ux; sc.light.SpotUp[1]    = uy; sc.light.SpotUp[2]    = uz; sc.light.SpotUp[3]    = 0.f;
									sc.light.SpotFwd[0]   = fx; sc.light.SpotFwd[1]   = fy; sc.light.SpotFwd[2]   = fz; sc.light.SpotFwd[3]   = 0.f;
								}
							}
						}
						silCandidates.push_back(sc);
					}
				}
			}
			lightindex++;
		}
		else
		{
			light->mShadowmapIndex = 1024;
		}

	}

	std::stable_sort(fogCandidates.begin(), fogCandidates.end(), [](const FogCandidate &a, const FogCandidate &b) { return a.score < b.score; });
	if (!stable)
	{
		for (int j=0;j<4;++j) { sm->FogSources[j]=nullptr; sm->FogWeights[j]=1; }
		for (int j=0;j<4 && j<int(fogCandidates.size());++j) sm->FogSources[j]=fogCandidates[j].source;
	}
	for (int slot=0;slot<4;++slot)
	{
		bool desired=false, exists=false;
		for (int j=0;j<int(fogCandidates.size());++j) if (fogCandidates[j].source==sm->FogSources[slot]) { exists=true; desired=j<4; break; }
		if (!exists) { sm->FogSources[slot]=nullptr; sm->FogWeights[slot]=0; }
		if (stable) sm->FogWeights[slot]=float(std::clamp(double(sm->FogWeights[slot])+(desired ? dt : -dt)/.65,0.0,1.0));
		if (sm->FogWeights[slot]<=0)
		{
			sm->FogSources[slot]=nullptr;
			for (int j=0;j<std::min(4,int(fogCandidates.size()));++j)
			{
				bool used=false;for (int k=0;k<4;++k) if (sm->FogSources[k]==fogCandidates[j].source) used=true;
				if (!used) { sm->FogSources[slot]=fogCandidates[j].source; break; }
			}
		}
		for (const auto &c : fogCandidates) if (c.source==sm->FogSources[slot])
		{
			for (int j=0;j<4;++j) { sm->FogPositions[slot][j]=c.position[j]; sm->FogColors[slot][j]=c.color[j]*(j<3 ? sm->FogWeights[slot] : 1.f); }
			break;
		}
	}
	if (gl_fog_trace) for(int j=0;j<4;++j)
		Printf(PRINT_NONOTIFY, "FOGSLOT clock=%d slot=%d x=%.3f y=%.3f row=%.0f weight=%.5f stable=%d\n",Level->maptime,j,sm->FogPositions[j][0],sm->FogPositions[j][1],sm->FogColors[j][3],sm->FogWeights[j],int(stable));

	// Assign the top N silhouette lights, preserving prior slot indices where possible.
	int maxSil = std::clamp(int(gl_light_shadowmap_silhouettes_lights), 1, IShadowMap::MAX_SILHOUETTE_LIGHTS);
	if (useSilhouettes && !silCandidates.empty())
	{
		std::stable_sort(silCandidates.begin(), silCandidates.end(),
			[](const SilhouetteCandidate &a, const SilhouetteCandidate &b) {
				return a.score != b.score ? a.score > b.score : a.lightIndex < b.lightIndex;
			});
		int take = std::min(maxSil, int(silCandidates.size()));
		const void *newSources[IShadowMap::MAX_SILHOUETTE_LIGHTS] = {};
		int assignedIdx[IShadowMap::MAX_SILHOUETTE_LIGHTS];
		for (int i = 0; i < IShadowMap::MAX_SILHOUETTE_LIGHTS; ++i) assignedIdx[i] = -1;
		bool candidateUsed[IShadowMap::MAX_SILHOUETTE_LIGHTS] = {};

		// Keep lights that stayed in the top N in their existing slot.
		for (int s = 0; s < maxSil; ++s)
		{
			if (!sm->SilhouetteSources[s]) continue;
			for (int c = 0; c < take; ++c)
			{
				if (!candidateUsed[c] && silCandidates[c].source == sm->SilhouetteSources[s])
				{
					assignedIdx[s] = c;
					newSources[s] = silCandidates[c].source;
					candidateUsed[c] = true;
					break;
				}
			}
		}
		// Fill remaining slots with newly promoted top-N candidates.
		for (int c = 0; c < take; ++c)
		{
			if (candidateUsed[c]) continue;
			for (int s = 0; s < maxSil; ++s)
			{
				if (assignedIdx[s] < 0)
				{
					assignedIdx[s] = c;
					newSources[s] = silCandidates[c].source;
					candidateUsed[c] = true;
					break;
				}
			}
		}
		// Pack active slots compactly into [0 .. SilhouetteLightCount - 1] while retaining stable source memory.
		int outCount = 0;
		for (int s = 0; s < maxSil; ++s)
		{
			if (assignedIdx[s] >= 0)
			{
				sm->SilhouetteSources[outCount] = newSources[s];
				sm->SilhouetteLights[outCount] = silCandidates[assignedIdx[s]].light;
				++outCount;
			}
		}
		for (int s = outCount; s < IShadowMap::MAX_SILHOUETTE_LIGHTS; ++s)
			sm->SilhouetteSources[s] = nullptr;
		sm->SilhouetteLightCount = outCount;

		// Map each fog slot to its matching silhouette atlas slot (if present).
		for (int f = 0; f < 5; ++f)
		{
			sm->FogSilhouetteSlot[f] = -1;
			if (sm->FogPositions[f][3] <= 0.f) continue;
			float frow = sm->FogColors[f][3];
			for (int s = 0; s < sm->SilhouetteLightCount; ++s)
			{
				if (fabsf(sm->SilhouetteLights[s].ShadowRow - frow) < 0.1f)
				{
					sm->FogSilhouetteSlot[f] = s;
					break;
				}
			}
		}
	}
	else
	{
		for (int s = 0; s < IShadowMap::MAX_SILHOUETTE_LIGHTS; ++s)
			sm->SilhouetteSources[s] = nullptr;
	}

	for (; lightindex < 1024; lightindex++)
	{
		sm->SetLight(lightindex, 0, 0, 0, 0);
	}
}


//-----------------------------------------------------------------------------
//
// Renders one viewpoint in a scene
//
//-----------------------------------------------------------------------------

// Independent half-resolution planar scene. Reuses the native plane-mirror
// handedness/clip convention, not the basin floor's mirror portal. No HUD,
// postprocess, recursive water pass or second shadow-atlas update is performed.
static void RenderWaterReflection(HWDrawInfo *main, FRenderState &state)
{
 auto &water=hw_postprocess.water;
 water.BeginReflection();
 float height;
 if (!water.SelectReflectionPlane(height)) return;
 auto reflected=main->Viewpoint;
 reflected.Pos.Z=2*height-reflected.Pos.Z;
 reflected.OffPos.Z=2*height-reflected.OffPos.Z;
 reflected.ViewActor=nullptr;
 reflected.showviewer=true;
 auto di=HWDrawInfo::StartDrawInfo(main->Level,nullptr,reflected,nullptr);
 di->Set3DViewport(state);
 int width=std::max(1,screen->mSceneViewport.width/2);
 int heightPixels=std::max(1,screen->mSceneViewport.height/2);
 state.SetViewport(0,0,width,heightPixels);
 state.SetScissor(0,0,width,heightPixels);
 di->SetViewArea();
 di->SetFullbrightFlags(main->Viewpoint.camera->player);
 di->VPUniforms.mProjectionMatrix=main->VPUniforms.mProjectionMatrix;
 di->ProjectionMatrix2=main->ProjectionMatrix2;
 di->SetClipHeight(height,1.f);
 int oldFlag=portalState.PlaneMirrorFlag,oldMode=portalState.PlaneMirrorMode;
 portalState.PlaneMirrorFlag=1;
 portalState.PlaneMirrorMode=1;
 std::swap(screen->instack[sector_t::floor],screen->instack[sector_t::ceiling]);
 di->SetupView(state,reflected.Pos.X,reflected.Pos.Y,reflected.Pos.Z,false,true);
 water.SetReflection(height,di->VPUniforms.mProjectionMatrix,di->VPUniforms.mViewMatrix);
 // Mirroring is represented by the matrix; BSP uses the reflected vertical ray.
 di->Viewpoint.ViewVector3D.Z=-di->Viewpoint.ViewVector3D.Z;
 di->ProcessScene(false);
 std::swap(screen->instack[sector_t::floor],screen->instack[sector_t::ceiling]);
 portalState.PlaneMirrorFlag=oldFlag;
 portalState.PlaneMirrorMode=oldMode;
 di->EndDrawInfo();
 screen->CaptureWaterReflection(width,heightPixels);
 // Start main eye afresh, including clip uniforms and native G-buffer state.
 main->mClipper->Clear(); main->mClipper->SetViewpoint(main->Viewpoint);
 main->vClipper->Clear(); main->vClipper->SetViewpoint(main->Viewpoint);
 main->rClipper->Clear(); main->rClipper->SetViewpoint(main->Viewpoint);
 main->Set3DViewport(state);
 main->SetupView(state,main->Viewpoint.Pos.X,main->Viewpoint.Pos.Y,main->Viewpoint.Pos.Z,false,false);
}

sector_t* RenderViewpoint(FRenderViewpoint& mainvp, AActor* camera, IntRect* bounds, float fov, float ratio, float fovratio, bool mainview, bool toscreen)
{
	auto& RenderState = *screen->RenderState();
	if (mainview && toscreen) ResetModelShadowPoses();
	// Register the contact material before scene workers can request it.
	if (gl_light_shadowmap_models && !screen->IsVulkan())
		TexMan.CheckForTexture("graphics/model-contact.png", ETextureType::MiscPatch);

	R_SetupFrame(mainvp, r_viewwindow, camera);

	if (mainview && toscreen && !(camera->Level->flags3 & LEVEL3_NOSHADOWMAP) && camera->Level->HasDynamicLights && gl_light_shadowmap && screen->allowSSBO() && (screen->hwcaps & RFL_SHADER_STORAGE_BUFFER))
	{
		screen->SetAABBTree(camera->Level->aabbTree);
		double ticFrac = mainvp.TicFrac;
		screen->mShadowMap.SetCollectLights([=] {
			CollectLights(camera->Level, camera, ticFrac);
		});
		screen->UpdateShadowMap();
	}
	else
	{
		// null all references to the level if we do not need a shadowmap. This will shortcut all internal calculations without further checks.
		screen->SetAABBTree(nullptr);
		screen->mShadowMap.SetCollectLights(nullptr);
	}

	screen->SetLevelMesh(camera->Level->levelMesh);

	// Update the attenuation flag of all light defaults for each viewpoint.
	// This function will only do something if the setting differs.
	FLightDefaults::SetAttenuationForLevel(!!(camera->Level->flags3 & LEVEL3_ATTENUATE));

	// Render (potentially) multiple views for stereo 3d
	// Fixme. The view offsetting should be done with a static table and not require setup of the entire render state for the mode.
	auto vrmode = VRMode::GetVRMode(mainview && toscreen);
	const int eyeCount = vrmode->mEyeCount;
	screen->FirstEye();
	for (int eye_ix = 0; eye_ix < eyeCount; ++eye_ix)
	{
		const auto& eye = vrmode->mEyes[eye_ix];
		screen->SetViewportRects(bounds);

		if (mainview) // Bind the scene frame buffer and turn on draw buffers used by ssao
		{
			bool useSSAO = (gl_ssao != 0);
			screen->SetSceneRenderTarget(useSSAO);
			RenderState.SetPassType(useSSAO ? GBUFFER_PASS : NORMAL_PASS);
			RenderState.EnableDrawBuffers(RenderState.GetPassDrawBufferCount(), true);
		}

		auto di = HWDrawInfo::StartDrawInfo(mainvp.ViewLevel, nullptr, mainvp, nullptr);
		auto& vp = di->Viewpoint;

		di->Set3DViewport(RenderState);
		di->SetViewArea();
		auto cm = di->SetFullbrightFlags(mainview ? vp.camera->player : nullptr);
		float flash = 1.f;

		// Only used by the GLES2 renderer
		RenderState.SetSpecialColormap(cm, flash);

		di->Viewpoint.FieldOfView = DAngle::fromDeg(fov);	// Set the real FOV for the current scene (it's not necessarily the same as the global setting in r_viewpoint)

		// Stereo mode specific perspective projection
		float inv_iso_dist = 1.0f;
		bool iso_ortho = (camera->ViewPos != NULL) && (camera->ViewPos->Flags & VPSF_ORTHOGRAPHIC);
		if (iso_ortho && (camera->ViewPos->Offset.Length() > 0)) inv_iso_dist = 1.0/camera->ViewPos->Offset.Length();
		di->VPUniforms.mProjectionMatrix = eye.GetProjection(fov, ratio, fovratio * inv_iso_dist, iso_ortho);
		di->ProjectionMatrix2 = eye.GetProjection(fov, ratio, fovratio, false); // Regular ol' perspective projection matrix

		// Stereo mode specific viewpoint adjustment
		vp.Pos += eye.GetViewShift(vp.HWAngles.Yaw.Degrees());
		di->SetupView(RenderState, vp.Pos.X, vp.Pos.Y, vp.Pos.Z, false, false);

		// Capture the main eye matrices before portals and HUD drawing change state.
		if (mainview)
		{
			hw_postprocess.customShaders.BeginScene();
			if (hw_postprocess.water.Enabled()) CollectWater(camera->Level, vp.Pos);
			else SetWaterState(0, 0, false);
		}

		if (mainview && hw_postprocess.water.Enabled())
		{
			// Reflection uses the normal scene target; main G-buffer remains separate.
			RenderState.SetPassType(NORMAL_PASS);
			RenderState.EnableDrawBuffers(1);
			screen->SetSceneRenderTarget(false);
			RenderWaterReflection(di,RenderState);
			bool useSSAO=(gl_ssao!=0);
			screen->SetSceneRenderTarget(useSSAO);
			RenderState.SetPassType(useSSAO?GBUFFER_PASS:NORMAL_PASS);
			RenderState.EnableDrawBuffers(RenderState.GetPassDrawBufferCount(),true);
		}

		if (mainview && hw_postprocess.customShaders.NeedsDepth())
			hw_postprocess.customShaders.SetSceneMatrices(di->VPUniforms.mProjectionMatrix, di->VPUniforms.mViewMatrix);

		di->ProcessScene(toscreen);

		if (mainview)
		{
			PostProcess.Clock();
			if (toscreen) di->EndDrawScene(mainvp.sector, RenderState); // do not call this for camera textures.

			if (RenderState.GetPassType() == GBUFFER_PASS) // Turn off ssao draw buffers
			{
				RenderState.SetPassType(NORMAL_PASS);
				RenderState.EnableDrawBuffers(1);
			}

			screen->PostProcessScene(false, cm, flash, [&]() { di->DrawEndScene2D(mainvp.sector, RenderState); });
			PostProcess.Unclock();
		}
		// Reset colormap so 2D drawing isn't affected
		RenderState.SetSpecialColormap(CM_DEFAULT, 1);

		di->EndDrawInfo();
		if (eyeCount - eye_ix > 1)
			screen->NextEye(eyeCount);
	}

	return mainvp.sector;
}

void DoWriteSavePic(FileWriter* file, ESSType ssformat, uint8_t* scr, int width, int height, sector_t* viewsector, bool upsidedown)
{
	PalEntry palette[256];
	PalEntry modulateColor;
	auto blend = V_CalcBlend(viewsector, &modulateColor);
	int pixelsize = 1;
	// Apply the screen blend, because the renderer does not provide this.
	if (ssformat == SS_RGB)
	{
		int numbytes = width * height * 3;
		pixelsize = 3;
		if (modulateColor != 0xffffffff)
		{
			float r = modulateColor.r / 255.f;
			float g = modulateColor.g / 255.f;
			float b = modulateColor.b / 255.f;
			for (int i = 0; i < numbytes; i += 3)
			{
				scr[i] = uint8_t(scr[i] * r);
				scr[i + 1] = uint8_t(scr[i + 1] * g);
				scr[i + 2] = uint8_t(scr[i + 2] * b);
			}
		}
		float iblendfac = 1.f - blend.W;
		blend.X *= blend.W;
		blend.Y *= blend.W;
		blend.Z *= blend.W;
		for (int i = 0; i < numbytes; i += 3)
		{
			scr[i] = uint8_t(scr[i] * iblendfac + blend.X);
			scr[i + 1] = uint8_t(scr[i + 1] * iblendfac + blend.Y);
			scr[i + 2] = uint8_t(scr[i + 2] * iblendfac + blend.Z);
		}
	}
	else
	{
		// Apply the screen blend to the palette. The colormap related parts get skipped here because these are already part of the image.
		DoBlending(GPalette.BaseColors, palette, 256, uint8_t(blend.X), uint8_t(blend.Y), uint8_t(blend.Z), uint8_t(blend.W * 255));
	}

	int pitch = width * pixelsize;
	if (upsidedown)
	{
		scr += ((height - 1) * width * pixelsize);
		pitch *= -1;
	}

	M_CreatePNG(file, scr, ssformat == SS_PAL ? palette : nullptr, ssformat, width, height, pitch, vid_gamma);
}

//===========================================================================
//
// Render the view to a savegame picture
//
//===========================================================================

void WriteSavePic(player_t* player, FileWriter* file, int width, int height)
{
	if (!V_IsHardwareRenderer())
	{
		SWRenderer->WriteSavePic(player, file, width, height);
	}
	else
	{
		IntRect bounds;
		bounds.left = 0;
		bounds.top = 0;
		bounds.width = width;
		bounds.height = height;
		auto& RenderState = *screen->RenderState();

		// we must be sure the GPU finished reading from the buffer before we fill it with new data.
		screen->WaitForCommands(false);

		// Switch to render buffers dimensioned for the savepic
		screen->SetSaveBuffers(true);
		screen->ImageTransitionScene(true);

		hw_postprocess.SetTonemapMode(level.info ? level.info->tonemap : ETonemapMode::None);
		hw_ClearFakeFlat();
		screen->mVertexData->Reset();
		RenderState.SetVertexBuffer(screen->mVertexData);
		screen->mLights->Clear();
		screen->mBones->Clear();
		screen->mViewpoints->Clear();

		// This shouldn't overwrite the global viewpoint even for a short time.
		FRenderViewpoint savevp;
		sector_t* viewsector = RenderViewpoint(savevp, players[consoleplayer].camera, &bounds, r_viewpoint.FieldOfView.Degrees(), 1.6f, 1.6f, true, false);
		RenderState.EnableStencil(false);
		RenderState.SetNoSoftLightLevel();

		TArray<uint8_t> scr(width * height * 3, true);
		screen->CopyScreenToBuffer(width, height, scr.Data());

		DoWriteSavePic(file, SS_RGB, scr.Data(), width, height, viewsector, screen->FlipSavePic());

		// Switch back the screen render buffers
		screen->SetViewportRects(nullptr);
		screen->SetSaveBuffers(false);
	}
}

//===========================================================================
//
// Renders the main view
//
//===========================================================================

static void CheckTimer(FRenderState &state, uint64_t ShaderStartTime)
{
	// if firstFrame is not yet initialized, initialize it to current time
	// if we're going to overflow a float (after ~4.6 hours, or 24 bits), re-init to regain precision
	if ((state.firstFrame == 0) || (screen->FrameTime - state.firstFrame >= 1 << 24) || ShaderStartTime >= state.firstFrame)
		state.firstFrame = screen->FrameTime - 1;
}


sector_t* RenderView(player_t* player)
{
	auto RenderState = screen->RenderState();
	RenderState->SetVertexBuffer(screen->mVertexData);
	screen->mVertexData->Reset();
	hw_postprocess.SetTonemapMode(level.info ? level.info->tonemap : ETonemapMode::None);

	if (level.flags3 & LEVEL3_NOAMBIENTOCCLUSION)
	{
		hw_postprocess.SetNoAmbientOcclusion();
	}

	sector_t* retsec;
	if (!V_IsHardwareRenderer())
	{
		SetWaterState(0, 0, false);
		screen->SetActiveRenderTarget();	// only relevant for Vulkan

		if (!swdrawer) swdrawer = new SWSceneDrawer;
		retsec = swdrawer->RenderView(player);
	}
	else
	{
		hw_ClearFakeFlat();

		iter_dlightf = iter_dlight = draw_dlight = draw_dlightf = 0;

		checkBenchActive();

		// reset statistics counters
		ResetProfilingData();

		// Get this before everything else
		if (cl_capfps || r_NoInterpolate) r_viewpoint.TicFrac = 1.;
		else r_viewpoint.TicFrac = I_GetTimeFrac();

		screen->mLights->Clear();
		screen->mBones->Clear();
		screen->mViewpoints->Clear();

		// NoInterpolateView should have no bearing on camera textures, but needs to be preserved for the main view below.
		bool saved_niv = NoInterpolateView;
		NoInterpolateView = false;

		// Shader start time does not need to be handled per level. Just use the one from the camera to render from.
		if (player->camera)
			CheckTimer(*RenderState, player->camera->Level->ShaderStartTime);

		// Draw all canvases that changed
		for (FCanvas* canvas : AllCanvases)
		{
			if (canvas->Tex && canvas->Tex->CheckNeedsUpdate())
			{
				screen->RenderTextureView(canvas->Tex, [=](IntRect& bounds)
					{
						screen->SetViewportRects(&bounds);
						Draw2D(&canvas->Drawer, *screen->RenderState(), 0, 0, canvas->Tex->GetWidth(), canvas->Tex->GetHeight());
						canvas->Drawer.Clear();
					});
				canvas->Tex->SetUpdated(true);
			}
		}

		// prepare all camera textures that have been used in the last frame.
		// This must be done for all levels, not just the primary one!
		for (auto Level : AllLevels())
		{
			Level->canvasTextureInfo.UpdateAll([&](AActor* camera, FCanvasTexture* camtex, double fov)
				{
					screen->RenderTextureView(camtex, [=](IntRect& bounds)
						{
							FRenderViewpoint texvp;
							float ratio = camtex->aspectRatio / Level->info->pixelstretch;
							RenderViewpoint(texvp, camera, &bounds, fov, ratio, ratio, false, false);
						});
				});
		}
		NoInterpolateView = saved_niv;

		// now render the main view
		float fovratio;
		float ratio = r_viewwindow.WidescreenRatio;
		if (r_viewwindow.WidescreenRatio >= 1.3f)
		{
			fovratio = 1.333333f;
		}
		else
		{
			fovratio = ratio;
		}

		screen->ImageTransitionScene(true); // Only relevant for Vulkan.

		retsec = RenderViewpoint(r_viewpoint, player->camera, NULL, r_viewpoint.FieldOfView.Degrees(), ratio, fovratio, true, true);
	}
	All.Unclock();
	return retsec;
}
