// REVIEW ONLY: disabled; see ENGINE-9-10-REVIEW.md. Do not register or run.
/*
** nr_clock.cpp
**
** See nr_clock.h.
**
**---------------------------------------------------------------------------
**
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
*/

#include "nr_clock.h"
#include "basics.h"
#include "c_cvars.h"
#include "i_time.h"
#include "vm.h"

#include <algorithm>
#include <cmath>

CVARD(Int, nr_clock_beatsperbar, 4, CVAR_ARCHIVE,
	"Beats per bar for the NR beat clock.");
CVARD(Float, nr_clock_tempo, 120.0, CVAR_ARCHIVE,
	"Tempo (BPM) of the internal NR beat clock. Used while no external clock is active.");
CVARD(Bool, nr_clock_running, true, CVAR_ARCHIVE,
	"Whether the internal NR beat clock runs.");

namespace NRClock
{

static constexpr double MinTempo = 20.0;	// BPM
static constexpr double MaxTempo = 400.0;	// BPM
static constexpr double MaxBend = 0.03;		// max tempo bend for phase pull-in (3%)
static constexpr double ExternalTimeoutMs = 2000.0;	// fall back to internal clock after this

// Anchor representation: at time beatTimeMs the clock reads beatBase beats,
// and advances at beatRate beats per second. This is what makes every read
// interpolated and jump-free.
static double beatBase = 0.0;
static double beatTimeMs = 0.0;
static double beatRate = 2.0;	// beats per second (120 BPM default)

static double stoppedBeat = 0.0;
static bool running = true;
static bool external = false;
static bool inited = false;

static double lastExternalMs = 0.0;
static double lastExternalBeat = 0.0;

static double NowMs()
{
	return I_msTimeF();
}

// The continuously integrated beat. When stopped it is frozen.
static double CurrentBeat()
{
	if (!running) return stoppedBeat;
	return beatBase + (NowMs() - beatTimeMs) * beatRate / 1000.0;
}

// Move the anchor to "now" without changing the beat value: no jump.
static void Rebase(double beat)
{
	beatBase = beat;
	beatTimeMs = NowMs();
}

static double ClampRate(double rate)
{
	return clamp(rate, MinTempo / 60.0, MaxTempo / 60.0);
}

static double InternalRate()
{
	return ClampRate((double)nr_clock_tempo / 60.0);
}

static void EnsureInit()
{
	if (inited) return;
	inited = true;
	running = nr_clock_running;
	beatRate = InternalRate();
	beatBase = 0.0;
	beatTimeMs = NowMs();
	stoppedBeat = 0.0;
}

void Tick()
{
	EnsureInit();
	if (running != (bool)nr_clock_running && !external)
	{
		// Follow the running cvar like a transport button.
		if (nr_clock_running)
		{
			Rebase(stoppedBeat);
			running = true;
		}
		else
		{
			stoppedBeat = CurrentBeat();
			running = false;
		}
	}
	if (!external)
	{
		// Internal clock follows the tempo cvar, without jumps.
		double wanted = InternalRate();
		if (wanted != beatRate)
		{
			Rebase(CurrentBeat());
			beatRate = wanted;
		}
	}
	else if (NowMs() - lastExternalMs > ExternalTimeoutMs)
	{
		// The external clock went silent: fall back to the internal tempo.
		external = false;
		Rebase(CurrentBeat());
		beatRate = InternalRate();
	}
}

double GetBeat()
{
	EnsureInit();
	return CurrentBeat();
}

double GetPhase()
{
	double b = GetBeat();
	return b - floor(b);
}

double GetBarBeat()
{
	double b = GetBeat();
	return fmod(b, (double)GetBeatsPerBar());
}

int GetBar()
{
	double b = GetBeat();
	return (int)floor(b / (double)GetBeatsPerBar()) + 1;
}

double GetTempo()
{
	EnsureInit();
	return beatRate * 60.0;
}

double GetTransportTime()
{
	EnsureInit();
	return GetBeat() / beatRate;
}

int GetBeatsPerBar()
{
	return max(1, (int)nr_clock_beatsperbar);
}

bool IsRunning()
{
	EnsureInit();
	return running;
}

bool IsExternal()
{
	EnsureInit();
	return external;
}

void FeedTempo(double bpm)
{
	EnsureInit();
	if (!std::isfinite(bpm) || bpm <= 0.0) return;
	// Keep the current beat, adopt the new tempo.
	Rebase(CurrentBeat());
	beatRate = ClampRate(bpm / 60.0);
	external = true;
	lastExternalMs = NowMs();
}

void FeedBeat(double beat)
{
	EnsureInit();
	if (!std::isfinite(beat)) return;
	double now = NowMs();
	if (!external)
	{
		// First external beat: adopt it, starting from the internal tempo so
		// the first interval after the message is sane.
		external = true;
		beatBase = beat;
		beatTimeMs = now;
		beatRate = InternalRate();
		lastExternalMs = now;
		lastExternalBeat = beat;
		running = true;
		return;
	}

	// Phase error before re-anchoring: this is what the PLL drains.
	double predicted = beatBase + (now - beatTimeMs) * beatRate / 1000.0;
	double error = beat - predicted;

	// Re-anchor to the reported beat: the phase snaps to the message
	// (the external clock is authoritative), so the value itself never
	// jumps backwards from the renderer's point of view.
	beatBase = beat;
	beatTimeMs = now;

	// Low-pass the measured tempo.
	double dt = now - lastExternalMs;
	double db = beat - lastExternalBeat;
	if (dt > 0.5 && dt < 4000.0 && db >= 0.0 && db <= 256.0)
	{
		double measured = db * 1000.0 / dt;
		beatRate += (measured - beatRate) * 0.20;
	}

	// Drift correction: bend the tempo slightly against the residual phase
	// error so a consistently late/early client converges with no jumps.
	double bend = clamp(error * 0.1, -MaxBend, MaxBend);
	beatRate = ClampRate(beatRate * (1.0 + bend));

	lastExternalMs = now;
	lastExternalBeat = beat;
	running = true;
}

void FeedPhase(double phase)
{
	EnsureInit();
	if (!std::isfinite(phase) || phase < 0.0 || phase >= 1.0) return;
	double nowBeat = CurrentBeat();
	double whole = floor(nowBeat);
	// A small phase right after a large phase means a new beat started.
	if (nowBeat - whole > 0.5 && phase < 0.5) whole += 1.0;
	FeedBeat(whole + phase);
}

void FeedBar(int bar)
{
	EnsureInit();
	if (bar < 1) return;
	// Re-sync the bar but keep the position within the bar: the beat phase
	// inside the bar is preserved, the absolute beat is re-anchored.
	int bpb = GetBeatsPerBar();
	double b = CurrentBeat();
	double target = (double)(bar - 1) * (double)bpb + fmod(b, (double)bpb);
	beatBase = target;
	beatTimeMs = NowMs();
	lastExternalMs = NowMs();
	external = true;
	running = true;
}

void FeedTransport(bool wantrunning)
{
	EnsureInit();
	if (wantrunning == running) return;
	if (wantrunning)
	{
		Rebase(stoppedBeat);
		running = true;
	}
	else
	{
		stoppedBeat = CurrentBeat();
		running = false;
	}
	lastExternalMs = NowMs();
}

void SetBeatsPerBar(int n)
{
	nr_clock_beatsperbar = clamp(n, 1, 64);
}

FVector4 GetShaderVector()
{
	EnsureInit();
	double beat = GetBeat();
	double bpb = (double)GetBeatsPerBar();
	double barBeat = fmod(beat, bpb);
	return FVector4(
		(float)(beat - floor(beat)),	// phase within beat
		(float)barBeat,					// beat within bar
		(float)((int)floor(beat / bpb) + 1),	// bar (1-based)
		(float)GetTempo());
}

} // namespace NRClock

//==========================================================================
//
// ZScript interface (struct NRClock in wadsrc/static/zscript/engine/nr_osc.zs)
//
//==========================================================================

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetBeat, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_FLOAT(NRClock::GetBeat());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetPhase, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_FLOAT(NRClock::GetPhase());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetBarBeat, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_FLOAT(NRClock::GetBarBeat());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetBar, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_INT(NRClock::GetBar());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetTempo, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_FLOAT(NRClock::GetTempo());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetTransportTime, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_FLOAT(NRClock::GetTransportTime());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, GetBeatsPerBar, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_INT(NRClock::GetBeatsPerBar());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, IsRunning, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_BOOL(NRClock::IsRunning());
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock, IsExternal, nullptr)
{
	PARAM_PROLOGUE;
	ACTION_RETURN_BOOL(NRClock::IsExternal());
}
