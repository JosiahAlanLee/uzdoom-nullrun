// SPDX-License-Identifier: GPL-3.0-or-later
// Generic simulation registry. No simulation maths or backend objects in saves.
#include "simtexture.h"
#include <algorithm>
#include <cmath>
#include <unordered_map>
#include "sc_man.h"
#include "filesystem.h"
#include "texturemanager.h"
#include "g_levellocals.h"
#include "serializer.h"
#include "c_dispatch.h"
#include "printf.h"
#include <miniz.h>
#include <cctype>

namespace SimTextures
{
bool Enabled = false;
uint64_t Frame = 0;
static std::vector<Definition> definitions;
static std::unordered_map<FLevelLocals*, std::vector<State>> levels;

void Parse(FScanner& sc)
{
    Definition d;
    sc.MustGetString(); d.name = sc.String;
    if (std::any_of(definitions.begin(),definitions.end(),[&](auto& x){return x.name.CompareNoCase(d.name)==0;}))
        sc.ScriptError("Duplicate simulation texture %s",d.name.GetChars());
    sc.MustGetStringName("{");
    while (!sc.CheckString("}"))
    {
        sc.MustGetString();
        if (sc.Compare("stepshader")) { sc.MustGetString(); d.step=sc.String; }
        else if (sc.Compare("displayshader")) { sc.MustGetString(); d.display=sc.String; }
        else if (sc.Compare("resolution")) { sc.MustGetNumber(); d.size=sc.Number; }
        else if (sc.Compare("updaterate")) { sc.MustGetFloat(); d.rate=sc.Float; }
        else if (sc.Compare("parameter"))
        {
            sc.MustGetString(); FString name=sc.String;
            const char* id=name.GetChars();
            if(!*id || (!std::isalpha((unsigned char)*id) && *id!='_')) sc.ScriptError("Invalid parameter name");
            for(const char* c=id;*c;++c) if(!std::isalnum((unsigned char)*c) && *c!='_') sc.ScriptError("Invalid parameter name");
            for(const char* reserved : {"time","dt","previousState","state","baseTexture","seeds","seedChannels","seedCount","initializing"})
                if(name.Compare(reserved)==0) sc.ScriptError("Reserved simulation uniform %s",id);
            if(d.params.size()>=64) sc.ScriptError("Too many simulation parameters");
            sc.MustGetFloat();
            if (!std::isfinite(sc.Float) || std::abs(sc.Float)>1e6) sc.ScriptError("Invalid simulation parameter");
            if (std::any_of(d.params.begin(),d.params.end(),[&](auto& p){return p.first==name;})) sc.ScriptError("Duplicate parameter");
            d.params.emplace_back(name,float(sc.Float));
        }
        else sc.ScriptError("Unknown simulation texture field %s",sc.String);
    }
    if(d.size<128 || d.size>512 || !std::isfinite(d.rate) || d.rate<=0 || d.rate>35)
        sc.ScriptError("Simulation resolution must be 128..512, rate >0 and <=35 Hz");
    auto tex=TexMan.FindGameTexture(d.name.GetChars(),ETextureType::Wall,FTextureManager::TEXMAN_TryAny);
    if(!tex || d.step.IsEmpty() || d.display.IsEmpty()) sc.ScriptError("Simulation requires a base texture and two shaders");
    d.texture=tex->GetTexture();
    for(auto& other:definitions) if(other.texture==d.texture) sc.ScriptError("Simulation base texture already registered");
    uLong signature=crc32(0,nullptr,0);
    for(auto* path : {&d.step,&d.display})
    {
        int lump=fileSystem.CheckNumForFullName(path->GetChars(),true);
        if(lump<0) sc.ScriptError("Missing simulation shader %s",path->GetChars());
        auto data=fileSystem.ReadFile(lump);
        signature=crc32(signature,(const Bytef*)data.data(),unsigned(data.size()));
    }
    for(auto& p:d.params) signature=crc32(signature,(const Bytef*)p.first.GetChars(),p.first.Len());
    d.signature=uint32_t(signature);
    definitions.push_back(std::move(d));
    Enabled=true;
}
std::vector<State>& States(FLevelLocals* level)
{
    auto& list=levels[level];
    if(list.empty()) for(auto& d:definitions)
    {
        State s; s.definition=&d; s.params=d.params;
        list.push_back(std::move(s));
    }
    return list;
}
State* Find(const FString& name)
{
    if(!Enabled || !primaryLevel) return nullptr;
    for(auto& s:States(primaryLevel)) if(s.definition->name.CompareNoCase(name)==0) return &s;
    return nullptr;
}
State* ForTexture(FTexture* texture)
{
    if(!Enabled || !primaryLevel) return nullptr;
    for(auto& s:States(primaryLevel)) if(s.definition->texture==texture) return &s;
    return nullptr;
}
void Forget(FLevelLocals* level) { if(Enabled) levels.erase(level); }
bool AddSeed(const FString& name,double u,double v,double radius,int channel,double amount)
{
    auto s=Find(name);
    if(!s || s->seeds.size()>=32 || !std::isfinite(u) || !std::isfinite(v) ||
        !std::isfinite(radius) || !std::isfinite(amount) || radius<=0 || radius>.5 ||
        channel<0 || channel>3 || std::abs(amount)>1) return false;
    s->seeds.push_back({float(u-floor(u)),float(v-floor(v)),float(radius),float(amount),channel});
    return true;
}
bool SetParam(const FString& name,const FString& param,double value)
{
    auto s=Find(name);
    if(!s || !std::isfinite(value) || std::abs(value)>1e6) return false;
    for(auto& p:s->params) if(p.first==param) {p.second=float(value);s->dirty=true;return true;}
    return false;
}
bool Pause(const FString& name,bool paused)
{
    auto s=Find(name); if(!s) return false;
    s->paused=paused; return true;
}
void Serialize(FSerializer& arc,FLevelLocals* level)
{
    if(!Enabled) return;
    auto& states=States(level);
    if(!arc.BeginArray("simulationtextures")) return;
    if(arc.isReading() && arc.ArraySize()!=states.size()) I_Error("Simulation texture declarations differ from save");
    for(auto& s:states)
    {
        if(!arc.BeginObject(nullptr)) break;
        int version=1;
        arc("version",version);
        if(version!=1) I_Error("Unsupported simulation snapshot version");
        FString name=s.definition->name;
        int size=s.definition->size;
        unsigned signature=s.definition->signature, checksum=0;
        uint64_t steps=s.steps;
        double rate=s.definition->rate;
        arc("name",name)("size",size)("signature",signature)("rate",rate)("steps",steps)("paused",s.paused)("nextupdate",s.nextUpdate);
        if(arc.isReading() && (name!=s.definition->name || size!=s.definition->size || signature!=s.definition->signature || rate!=s.definition->rate))
            I_Error("Incompatible simulation texture in save: %s",name.GetChars());
        if(arc.isWriting() && s.backend) s.backend->Snapshot(s.snapshot);
        bool initialized=!s.snapshot.empty();
        arc("initialized",initialized);
        if(initialized)
        {
            const size_t count=size_t(size)*size*4;
            if(arc.isReading()) s.snapshot.resize(count);
            if(arc.isWriting()) checksum=crc32(0,(const Bytef*)s.snapshot.data(),unsigned(count*sizeof(float)));
            arc("checksum",checksum).SerializeMemory("state",s.snapshot.data(),count*sizeof(float));
            if(arc.isReading() && (checksum!=crc32(0,(const Bytef*)s.snapshot.data(),unsigned(count*sizeof(float))) ||
                std::any_of(s.snapshot.begin(),s.snapshot.end(),[](float x){return !std::isfinite(x);})))
                I_Error("Corrupt simulation texture state: %s",name.GetChars());
        }
        else if(arc.isReading()) s.snapshot.clear();
        if(arc.BeginObject("parameters"))
        {
            for(auto& p:s.params)
            {
                arc(p.first.GetChars(),p.second);
                if(!std::isfinite(p.second) || std::abs(p.second)>1e6) I_Error("Invalid simulation parameter in save");
            }
            arc.EndObject();
        }
        unsigned seedCount=unsigned(s.seeds.size());
        arc("seedcount",seedCount);
        if(seedCount>32) I_Error("Invalid simulation seed count");
        if(arc.isReading()) s.seeds.resize(seedCount);
        if(arc.BeginArray("seeds"))
        {
            for(auto& seed:s.seeds) if(arc.BeginObject(nullptr))
            {
                arc("u",seed.u)("v",seed.v)("radius",seed.radius)("amount",seed.amount)("channel",seed.channel);
                if(!std::isfinite(seed.u) || !std::isfinite(seed.v) || !std::isfinite(seed.radius) || !std::isfinite(seed.amount) || seed.radius<=0 || seed.radius>.5 || seed.channel<0 || seed.channel>3 || std::abs(seed.amount)>1) I_Error("Invalid simulation seed in save");
                arc.EndObject();
            }
            arc.EndArray();
        }
        if(!std::isfinite(s.nextUpdate) || s.nextUpdate<0) I_Error("Invalid simulation clock in save");
        if(arc.isReading()) {s.steps=steps;s.backend.reset();s.dirty=true;}
        arc.EndObject();
    }
    arc.EndArray();
}
}
CCMD(simtexture_stats)
{
    if(!SimTextures::Enabled || !primaryLevel) {Printf("No simulation textures declared\n");return;}
    for(auto& s:SimTextures::States(primaryLevel))
        Printf("SIM %s %dx%d steps=%llu GPU=%.6fms peak=%.6fms seeds=%u paused=%d\n",
            s.definition->name.GetChars(),s.definition->size,s.definition->size,
            (unsigned long long)s.steps,s.gpuMs,s.gpuPeakMs,unsigned(s.seeds.size()),s.paused);
}
