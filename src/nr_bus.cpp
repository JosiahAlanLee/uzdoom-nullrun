// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_bus.h"
#include "nr_osc.h"
#include "nr_clock.h"
#include "nr_limits.h"
#include "c_cvars.h"
#include "c_console.h"
#include "i_time.h"
#include "doomstat.h"
#include "g_levellocals.h"
#include "events.h"
#include "actor.h"
#include "d_player.h"
#include "info.h"
#include "version.h"
#include "vm.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <climits>
#ifdef _WIN32
#include <winsock2.h>
using NRSocket=SOCKET;
static constexpr NRSocket Invalid=INVALID_SOCKET;
#else
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <netinet/in.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
using NRSocket=int;
static constexpr NRSocket Invalid=-1;
#endif

#ifdef NR_OSC_TEST_PROBE
EXTERN_CVAR(Bool,nr_test_profileoff)
EXTERN_CVAR(Bool,nr_test_traceclock)
static uint64_t profileTicks=0,profileViews=0;
static double profileMs=0;
#endif
bool NR_OSC_Enabled=false;
namespace NRClock { ShaderData ShaderSnapshot; }
EXTERN_CVAR(Int,nr_osc_port)
CVAR(Int,nr_osc_send_port,0,CVAR_ARCHIVE)
CVAR(Int,nr_osc_events,0,CVAR_ARCHIVE|CVAR_NROSC)
CVAR(Bool,nr_osc_debug,false,CVAR_ARCHIVE)
CVAR(Bool,nr_osc_bind_any,false,0)
CVAR(Float,nr_clock_tempo,120.0f,CVAR_ARCHIVE|CVAR_NROSC)
CVAR(Int,nr_clock_beatsperbar,4,CVAR_ARCHIVE|CVAR_NROSC)
CVAR(Bool,nr_clock_running,true,CVAR_ARCHIVE|CVAR_NROSC)

