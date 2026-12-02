// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_heavy.h"
#include "nr_heavy_dsp.h"
#include "c_cvars.h"
#include "c_console.h"
#include "c_dispatch.h"
#include "cmdlib.h"
#include "printf.h"
#include "s_music.h"
#include "i_sound.h"
#include "vm.h"
#include <atomic>
#include <chrono>
#include <ctime>
#include <filesystem>
#include <memory>
#include <algorithm>
#include <set>
#include <string>
#include <vector>

namespace {
 std::unique_ptr<NRHeavyDSP> dsp;
 SoundStream* stream=nullptr;
 bool paused=false,failed=false,inited=false;
 std::atomic<SoundStream*> observed{nullptr};
 std::atomic<float> section{0},intensity{1},menace{0},room{0},seed{20261107.f};
 std::atomic<float> gain{1};
 int current=-1;
 std::string lastUnknownName;
 std::atomic<bool> fed{false};
 std::atomic<unsigned long long> calls{0},frames{0},cpuNs{0},wallMaxNs{0},late{0},underruns{0};
 unsigned long long CpuTime(){
#ifdef CLOCK_THREAD_CPUTIME_ID
  timespec t{};clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return (unsigned long long)t.tv_sec*1000000000+t.tv_nsec;
#else
  return (unsigned long long)(std::clock()*(1000000000.0/CLOCKS_PER_SEC));
#endif
 }
 bool Fill(SoundStream*,void* buffer,int bytes,void*){
  auto a=std::chrono::steady_clock::now();auto cpu=CpuTime();int n=bytes/(2*sizeof(float));
  NRScoreInputs p{section.load(),intensity.load(),menace.load(),room.load(),seed.load()};
  dsp->Process(static_cast<float*>(buffer),n,p,S_GetHFComfort());
  auto wall=(unsigned long long)std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-a).count();
  cpuNs.fetch_add(CpuTime()-cpu);calls.fetch_add(1);frames.fetch_add(n);if(wall>n*1000000000ull/48000)late.fetch_add(1);
  auto old=wallMaxNs.load();while(old<wall&&!wallMaxNs.compare_exchange_weak(old,wall)){}
  return true;
 }
 void Stats(){double seconds=frames.load()/48000.;Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),"NR_HEAVY_STATS seconds=%.3f calls=%llu cpu_percent=%.6f max_ms=%.6f late=%llu underruns=%llu\n",seconds,calls.load(),seconds?cpuNs.load()/1e7/seconds:0.,wallMaxNs.load()/1e6,late.load(),underruns.load());}
 void PluginLog(const char* msg,void*){
  if(msg&&msg[0])Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),"%s\n",msg);
 }
 void PrintRegistry(){
  const int count=NRScoreCount();
  for(int i=0;i<count;++i){
   NRScoreInfo info;
   if(!NRScoreGetInfo(i,&info))continue;
   if(info.is_plugin){
    char lufsBuf[48]="";
    if(info.has_lufs)std::snprintf(lufsBuf,sizeof(lufsBuf)," lufs=%.2f",info.lufs_measured);
    Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),
           "NR_SCORE_REGISTRY index=%d name=%s kind=plugin%s gain=%.4f bpm=%.2f%s path=%s\n",
           info.index,info.name.c_str(),info.replaces_builtin?" replaces=builtin":"",
           info.gain,info.bpm,lufsBuf,info.plugin_path.c_str());
   }else{
    Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),
           "NR_SCORE_REGISTRY index=%d name=%s kind=builtin gain=%.4f bpm=%.2f\n",
           info.index,info.name.c_str(),info.gain,info.bpm);
   }
  }
 }
}

// Score bank: select by index (nr_score) or by name (nr_score_name, wins when non-empty).
// Changing either restarts the stream with the selected score.
CVAR(Int,nr_score,0,0)
CVAR(String,nr_score_name,"",0)
// Optional extra plugin directory (or ':' / ';' separated list) scanned after <game dir>/scores/.
CVAR(String,nr_score_dir,"",0)

namespace {
 int ResolveRequestedScore(){
  const char* reqName=nr_score_name;
  if(reqName&&reqName[0]!='\0'){
   const int idx=NRScoreFindByName(reqName);
   if(idx>=0){
    lastUnknownName.clear();
    return idx;
   }
   if(lastUnknownName!=reqName){
    lastUnknownName=reqName;
    Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),
           "NR_SCORE_PLUGIN_WARN: unknown nr_score_name='%s', falling back to nr_score=%d\n",
           reqName,int(nr_score));
   }
  }else{
   lastUnknownName.clear();
  }
  const int count=NRScoreCount();
  return count>0?std::clamp(int(nr_score),0,count-1):0;
 }
}

