// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
struct AActor;
struct player_t;
extern bool NR_OSC_Enabled; // cached by nr_osc_port callback, main-thread only
namespace NRPlate { struct ShaderData {float drive[4]{}, modes[4]{};}; extern ShaderData Snapshot; extern bool Active; void Tick(); }
void NR_OSC_Frame();
void NR_OSC_Poll();
void NR_OSC_Shutdown();
void NR_OSC_MapLoaded();
void NR_OSC_KillActive(AActor* a);
inline void NR_OSC_Kill(AActor* a) { if (NR_OSC_Enabled) NR_OSC_KillActive(a); }
void NR_OSC_DamageActive(AActor* a,int n,const char* type);
inline void NR_OSC_Damage(AActor* a,int n,const char* type) { if (NR_OSC_Enabled) NR_OSC_DamageActive(a,n,type); }
void NR_OSC_PlayerDiedActive(int n);
inline void NR_OSC_PlayerDied(int n) { if (NR_OSC_Enabled) NR_OSC_PlayerDiedActive(n); }
void NR_OSC_StateActive(AActor* a);
inline void NR_OSC_State(AActor* a) { if (NR_OSC_Enabled) NR_OSC_StateActive(a); }
void NR_OSC_RoomActive(player_t* p);
inline void NR_OSC_Room(player_t* p) { if (NR_OSC_Enabled) NR_OSC_RoomActive(p); }
void NR_OSC_SendEventActive(const char* name,int a,int b,int c);
inline void NR_OSC_SendEvent(const char* name,int a,int b,int c) { if (NR_OSC_Enabled) NR_OSC_SendEventActive(name,a,b,c); }
namespace NRClock {
void Tick();
struct alignas(16) ShaderData { float clock[4]{}; float ext[4]{}; };
extern ShaderData ShaderSnapshot; // zero while disabled; one coherent publish per frame
void TraceViewpoint(const float* clock,const float* ext); // test build only
}

namespace NREnvironment { void Read(float out[4]); }
