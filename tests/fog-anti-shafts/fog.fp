// SPDX-License-Identifier: GPL-3.0-or-later
// Doom XYZ, matching live practical lights and the engine's polar shadow map.
vec3 worldAt(vec2 uv, float depth) {
    vec2 q = (uv - DepthViewport.zw) / DepthViewport.xy;
    vec4 p = DepthInverseViewProjection * vec4(q*2.0-1.0, depth*2.0-1.0, 1.0);
    return (p.xyz/p.w).xzy;
}
float roomDensity(vec3 p) {
    float a=clamp((p.x-448.0)/64.0,0.0,1.0);
    float b=clamp((p.x-1280.0)/64.0,0.0,1.0);
    return a*a*(3.0-2.0*a)*(1.0-b*b*(3.0-2.0*b));
}
float density(vec3 p, vec3 camera) {
    // Fixed world banks plus a low-amplitude camera mist; no time noise or
    // temporal accumulation. A stationary view/light produces identical fog.
    float bank = 1.0 + .24*sin(p.x*.013 + p.y*.009)*cos(p.z*.018);
    float nearMist = .08*exp(-length(p-camera)/72.0);
    return roomDensity(p)*max(.2, bank + nearMist)*exp(-max(p.z-FogFloor, 0.0)*.003);
}
float opticalDepth(vec3 c, vec3 w, float s) {
    float integral = (5.0*density(c+w*s*.1127016654,c)
                    +8.0*density(c+w*s*.5,c)
                    +5.0*density(c+w*s*.8872983346,c))/18.0;
    // Emergence knee preserves the immediate combat space.
    float fogDistance=s*(5.0*roomDensity(c+w*s*.1127016654)
                         +8.0*roomDensity(c+w*s*.5)
                         +5.0*roomDensity(c+w*s*.8872983346))/18.0;
    float x=fogDistance/128.0;
    float knee=FogKnee*pow(x,6.0)/(1.0+pow(x,5.0));
    return FogSigma*s*integral + knee;
}
float shadowU(vec2 d) {
    if(abs(d.y)>abs(d.x)) return (d.y>=0.0 ? .125 : .625) + d.x/d.y*.125;
    return (d.x>=0.0 ? .375 : .875) - d.y/d.x*.125;
}
float visibility(vec3 p, vec4 light, float row) {
    if(AntiShafts==0) return 1.0;
    vec2 d=p.xy-light.xy;
    float distance=length(d);
    if(distance<1.0) return 1.0;
    // Three polar taps soften moving actor-column edges without history trails.
    float u=shadowU(d), du=1.0/float(textureSize(FogShadowMap,0).x);
    float lit=0.0;
    for(int k=-1;k<=1;++k) {
        float hit=sqrt(max(0.0,texture(FogShadowMap,vec2(fract(u+float(k)*du),(row+.5)/1024.0)).r));
        lit+=1.0-smoothstep(hit+1.0,hit+7.0,distance);
    }
    return lit/3.0;
}
void main() {
    vec3 c=CameraPosition, delta=worldAt(TexCoord,texture(DepthTexture,TexCoord).r)-c;
    float s=min(length(delta),768.0);
    vec3 w=delta/max(length(delta),.0001);
    float tau=opticalDepth(c,w,s), T=exp(-tau);
    vec3 fog=(1.0-T)*FogColor;
    vec4 positions[4]=vec4[4](FogLightPosition0,FogLightPosition1,FogLightPosition2,FogLightPosition3);
    vec4 colors[4]=vec4[4](FogLightColor0,FogLightColor1,FogLightColor2,FogLightColor3);
    // Static interleaved sampling: no frame index, no flickering phase changes.
    float jitter=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    for(int l=0;l<4;++l) {
        vec4 lamp=positions[l];
        if(lamp.w<=0.0) continue;
        vec3 m=c-lamp.xyz;
        float b=dot(m,w),disc=b*b-dot(m,m)+lamp.w*lamp.w;
        if(disc<=0.0) continue;
        float lo=max(0.0,-b-sqrt(disc)),hi=min(s,-b+sqrt(disc));
        if(hi<=lo) continue;
        float ds=(hi-lo)/16.0;
        for(int i=0;i<16;++i) {
            float t=lo+(float(i)+jitter)*ds;
            vec3 p=c+w*t, fromLamp=p-lamp.xyz;
            float dist=length(fromLamp), r=clamp(dist/lamp.w,0.0,1.0);
            float attenuation=pow(1.0-r*r,2.0);
            float mu=dot(fromLamp/max(dist,.001),-w);
            float phase=(1.0-.35*.35)/(12.5663706*pow(1.0+.35*.35-.7*mu,1.5));
            fog+=exp(-opticalDepth(c,w,t))*FogSigma*density(p,c)*ds
                 *attenuation*phase*colors[l].rgb*FogScatter*visibility(p,lamp,colors[l].w);
        }
    }
    FragColor=vec4(fog,1.0-T);
}
