// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Heavy_nr_score.h"
struct NRScoreInputs { float section=0, intensity=1, menace=0, room=0, seed=20261107; };
class NRHeavyDSP {
 HeavyContextInterface* context=nullptr;
 NRScoreInputs previous{};
 bool first=true;
public:
 explicit NRHeavyDSP(double rate);
 ~NRHeavyDSP();
 NRHeavyDSP(const NRHeavyDSP&)=delete;
 NRHeavyDSP& operator=(const NRHeavyDSP&)=delete;
 bool Ready() const {return context!=nullptr;}
 void Process(float* stereo,int frames,const NRScoreInputs& inputs);
};
