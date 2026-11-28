// Passive timing only. Chain to the existing capture bridge; count every GL swap,
// including those for which its 16ms image-readback throttle produces no picture.
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <ctime>
static FILE* logFile;static unsigned long long previous;
extern "C" void SDL_GL_SwapWindow(void* window){
 static auto next=(void(*)(void*))dlsym(RTLD_NEXT,"SDL_GL_SwapWindow");next(window);
 const char* path=getenv("NRAI_SWAP_LOG");if(!path)return;
 if(!logFile){logFile=fopen(path,"w");if(logFile){setvbuf(logFile,nullptr,_IOFBF,65536);fputs("stamp_ns,dt_ns\n",logFile);}}
 timespec t;clock_gettime(CLOCK_MONOTONIC,&t);unsigned long long now=(unsigned long long)t.tv_sec*1000000000ULL+t.tv_nsec;
 if(logFile&&previous)fprintf(logFile,"%llu,%llu\n",now,now-previous);previous=now;
}
__attribute__((destructor)) static void finish(){if(logFile)fclose(logFile);}
