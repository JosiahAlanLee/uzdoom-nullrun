// REVIEW ONLY: disabled; see ENGINE-9-10-REVIEW.md. Do not register or run.
/*
** nr_osc.zs
**
** Native interfaces for the Null Run OSC event bus and beat clock
** (ENGINE-WISHLIST items 9 and 10).
**
**---------------------------------------------------------------------------
**
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
*/

// The beat/transport clock. When an external clock feeds the engine over
// /nr/clock/* OSC messages the values follow it (interpolated, no jumps);
// otherwise an internal clock runs at nr_clock_tempo.
struct NRClock native
{
	native static double GetBeat();			// continuous beat index
	native static double GetPhase();		// 0..1 within the current beat
	native static double GetBarBeat();		// 0 .. beatsperbar-1 within the bar
	native static int GetBar();				// 1-based bar number
	native static double GetTempo();		// effective BPM
	native static double GetTransportTime();// transport seconds
	native static int GetBeatsPerBar();
	native static bool IsRunning();
	native static bool IsExternal();
}

// Outbound OSC from scripts. NR_OSC.SendEvent(name, a1, a2, a3) sends
// "/nr/script/<name> iii" to the OSC bus (see docs/osc-event-bus.md).
// Incoming events arrive in StaticEventHandler.NetworkProcess with
// e.Name = <name> and e.Args[0..2] = a1..a3.
struct NR_OSC native
{
	native static void SendEvent(String name, int arg1 = 0, int arg2 = 0, int arg3 = 0);
}
