#include "nr_osc.h"
#include "nr_clock.h"
#include "nr_limits.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
#include <limits>
#include <string>
#include <cstdlib>
#include <new>
static size_t allocations=0;
void* operator new(size_t n) {++allocations;if(void* p=std::malloc(n?n:1))return p;throw std::bad_alloc();}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete(void* p,size_t) noexcept {std::free(p);}
#include "fixtures.h"
using Bytes=std::vector<uint8_t>;
Bytes pack(const char* addr,const char* tags="",int v=1) {
    NR_OSC_Message m; m.address=addr; m.nargs=int(strlen(tags)); strcpy(m.tags,tags);
    for(int k=0;k<m.nargs;++k){m.i[k]=v;m.f[k]=.5;m.s[k]="hi";}
    Bytes b(2048); size_t n=NR_OSC_Encode(m,b.data(),b.size());assert(n);b.resize(n);return b;
}
int main() {
    unsigned positive=0;
    NR_OSC_Message raw;
    assert(NR_OSC_ParsePacket(RawE9,sizeof(RawE9),raw)==NRParseResult::Padding);
    assert(NR_OSC_ParsePacket(RawE21,sizeof(RawE21),raw)==NRParseResult::Typetag);
    assert(NR_OSC_ParsePacket(RawE24,sizeof(RawE24),raw)==NRParseResult::Typetag);
    const char* addresses[]={"/nr/hello","/nr/subscribe","/nr/unsubscribe","/nr/status","/nr/clock/tempo","/nr/clock/beat","/nr/clock/phase","/nr/clock/seek","/nr/clock/bar","/nr/clock/transport","/nr/clock/transport","/nr/clock/beatsperbar","/nr/cvar/sv_gravity","/nr/cvar/nr_clock_beatsperbar","/nr/cvar/mymod.hello","/nr/event/flashlight","/nr/hello_ack","/nr/status","/nr/game/map_load","/nr/game/kill","/nr/game/player_damage","/nr/game/player_died","/nr/game/state","/nr/game/room_enter","/nr/script/pulse"};
    const char* types[]={"","","","","f","f","f","f","i","i","s","i","f","i","s","iii","iis","iiiiiiiff","sii","si","iisi","i","sis","ii","iii"};
    for(auto fixture:fixtures) {
        NR_OSC_Message m; auto r=NR_OSC_ParsePacket(fixture.p,fixture.n,m);
        if(r!=NRParseResult::Ok) { printf("E%u parse %d\n",positive+1,int(r));return 1; }
        NR_OSC_Message expected;expected.address=addresses[positive];strcpy(expected.tags,types[positive]);expected.nargs=int(strlen(expected.tags));
        switch(positive+1) {
        case 5:expected.f[0]=120;break;
        case 6:expected.f[0]=32;break;
        case 7:expected.f[0]=.25;break;
        case 8:expected.f[0]=64;break;
        case 9:expected.i[0]=5;break;
        case 11:expected.s[0]="stop";break;
        case 12:expected.i[0]=4;break;
        case 13:expected.f[0]=800;break;
        case 14:expected.i[0]=3;break;
        case 15:expected.s[0]="hi";break;
        case 16:expected.i[0]=1;expected.i[1]=200;break;
        case 17:expected.i[0]=2;expected.i[1]=0x12345678;expected.s[2]="UZDoom 5.0.3";break;
        case 18:expected.i[0]=10;expected.i[1]=3;expected.i[3]=2;expected.i[4]=1;expected.i[5]=4;expected.i[6]=3;expected.f[7]=100.5;expected.f[8]=120;break;
        case 19:expected.s[0]="MAP01";expected.i[1]=0x12345678;expected.i[2]=1;break;
        case 20:expected.s[0]="Zombieman";expected.i[1]=3;break;
        case 21:expected.i[1]=25;expected.s[2]="fire";expected.i[3]=85;break;
        case 23:expected.s[0]="DoomImp";expected.i[1]=7;expected.s[2]="See";break;
        case 24:expected.i[1]=321;break;
        case 25:expected.i[0]=1;expected.i[1]=2;expected.i[2]=3;break;
        }
        assert(!strcmp(m.address,expected.address) && !strcmp(m.tags,expected.tags) && m.nargs==expected.nargs);
        for(int k=0;k<m.nargs;++k) {
            if(m.tags[k]=='i')assert(m.i[k]==expected.i[k]);
            if(m.tags[k]=='f')assert(m.f[k]==expected.f[k]);
            if(m.tags[k]=='s')assert(!strcmp(m.s[k],expected.s[k]));
        }
        uint8_t out[2048];auto n=NR_OSC_Encode(expected,out,sizeof(out));
        assert(n==fixture.n && !memcmp(out,fixture.p,n));++positive;
    }
    NR_OSC_Message big; big.address="/nr/script/x"; big.nargs=1;big.tags[0]='s';char huge[301];memset(huge,'x',300);huge[300]=0;big.s[0]=huge;
    uint8_t out[256];assert(!NR_OSC_Encode(big,out,sizeof(out)));
    printf("E1-E25 hex parse/encode roundtrip (E9/E21/E24 padding corrected): %u/25\n",positive);
    // All 25 spec categories. The count table sums to 600.
    const int counts[]={25,25,25,25,25,25,25,25,25,25,25,25,10,50,50,10,25,10,10,25,25,25,25,25,10};
    unsigned rejected=0,accepted=0;
    for(int c=0;c<25;++c)for(int k=0;k<counts[c];++k) {
        Bytes b;NRParseResult expected=NRParseResult::Truncated;
        switch(c+1) {
        case 1:case 2:b=pack("/nr/event/x",c==0?"i":"f");b.resize(b.size()-1-k%3);break;
        case 3:case 9:b=pack("/nr/hello");b.resize(12);b.push_back(',');b.insert(b.end(),1+k%10,'i');break;
        case 4:b=pack("/nr/event/x","i");b[15]=1;expected=NRParseResult::Padding;break;
        case 5:b=pack("/nr/hello");b[10]=1;expected=NRParseResult::Padding;break;
        case 6:b=pack("/nr/event/x","s");b.back()=1;expected=NRParseResult::Padding;break;
        case 7:b=pack("/nr/hello");b.insert(b.end(),1+k%4,0);expected=NRParseResult::TrailingBytes;break;
        case 8:b=pack("/nr/event/x","s");b.resize(16);b.insert(b.end(),1+k%20,'a');break;
        case 10:b=pack("/nr/hello");b.resize(12);expected=NRParseResult::Typetag;break;
        case 11:b=pack("/nr/hello");b[0]='x';expected=NRParseResult::Address;break;
        case 12:b={'#','b','u','n','d','l','e',0};b.insert(b.end(),k,0);expected=NRParseResult::Bundle;break;
        case 13:b={'#','f','o','o',0};expected=NRParseResult::Address;break;
        case 14:case 25:b=pack("/nr/event/x","i");b[13]=c==24?'b':"TFNIhtdcrm[]'\"b"[k%15];expected=NRParseResult::UnsupportedType;break;
        case 15:b=pack("/nr/event/x","f");{uint32_t bits[]={0x7f800000,0xff800000,0x7fc00000,0x7f800001};auto v=bits[k%4];b[16]=v>>24;b[17]=v>>16;b[18]=v>>8;b[19]=v;}expected=NRParseResult::Nonfinite;break;
        case 16:if(k==9)b.resize(4);expected=k==9?NRParseResult::Address:NRParseResult::Empty;break;
        case 17:b=pack("/nr/event/x","s");if(k%2){b[1]=1+k%31;expected=NRParseResult::Address;}else {b[16]=128+k;expected=NRParseResult::String;}break;
        case 18:b.assign(256+k,'x');b[0]='/';b.push_back(0);while(b.size()%4)b.push_back(0);b.insert(b.end(),{',',0,0,0});expected=NRParseResult::Address;break;
        case 19:b=pack("/nr/event/x");b.resize(12);b.push_back(',');b.insert(b.end(),13,'i');b.insert(b.end(),2,0);b.insert(b.end(),52,0);expected=NRParseResult::TooManyArgs;break;
        case 20:b=pack("/nr/hello");b[5]="?*[]{},"[k%7];expected=NRParseResult::Address;break;
        case 21:b=pack("/nr/clock/beat","f");b.resize(2049+k*80);expected=NRParseResult::Oversized;break;
        case 22:b=pack("/nr/hello");b.insert(b.end(),4,0);expected=NRParseResult::TrailingBytes;break;
        case 23:if(k%2){b=pack("/nr/event/x","ii");b.insert(b.end(),4,0);expected=NRParseResult::TrailingBytes;}else {b=pack("/nr/event/x","iii");b.resize(b.size()-4);}break;
        case 24:b=pack("/nr/hello");{auto other=b;b.insert(b.end(),other.begin(),other.end());}expected=NRParseResult::TrailingBytes;break;
        }
        NR_OSC_Message m;m.address="old";m.nargs=12;auto r=NR_OSC_ParsePacket(b.data(),b.size(),m);accepted+=r==NRParseResult::Ok;rejected+=r!=NRParseResult::Ok;
        if(r!=expected){printf("category %d item %d: got %d expected %d\n",c+1,k,int(r),int(expected));return 1;}
        assert(!m.address && !m.nargs);
    }
    auto maxPacket=pack((std::string("/")+std::string(254,'x')).c_str(),"s");
    NR_OSC_Message boundary;assert(NR_OSC_ParsePacket(maxPacket.data(),maxPacket.size(),boundary)==NRParseResult::Ok);
    printf("Malformed corpus: accepted %u rejected %u (all categories exact)\n",accepted,rejected);assert(!accepted);
    assert(NRClock::BendForError(1)==.03 && NRClock::BendForError(-1)==-.03);
    NRClock::Clock c;
    auto check=[&](int v,double t,double b,double tempo,bool ext=true,bool run=true){auto s=c.Read(t);if(std::abs(s.beat-b)>1e-9 || std::abs(s.tempo-tempo)>1e-9 || s.external!=ext || s.running!=run){printf("V%d got beat %.12f tempo %.12f external %d running %d\n",v,s.beat,s.tempo,s.external,s.running);std::abort();}};
    c.Tick(0);check(0,0,0,120,false);
    c.FeedBeat(1000,0);check(1,1000,0,120);
    c.FeedBeat(1500,1);check(2,1500,1,120);check(3,2000,2,120);
    c.FeedBeat(2500,3.1);check(4,2500,3,120.6);
    for(int i=0;i<100;++i)c.FeedBeat(2500,3.1);check(5,2500,3,120.6);
    assert(!strcmp(c.FeedBeat(2600,2.5),"late"));check(6,2600,3.201,120.6);
    assert(!strcmp(c.FeedBeat(2700,13.4),"out-of-window"));check(7,2700,3.402,120.6);
    c.FeedSeek(2800,100);check(8,2800,100,120);
    c.FeedTempo(3000,60);check(9,3000,100.4,60);
    c.FeedPhase(3100,.95);check(10,3100,100.5,61.35);
    c.FeedPhase(3200,.05);check(11,3200,100.60225,61.34325);
    assert(!strcmp(c.FeedPhase(3300,.3),"out-of-window"));check(12,3300,100.70448875,61.34325);
    c.FeedTransport(3400,false);check(13,3400,100.8067275,61.34325,true,false);
    c.Tick(3600);c.Tick(3600);check(14,3600,100.8067275,61.34325,true,false);
    c.FeedTransport(3700,true);check(15,3700,100.8067275,60);
    c.FeedTransport(3800,false);c.FeedTransport(3900,false);check(16,3900,100.9067275,60,true,false);
    c.Tick(5910);check(17,5910,100.9067275,120,false);
    check(18,6410,101.9067275,120,false);
    c.FeedBar(6410,7);check(19,6410,25.9067275,120);assert(c.Read(6410).bar==7);
    assert(!c.FeedBeatsPerBar(3));assert(c.FeedBeatsPerBar(0));assert(c.FeedBeatsPerBar(65));check(20,6500,26.0867275,120);
    double last=c.lastExtMs;
    for(double b:{-1.,16777216.,1e30,double(NAN),double(INFINITY)})assert(c.FeedBeat(6500,b));
    for(double p:{-.1,1.,double(NAN)})assert(c.FeedPhase(6500,p));
    for(double bpm:{0.,19.99,400.01,double(NAN)})assert(c.FeedTempo(6500,bpm));
    assert(c.FeedSeek(6500,-1));assert(c.FeedSeek(6500,16777216));check(21,6500,26.0867275,120);assert(c.lastExtMs==last);c.Tick(8411);assert(!c.external);
    puts("Clock vectors V0-V21: 22/22");
    size_t allocBefore=allocations;
    NRClock::Clock random;random.Tick(0);random.FeedBeat(0,0);
    unsigned seed=0x12345678;double t=0;unsigned backwards=0;
    for(int step=0;step<100000;++step) {
        seed=1664525*seed+1013904223;t+=1+seed%50;auto before=random.Read(t);bool newRun=false;
        switch(seed%9) {
        case 0:random.FeedBeat(t,before.beat+(int(seed%200)-100)/100.);break;
        case 1:random.FeedPhase(t,(seed%1000)/1000.);break;
        case 2:random.FeedTempo(t,20+seed%381);break;
        case 3:random.FeedTransport(t,seed%2);break;
        case 4:newRun=true;random.FeedSeek(t,seed%10000);break;
        case 5:random.internalRunning=seed%2;random.Tick(t);break;
        case 6:random.FeedBeatsPerBar(1+seed%64);break;
        case 7:random.FeedBeat(t,NAN);break;
        case 8:random.internalTempo=seed%2?NAN:double(seed%1000);random.Tick(t);break;
        }
        auto after=random.Read(t);
        if(!newRun && after.beat+1e-9<before.beat)++backwards;
        assert(std::abs(random.bend)<=.03 && after.phase>=0 && after.phase<1);
        assert(after.bpb>=1 && after.bpb<=64 && std::isfinite(after.tempo));
    }
    assert(!backwards && allocations==allocBefore);
    printf("Random clock invariants: 100000 steps, backward steps %u, allocations %zu\n",backwards,allocations-allocBefore);
    NRClock::Clock nanClock;nanClock.internalTempo=NAN;nanClock.Tick(0);assert(nanClock.Read(0).tempo==120);
    const char* tracePath=std::getenv("NR_OSC_TEST_TRACE");
    FILE* traceFile=tracePath?std::fopen(tracePath,"w"):nullptr;
    if(traceFile)std::fprintf(traceFile,"frame,time_ms,beat,phase,tempo,external\n");
    NRClock::Clock trace;trace.Tick(0);double previous=0;
    for(int frame=0;frame<300;++frame) {
        double now=frame*1000./60.;trace.Tick(now);
        if(frame==30)trace.FeedPhase(now,.25);
        if(frame==31)trace.FeedPhase(now,.1);
        if(frame==100)trace.FeedTempo(now,90);
        if(frame==150)trace.FeedTransport(now,false);
        if(frame==200)trace.FeedTransport(now,true);
        if(frame==250)trace.FeedBeat(now,50);
        auto snapshot=trace.Read(now);double b=snapshot.beat;assert(b>=previous);previous=b;
        if(traceFile)std::fprintf(traceFile,"%d,%.12f,%.12f,%.12f,%.12f,%d\n",frame,now,b,snapshot.phase,snapshot.tempo,snapshot.external);
    }
    if(traceFile)std::fclose(traceFile);
    assert(NR_OSC_ValidName("mymod.hello") && !NR_OSC_ValidName("a..b") && !NR_OSC_ValidName("a.") && !NR_OSC_ValidName("a/b"));
    puts("300-frame clock trace: 0 backward steps; name boundaries pass");
    NRBounds::Ring ring;unsigned drop=0;
    for(unsigned i=0;i<10000;++i){NRBounds::Slot s;s.n=i;drop+=ring.push(s);assert(ring.count<=512);}
    assert(drop==10000-512);
    for(unsigned i=10000-512;i<10000;++i){assert(ring.front().n==i);ring.pop();}
    assert(!ring.count);
    NRBounds::Rolling cap;
    for(int i=0;i<2000;++i)assert(cap.take(i/2.,2000));
    assert(!cap.take(999.99,2000));assert(cap.take(1000,2000));assert(!cap.take(1000,2000));
    NRBounds::Bucket bucket;unsigned delivered=0;
    for(int i=0;i<500;++i)delivered+=bucket.take(i*2.,60);
    assert(delivered<=90 && delivered>=88);
    printf("Queue: 512 bound, %u oldest drops, FIFO retained; rolling caps and 60/s bucket pass\n",drop);
}
