/*
** nr_osc.h
**
** Null Run external event bus: a small built-in OSC (Open Sound Control)
** server and client on UDP over loopback (ENGINE-WISHLIST item 9).
**
** Inbound address space (whitelisted, see docs/osc-event-bus.md):
**   /nr/cvar/<name>   set a cvar flagged CVAR_NROSC (i/f/s)
**   /nr/event/<name>  dispatched to StaticEventHandler.NetworkProcess (iii)
**   /nr/clock/*       beat/transport clock feeds (see nr_clock.h)
** Anything else, including console commands, is rejected.
**
** Outbound: game events are sent as OSC to the address of the most recent
** inbound packet ("reply to sender"), or to nr_osc_send_port when set.
**
** Everything runs on the main thread: NR_OSC_Poll() is called once per
** frame from D_DoomLoop. Queues are bounded by fixed per-frame caps and a
** fixed packet buffer; no allocation happens in the render path.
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

#include "name.h"

class AActor;
class FState;
struct FLevelLocals;
struct player_t;

// Called once per frame from D_DoomLoop (before TryRunTics).
void NR_OSC_Poll();

// Outbound game events. Each is a no-op unless the bus is on and the
// matching bit in nr_osc_events is set. All skip anything that is not
// happening in primaryLevel (hub/other levels are ignored).
enum
{
	NREV_MAPLOAD = 1,		// /nr/game/map_load
	NREV_KILL = 2,			// /nr/game/kill
	NREV_PLAYERDAMAGE = 4,	// /nr/game/player_damage
	NREV_STATE = 8,			// /nr/game/state
	NREV_ROOM = 16,			// /nr/game/room_enter
	NREV_PLAYERDIED = 32,	// /nr/game/player_died
};

void NR_OSC_MapLoaded(FLevelLocals* level);
void NR_OSC_ThingDied(AActor* actor, AActor* inflictor);
void NR_OSC_PlayerDamaged(AActor* actor, AActor* source, int damage, FName mod);
void NR_OSC_PlayerDied(int playernum);
void NR_OSC_StateChanged(AActor* actor, FState* state);
void NR_OSC_RoomEntered(player_t* player);

// ZScript send: NR_OSC.SendEvent(name, a1, a2, a3) -> /nr/script/<name> iii.
// Not masked by nr_osc_events (the script asked for it explicitly).
void NR_OSC_SendScriptEvent(const char* name, int a1, int a2, int a3);
