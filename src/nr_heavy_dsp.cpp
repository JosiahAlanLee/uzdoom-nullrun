// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_heavy_dsp.h"
#include <algorithm>
#include <cstring>
NRHeavyDSP::NRHeavyDSP(double rate):context(hv_nr_score_new_with_options(rate,64,16,0)){}
NRHeavyDSP::~NRHeavyDSP(){if(context)hv_nr_score_free(context);}
void NRHeavyDSP::Process(float* out,int frames,const NRScoreInputs& p){
 if(!context){std::memset(out,0,frames*2*sizeof(float));return;}
 const float values[]={p.section,p.intensity,p.menace,p.room,p.seed};
 const float old[]={previous.section,previous.intensity,previous.menace,previous.room,previous.seed};
 const unsigned ids[]={HV_NR_SCORE_PARAM_IN_NR_SECTION,HV_NR_SCORE_PARAM_IN_NR_INTENSITY,HV_NR_SCORE_PARAM_IN_NR_MENACE,HV_NR_SCORE_PARAM_IN_NR_ROOM,HV_NR_SCORE_PARAM_IN_NR_SEED};
 for(int k=0;k<5;k++)if(first||values[k]!=old[k])hv_sendFloatToReceiver(context,ids[k],values[k]);
 first=false;previous=p;
 // Use the same 64-frame quantum as Pd, also for arbitrary backend buffer sizes.
 for(int at=0;at<frames;){int n=std::min(64,frames-at);hv_processInlineInterleaved(context,nullptr,out+at*2,n);at+=n;}
}
