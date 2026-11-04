// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
struct AActor;
struct player_t;
void NR_OSC_Poll();
void NR_OSC_Shutdown();
void NR_OSC_MapLoaded();
void NR_OSC_Kill(AActor*);
void NR_OSC_Damage(AActor*,int,const char*);
void NR_OSC_PlayerDied(int);
void NR_OSC_State(AActor*);
void NR_OSC_Room(player_t*);
void NR_OSC_SendEvent(const char*,int,int,int);
namespace NRClock {
void Tick();
void GetShaderVectors(float* clock,float* ext);
}
