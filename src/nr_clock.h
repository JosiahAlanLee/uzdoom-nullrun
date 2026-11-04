/*
** nr_clock.h
**
** Beat/transport clock for the Null Run fork (ENGINE-WISHLIST item 10).
** Follows an external clock fed over the OSC event bus (/nr/clock/*) and
** falls back to an internal clock running at a cvar tempo. The beat is
** integrated from wall-clock time, so every read is interpolated; there
** are no per-tic steps and no phase jumps: incoming corrections bend the
** tempo by at most a few percent until the phase error drains out.
**
**---------------------------------------------------------------------------
**
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
*/

#pragma once

#include "vectors.h"

// All functions are main-thread only; the clock is fed from the OSC poll
// (D_DoomLoop) and read from ZScript and the renderer.
namespace NRClock
{
	// Call once per frame (from D_DoomLoop, next to NR_OSC_Poll).
	// Cheap: tracks the tempo cvar and the external-clock timeout.
	void Tick();

	// Continuous beat index (fractional). External messages re-anchor it.
	double GetBeat();
	// 0..1 within the current beat.
	double GetPhase();
	// 0 .. beatsperbar-1 within the current bar.
	double GetBarBeat();
	// 1-based bar number.
	int GetBar();
	// Effective tempo in BPM.
	double GetTempo();
	// Transport time in seconds (beat / (tempo/60)).
	double GetTransportTime();
	int GetBeatsPerBar();
	bool IsRunning();
	bool IsExternal();

	// OSC /nr/clock feeds.
	void FeedTempo(double bpm);
	void FeedPhase(double phase);	// 0..1 within the beat
	void FeedBeat(double beat);		// absolute beat index
	void FeedBar(int bar);			// 1-based; re-syncs the bar, keeps beat phase in bar
	void FeedTransport(bool running);
	void SetBeatsPerBar(int n);		// clamped to 1..64

	// (phase, barbeat, bar, tempo) for the ViewpointUBO.uNrClock shader uniform.
	FVector4 GetShaderVector();
}
