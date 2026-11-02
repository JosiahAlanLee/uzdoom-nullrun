// SPDX-License-Identifier: GPL-3.0-or-later
// Port of Argon's reviewed nullrun_fork_volumetric_fog.py, GPL-3.0-or-later.
// Light and camera uniforms use Doom XYZ. Scene reconstruction uses renderer XZY.
vec3 worldAt(vec2 uv,float d) {
    vec2 q=(uv-DepthViewport.zw)/DepthViewport.xy;
    vec4 p=DepthInverseViewProjection*vec4(q*2.0-1.0,d*2.0-1.0,1.0);
    return (p.xyz/p.w).xzy;
}
float tauHeight(vec3 c,vec3 w,float s) {
    float u=FogBeta*w.z*s;
    float ratio=abs(u)<1e-4 ? 1.0-u*0.5+u*u/6.0-u*u*u/24.0 : (1.0-exp(clamp(-u,-80.0,80.0)))/u;
    return max(0.0,FogSigma*exp(clamp(-FogBeta*(c.z-FogFloor),-80.0,80.0))*s*ratio);
}
vec3 curlFlow(vec3 p,float t) {
    float a=0.35,b=0.45,c=0.55;
    float px_y=0.60*a*cos(a*p.y+0.7*t)*cos(a*p.z-0.5*t);
    float px_z=-0.60*a*sin(a*p.y+0.7*t)*sin(a*p.z-0.5*t);
    float py_z=0.50*b*cos(b*p.z-0.6*t)*cos(b*p.x+0.8*t);
    float py_x=-0.50*b*sin(b*p.z-0.6*t)*sin(b*p.x+0.8*t);
    float pz_x=0.55*c*cos(c*p.x+0.5*t)*cos(c*p.y-0.9*t);
    float pz_y=-0.55*c*sin(c*p.x+0.5*t)*sin(c*p.y-0.9*t);
    return vec3(pz_y-py_z,px_z-pz_x,py_x-px_y);
}
float density(vec3 p,float t) {
    p*=0.03;
    vec3 q=p+1.85*curlFlow(p,t);
    float a=sin(0.32*q.x+0.27*q.y)*cos(0.29*q.z-0.22*t);
    float b=0.5*sin(0.71*q.y-0.63*q.z+0.35*t)*cos(0.67*q.x);
    return clamp(1.0+0.42*(a+b),0.35,1.65);
}
float HG(float mu) {
    float g=clamp(FogG,-0.95,0.95);
    return (1.0-g*g)/(12.5663706144*pow(max(1.0+g*g-2.0*g*mu,1e-6),1.5));
}
float IGN(vec2 pixel,float frame) {
    float base=fract(52.9829189*fract(dot(pixel,vec2(0.06711056,0.00583715))));
    return fract(base+mod(frame,8.0)/8.0+floor(frame/8.0)*0.61803398875);
}
// Clip to the bounding sphere AND the forward cone, not only its sphere.
bool coneInterval(vec3 c,vec3 w,float maxS,vec4 position,vec4 direction,out vec2 interval) {
    vec3 m=c-position.xyz, axis=normalize(direction.xyz);
    float b=dot(m,w),disc=b*b-dot(m,m)+position.w*position.w;
    if(disc<=0.0) return false;
    float lo=max(0.0,-b-sqrt(disc)),hi=min(maxS,-b+sqrt(disc));
    float h=dot(m,axis),v=dot(w,axis);
    if(abs(v)<1e-7) { if(h<0.0) return false; }
    else if(v>0.0) lo=max(lo,-h/v); else hi=min(hi,-h/v);
    if(hi<=lo) return false;
    float k=direction.w*direction.w;
    float A=v*v-k,B=2.0*(h*v-k*dot(m,w)),C=h*h-k*dot(m,m);
    if(abs(A)<1e-7) {
        if(abs(B)<1e-7) { if(C<0.0) return false; }
        else if(B>0.0) lo=max(lo,-C/B); else hi=min(hi,-C/B);
        interval=vec2(lo,hi);return hi>lo;
    }
    float roots=B*B-4.0*A*C;
    if(roots<=0.0) {
        if(A<0.0) return false;
        interval=vec2(lo,hi);return true;
    }
    float r0=(-B-sqrt(roots))/(2.0*A),r1=(-B+sqrt(roots))/(2.0*A);
    float cuts[4];cuts[0]=lo;cuts[1]=hi;cuts[2]=clamp(r0,lo,hi);cuts[3]=clamp(r1,lo,hi);
    for(int i=0;i<4;++i)for(int j=i+1;j<4;++j)if(cuts[j]<cuts[i]) {float q=cuts[i];cuts[i]=cuts[j];cuts[j]=q;}
    interval=vec2(hi,lo);
    for(int i=0;i<3;++i) {
        float mid=0.5*(cuts[i]+cuts[i+1]);
        if((A*mid+B)*mid+C>=0.0) {interval.x=min(interval.x,cuts[i]);interval.y=max(interval.y,cuts[i+1]);}
    }
    return interval.y>interval.x;
}
void main() {
    float d=texture(DepthTexture,TexCoord).r;
    vec3 c=CameraPosition;
    vec3 delta=worldAt(TexCoord,d)-c;
    float s=min(length(delta),4096.0);
    vec3 w=delta/max(length(delta),1e-5);
    float tau=tauHeight(c,w,s),T=exp(-tau);
    vec3 fog=(1.0-T)*FogColor;
    vec4 positions[4]=vec4[4](LightPosition0,LightPosition1,LightPosition2,LightPosition3);
    vec4 directions[4]=vec4[4](LightDirection0,LightDirection1,LightDirection2,LightDirection3);
    vec4 colors[4]=vec4[4](LightColor0,LightColor1,LightColor2,LightColor3);
    float jitter=IGN(gl_FragCoord.xy,floor(InputTime*60.0));
    float t=InputTime*0.12;
    for(int light=0;light<4;++light) {
        if(light>=LightCount)break;
        vec2 span;
        if(!coneInterval(c,w,s,positions[light],directions[light],span))continue;
        int steps=clamp(ShaftSteps,6,8);
        float ds=(span.y-span.x)/float(steps);
        for(int i=0;i<8;++i) {
            if(i>=steps)break;
            float sk=span.x+(float(i)+jitter)*ds;
            vec3 p=c+w*sk,toSample=p-positions[light].xyz;
            float dist=max(length(toSample),0.001);
            vec3 fromLight=toSample/dist;
            float cone=smoothstep(directions[light].w,colors[light].w,dot(fromLight,normalize(directions[light].xyz)));
            float r=clamp(dist/positions[light].w,0.0,1.0);
            // Distance attenuation uses metres; geometry and optical depth use map units.
            float atten=pow(1.0-r*r,2.0)/(1.0+0.08*pow(dist*0.02,2.0));
            float sigma=FogSigma*exp(clamp(-FogBeta*(p.z-FogFloor),-80.0,80.0))*density(p,t);
            fog+=exp(-tauHeight(c,w,sk))*sigma*ds*cone*atten*HG(dot(fromLight,-w))*colors[light].rgb;
        }
    }
    FragColor=vec4(fog,1.0-T); // Only the fog layer; the engine composites scene later.
}