namespace {
NRSocket sock=Invalid;
sockaddr_in sender{};
bool haveSender=false;
// Once a hard drain bound is hit, finish discarding that backlog in later frames.
bool drainPending=false;
double nextOpen=0;
uint64_t accepted=0,rejected=0,droppedIn=0,droppedOut=0;
int peakKernel=0,session=0;
int runId=0;
bool runIdSet=false;
NRClock::Clock clockCore;
NRClock::Snapshot cachedClock{};
using NRBounds::Slot;
NRBounds::Ring queue;
struct Room { FLevelLocals* level=nullptr; sector_t* sector=nullptr; } rooms[MAXPLAYERS];
struct Warning { uint64_t total=0; double next=-1; } warnings[40];
const char* parseReasons[]={"ok","empty","oversized","bundles are not supported","address","typetag","padding","string","truncated","trailing-bytes","nonfinite","too-many-args","unsupported-type"};
const char* rejectReasons[]={"unsupported-address","bad-name","bad-args","range","not-in-level","late","out-of-window","unknown-cvar","not-writable","write-protected","cheat-gated","type-mismatch","bad-value","no-clock-anchor","nonfinite"};
bool warn(unsigned cat) { auto& w=warnings[cat];++w.total;double t=I_msTimeF();if(t<w.next)return false;w.next=t+NR_OSC_WARN_THROTTLE_MS;return true; }
void reject(const char* addr,const char* reason) {
    ++rejected;unsigned k=0;for(;k<14 && strcmp(reason,rejectReasons[k]);++k){}
    if(warn(13+k))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: rejected %s: %s (total=%llu)\n",addr,reason,(unsigned long long)warnings[13+k].total);
}
void malformed(NRParseResult r) {++rejected;auto k=unsigned(r);if(warn(k))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: dropped malformed packet: %s (total=%llu)\n",parseReasons[k],(unsigned long long)warnings[k].total);}
int err() {
#ifdef _WIN32
return WSAGetLastError();
#else
return errno;
#endif
}
void closeSocket(NRSocket s) {
#ifdef _WIN32
closesocket(s);
#else
close(s);
#endif
}
void socketError(int code) { if(warn(32))Printf("NR_OSC: socket error %d; OSC bus disabled (total=%llu)\n",code,(unsigned long long)warnings[32].total); }
NRBounds::Rolling inbound,outbound,debug;
NRBounds::Bucket buckets[8];
bool debugLine() {
    if(!nr_osc_debug)return false;
    if(debug.take(I_msTimeF(),NR_OSC_DEBUG_LIMIT))return true;
    if(warn(35))Printf("NR_OSC: debug output suppressed (total=%llu)\n",(unsigned long long)warnings[35].total);
    return false;
}
constexpr int rates[]={4,64,100,60,50,64,128,16};
bool recipient(sockaddr_in& dest) {
    int p=nr_osc_send_port;
    if(p>0 && p<=65535) {dest={};dest.sin_family=AF_INET;dest.sin_addr.s_addr=htonl(INADDR_LOOPBACK);dest.sin_port=htons(p);return true;}
    if(!haveSender)return false;
    dest=sender;return true;
}
bool ready(int type,int bit) {
    if(nr_osc_port<=0 || nr_osc_port>65535 || sock==Invalid)return false;
    if(bit && !(int(nr_osc_events)&bit))return false;
    sockaddr_in dest;if(!recipient(dest))return false;
    if(!buckets[type].take(I_msTimeF(),rates[type])) {
        ++droppedOut;if(warn(31))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: outbound rate limit reached; dropping (total=%llu)\n",(unsigned long long)warnings[31].total);return false;
    }
    return true;
}
void enqueue(const NR_OSC_Message& m) {
    // Serialize off-ring: oversized messages cannot overwrite a live slot.
    Slot s; s.n=NR_OSC_Encode(m,s.bytes,sizeof(s.bytes));
    if(!s.n){++droppedOut;return;}
    if(queue.push(s)) {
        ++droppedOut;
        if(warn(30))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: outbound queue full; dropping oldest (total=%llu)\n",(unsigned long long)warnings[30].total);
    }
}
NR_OSC_Message message(const char* addr,const char* tags) {NR_OSC_Message m;m.address=addr;strcpy(m.tags,tags);m.nargs=int(strlen(tags));return m;}
bool safeName(char (&dest)[256],const char* src) {
    size_t n=0;
    for(;src[n] && n<255;++n) {unsigned char c=src[n];dest[n]=c>=32 && c<=126?c:'?';}
    if(src[n]) {++droppedOut;return false;}
    dest[n]=0;if(!n)strcpy(dest,"?");
    return true;
}
void mapReply(bool hello=false) {
    if(!ready(0,hello?0:1))return;
    auto m=message("/nr/game/map_load","sii");char name[256];if(!safeName(name,primaryLevel->MapName.GetChars()))return;m.s[0]=name;m.i[1]=runId;m.i[2]=session;enqueue(m);
}
void syncClock() {
    clockCore.internalTempo=nr_clock_tempo;clockCore.internalRunning=nr_clock_running;clockCore.bpb=nr_clock_beatsperbar;
    static bool warned=false;
    if(!std::isfinite(clockCore.internalTempo) && !warned){Printf("NRClock: nr_clock_tempo is not finite; using 120\n");warned=true;}
    clockCore.Init(I_msTimeF());
}
const char* cvarWrite(const NR_OSC_Message& m,bool apply) {
    const char* name=m.address+9;
    if(!NR_OSC_ValidName(name))return "bad-name";
    if(m.nargs!=1)return "bad-args";
    auto* c=FindCVar(name,nullptr);if(!c)return "unknown-cvar";
    int flags=c->GetFlags();if(!(flags&CVAR_NROSC))return "not-writable";
    if(flags&CVAR_NOSET)return "write-protected";
    if(flags&CVAR_CHEAT)return "cheat-gated";
    auto t=c->GetRealType();UCVarValue v{};
    if(t==CVAR_Int || t==CVAR_Color){if(m.tags[0]!='i')return "type-mismatch";v.Int=m.i[0];}
    else if(t==CVAR_Bool){if(m.tags[0]!='i')return "type-mismatch";if(m.i[0]!=0 && m.i[0]!=1)return "range";v.Bool=m.i[0]!=0;}
    else if(t==CVAR_Float){if(m.tags[0]!='f')return "type-mismatch";v.Float=float(m.f[0]);}
    else if(t==CVAR_String){if(m.tags[0]!='s')return "type-mismatch";v.String=m.s[0];}
    else return "type-mismatch";
    if((!strcmp(name,"nr_osc_events") && (m.i[0]<0 || m.i[0]>63)) ||
       (!strcmp(name,"nr_clock_beatsperbar") && (m.i[0]<1 || m.i[0]>64)) ||
       (!strcmp(name,"nr_clock_tempo") && (m.f[0]<20 || m.f[0]>400)))return "range";
    if(apply)c->SetGenericRep(v,t);
    return nullptr;
}
// Validation is transactional: no state/recipient change until all gates pass.
const char* dispatch(const NR_OSC_Message& m,bool apply,double t) {
    const char* a=m.address;
    if(!strncmp(a,"/nr/cvar/",9))return cvarWrite(m,apply);
    if(!strncmp(a,"/nr/event/",10)) {
        if(!NR_OSC_ValidName(a+10))return "bad-name";
        if(m.nargs>3)return "bad-args";
        for(int i=0;i<m.nargs;++i)if(m.tags[i]!='i')return "bad-args";
        if(gamestate!=GS_LEVEL || !primaryLevel)return "not-in-level";
        if(apply)primaryLevel->localEventManager->Console(consoleplayer,a+10,m.i[0],m.i[1],m.i[2],false,false);
        return nullptr;
    }
    if(!strncmp(a,"/nr/clock/",10)) {
        const char* sub=a+10;
        syncClock();auto copy=clockCore;auto& c=apply?clockCore:copy;
        if(!strcmp(sub,"transport")) {
            if(m.nargs!=1 || (m.tags[0]!='i' && m.tags[0]!='s'))return "bad-args";
            bool run;
            if(m.tags[0]=='i'){if(m.i[0]<0 || m.i[0]>1)return "range";run=m.i[0]!=0;}
            else {if(strcmp(m.s[0],"start") && strcmp(m.s[0],"stop"))return "range";run=!strcmp(m.s[0],"start");}
            c.FeedTransport(t,run);return nullptr;
        }
        if(!strcmp(sub,"bar") || !strcmp(sub,"beatsperbar")) {
            if(m.nargs!=1 || m.tags[0]!='i')return "bad-args";
            if(!strcmp(sub,"bar"))return c.FeedBar(t,m.i[0]);
            const char* e=c.FeedBeatsPerBar(m.i[0]);if(!e && apply)nr_clock_beatsperbar=m.i[0];return e;
        }
        if(strcmp(sub,"beat") && strcmp(sub,"phase") && strcmp(sub,"seek") && strcmp(sub,"tempo"))return "unsupported-address";
        if(m.nargs!=1 || m.tags[0]!='f')return "bad-args";
        if(!strcmp(sub,"beat"))return c.FeedBeat(t,m.f[0]);
        if(!strcmp(sub,"phase"))return c.FeedPhase(t,m.f[0]);
        if(!strcmp(sub,"seek"))return c.FeedSeek(t,m.f[0]);
        return c.FeedTempo(t,m.f[0]);
    }
    if(strcmp(a,"/nr/hello") && strcmp(a,"/nr/status") && strcmp(a,"/nr/subscribe") && strcmp(a,"/nr/unsubscribe"))return "unsupported-address";
    if(m.nargs)return "bad-args";
    if(!apply)return nullptr;
    if(!strcmp(a,"/nr/unsubscribe")){haveSender=false;queue.clear();return nullptr;}
    if(!strcmp(a,"/nr/hello")) {
        if(ready(7,0)){auto reply=message("/nr/hello_ack","iis");reply.i[0]=2;reply.i[1]=runId;reply.s[2]=GAMENAME " " VERSIONSTR;enqueue(reply);}
        if(gamestate==GS_LEVEL && primaryLevel)mapReply(true);
    }
    else if(!strcmp(a,"/nr/status") && ready(7,0)) {
        syncClock();auto s=clockCore.Read(I_msTimeF());auto reply=message("/nr/status","iiiiiiiff");
        // Saturate wire counters rather than overflowing signed integer conversions.
        auto wire=[](uint64_t n){return int32_t(std::min(n,uint64_t(INT_MAX)));};
        reply.i[0]=wire(accepted);reply.i[1]=wire(rejected);reply.i[2]=wire(droppedIn);reply.i[3]=wire(droppedOut);
        reply.i[4]=queue.count;reply.i[5]=peakKernel;reply.i[6]=int(s.running)|int(s.external)<<1|4|8;
        reply.f[7]=s.beat;reply.f[8]=s.tempo;enqueue(reply);peakKernel=0;
    }
    return nullptr;
}
void openSocket() {
    double t=I_msTimeF();if(t<nextOpen)return;nextOpen=t+NR_OSC_SOCKET_RETRY_MS;
    NRSocket s=socket(AF_INET,SOCK_DGRAM,0);if(s==Invalid){socketError(err());return;}
    sockaddr_in a{};a.sin_family=AF_INET;a.sin_port=htons(int(nr_osc_port));a.sin_addr.s_addr=htonl(nr_osc_bind_any?INADDR_ANY:INADDR_LOOPBACK);
    if(bind(s,reinterpret_cast<sockaddr*>(&a),sizeof(a))) {
        closeSocket(s);if(warn(33))Printf("NR_OSC: could not bind 127.0.0.1:%d (in use?); OSC bus disabled (total=%llu)\n",int(nr_osc_port),(unsigned long long)warnings[33].total);return;
    }
#ifdef _WIN32
    u_long one=1;bool nonblock=ioctlsocket(s,FIONBIO,&one)==0;
#else
    int flags=fcntl(s,F_GETFL);bool nonblock=flags>=0 && fcntl(s,F_SETFL,flags|O_NONBLOCK)==0;
    if(nonblock){int verify=fcntl(s,F_GETFL);nonblock=verify>=0 && (verify&O_NONBLOCK);}
#endif
    if(!nonblock){int code=err();closeSocket(s);socketError(code);return;}
    if(!runIdSet){runId=int(uint64_t(I_msTimeF())&0x7fffffff);runIdSet=true;}
    sock=s;accepted=rejected=droppedIn=droppedOut=0;peakKernel=0;
    for(auto& w:warnings)w={};
    for(auto& b:buckets)b={};
    inbound={};outbound={};debug={};
    if(nr_osc_bind_any)Printf(TEXTCOLOR_RED "NR_OSC: WARNING: nr_osc_bind_any is set; the OSC bus listens on ALL interfaces (security risk)\n");
    if(nr_osc_debug)Printf("NR_OSC: listening on 127.0.0.1:%d\n",int(nr_osc_port));
}
}
CUSTOM_CVAR(Int,nr_osc_port,0,0) {
    NR_OSC_Shutdown();
    NR_OSC_Enabled = self > 0 && self <= 65535;
    if(self < 0 || self > 65535)
        if(warn(34))Printf("NR_OSC: nr_osc_port must be 0..65535; OSC bus disabled (total=%llu)\n",(unsigned long long)warnings[34].total);
}
void NR_OSC_Shutdown() {
#ifdef NR_OSC_TEST_PROBE
    if(nr_test_profileoff)
        Printf("NR_OFF_PROFILE ticks=%llu views=%llu clock_ms=%.9f\n",(unsigned long long)profileTicks,(unsigned long long)profileViews,profileMs);
    profileTicks=profileViews=0;profileMs=0;
#endif
    if(sock!=Invalid)closeSocket(sock);
    sock=Invalid;haveSender=false;drainPending=false;queue.clear();nextOpen=0;
    for(auto& room:rooms)room={};
    NR_OSC_Enabled=false;NRClock::ShaderSnapshot={};cachedClock={};clockCore={};
}
void NR_OSC_Poll() {
    int port=nr_osc_port;
    if(!port)return;
    if(port<0 || port>65535){if(warn(34))Printf("NR_OSC: nr_osc_port must be 0..65535; OSC bus disabled (total=%llu)\n",(unsigned long long)warnings[34].total);return;}
    if(sock==Invalid)openSocket();
    if(sock==Invalid)return;
#ifdef _WIN32
    u_long pending=0;if(ioctlsocket(sock,FIONREAD,&pending)==0)peakKernel=std::max(peakKernel,int(std::min(pending,u_long(INT_MAX))));
#else
    int pending=0;if(ioctl(sock,FIONREAD,&pending)==0)peakKernel=std::max(peakKernel,pending);
#endif
    static uint8_t buf[NR_OSC_MAX_PACKET];unsigned packets=drainPending?NR_OSC_MAX_PACKETS_PER_FRAME:0,events=0,drained=0;
    int reads=0;
    for(;reads<NR_OSC_MAX_READS_PER_FRAME;++reads) {
        sockaddr_in from{};
#ifdef _WIN32
        int len=sizeof(from);int n=recvfrom(sock,reinterpret_cast<char*>(buf),sizeof(buf),0,reinterpret_cast<sockaddr*>(&from),&len);
#else
        socklen_t len=sizeof(from);int n=int(recvfrom(sock,buf,sizeof(buf),MSG_TRUNC,reinterpret_cast<sockaddr*>(&from),&len));
#endif
        if(n<0){int e=err();
#ifdef _WIN32
            if(e==WSAEWOULDBLOCK){drainPending=false;break;}
            if(e==WSAEMSGSIZE)n=NR_OSC_MAX_PACKET+1;
            else if(e==WSAECONNRESET){++droppedIn;continue;}
#else
            if(e==EAGAIN || e==EWOULDBLOCK){drainPending=false;break;}
            if(e==ECONNRESET || e==ECONNREFUSED){++droppedIn;continue;}
#endif
            else {socketError(e);auto heldClock=clockCore;NR_OSC_Shutdown();clockCore=heldClock;NR_OSC_Enabled=nr_osc_port>0 && nr_osc_port<=65535;nextOpen=I_msTimeF()+NR_OSC_SOCKET_RETRY_MS;return;}
        }
        if(packets++>=NR_OSC_MAX_PACKETS_PER_FRAME){++droppedIn;++drained;continue;}
        NR_OSC_Message m;auto r=NR_OSC_ParsePacket(buf,size_t(n),m);
        if(r!=NRParseResult::Ok){malformed(r);continue;}
        double dispatchMs=I_msTimeF();
        const char* e=dispatch(m,false,dispatchMs);if(e){reject(!strcmp(e,"bad-name")?"<invalid>":m.address,e);continue;}
        if(events>=NR_OSC_MAX_EVENTS_PER_FRAME || !inbound.take(I_msTimeF(),NR_OSC_IN_RATE_LIMIT)) {
            ++droppedIn;if(warn(29))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: inbound rate limit reached; dropping (total=%llu)\n",(unsigned long long)warnings[29].total);continue;
        }
        ++events;++accepted;sender=from;haveSender=true;
        dispatch(m,true,dispatchMs);
        // A trusted cvar callback or mod handler may change the listener.
        if(sock==Invalid || !NR_OSC_Enabled)return;
        if(debugLine())Printf("NR_OSC: got %s (%d args)\n",m.address,m.nargs);
    }
    if(reads==NR_OSC_MAX_READS_PER_FRAME)drainPending=true;
    if(drained && warn(28))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: per-frame inbound packet cap reached; drained %u (total=%llu)\n",drained,(unsigned long long)warnings[28].total);
    for(int sent=0;queue.count && sent<NR_OSC_MAX_OUT_PER_FRAME;++sent) {
        Slot& s=queue.front();sockaddr_in dest;
        if(!recipient(dest))++droppedOut;
        else if(!outbound.take(I_msTimeF(),NR_OSC_OUT_RATE_LIMIT)) {
            ++droppedOut;
            if(warn(31))Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,"NR_OSC: outbound rate limit reached; dropping (total=%llu)\n",(unsigned long long)warnings[31].total);
        }
        else {
#ifdef _WIN32
            int n=sendto(sock,reinterpret_cast<const char*>(s.bytes),int(s.n),0,reinterpret_cast<sockaddr*>(&dest),sizeof(dest));
#else
            int n=int(sendto(sock,s.bytes,s.n,0,reinterpret_cast<sockaddr*>(&dest),sizeof(dest)));
#endif
            if(n!=int(s.n))++droppedOut;
            else if(debugLine())Printf("NR_OSC: sent %s (%d bytes)\n",reinterpret_cast<const char*>(s.bytes),n);
        }
        queue.pop();
    }
}
void NR_OSC_MapLoaded() {++session;for(auto& r:rooms)r={};mapReply();}
void NR_OSC_KillActive(AActor* a) {
    if(!ready(1,2) || !a || a->player)return;
    auto m=message("/nr/game/kill","si");char name[256];if(!safeName(name,a->GetClass()->TypeName.GetChars()))return;m.s[0]=name;m.i[1]=a->tid;enqueue(m);
}
void NR_OSC_DamageActive(AActor* a,int damage,const char* mod) {
    if(!ready(2,4) || !a || !a->player)return;
    auto m=message("/nr/game/player_damage","iisi");char name[256];if(!safeName(name,mod))return;m.i[0]=int(a->player-players);m.i[1]=damage;m.s[2]=name;m.i[3]=a->health;enqueue(m);
}
void NR_OSC_PlayerDiedActive(int n) {
    if(n<0 || n>=int(MAXPLAYERS))return;
    rooms[n]={};if(!ready(5,32))return;
    auto m=message("/nr/game/player_died","i");m.i[0]=n;enqueue(m);
}
void NR_OSC_StateActive(AActor* a) {
    if(!ready(3,8) || !a || a->Level!=primaryLevel)return;
    auto m=message("/nr/game/state","sis");char name[256],state[256];if(!safeName(name,a->GetClass()->TypeName.GetChars()))return;
    auto label=FState::StaticGetStateName(a->state,a->GetClass());if(!safeName(state,label.GetChars()))return;m.s[0]=name;m.i[1]=a->tid;m.s[2]=state;enqueue(m);
}
void NR_OSC_RoomActive(player_t* p) {
    if(!nr_osc_port || sock==Invalid)return;
    if(!p || !p->mo || p->mo->Level!=primaryLevel)return;
    int n=int(p-players);if(n<0 || n>=int(MAXPLAYERS))return;
    auto* sector=p->mo->Sector;auto& r=rooms[n];if(r.level==primaryLevel && r.sector==sector)return;
    if(!ready(4,16))return;
    r={primaryLevel,sector};
    auto m=message("/nr/game/room_enter","ii");m.i[0]=n;m.i[1]=sector->Index();enqueue(m);
}
void NR_OSC_SendEventActive(const char* name,int a,int b,int c) {
    if(!ready(6,0))return;
    if(!NR_OSC_ValidName(name)){reject("<invalid>","bad-name");return;}
    char addr[80];snprintf(addr,sizeof(addr),"/nr/script/%s",name);auto m=message(addr,"iii");m.i[0]=a;m.i[1]=b;m.i[2]=c;enqueue(m);
}
namespace NRClock {
void Tick() {
#ifdef NR_OSC_TEST_PROBE
    double start=I_msTimeF();++profileTicks;
#endif
    syncClock();clockCore.Tick(I_msTimeF());
#ifdef NR_OSC_TEST_PROBE
    profileMs+=I_msTimeF()-start;
#endif
}
#ifdef NR_OSC_TEST_PROBE
void TraceViewpoint(const float* v,const float* e) {
    if(!nr_test_traceclock)return;
    static int lastTic=-1;
    // Multiple rendered frames can share a tic; bits identify the exact snapshot.
    lastTic=gametic;
    // Independent expected values come from the CPU clock, not the upload.
    const auto& s=cachedClock;
    float expected[8]={float(s.phase),float(s.barBeat),float(s.bar),float(s.tempo),
        float(s.bpb),float(s.running),float(s.external),0};
    if(std::memcmp(expected,v,16) || std::memcmp(expected+4,e,16))
        Printf("NR_CLOCK_UPLOAD_MISMATCH tic=%d\n",gametic);
    uint32_t bits[8];std::memcpy(bits,expected,sizeof(bits));
    Printf("NR_CLOCK_CPU tic=%d bits=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x\n",lastTic,
        bits[0],bits[1],bits[2],bits[3],bits[4],bits[5],bits[6],bits[7]);
}
#endif
}
#define NR_FLOAT_GETTER(name,field) \
DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock,name,nullptr) { PARAM_PROLOGUE;const auto& s=cachedClock;ACTION_RETURN_FLOAT(s.field); }
#define NR_INT_GETTER(name,field) \
DEFINE_ACTION_FUNCTION_NATIVE0(_NRClock,name,nullptr) { PARAM_PROLOGUE;const auto& s=cachedClock;ACTION_RETURN_INT(s.field); }
NR_FLOAT_GETTER(GetBeat,beat)
NR_FLOAT_GETTER(GetPhase,phase)
NR_FLOAT_GETTER(GetBarBeat,barBeat)
NR_FLOAT_GETTER(GetTempo,tempo)
NR_FLOAT_GETTER(GetTransportTime,seconds)
NR_INT_GETTER(GetBar,bar)
NR_INT_GETTER(GetBeatsPerBar,bpb)
NR_INT_GETTER(IsRunning,running)
NR_INT_GETTER(IsExternal,external)
DEFINE_ACTION_FUNCTION_NATIVE0(_NR_OSC,SendEvent,nullptr) {
    PARAM_PROLOGUE;PARAM_STRING(name);PARAM_INT(a);PARAM_INT(b);PARAM_INT(c);
    NR_OSC_SendEvent(name.GetChars(),a,b,c);return 0;
}

