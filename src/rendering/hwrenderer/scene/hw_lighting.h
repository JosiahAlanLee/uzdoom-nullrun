/*
** hw_lighting.h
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

#pragma once

#include "c_cvars.h"
#include "v_palette.h"

#include "r_utility.h"

struct Colormap;

EXTERN_CVAR(Int, r_extralight)

inline int hw_ClampLight(int lightlevel)
{
	return clamp(lightlevel, 0, 255);
}

template<bool doClamp = true>
inline int RescaleLightLevel(int lightlevel) // TODO/tidy: move out of hwrenderer namespace
{
	if constexpr(doClamp)
	{
		//max is needed for negative r_extralight values
		return max(int((clamp(lightlevel, 0, 255) / 255.0) * (255.0 - r_extralight)) + r_extralight, 0);
	}
	else
	{
		//max is needed for negative r_extralight values
		return max(int((max(lightlevel, 0) / 255.0) * (255.0 - r_extralight)) + r_extralight, 0);
	}
}

EXTERN_CVAR(Int, gl_weaponlight);
EXTERN_CVAR(Float, nr_light_scale);
EXTERN_CVAR(Float, nr_cave_light);
EXTERN_CVAR(Float, nr_min_visibility);
EXTERN_CVAR(Float, nr_lamp_brightness);

struct FLevelLocals;
struct sector_t;
struct FDynamicLight;
class AActor;

float NR_GetSmoothedLightScale(FLevelLocals *Level);
float NR_GetSectorLightMul(FLevelLocals *Level, const sector_t *sec);
void NR_SetSectorLightMul(FLevelLocals *Level, int secIdx, float targetMul, float fadeTics);
bool NR_IsPlayerOwnedLight(const FDynamicLight *light);
float NR_GetLightEffectiveScale(const FDynamicLight *light);
float NR_GetLightColorScale(const FDynamicLight *light);
float NR_GetLightRadiusScale(const FDynamicLight *light);
double NR_SampleRenderedLight(AActor *self, double x, double y, double z);

inline	int getExtraLight()
{
	return r_viewpoint.extralight * gl_weaponlight;
}