namespace NRHeavy {
 void Init(){
  if(inited)return;
  inited=true;
  std::vector<std::filesystem::path> dirs;
  if(progdir.IsNotEmpty()){
   dirs.push_back(std::filesystem::path(progdir.GetChars())/"scores");
  }
  std::error_code ec;
  auto cwd=std::filesystem::current_path(ec);
  if(!ec){
   dirs.push_back(cwd/"scores");
  }
  const char* extra=nr_score_dir;
  if(extra&&extra[0]!='\0'){
#ifdef _WIN32
   const char sep=';';
#else
   const char sep=':';
#endif
   std::string s(extra);
   size_t start=0;
   while(start<=s.size()){
    size_t pos=s.find(sep,start);
    std::string item=(pos==std::string::npos)?s.substr(start):s.substr(start,pos-start);
    if(!item.empty())dirs.push_back(std::filesystem::path(item));
    if(pos==std::string::npos)break;
    start=pos+1;
   }
  }
  std::set<std::string> seen;
  for(const auto& d:dirs){
   std::error_code dec;
   auto canon=std::filesystem::weakly_canonical(d,dec);
   std::string key=dec?d.lexically_normal().string():canon.string();
   if(!seen.insert(key).second)continue;
   NRScoreScanDir(d.string().c_str(),PluginLog,nullptr);
  }
  PrintRegistry();
 }
 bool Requested(){auto c=FindCVar("nr_music_mode",nullptr);return fed.load()&&c&&c->GetGenericRep(CVAR_Int).Int==2;}
 void Pause(bool on){if(paused==on)return;paused=on;if(stream)stream->SetPaused(on);}
 void Shutdown(){failed=false;observed.store(nullptr);if(stream){S_StopCustomStream(stream);stream=nullptr;Stats();}dsp.reset();}
 void Update(){
  if(!Requested()||!MusicEnabled()){if(stream||failed)Shutdown();return;}
  if(!inited)Init();
  const int want=ResolveRequestedScore();
  if(stream&&want!=current)Shutdown();
  if(stream){stream->SetVolume(.68f*gain.load());return;}if(failed)return;
  const bool keepPaused=paused;S_StopMusic(true);paused=keepPaused;current=want;dsp=std::make_unique<NRHeavyDSP>(48000,want);if(!dsp->Ready()){dsp.reset();return;}
  calls=0;frames=0;cpuNs=0;wallMaxNs=0;late=0;underruns=0;
  stream=S_CreateCustomStream(16384,48000,2,MusicSamplesFloat,Fill,nullptr,true);
  observed.store(stream);if(stream)stream->SetPaused(paused);
  if(!stream){dsp.reset();failed=true;}
  Printf(static_cast<PrintFlag>(PRINT_LOG|PRINT_NONOTIFY),"NR_HEAVY_START ok=%d rate=48000 mode=2 score=%d name=%s\n",stream!=nullptr,current,NRScoreName(current));
 }
 void Underrun(SoundStream* s){if(observed.load()==s)underruns.fetch_add(1);}
}
DEFINE_ACTION_FUNCTION_NATIVE0(_NRHeavy,SetInputs,nullptr){
 PARAM_PROLOGUE;PARAM_FLOAT(s);PARAM_FLOAT(i);PARAM_FLOAT(m);PARAM_FLOAT(r);PARAM_FLOAT(k);
 section.store(std::clamp(float(s),0.f,299.f));intensity.store(std::clamp(float(i),0.f,1.f));menace.store(std::clamp(float(m),0.f,1.f));room.store(std::clamp(float(r),0.f,5.f));seed.store(std::clamp(float(k),0.f,99999999.f));fed.store(true);return 0;
}
CCMD(nr_heavy_stats){Stats();}
CCMD(nr_score_list){PrintRegistry();}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRHeavy,SetGain,nullptr){PARAM_PROLOGUE;PARAM_FLOAT(g);gain.store(std::clamp(float(g),0.f,1.f));return 0;}
DEFINE_ACTION_FUNCTION_NATIVE0(_NRHeavy,GetBeat,nullptr){PARAM_PROLOGUE;double beat=stream?stream->GetPlayPosition().samplesplayed*NRScoreBPM(current)/(60.*48000.):0;ACTION_RETURN_FLOAT(beat);}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRHeavy,IsPlaying,nullptr){PARAM_PROLOGUE;ACTION_RETURN_BOOL(stream!=nullptr&&!paused&&NRHeavy::Requested()&&MusicEnabled());}
