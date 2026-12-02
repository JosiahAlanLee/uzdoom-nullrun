#include "nr_heavy_dsp.h"
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <algorithm>
#include <ctime>
static double cpuTime(){
#ifdef CLOCK_THREAD_CPUTIME_ID
 timespec t{};clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+t.tv_nsec/1e9;
#else
 return double(std::clock())/CLOCKS_PER_SEC;
#endif
}
int main(int argc,char** argv){
 if(argc<3)return 2;int seconds=atoi(argv[2]);if(seconds<1||seconds>1200)return 2;
 FILE* f=fopen(argv[1],"wb");if(!f)return 3;NRHeavyDSP dsp(48000,argc>3?atoi(argv[3]):0);if(!dsp.Ready())return 4;NRScoreInputs in;
 const float comfort=argc>4?float(atof(argv[4])):0.f;
 float out[128];double total=0,cpu=0,worst=0;int deadlines=0;long count=0;
 for(long at=0;at<long(seconds)*48000;at+=64){auto a=std::chrono::steady_clock::now();double c0=cpuTime();dsp.Process(out,64,in,comfort);cpu+=cpuTime()-c0;double d=std::chrono::duration<double>(std::chrono::steady_clock::now()-a).count();total+=d;worst=std::max(worst,d);deadlines+=d>64./48000;count++;fwrite(out,sizeof(float),128,f);}
 fclose(f);printf("{\"seconds\":%d,\"cpu_seconds\":%.9f,\"cpu_percent\":%.6f,\"wall_seconds\":%.9f,\"max_callback_ms\":%.6f,\"deadline_misses\":%d,\"callbacks\":%ld}\n",seconds,cpu,cpu/seconds*100,total,worst*1000,deadlines,count);
}