void NR_OSC_Frame() {
    NRClock::Tick();
    NR_OSC_Poll();
    if(!NR_OSC_Enabled)return;
    if(!clockCore.inited)syncClock();
    cachedClock=clockCore.Read(I_msTimeF());
    const auto& s=cachedClock;
    NRClock::ShaderSnapshot={{float(s.phase),float(s.barBeat),float(s.bar),float(s.tempo)},
        {float(s.bpb),float(s.running),float(s.external),0}};
}

// Chladni material controls: cosmetic, main thread only, independent of OSC enable.
CVAR(Bool, nr_chladni, true, CVAR_ARCHIVE)
namespace NRPlate {
ShaderData Snapshot;
bool Active=false;
static double sampleBeat=0, rate=0, enabled=0, sampleSub=0, phase=0, sub=0, targetSub=0;
static double lastMs=0, latchMs=-1000, sampleMs=-10000, oldMood=0, newMood=0, blend=1;
static bool playing=false;
static int requestedMood=0;
void Tick() {
 double now=I_msTimeF(),dt=lastMs?std::clamp((now-lastMs)/1000.,0.,.1):0.;lastMs=now;
 bool fresh=now-sampleMs<1000;
 if(now-latchMs>=1000) {targetSub=fresh?sampleSub:0.;latchMs=now; if(blend>=1&&requestedMood!=newMood){oldMood=newMood;newMood=requestedMood;blend=0;}}
 sub+=std::clamp(targetSub-sub,-.4*dt,.4*dt);blend=std::min(1.,blend+dt);
 // A seek/reconnect cannot jump the visual phase; only forward beat increments count.
 enabled+=std::clamp((nr_chladni?1.:0.)-enabled,-dt,dt);
 if(fresh&&playing){double target=sampleBeat*.78539816339+rate*(now-sampleMs)/1000.;phase+=std::clamp(std::remainder(target-phase,6.28318530718),-4.5*dt,4.5*dt);}else phase+=.15*dt;
 if(phase>6283.18530718)phase-=6283.18530718;
 Snapshot={{float(phase),float(sub),float(blend),float(enabled)},{float(oldMood),float(newMood),0,0}};
}
void SetDrive(double beat,double value,bool run,int mood) {
 if(!std::isfinite(beat)||!std::isfinite(value))return;
 Active=true;
 double now=I_msTimeF(), elapsed=(now-sampleMs)/1000.;
 if(elapsed>.001)rate=std::clamp((beat-sampleBeat)*.78539816339/elapsed,0.,4.5);
 sampleBeat=beat;sampleSub=std::clamp(value,0.,1.);playing=run;sampleMs=I_msTimeF();requestedMood=std::clamp(mood,0,3);
}
}
DEFINE_ACTION_FUNCTION_NATIVE0(_NRPlate,SetDrive,nullptr) {
 PARAM_PROLOGUE;PARAM_FLOAT(beat);PARAM_FLOAT(sub);PARAM_BOOL(playing);PARAM_INT(mood);
 NRPlate::SetDrive(beat,sub,playing,mood);return 0;
}

