/*
** hw_lighting.cpp
**
** Light level / fog management / dynamic lights
**
**---------------------------------------------------------------------------
**
** Copyright 2002-2018 Christoph Oelckers
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include "c_cvars.h"
#include "r_sky.h"
#include "g_levellocals.h"
#include "hw_lighting.h"
#include "hwrenderer/scene/hw_drawinfo.h"
#include <chrono>
#include <cmath>
#include <algorithm>

// externally settable lighting properties
static float distfogtable[2][256];	// light to fog conversion table for black fog

CVAR(Int, gl_weaponlight, 8, CVAR_ARCHIVE);
CVAR(Bool, gl_enhanced_nightvision, false, CVAR_ARCHIVE|CVAR_NOINITCALL)

//==========================================================================
//
// Null Run Carbon Lighting CVars & Smooth Slew State
//
//==========================================================================

CUSTOM_CVAR(Float, nr_light_scale, 0.45f, CVAR_ARCHIVE)
{
	if (self < 0.05f) self = 0.05f;
	else if (self > 1.50f) self = 1.50f;
}

CUSTOM_CVAR(Float, nr_cave_light, 0.40f, CVAR_ARCHIVE)
{
	if (self < 0.05f) self = 0.05f;
	else if (self > 1.00f) self = 1.00f;
}

CUSTOM_CVAR(Float, nr_min_visibility, 0.35f, CVAR_ARCHIVE)
{
	if (self < 0.0f) self = 0.0f;
	else if (self > 1.0f) self = 1.0f;
}

CUSTOM_CVAR(Float, nr_lamp_brightness, 1.00f, CVAR_ARCHIVE)
{
	if (self < 0.25f) self = 0.25f;
	else if (self > 2.00f) self = 2.00f;
}

namespace
{
	bool g_nrScaleInit = false;
	float g_nrSmoothedScale = 0.45f;
	const FLevelLocals *g_nrLastLevel = nullptr;
	int g_nrLastWorldTimer = 0;
	std::chrono::steady_clock::time_point g_nrLastWall;

	const FLevelLocals *g_nrSecLevel = nullptr;
	int g_nrSecLastTic = -1;
	TArray<float> g_nrSecCur;
	TArray<float> g_nrSecTarget;
	TArray<float> g_nrSecStep;

	void NR_StepSectorMultipliers(FLevelLocals *Level)
	{
		if (!Level) return;
		if (Level != g_nrSecLevel || Level->LocalWorldTimer <= 1)
		{
			if (Level != g_nrSecLevel)
			{
				g_nrSecCur.Clear();
				g_nrSecTarget.Clear();
				g_nrSecStep.Clear();
				g_nrSecLevel = Level;
			}
			g_nrSecLastTic = Level->LocalWorldTimer;
			return;
		}
		int dtTics = Level->LocalWorldTimer - g_nrSecLastTic;
		if (dtTics <= 0) return;
		g_nrSecLastTic = Level->LocalWorldTimer;
		const unsigned n = g_nrSecCur.Size();
		for (unsigned i = 0; i < n; ++i)
		{
			float cur = g_nrSecCur[i];
			float dst = g_nrSecTarget[i];
			if (cur != dst)
			{
				float maxDelta = g_nrSecStep[i] * float(dtTics);
				float diff = dst - cur;
				if (std::fabs(diff) <= maxDelta) g_nrSecCur[i] = dst;
				else g_nrSecCur[i] = cur + (diff > 0.0f ? maxDelta : -maxDelta);
			}
		}
	}
}

float NR_GetSmoothedLightScale(FLevelLocals *Level)
{
	const float want = clamp((float)nr_light_scale, 0.05f, 1.50f);
	const auto now = std::chrono::steady_clock::now();
	if (!g_nrScaleInit || (Level && (Level != g_nrLastLevel || Level->LocalWorldTimer <= 3)))
	{
		g_nrScaleInit = true;
		g_nrSmoothedScale = want;
		g_nrLastLevel = Level;
		g_nrLastWorldTimer = Level ? Level->LocalWorldTimer : 0;
		g_nrLastWall = now;
		NR_StepSectorMultipliers(Level);
		return g_nrSmoothedScale;
	}

	float wallDt = std::chrono::duration<float>(now - g_nrLastWall).count();
	wallDt = clamp(wallDt, 0.0f, 0.10f);
	float ticDt = 0.0f;
	if (Level)
	{
		if (Level->LocalWorldTimer > g_nrLastWorldTimer)
			ticDt = clamp(float(Level->LocalWorldTimer - g_nrLastWorldTimer) / float(TICRATE), 0.0f, 2.0f);
		g_nrLastWorldTimer = Level->LocalWorldTimer;
		NR_StepSectorMultipliers(Level);
	}

	const float dt = std::max(wallDt, ticDt);
	if (dt > 0.0001f)
	{
		g_nrLastWall = now;
		const float maxStep = 0.75f * dt; // ~0.73 s smooth fade for 1.0 -> 0.45 (Rule 5: zero snap)
		const float diff = want - g_nrSmoothedScale;
		if (std::fabs(diff) <= maxStep)
			g_nrSmoothedScale = want;
		else
			g_nrSmoothedScale += (diff > 0.0f ? maxStep : -maxStep);
	}
	return g_nrSmoothedScale;
}

void NR_SetSectorLightMul(FLevelLocals *Level, int secIdx, float targetMul, float fadeTics)
{
	if (!Level || secIdx < 0 || secIdx > 65535) return;
	if (Level != g_nrSecLevel)
	{
		g_nrSecCur.Clear();
		g_nrSecTarget.Clear();
		g_nrSecStep.Clear();
		g_nrSecLevel = Level;
		g_nrSecLastTic = Level->LocalWorldTimer;
	}
	if (g_nrSecCur.SSize() <= secIdx)
	{
		unsigned oldSize = g_nrSecCur.Size();
		unsigned newSize = unsigned(secIdx + 1);
		g_nrSecCur.Resize(newSize);
		g_nrSecTarget.Resize(newSize);
		g_nrSecStep.Resize(newSize);
		for (unsigned i = oldSize; i < newSize; ++i)
		{
			g_nrSecCur[i] = 1.0f;
			g_nrSecTarget[i] = 1.0f;
			g_nrSecStep[i] = 1.0f;
		}
	}
	const float clamped = clamp(targetMul, 0.02f, 2.00f);
	g_nrSecTarget[secIdx] = clamped;
	if (fadeTics <= 0.5f || Level->LocalWorldTimer <= 12)
	{
		g_nrSecCur[secIdx] = clamped;
		g_nrSecStep[secIdx] = 1.0f;
	}
	else
	{
		const float span = std::max(0.05f, std::fabs(clamped - g_nrSecCur[secIdx]));
		g_nrSecStep[secIdx] = span / fadeTics;
	}
}

float NR_GetSectorLightMul(FLevelLocals *Level, const sector_t *sec)
{
	if (!Level || !sec || Level != g_nrSecLevel) return 1.0f;
	const int idx = sec->Index();
	if (idx < 0 || idx >= g_nrSecCur.SSize()) return 1.0f;
	return g_nrSecCur[idx];
}

//==========================================================================
//
// Sets up the fog tables
//
//==========================================================================

CUSTOM_CVAR(Int, gl_distfog, 70, CVAR_ARCHIVE | CVAR_GLOBALCONFIG)
{
	for (int i = 0; i < 256; i++)
	{

		if (i < 164)
		{
			distfogtable[0][i] = (float)((gl_distfog >> 1) + (gl_distfog)*(164 - i) / 164);
		}
		else if (i < 230)
		{
			distfogtable[0][i] = (float)((gl_distfog >> 1) - (gl_distfog >> 1)*(i - 164) / (230 - 164));
		}
		else distfogtable[0][i] = 0;

		if (i < 128)
		{
			distfogtable[1][i] = 6.f + (float)((gl_distfog >> 1) + (gl_distfog)*(128 - i) / 48);
		}
		else if (i < 216)
		{
			distfogtable[1][i] = (216.f - i) / ((216.f - 128.f)) * gl_distfog / 10;
		}
		else distfogtable[1][i] = 0;
	}
}

//==========================================================================
//
// Get current light level
//
//==========================================================================

int CalcLightLevel(ELightMode lightmode, int lightlevel, int rellight, bool weapon, int blendfactor, bool weaponPureLightLevel)
{
	int light;

	if (lightlevel <= 0) return 0;

	bool darklightmode = (isDarkLightMode(lightmode)) || (isSoftwareLighting(lightmode) && blendfactor > 0);

	// [Nash] 14 June 2026 - disabled pure light level temporarily. Will be fixed after UZDoom v5.0
	if (darklightmode && lightlevel < 192 && !weapon)
	{
		if (lightlevel > 100)
		{
			light = RoundHalfEven(192.f - (192 - lightlevel)* 1.87f);
			if (light + rellight < 20)
			{
				light = 20 + (light + rellight - 20) / 5;
			}
			else
			{
				light += rellight;
			}
		}
		else
		{
			light = (lightlevel + rellight) / 5;
		}

	}
	else
	{
		light=lightlevel+rellight;
	}

	// Fake contrast should never turn a positive value into 0.
	return clamp(light, 1, 255);
}

//==========================================================================
//
// Get current light color
//
//==========================================================================

PalEntry CalcLightColor(ELightMode lightmode, int light, PalEntry pe, int blendfactor)
{
	int r,g,b;

	if (blendfactor == 0)
	{
		if (isSoftwareLighting(lightmode))
		{
			return pe;
		}

		r = pe.r * light / 255;
		g = pe.g * light / 255;
		b = pe.b * light / 255;
	}
	else
	{
		// This is what Legacy does with colored light in 3D volumes. No, it doesn't really make sense...
		// It also doesn't translate well to software style lighting.
		int mixlight = light * (255 - blendfactor);

		r = (mixlight + pe.r * blendfactor) / 255;
		g = (mixlight + pe.g * blendfactor) / 255;
		b = (mixlight + pe.b * blendfactor) / 255;
	}
	return PalEntry(255, uint8_t(r), uint8_t(g), uint8_t(b));
}

//==========================================================================
//
// calculates the current fog density
//
//	Rules for fog:
//
//  1. If bit 4 of gl_lightmode is set always use the level's fog density.
//     This is what Legacy's GL render does.
//	2. black fog means no fog and always uses the distfogtable based on the level's fog density setting
//	3. If outside fog is defined and the current fog color is the same as the outside fog
//	   the engine always uses the outside fog density to make the fog uniform across the Level->
//	   If the outside fog's density is undefined it uses the level's fog density and if that is
//	   not defined it uses a default of 70.
//	4. If a global fog density is specified it is being used for all fog on the level
//	5. If none of the above apply fog density is based on the light level as for the software renderer.
//
//==========================================================================

float GetFogDensity(FLevelLocals* Level, ELightMode lightmode, int lightlevel, PalEntry fogcolor, int sectorfogdensity, int blendfactor)
{
	float density;

	auto oldlightmode = lightmode;
	if (isSoftwareLighting(lightmode) && blendfactor > 0) lightmode = ELightMode::Doom;	// The blendfactor feature does not work with software-style lighting.

	if (lightmode == ELightMode::DoomLegacy)
	{
		// uses approximations of Legacy's default settings.
		density = Level->fogdensity ? (float)Level->fogdensity : 18;
	}
	else if (sectorfogdensity != 0)
	{
		// case 1: Sector has an explicit fog density set.
		density = (float)sectorfogdensity;
	}
	else if ((fogcolor.d & 0xffffff) == 0)
	{
		// case 2: black fog
		if ((!isDoomSoftwareLighting(lightmode) || blendfactor > 0) && !(Level->flags3 & LEVEL3_NOLIGHTFADE))
		{
			density = distfogtable[lightmode != ELightMode::LinearStandard][hw_ClampLight(lightlevel)];
		}
		else
		{
			density = 0;
		}
	}
	else if (Level->outsidefogdensity != 0 && APART(Level->info->outsidefog) != 0xff && (fogcolor.d & 0xffffff) == (Level->info->outsidefog & 0xffffff))
	{
		// case 3. outsidefogdensity has already been set as needed
		density = (float)Level->outsidefogdensity;
	}
	else  if (Level->fogdensity != 0)
	{
		// case 4: level has fog density set
		density = (float)Level->fogdensity;
	}
	else if (lightlevel < 248)
	{
		// case 5: use light level
		density = (float)clamp<int>(255 - lightlevel, 30, 255);
	}
	else
	{
		density = 0.f;
	}
	return density;
}

//==========================================================================
//
// Check if the current linedef is a candidate for a fog boundary
//
// Requirements for a fog boundary:
// - front sector has no fog
// - back sector has fog
// - at least one of both does not have a sky ceiling.
//
//==========================================================================

bool CheckFog(FLevelLocals* Level, sector_t *frontsector, sector_t *backsector, ELightMode lightmode)
{
	if (frontsector == backsector) return false;	// there can't be a boundary if both sides are in the same sector.

	// Check for fog boundaries. This needs a few more checks for the sectors

	PalEntry fogcolor = frontsector->Colormap.FadeColor;

	if ((fogcolor.d & 0xffffff) == 0)
	{
		return false;
	}
	else if (fogcolor.a != 0)
	{
	}
	else if (Level->outsidefogdensity != 0 && APART(Level->info->outsidefog) != 0xff && (fogcolor.d & 0xffffff) == (Level->info->outsidefog & 0xffffff))
	{
	}
	else  if (Level->fogdensity!=0 || lightmode == ELightMode::DoomLegacy)
	{
		// case 3: level has fog density set
	}
	else
	{
		// case 4: use light level
		if (frontsector->lightlevel >= 248) return false;
	}

	fogcolor = backsector->Colormap.FadeColor;

	if ((fogcolor.d & 0xffffff) == 0)
	{
	}
	else if (Level->outsidefogdensity != 0 && APART(Level->info->outsidefog) != 0xff && (fogcolor.d & 0xffffff) == (Level->info->outsidefog & 0xffffff))
	{
		return false;
	}
	else  if (Level->fogdensity!=0 || lightmode == ELightMode::DoomLegacy)
	{
		// case 3: level has fog density set
		return false;
	}
	else
	{
		// case 4: use light level
		if (backsector->lightlevel < 248) return false;
	}

	// in all other cases this might create more problems than it solves.
	return ((frontsector->GetTexture(sector_t::ceiling)!=skyflatnum ||
			 backsector->GetTexture(sector_t::ceiling)!=skyflatnum));
}
