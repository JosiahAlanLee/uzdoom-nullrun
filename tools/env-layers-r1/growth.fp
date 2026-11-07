// GPL-3.0-or-later. Adapted from Argon's 20261107 Physarum / Gray-Scott growth.
// Four bound textures: three real level fields and one tileable branching detail.
void SetupMaterial(inout Material material) {
 SetMaterialProps(material,vTexCoord.st);
 material.Specular=texture(speculartexture,vTexCoord.st).rgb;
 material.Glossiness=uSpecularMaterial.x;material.SpecularLevel=uSpecularMaterial.y;
 if(uNrEnvironment.x<61.||uNrEnvironment.x>63.)return;
 if(uNrEnvironment.y<.001||uNrEnvironment.z<=0.)return;
 vec3 p=pixelpos.xzy;vec3 n=normalize(vWorldNormal.xzy);vec4 bounds=vec4(0);vec4 field=vec4(0);vec2 uv;
 // Generated level bounds / texture selection inserted here.
 NR_LEVEL_FIELDS
 vec3 w=pow(abs(n),vec3(4));w/=max(dot(w,vec3(1)),.0001);
 vec3 q=p/64.;
 vec4 d=textureGrad(growthDetail,fract(q.yz),dFdx(q.yz),dFdy(q.yz))*w.x+textureGrad(growthDetail,fract(q.xz),dFdx(q.xz),dFdy(q.xz))*w.y+textureGrad(growthDetail,fract(q.xy),dFdx(q.xy),dFdy(q.xy))*w.z;
 // Broad low-contrast felt, with secondary branching rather than bright wire lines.
 float moisture=clamp(field.b,0.,1.);
 float height=clamp(exp(-max(p.z,0.)/84.)+moisture*.65,.12,1.);
 float threads=smoothstep(.13,.75,field.r*(.45+.65*d.r));
 float felt=smoothstep(.10,.68,field.g*(.65+.55*d.g)+moisture*.22);
 float cover=clamp((threads*.28+felt*.63)*height*field.a*uNrEnvironment.z,0.,.72);
 vec3 tone=mix(vec3(.61,.62,.53),vec3(.37,.45,.39),moisture);
 float luminance=dot(material.Base.rgb,vec3(.2126,.7152,.0722));
 tone=mix(vec3(luminance),tone,.52);
 float salt=(exp(-pow((p.z-32.)/3.,2.))*.5+exp(-pow((p.z-17.6)/3.2,2.))*.7+exp(-pow((p.z-6.4)/2.8,2.))*.4)*(1.-abs(n.z))*field.b*field.a*.14;
 material.Base.rgb=mix(material.Base.rgb,tone,cover);
 material.Base.rgb=mix(material.Base.rgb,vec3(.65,.64,.58),clamp(salt*uNrEnvironment.z,0.,.18));
 material.Glossiness=mix(material.Glossiness,4.,cover);
 material.Specular*=1.-cover*.65;
}
