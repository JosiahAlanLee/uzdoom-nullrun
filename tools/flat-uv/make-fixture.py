#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Deterministic FlatUV proof map; output only in the supplied PK3 path."""
import argparse, io, struct, zipfile
from pathlib import Path
from PIL import Image
p=argparse.ArgumentParser(); p.add_argument('output',type=Path); p.add_argument('--music',type=Path); p.add_argument('--sfx',type=Path); a=p.parse_args()
root=Path(__file__).parent
text=['namespace="zdoom";']
for x,y in [(-192,-192),(-192,192),(192,192),(192,-192)]: text.append(f'vertex {{ x={x}; y={y}; }}')
for i in range(4):
 text.extend([f'sidedef {{ sector=0; texturemiddle="UVWALL"; }}',f'linedef {{ v1={i}; v2={(i+1)%4}; sidefront={i}; blocking=true; }}'])
text.append('''sector { heightfloor=0; heightceiling=128; texturefloor="UVFLOOR"; textureceiling="UVCEIL"; lightlevel=224;
 rotationfloor=37; xscalefloor=1.5; yscalefloor=.75; xpanningfloor=31; ypanningfloor=-47;
 rotationceiling=-23; xscaleceiling=.625; yscaleceiling=1.75; xpanningceiling=-19; ypanningceiling=53; }
 thing { x=0; y=-150; angle=90; type=1; skill1=true; skill2=true; skill3=true; skill4=true; skill5=true; single=true; }''')
lumps=[('MAP01',b''),('TEXTMAP','\n'.join(text).encode()),('ENDMAP',b'')]; body=bytearray(); directory=bytearray()
for name,data in lumps:
 directory+=struct.pack('<ii8s',12+len(body),len(data),name.encode().ljust(8,b'\0')); body+=data
with zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('maps/MAP01.wad',struct.pack('<4sii',b'PWAD',3,12+len(body))+body+directory)
 z.writestr('MAPINFO','gameinfo { AddEventHandlers="FlatUVProof" }\nmap MAP01 "FlatUV renderer alignment" { music="nr_music" sky1="SKY1" }')
 z.write(root/'proof.zs','ZSCRIPT')
 if a.music:z.write(a.music,'music/nr_music.wav')
 if a.sfx:
  z.write(a.sfx,'sounds/proof.wav');z.writestr('SNDINFO','proof/sfx sounds/proof.wav')
 z.writestr('GLDEFS','\n'.join(f'simulationtexture {n} {{ stepshader "shaders/seed.frag" displayshader "shaders/display.frag" resolution 512 updaterate 15 }}' for n in ['UVFLOOR','UVCEIL']))
 z.writestr('shaders/seed.frag','''#version 330 core
uniform sampler2D previousState; uniform vec4 seeds[32]; uniform int seedCount; uniform bool initializing;
in vec2 uv; out vec4 result;
void main(){float v=initializing?0.:texture(previousState,uv).r;
for(int i=0;i<seedCount;i++){vec2 d=fract(uv-seeds[i].xy+.5)-.5;v=max(v,1.-smoothstep(seeds[i].z*.5,seeds[i].z,length(d)));}result=vec4(v,0,0,0);}''')
 z.writestr('shaders/display.frag','''#version 330 core
uniform sampler2D state; uniform sampler2D baseTexture; in vec2 uv; out vec4 result;
void main(){result=vec4(mix(texture(baseTexture,uv).rgb,vec3(.75,.32,.08),texture(state,uv).r),1);}''')
 for name,size in [('UVFLOOR',(256,128)),('UVCEIL',(128,256)),('UVWALL',(64,64))]:
  im=Image.new('RGB',size,(55,61,64)); b=io.BytesIO(); im.save(b,format='PNG'); z.writestr('textures/'+name+'.png',b.getvalue())
 # A narrow cyan vertical sprite has its bottom at the exact world contact XY.
 im=Image.new('RGBA',(3,32),(40,160,180,255)); b=io.BytesIO(); im.save(b,format='PNG'); z.writestr('sprites/UVPTA0.png',b.getvalue())
 z.writestr('TEXTURES','sprite UVPTA0, 3, 32 { Offset 1, 32 Patch UVPTA0, 0, 0 }')
print(a.output)
