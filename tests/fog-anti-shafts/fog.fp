// SPDX-License-Identifier: GPL-3.0-or-later
// Integrate one continuous medium. All geometry/light positions are Doom XYZ.
vec3 worldAt(vec2 uv,float d) {
    vec2 q=(uv-DepthViewport.zw)/DepthViewport.xy;
    vec4 p=DepthInverseViewProjection*vec4(q*2.0-1.0,d*2.0-1.0,1.0);
    return (p.xyz/p.w).xzy;
}
vec3 eyePosition() {
    vec2 centre=DepthViewport.zw+DepthViewport.xy*.5;
    vec3 nearPoint=worldAt(centre,0.0), along=worldAt(centre,.5)-nearPoint;
    return nearPoint-normalize(along)/DepthLinearize.y;
}
float roomDensity(vec3 p) {
    // Overlapping banks have no clipped boundary at a sector or doorway.
    vec2 a=vec2((p.x-704.0)/340.0,p.y/400.0);
    vec2 b=vec2((p.x-1152.0)/340.0,p.y/400.0);
    float banks=exp(-dot(a*a,a*a))+exp(-dot(b*b,b*b));
    return 1.0-exp(-1.35*banks);
}
float density(vec3 p,vec3 eye) {
    float time=InputTimeGame;
    vec3 q=(p+vec3(-.8*time,.32*time,0.0))*.009;
    q+=.45*vec3(sin(q.y*.7),sin(q.z*.9),sin(q.x*.8));
    float banks=sin(q.x+.3*sin(q.z))*cos(q.y*.8-.025*time);
    float wisps=sin(2.7*q.x+1.7*q.y-1.3*q.z+.013*time);
    float fine=sin(6.2*q.y-3.5*q.x+.019*time)*cos(4.7*q.z+.3);
    float noise=max(.18,1.0+.46*banks+.25*wisps+.10*fine);
    float z=max(p.z-FogFloor,0.0);
    float height=exp(-z/78.0)*(1.0-smoothstep(92.0,180.0,z));
    float nearMist=.06*exp(-length(p-eye)/96.0);
    return roomDensity(p)*height*(noise+nearMist);
}
float shadowU(vec2 d) {
    if(abs(d.y)>abs(d.x))return (d.y>=0.0?.125:.625)+d.x/d.y*.125;
    return (d.x>=0.0?.375:.875)-d.y/d.x*.125;
}
float visibility(vec3 p,vec4 lamp,float row,int slot) {
    if(AntiShafts==0)return 1.0;
    vec2 d=p.xy-lamp.xy;float distance=length(d);
    if(distance<1.0)return 1.0;
    float width=float(textureSize(FogShadowMap,0).x);
    float texel=shadowU(d)*width-.5,base=floor(texel),f=fract(texel),lit=0.0;
    // Interpolate adjacent PCF windows instead of snapping a three-tap
    // window to the next polar texel as the camera/creature moves.
    for(int k=-1;k<=2;++k){
        float hit=sqrt(max(0.0,texture(FogShadowMap,vec2(fract((base+float(k)+.5)/width),(row+.5)/1024.0)).r));
        float weight=max(0.0,.5-abs(float(k)-f)*.25);
        lit+=weight*(1.0-smoothstep(hit+1.0,hit+9.0,distance));
    }
    return lit*FogModelVisibility(p,slot);
}
void main() {
    vec3 c=eyePosition();
    vec3 delta=worldAt(TexCoord,texture(DepthTexture,TexCoord).r)-c;
    float s=min(length(delta),768.0);vec3 w=delta/max(length(delta),.00001);
    vec4 positions[5]=vec4[5](FogLightPosition0,FogLightPosition1,FogLightPosition2,FogLightPosition3,FogLightPosition4);
    vec4 colors[5]=vec4[5](FogLightColor0,FogLightColor1,FogLightColor2,FogLightColor3,FogLightColor4);
    float jitter=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    vec3 fog=vec3(0.0);float T=1.0,tau=0.0;
    // Fixed eight-unit strata. The final partial interval grows continuously:
    // changing depth never redistributes all samples or changes an integer LOD.
    for(int i=0;i<96;++i){
        float ds=clamp(s-float(i)*8.0,0.0,8.0);if(ds<=0.0)break;
        float t=float(i)*8.0+ds*(.4+.2*jitter);vec3 p=c+w*t;
        float dtau=FogSigma*density(p,c)*ds;
        // Smooth effective contrast extinction from integrated density, not a
        // three-node distance knee. The segment opacity is energy bounded.
        float optical=dtau+2.0*((tau+dtau)*(tau+dtau)-tau*tau);
        float opacity=1.0-exp(-optical);tau+=dtau;
        vec3 source=FogColor;
        for(int l=0;l<5;++l){
            vec4 lamp=positions[l];if(lamp.w<=2.0)continue;
            vec3 fromLamp=p-lamp.xyz;float distance=length(fromLamp);
            float r=distance/lamp.w;if(r>=1.0)continue;
            // A finite practical emitter avoids a phase-direction flip when a
            // sample crosses the point origin. No time jitter is involved.
            float mu=dot(fromLamp,-w)/sqrt(distance*distance+144.0),g=.55;
            float phase=(1.0-g*g)/(12.5663706*pow(1.0+g*g-2.0*g*mu,1.5));
            float attenuation=pow(1.0-r*r,2.0);
            if(l==4) attenuation*=smoothstep(FogPlayerDirection.w,FogPlayerInner,dot(fromLamp/max(distance,.00001),FogPlayerDirection.xyz));
            source+=FogScatter*phase*attenuation*colors[l].rgb*visibility(p,lamp,colors[l].w,l);
        }
        fog+=T*opacity*source;T*=1.0-opacity;
    }
    FragColor=vec4(fog,FogDiagnostic!=0?1.0:1.0-T);
}
