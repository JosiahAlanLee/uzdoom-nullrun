// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_heavy_dsp.h"
#include "nr_hf_comfort_dsp.h"
#include "Heavy_nr_score.h"
#include "Heavy_nr_todi.h"
#include "Heavy_nr_darbari.h"
#include "Heavy_nr_sindhi.h"
#include "Heavy_nr_simhendra.h"
#include "Heavy_nr_ryukyu_moroder.h"
#include "Heavy_nr_iwato_genesis.h"
#include "Heavy_nr_hirajoshi_ymo.h"
#include "Heavy_nr_gagaku_ebm.h"
#include "Heavy_nr_pelog_kotekan.h"
#include "Heavy_nr_slendro_basic.h"
#include "Heavy_nr_degung_jungle.h"
#include "Heavy_nr_baleganjur_doom.h"
#include "Heavy_nr_hijazkar_muslim.h"
#include "Heavy_nr_saba_chaabi.h"
#include "Heavy_nr_huzzam_aksak.h"
#include "Heavy_nr_gnawa_trance.h"
#include "Heavy_nr_ambassel_grime.h"
#include "Heavy_nr_chahargah_synth.h"
#include "Heavy_nr_rustavi_industrial.h"
#include "Heavy_nr_shopi_electro.h"
#include "Heavy_nr_marwa_void.h"
#include "Heavy_nr_shivaranjani_fm.h"
#include "Heavy_nr_charukeshi_moroder.h"
#include "Heavy_nr_malkauns_abyss.h"
#include "Heavy_nr_croydon_vault.h"
#include "Heavy_nr_thornton_ossuary.h"
#include "Heavy_nr_millwall_furnace.h"
#include "Heavy_nr_plastician_ward.h"
#include <algorithm>
#include <cstring>
// Per-score host gain. Scores 5-24 (arsenal pack, 11-27) render 5-9 LU under the first five at default inputs; gains bring each to about -21.5 LUFS there, measured through nr_heavy_render (arsenal-loudness.txt).
static const struct { const char* name; float gain; double bpm; HeavyContextInterface* (*make)(double,int,int,int); } Scores[NR_SCORE_COUNT]={
 {"bhairav",1.0f,120.0,&hv_nr_score_new_with_options},
 {"todi",4.5f,120.0,&hv_nr_todi_new_with_options},
 {"darbari",3.2f,140.0,&hv_nr_darbari_new_with_options},
 {"sindhi",3.6f,140.0,&hv_nr_sindhi_new_with_options},
 {"simhendra",3.76f,116.0,&hv_nr_simhendra_new_with_options},
 {"ryukyu",2.14f,126.0,&hv_nr_ryukyu_moroder_new_with_options},
 {"iwato",1.88f,132.0,&hv_nr_iwato_genesis_new_with_options},
 {"hirajoshi",1.91f,128.0,&hv_nr_hirajoshi_ymo_new_with_options},
 {"gagaku",2.45f,112.0,&hv_nr_gagaku_ebm_new_with_options},
 {"pelog",1.55f,80.0,&hv_nr_pelog_kotekan_new_with_options},
 {"slendro",1.97f,118.0,&hv_nr_slendro_basic_new_with_options},
 {"degung",1.68f,82.0,&hv_nr_degung_jungle_new_with_options},
 {"baleganjur",1.86f,96.0,&hv_nr_baleganjur_doom_new_with_options},
 {"hijazkar",2.02f,108.0,&hv_nr_hijazkar_muslim_new_with_options},
 {"saba",1.8f,134.0,&hv_nr_saba_chaabi_new_with_options},
 {"huzzam",1.78f,84.0,&hv_nr_huzzam_aksak_new_with_options},
 {"gnawa",1.93f,124.0,&hv_nr_gnawa_trance_new_with_options},
 {"ambassel",2.11f,70.0,&hv_nr_ambassel_grime_new_with_options},
 {"chahargah",2.66f,110.0,&hv_nr_chahargah_synth_new_with_options},
 {"rustavi",2.69f,104.0,&hv_nr_rustavi_industrial_new_with_options},
 {"shopi",2.21f,97.14,&hv_nr_shopi_electro_new_with_options},
 {"marwa",1.86f,106.0,&hv_nr_marwa_void_new_with_options},
 {"shivaranjani",1.91f,130.0,&hv_nr_shivaranjani_fm_new_with_options},
 {"charukeshi",1.8f,122.0,&hv_nr_charukeshi_moroder_new_with_options},
 {"malkauns",1.84f,114.0,&hv_nr_malkauns_abyss_new_with_options},
 {"croydon_vault",0.46f,138.0,&hv_nr_croydon_vault_new_with_options},
 {"thornton_ossuary",0.45f,136.0,&hv_nr_thornton_ossuary_new_with_options},
 {"millwall_furnace",0.40f,130.0,&hv_nr_millwall_furnace_new_with_options},
 {"plastician_ward",0.55f,140.0,&hv_nr_plastician_ward_new_with_options}}; // 12-02 Carbon "Dark Triptych" (thornton/millwall/plastician) via Leviathan Heavy export (dark heavy.rs); host gain to the bank's -21.5 LUFS. // 11-30 Carbon via Leviathan Heavy export (own 6-lane patch set, not the arsenal template); host gain 0.46 = -21.5 LUFS at default inputs (Carbon suggested 1.13 = -13.7 LUFS)
double NRScoreBPM(int score){return score>=0&&score<NR_SCORE_COUNT?Scores[score].bpm:120.;}
const char* NRScoreName(int score){return score>=0&&score<NR_SCORE_COUNT?Scores[score].name:"?";}
NRHeavyDSP::NRHeavyDSP(double rate,int score){
 sampleRate=rate>0.?rate:48000.;
 score=std::clamp(score,0,NR_SCORE_COUNT-1);gain=Scores[score].gain;
 context=Scores[score].make(rate,64,16,0);
}
NRHeavyDSP::~NRHeavyDSP(){if(context)hv_delete(context);}
void NRHeavyDSP::Process(float* out,int frames,const NRScoreInputs& p,float hfComfort){
 if(!context){std::memset(out,0,frames*2*sizeof(float));return;}
 const float values[]={p.section,p.intensity,p.menace,p.room,p.seed};
 const float old[]={previous.section,previous.intensity,previous.menace,previous.room,previous.seed};
 const unsigned ids[]={HV_NR_SCORE_PARAM_IN_NR_SECTION,HV_NR_SCORE_PARAM_IN_NR_INTENSITY,HV_NR_SCORE_PARAM_IN_NR_MENACE,HV_NR_SCORE_PARAM_IN_NR_ROOM,HV_NR_SCORE_PARAM_IN_NR_SEED};
 for(int k=0;k<5;k++)if(first||values[k]!=old[k])hv_sendFloatToReceiver(context,ids[k],values[k]);
 first=false;previous=p;
 // Use the same 64-frame quantum as Pd, also for arbitrary backend buffer sizes.
 for(int at=0;at<frames;){int n=std::min(64,frames-at);hv_processInlineInterleaved(context,nullptr,out+at*2,n);at+=n;}
 if(gain!=1.f)for(int k=0;k<frames*2;k++)out[k]*=gain;
 const float target=NRHFComfortClamp(hfComfort);
 if(target>0.f||comfortFilter){
  if(!comfortFilter)comfortFilter=std::make_unique<NRHFComfortFilter>(sampleRate,2);
  if(!comfortFilter->Process(out,frames,target))comfortFilter.reset();
 }
}