DEFINE_ACTION_FUNCTION_NATIVE0(_NRPlate,GetPhase,nullptr){PARAM_PROLOGUE;ACTION_RETURN_FLOAT(NRPlate::Snapshot.drive[0]);}
DEFINE_ACTION_FUNCTION_NATIVE0(_NRPlate,GetSub,nullptr){PARAM_PROLOGUE;ACTION_RETURN_FLOAT(NRPlate::Snapshot.drive[1]);}

// Environment material controls are package cvars; absent package leaves the layer off.
namespace NREnvironment { void Read(float out[4]) {
 auto* enabled=FindCVar("nr_env_growth",nullptr);auto* strength=FindCVar("nr_env_growth_strength",nullptr);auto* lamps=FindCVar("nr_env_lamps",nullptr);
 out[0]=primaryLevel?float(primaryLevel->levelnum):0;
 out[1]=enabled&&enabled->GetGenericRep(CVAR_Bool).Bool?1.f:0.f;
 out[2]=strength?std::clamp(strength->GetGenericRep(CVAR_Float).Float,0.f,1.f):0.f;
 static double lastMs=0, lampMix=0;double now=I_msTimeF();double dt=lastMs?std::clamp((now-lastMs)/1000.,0.,.1):0;lastMs=now;
 double target=lamps&&lamps->GetGenericRep(CVAR_Bool).Bool?1.:0.;lampMix+=std::clamp(target-lampMix,-dt/1.2,dt/1.2);out[3]=float(lampMix);
}}
