// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "HvHeavy.h"
#include <memory>
class NRHFComfortFilter;
struct NRScoreInputs { float section=0, intensity=1, menace=0, room=0, seed=20261107; };
// Score bank: index = cvar nr_score. All scores share the five receivers (same names, so the same hashes).
enum { NR_SCORE_COUNT=25 };
const char* NRScoreName(int score);
double NRScoreBPM(int score);
class NRHeavyDSP {
 HeavyContextInterface* context=nullptr;
 NRScoreInputs previous{};
 bool first=true;
 float gain=1;
 double sampleRate=48000.;
 std::unique_ptr<NRHFComfortFilter> comfortFilter;
public:
 explicit NRHeavyDSP(double rate,int score=0);
 ~NRHeavyDSP();
 NRHeavyDSP(const NRHeavyDSP&)=delete;
 NRHeavyDSP& operator=(const NRHeavyDSP&)=delete;
 bool Ready() const {return context!=nullptr;}
 void Process(float* stereo,int frames,const NRScoreInputs& inputs,float hfComfort=0.f);
};
