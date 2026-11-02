// SPDX-License-Identifier: AGPL-3.0-or-later
// Source: HydraPy ops_marble.py swirl (_np_swirl), inverse circular advection.
// Adds a decaying wake/velocity field so foot disturbances continue to spread.
#version 330 core
uniform sampler2D previousState;
uniform vec4 seeds[32];
uniform int seedChannels[32];
uniform int seedCount;
uniform bool initializing;
uniform float viscosity;
in vec2 uv;
out vec4 result;
vec4 sampleState(vec2 p){return texture(previousState,fract(p));}
void main(){
    if(initializing){float r=.5+.36*sin(uv.x*62.83185+sin(uv.y*25.13274)*2)+.08*sin(uv.y*75.398);result=vec4(r,0,0,0);return;}
    vec4 old=sampleState(uv);vec2 p=uv,velocity=old.ba*.97;
    float wake=old.g*.985;
    for(int i=0;i<seedCount;++i){
        if(seedChannels[i]!=0)continue;
        vec2 q=fract(p-seeds[i].xy+.5)-.5;
        float r=length(q),radius=max(seeds[i].z,.001);
        float fall=pow(.5,abs(r-radius)/max(radius*.35,.001));
        float angle=-seeds[i].w*.003*fall/max(r,.001);
        float c=cos(angle),s=sin(angle);
        p=seeds[i].xy+vec2(c*q.x-s*q.y,s*q.x+c*q.y);
        float brush=(1-smoothstep(0.,radius,r))*abs(seeds[i].w);
        wake=max(wake,brush);
        velocity+=vec2(-q.y,q.x)/max(r,.001)*brush*.001;
    }
    velocity=clamp(velocity,vec2(-.003),vec2(.003));
    p-=velocity;
    vec2 px=1./vec2(textureSize(previousState,0));
    float pigment=sampleState(p).r;
    float blur=(sampleState(p+vec2(px.x,0)).r+sampleState(p-vec2(px.x,0)).r+sampleState(p+vec2(0,px.y)).r+sampleState(p-vec2(0,px.y)).r)*.25;
    pigment=mix(pigment,blur,clamp(viscosity,0.,.1));
    result=vec4(clamp(pigment,old.r-.025,old.r+.025),clamp(wake,old.g-.025,old.g+.025),velocity);
}
