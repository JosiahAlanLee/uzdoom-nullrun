// SPDX-License-Identifier: GPL-3.0-or-later
// Ray/convex-prism water: opaque scene depth supplies the submerged endpoint.
layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;
layout(binding=0) uniform sampler2D Scene;
layout(binding=1) uniform sampler2D Depth;
layout(binding=2) uniform sampler2D Volumes;
vec4 row(int i)
{
 return vec4(texelFetch(Volumes,ivec2(0,i),0).r, texelFetch(Volumes,ivec2(1,i),0).r,
             texelFetch(Volumes,ivec2(2,i),0).r, texelFetch(Volumes,ivec2(3,i),0).r);
}
void main()
{
 vec4 color = texture(Scene, TexCoord);
 float depth = texture(Depth, TexCoord).r;
 vec2 sceneUV = (TexCoord - DepthViewport.zw) / DepthViewport.xy;
 vec4 h = InverseViewProjection * vec4(sceneUV * 2.0 - 1.0, min(depth,0.999999) * 2.0 - 1.0, 1.0);
 vec3 delta = h.xyz / h.w - Camera.xyz;
 float distance = length(delta);
 vec3 ray = delta / max(distance,0.0001);
 float wet = 0.0, first = distance;
 vec4 surface = vec4(0.0);
 int at = 0;
 for (int v=0; v<VolumeCount; ++v)
 {
  int n = int(row(at).x);
  float enter = 0.0, leave = distance;
  vec4 top = row(at+1);
  for (int j=0; j<n; ++j)
  {
   vec4 p = row(at+1+j);
   float a = dot(p.xyz,Camera.xyz) + p.w;
   float b = dot(p.xyz,ray);
   if (abs(b)<0.000001)
   {
    // Half-open shared boundaries: a ray lying along a BSP edge belongs
    // to one prism, avoiding doubled extinction on internal leaf seams.
    bool positive = p.x>0.0 || (p.x==0.0 && (p.z>0.0 || (p.z==0.0 && p.y>0.0)));
    if(a>0.001 || (abs(a)<=0.001 && positive)) leave = -1.0;
   }
   else if (b<0.0) enter = max(enter,-a/b);
   else leave = min(leave,-a/b);
  }
  if (leave>enter)
  {
   wet += leave-enter;
   if (enter<first) { first=enter; surface=top; }
  }
  at += n+1;
 }
 if (wet<=0.0 || Density<=0.0) { FragColor=color; return; }
 // Beer-Lambert RGB extinction: red goes first, then blue, then green.
 vec3 transmittance = exp(-wet * Density * vec3(1.65,0.75,1.05));
 vec3 rgb = color.rgb * transmittance + vec3(0.003,0.018,0.014)*(1.0-transmittance);
 // A continuous, analytic normal map. No caustics, noise frames, bright
 // specular pulses or scene-colour displacement at geometry silhouettes.
 vec3 hit = Camera.xyz + ray*first;
 float height = dot(surface.xyz,Camera.xyz)+surface.w;
 float topHit = abs(dot(surface.xyz,hit)+surface.w);
 if (height>0.0 && topHit<0.1 && first>0.0)
 {
  vec2 q=hit.xz;
  float t=InputTime*0.35;
  vec2 slope=vec2(0.045*cos(q.x*0.035+q.y*0.018+t),
                  0.035*sin(q.y*0.028-q.x*0.012-t*0.7));
  vec3 normal=normalize(surface.xyz+vec3(slope.x,0.0,slope.y));
  float fresnel=0.025+0.22*pow(1.0-clamp(dot(normal,-ray),0.0,1.0),5.0);
  rgb=mix(rgb,vec3(0.028,0.047,0.043),fresnel);
  // Low-amplitude broad reflection variation makes the normal map readable
  // even when extinction removes the bottom. Its full green swing is <1%.
  float ripple=clamp(dot(normal.xz,vec2(0.6,0.8))/0.08,-1.0,1.0);
  rgb+=vec3(0.003,0.008,0.006)*(0.5+0.5*ripple);
 }
 FragColor=vec4(rgb,color.a);
}
