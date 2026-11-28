// SPDX-License-Identifier: GPL-3.0-or-later
// GL world coordinates (X,Z,Y). Must match modelshadow.vp exactly.
// MODEL_SHADOW_FACE / _NEAR / _FAR are defined by gl_shader.cpp from the atlas size and bias cvars.
#ifndef MODEL_SHADOW_FACE
#define MODEL_SHADOW_FACE 256.0
#define MODEL_SHADOW_NEAR 0.5
#define MODEL_SHADOW_FAR 2.0
#endif
const int MODEL_SHADOW_FACE_I=int(MODEL_SHADOW_FACE);
void modelCubeProject(vec3 d,out int face,out vec2 uv)
{
    vec3 a=abs(d),q;
    if(a.x>=a.y && a.x>=a.z) {
        if(d.x>=0.0){face=0;q=vec3(-d.z,-d.y,d.x);}
        else{face=1;q=vec3(d.z,-d.y,-d.x);}
    }else if(a.y>=a.z){
        if(d.y>=0.0){face=2;q=vec3(d.x,d.z,d.y);}
        else{face=3;q=vec3(d.x,-d.z,-d.y);}
    }else{
        if(d.z>=0.0){face=4;q=vec3(d.x,-d.y,d.z);}
        else{face=5;q=vec3(-d.x,-d.y,-d.z);}
    }
    uv=q.xy/q.z*.5+.5;
}
vec3 modelCubeRay(vec2 uv,int face)
{
    vec2 p=uv*2.0-1.0;
    if(face==0)return vec3(1,-p.y,-p.x);
    if(face==1)return vec3(-1,-p.y,p.x);
    if(face==2)return vec3(p.x,1,p.y);
    if(face==3)return vec3(p.x,-1,-p.y);
    if(face==4)return vec3(p.x,-p.y,1);
    return vec3(-p.x,-p.y,-1);
}
float modelRadialDepth(sampler2D atlas,vec3 d,int slot)
{
    int face;vec2 uv;modelCubeProject(d,face,uv);
    uv=clamp(uv,vec2(.5/MODEL_SHADOW_FACE),vec2(1.0-.5/MODEL_SHADOW_FACE));
    return texture(atlas,(uv+vec2(face,slot))/vec2(6,5)).r;
}
float sampleModelShadow(sampler2D atlas,vec3 d,int slot,int tileMask)
{
    float distance=length(d);if(distance<.25)return 1.0;
    int face;vec2 uv;modelCubeProject(d,face,uv);
    if((tileMask&(1<<(slot*6+face)))==0)return 1.0;
    vec2 p=uv*MODEL_SHADOW_FACE-.5,base=floor(p),f=fract(p);
    float lit=0.0;
    if(base.x>=1.0&&base.x<=MODEL_SHADOW_FACE-3.0&&base.y>=1.0&&base.y<=MODEL_SHADOW_FACE-3.0){
        ivec2 ib=ivec2(base)+ivec2(face,slot)*MODEL_SHADOW_FACE_I;
        float wx[4]=float[4](.25-.25*f.x,.5-.25*f.x,.25+.25*f.x,.25*f.x);
        float wy[4]=float[4](.25-.25*f.y,.5-.25*f.y,.25+.25*f.y,.25*f.y);
        float farEdge=distance-MODEL_SHADOW_FAR,nearEdge=distance-MODEL_SHADOW_NEAR;
        for(int y=-1;y<=2;++y){
            float row=0.0;
            for(int x=-1;x<=2;++x){
                float depth=texelFetch(atlas,ib+ivec2(x,y),0).r;
                row+=wx[x+1]*smoothstep(farEdge,nearEdge,depth);
            }
            lit+=wy[y+1]*row;
        }
        return clamp(lit,0.0,1.0);
    }
    // Interpolate 3x3 PCF windows with a continuous four-tap tent per axis.
    // Every tap is reprojected, so taps outside a face use its neighbor,
    // never another light's atlas row. No time noise or moving kernel basis.
    for(int y=-1;y<=2;++y)for(int x=-1;x<=2;++x){
        vec2 k=vec2(x,y);
        vec2 weight=max(vec2(0.0),vec2(.5)-abs(k-f)*.25);
        vec3 tap=modelCubeRay((base+k+.5)/MODEL_SHADOW_FACE,face);
        float depth=modelRadialDepth(atlas,tap,slot);
        lit+=weight.x*weight.y*smoothstep(distance-MODEL_SHADOW_FAR,distance-MODEL_SHADOW_NEAR,depth);
    }
    return clamp(lit,0.0,1.0);
}
float sampleModelShadow(sampler2D atlas,vec3 d,int slot)
{
    return sampleModelShadow(atlas,d,slot,0x3fffffff);
}
