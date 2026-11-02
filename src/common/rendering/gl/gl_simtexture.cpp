// SPDX-License-Identifier: GPL-3.0-or-later
// OpenGL backend for generic opt-in simulation textures. Maths live in PK3s.
#include "gl_system.h"
#include "gl_interface.h"
#include "gl_simtexture.h"
#include "gl_hwtexture.h"
#include "r_data/simtexture.h"
#include "g_levellocals.h"
#include "filesystem.h"
#include "textures.h"
#include "i_system.h"
#include "i_time.h"
#include <algorithm>
#include <cmath>
extern bool gpuStatActive;

namespace OpenGLRenderer
{
namespace
{
// All calls run on the engine's render/context thread. Preserve raw GL state;
// engine caches continue to describe exactly the state they described on entry.
struct SavedGL
{
    GLint program,vao,draw,read,viewport[4],active,texture[2],sampler[2];
    GLboolean blend,depth,scissor,cull,stencil,mask[4],multisample,coverage,discard,clip[8];
    GLint pack,unpack,packAlign,unpackAlign,packRow,unpackRow;
    SavedGL()
    {
        glGetIntegerv(GL_CURRENT_PROGRAM,&program); glGetIntegerv(GL_VERTEX_ARRAY_BINDING,&vao);
        glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&draw); glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);
        glGetIntegerv(GL_VIEWPORT,viewport); glGetIntegerv(GL_ACTIVE_TEXTURE,&active);
        for(int i=0;i<2;++i) {glActiveTexture(GL_TEXTURE0+i);glGetIntegerv(GL_TEXTURE_BINDING_2D,&texture[i]);glGetIntegerv(GL_SAMPLER_BINDING,&sampler[i]);glBindSampler(i,0);}
        glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING,&pack);glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING,&unpack);
        glGetIntegerv(GL_PACK_ALIGNMENT,&packAlign);glGetIntegerv(GL_UNPACK_ALIGNMENT,&unpackAlign);
        glGetIntegerv(GL_PACK_ROW_LENGTH,&packRow);glGetIntegerv(GL_UNPACK_ROW_LENGTH,&unpackRow);
        glBindBuffer(GL_PIXEL_PACK_BUFFER,0);glBindBuffer(GL_PIXEL_UNPACK_BUFFER,0);
        glPixelStorei(GL_PACK_ALIGNMENT,4);glPixelStorei(GL_UNPACK_ALIGNMENT,4);
        glPixelStorei(GL_PACK_ROW_LENGTH,0);glPixelStorei(GL_UNPACK_ROW_LENGTH,0);
        blend=glIsEnabled(GL_BLEND);depth=glIsEnabled(GL_DEPTH_TEST);scissor=glIsEnabled(GL_SCISSOR_TEST);
        cull=glIsEnabled(GL_CULL_FACE);stencil=glIsEnabled(GL_STENCIL_TEST);
        glGetBooleanv(GL_COLOR_WRITEMASK,mask);
        glDisable(GL_BLEND);glDisable(GL_DEPTH_TEST);glDisable(GL_SCISSOR_TEST);glDisable(GL_CULL_FACE);glDisable(GL_STENCIL_TEST);
        multisample=glIsEnabled(GL_MULTISAMPLE);coverage=glIsEnabled(GL_SAMPLE_ALPHA_TO_COVERAGE);discard=glIsEnabled(GL_RASTERIZER_DISCARD);
        glDisable(GL_MULTISAMPLE);glDisable(GL_SAMPLE_ALPHA_TO_COVERAGE);glDisable(GL_RASTERIZER_DISCARD);
        for(int i=0;i<8;++i){clip[i]=glIsEnabled(GL_CLIP_DISTANCE0+i);glDisable(GL_CLIP_DISTANCE0+i);}
        glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    }
    ~SavedGL()
    {
        for(int i=0;i<2;++i) {glActiveTexture(GL_TEXTURE0+i);glBindTexture(GL_TEXTURE_2D,texture[i]);glBindSampler(i,sampler[i]);}
        glBindBuffer(GL_PIXEL_PACK_BUFFER,pack);glBindBuffer(GL_PIXEL_UNPACK_BUFFER,unpack);
        glPixelStorei(GL_PACK_ALIGNMENT,packAlign);glPixelStorei(GL_UNPACK_ALIGNMENT,unpackAlign);
        glPixelStorei(GL_PACK_ROW_LENGTH,packRow);glPixelStorei(GL_UNPACK_ROW_LENGTH,unpackRow);
        glActiveTexture(active);glUseProgram(program);glBindVertexArray(vao);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,draw);glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
        glViewport(viewport[0],viewport[1],viewport[2],viewport[3]);glColorMask(mask[0],mask[1],mask[2],mask[3]);
        auto set=[](GLenum cap,GLboolean on){if(on)glEnable(cap);else glDisable(cap);};
        set(GL_BLEND,blend);set(GL_DEPTH_TEST,depth);set(GL_SCISSOR_TEST,scissor);set(GL_CULL_FACE,cull);set(GL_STENCIL_TEST,stencil);
        set(GL_MULTISAMPLE,multisample);set(GL_SAMPLE_ALPHA_TO_COVERAGE,coverage);set(GL_RASTERIZER_DISCARD,discard);
        for(int i=0;i<8;++i) set(GL_CLIP_DISTANCE0+i,clip[i]);
    }
};
const char* vertex=R"(#version 330 core
out vec2 uv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.0-1.0,0,1);}
)";
GLuint Compile(GLenum type,const char* source)
{
    GLuint shader=glCreateShader(type);glShaderSource(shader,1,&source,nullptr);glCompileShader(shader);
    GLint ok=0;glGetShaderiv(shader,GL_COMPILE_STATUS,&ok);
    if(!ok){char log[8192];glGetShaderInfoLog(shader,sizeof(log),nullptr,log);I_Error("Simulation shader: %s",log);}
    return shader;
}
GLuint Program(const FString& path)
{
    int lump=fileSystem.CheckNumForFullName(path.GetChars(),true);
    auto data=fileSystem.ReadFile(lump);std::string code((const char*)data.data(),data.size());
    GLuint vs=Compile(GL_VERTEX_SHADER,vertex),fs=Compile(GL_FRAGMENT_SHADER,code.c_str());
    GLuint program=glCreateProgram();glAttachShader(program,vs);glAttachShader(program,fs);glLinkProgram(program);
    glDeleteShader(vs);glDeleteShader(fs);
    GLint ok=0;glGetProgramiv(program,GL_LINK_STATUS,&ok);
    if(!ok){char log[8192];glGetProgramInfoLog(program,sizeof(log),nullptr,log);I_Error("Simulation program: %s",log);}
    return program;
}
void Uniform(GLuint p,const char* name,int value){glUniform1i(glGetUniformLocation(p,name),value);}
struct GLBackend : SimTextures::Backend
{
    GLuint targets[2]={},output=0,base=0,fbo=0,vao=0,stepProgram=0,displayProgram=0,queries[2]={};
    bool busy[2]={};
    int front=0,size;
    GLBackend(SimTextures::State& state) : size(state.definition->size)
    {
        SavedGL saved;
        stepProgram=Program(state.definition->step);displayProgram=Program(state.definition->display);
        glGenFramebuffers(1,&fbo);glGenVertexArrays(1,&vao);glGenQueries(2,queries);
        glGenTextures(2,targets);glGenTextures(1,&output);glGenTextures(1,&base);
        glActiveTexture(GL_TEXTURE0);
        std::vector<float> zero(size_t(size)*size*4,0);
        for(auto texture : {targets[0],targets[1],output})
        {
            glBindTexture(GL_TEXTURE_2D,texture);
            glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA32F,size,size,0,GL_RGBA,GL_FLOAT,
                state.snapshot.empty()?zero.data():state.snapshot.data());
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAX_LEVEL,0);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_REPEAT);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_REPEAT);
        }
        // Independent original image, so display never feeds back into itself.
        auto pixels=state.definition->texture->CreateTexBuffer(0,0);
        glBindTexture(GL_TEXTURE_2D,base);
        glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,pixels.mWidth,pixels.mHeight,0,GL_BGRA,GL_UNSIGNED_BYTE,pixels.mBuffer);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        if(state.snapshot.empty()) RunStep(state,true);
        DrawDisplay(state);
        state.snapshot.clear(); state.dirty=false;
    }
    ~GLBackend()
    {
        for(auto& bound:FHardwareTexture::lastbound)
            if(bound==output || bound==base || bound==targets[0] || bound==targets[1]) bound=0;
        glDeleteTextures(2,targets);glDeleteTextures(1,&output);glDeleteTextures(1,&base);
        glDeleteFramebuffers(1,&fbo);glDeleteVertexArrays(1,&vao);glDeleteProgram(stepProgram);glDeleteProgram(displayProgram);glDeleteQueries(2,queries);
    }
    void Target(GLuint texture)
    {
        glBindFramebuffer(GL_FRAMEBUFFER,fbo);glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,texture,0);
        if(glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE) I_Error("Simulation framebuffer incomplete");
        glViewport(0,0,size,size);glBindVertexArray(vao);
    }
    void Params(GLuint program,SimTextures::State& state)
    {
        glUniform1f(glGetUniformLocation(program,"time"),float(state.steps/state.definition->rate));
        glUniform1f(glGetUniformLocation(program,"dt"),float(1/state.definition->rate));
        for(auto& p:state.params) glUniform1f(glGetUniformLocation(program,p.first.GetChars()),p.second);
    }
    void RunStep(SimTextures::State& state,bool initialize)
    {
        glUseProgram(stepProgram);Params(stepProgram,state);
        Uniform(stepProgram,"previousState",0);Uniform(stepProgram,"initializing",initialize);
        Uniform(stepProgram,"seedCount",initialize?0:int(state.seeds.size()));
        float seeds[32][4]={};int channels[32]={};
        for(size_t i=0;i<state.seeds.size();++i){auto& s=state.seeds[i];seeds[i][0]=s.u;seeds[i][1]=s.v;seeds[i][2]=s.radius;seeds[i][3]=s.amount;channels[i]=s.channel;}
        glUniform4fv(glGetUniformLocation(stepProgram,"seeds"),32,&seeds[0][0]);
        glUniform1iv(glGetUniformLocation(stepProgram,"seedChannels"),32,channels);
        glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,targets[front]);
        Target(targets[1-front]);glDrawArrays(GL_TRIANGLES,0,3);front=1-front;
    }
    void DrawDisplay(SimTextures::State& state)
    {
        glUseProgram(displayProgram);Params(displayProgram,state);
        Uniform(displayProgram,"state",0);Uniform(displayProgram,"baseTexture",1);
        glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,targets[front]);
        glActiveTexture(GL_TEXTURE1);glBindTexture(GL_TEXTURE_2D,base);
        Target(output);glDrawArrays(GL_TRIANGLES,0,3);
    }
    void Update(SimTextures::State& state,bool step) override
    {
        SavedGL saved;
        int query=-1;
        for(int i=0;i<2;++i)
        {
            if(busy[i]){GLint ready=0;glGetQueryObjectiv(queries[i],GL_QUERY_RESULT_AVAILABLE,&ready);if(ready){GLuint64 ns;glGetQueryObjectui64v(queries[i],GL_QUERY_RESULT,&ns);state.gpuMs=ns/1e6;state.gpuPeakMs=std::max(state.gpuMs,state.gpuPeakMs);busy[i]=false;}}
            if(!busy[i]) query=i;
        }
        if(gpuStatActive) query=-1; // avoid nested elapsed queries with stat gpu
        if(query>=0) glBeginQuery(GL_TIME_ELAPSED,queries[query]);
        if(step){RunStep(state,false);++state.steps;state.seeds.clear();}
        DrawDisplay(state);state.dirty=false;
        if(query>=0){glEndQuery(GL_TIME_ELAPSED);busy[query]=true;}
    }
    void Snapshot(std::vector<float>& data) override
    {
        SavedGL saved;data.resize(size_t(size)*size*4);
        glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,targets[front]);
        glGetTexImage(GL_TEXTURE_2D,0,GL_RGBA,GL_FLOAT,data.data());
    }
    unsigned Texture() const override {return output;}
};
}
void UpdateSimulationTextures()
{
    if(!SimTextures::Enabled || !primaryLevel) return;
    ++SimTextures::Frame;
    double now=primaryLevel->maptime/double(TICRATE);
    double wallNow=I_msTimeFS();
    for(auto& s:SimTextures::States(primaryLevel))
    {
        bool visible=s.lastVisible && SimTextures::Frame-s.lastVisible<=2;
        if(!visible && s.seeds.empty()) continue;
        if(!s.backend) s.backend.reset(new GLBackend(s));
        bool step=!s.paused && now+1e-9>=s.nextUpdate && (s.lastWallUpdate<0 || wallNow-s.lastWallUpdate>=1000.0/35);
        if(step || s.dirty) s.backend->Update(s,step);
        if(step)
        {
            s.lastWallUpdate=wallNow;
            const double period=1/s.definition->rate;
            s.nextUpdate=s.nextUpdate>0?s.nextUpdate+period:now+period;
            if(s.nextUpdate<=now) s.nextUpdate=now+period; // discard hitch backlog
        }
    }
}
unsigned BindSimulationTexture(FTexture* texture)
{
    auto s=SimTextures::ForTexture(texture);if(!s) return 0;
    s->lastVisible=SimTextures::Frame;
    if(!s->backend) s->backend.reset(new GLBackend(*s));
    return s->backend->Texture();
}
void ReleaseSimulationTextures()
{
    // All live levels, before GL context teardown (including saved hub maps).
    for(auto level:AllLevels()) if(level) for(auto& s:SimTextures::States(level)) if(s.backend)
    {s.backend->Snapshot(s.snapshot);s.backend.reset();}
}
}
