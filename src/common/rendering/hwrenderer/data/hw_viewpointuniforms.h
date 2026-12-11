/*
** hw_viewpointuniforms.h
**
**
**
**---------------------------------------------------------------------------
**
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#pragma once

#include "matrix.h"
#include <cstddef>

struct HWDrawInfo;

enum class ELightBlendMode : uint8_t
{
	CLAMP = 0,
	CLAMP_COLOR = 1,
	NOCLAMP = 2,

	DEFAULT = CLAMP,
};

struct HWViewpointUniforms
{
	VSMatrix mProjectionMatrix;
	VSMatrix mViewMatrix;
	VSMatrix mNormalViewMatrix;
	FVector4 mCameraPos;
	FVector4 mNrClock = {0,0,0,0};
	FVector4 mNrClockExt = {0,0,0,0};
	FVector4 mNrPlate = {0,0,0,0};
	FVector4 mNrPlateModes = {0,0,0,0};
	FVector4 mNrEnvironment = {0,0,0,0};
	FVector4 mClipLine;

	float mGlobVis = 1.f;
	int mPalLightLevels = 0;
	int mViewHeight = 0;
	float mClipHeight = 0.f;
	float mClipHeightDirection = 0.f;
	int mShadowmapFilter = 1;

	int mLightBlendMode = 0;

	float mThickFogDistance = -1.f;
	float mThickFogMultiplier = 30.f;
	int mBoundedCasterCount = 0;

	void CalcDependencies()
	{
		mNormalViewMatrix.computeNormalMatrix(mViewMatrix);
	}
};

static_assert(offsetof(HWViewpointUniforms, mNrClock) % 16 == 0);
static_assert(offsetof(HWViewpointUniforms, mNrClockExt) == offsetof(HWViewpointUniforms, mNrClock) + 16);
static_assert(offsetof(HWViewpointUniforms, mClipLine) == offsetof(HWViewpointUniforms, mNrEnvironment) + 16);

static_assert(offsetof(HWViewpointUniforms, mNrEnvironment) == offsetof(HWViewpointUniforms, mNrPlateModes) + 16);
