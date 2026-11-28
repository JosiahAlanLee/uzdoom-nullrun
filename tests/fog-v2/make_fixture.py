#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import struct
O=Path(__file__).resolve().parent
B=Path('/home/echevarian/dev/shared/codex/nullrun-build-20261101e')
# Clockwise polygons; the right-hand doorway is physically open to a bright recess.
polys=[([(-128,0),(-128,1024),(128,1024),(128,304),(128,176),(128,0)],0), ([(128,176),(128,304),(384,304),(384,176)],1)]
# Thin ceiling ducts and left-wall columns break the long corridor silhouette.
for y in [400,640,880]:polys.append(([(-128,y),(-128,y+24),(-106,y+24),(-106,y)],2))
# Isolated columns are drawn inside the corridor as raised sectors.
polys.append(([(150,275),(154,279),(204,229),(200,225)],3))
verts=[];edges={};sides=[];lines=[]
for points,sector in polys:
 for a,b in zip(points,points[1:]+points[:1]):
  for pt in [a,b]:
   if pt not in verts:verts.append(pt)
  key=tuple(sorted([a,b]));side=len(sides);sides.append(sector)
  if key in edges:lines[edges[key]]['back']=side
  else:
   back=None
   if sector in [2,3]:back=len(sides);sides.append(0 if sector==2 else 1)
   edges[key]=len(lines);lines.append(dict(a=verts.index(a),b=verts.index(b),front=side,back=back))
text='namespace="ZDoom";\n'
for x,y in verts:text+=f'vertex {{ x={x}; y={y}; }}\n'
open_sides={i for line in lines if line["back"] is not None for i in [line["front"],line["back"]]}
for side_index,sec in enumerate(sides):
 middle="-" if side_index in open_sides else "V2WALL"
 upper="NRLDOOR" if sec==3 or (side_index in open_sides and sec==1) else "V2WALL"
 text+=f'sidedef {{ sector={sec}; texturemiddle="{middle}"; texturetop="{upper}"; texturebottom="{upper}"; }}\n'
for line in lines:
 back=line['back'];text+=f'linedef {{ v1={line["a"]}; v2={line["b"]}; sidefront={line["front"]}; '+(f'sideback={back}; twosided=true;' if back is not None else 'blocking=true;')+' }\n'
text+='sector { heightfloor=0; heightceiling=192; texturefloor="NRFCON1"; textureceiling="NRWPLS1"; lightlevel=126; }\n'
text+='sector { heightfloor=0; heightceiling=144; texturefloor="NRFCON1"; textureceiling="F_SKY1"; lightlevel=255; lightcolor=13819898; }\n'
text+='sector { heightfloor=192; heightceiling=192; texturefloor="NRWPLS1"; textureceiling="NRWPLS1"; lightlevel=90; }\n'
text+='sector { heightfloor=144; heightceiling=144; texturefloor="NRLDOOR"; textureceiling="NRLDOOR"; lightlevel=210; lightcolor=13819898; }\n'
text+='thing { x=-24; y=48; type=1; angle=86; skill1=true; skill2=true; skill3=true; skill4=true; skill5=true; single=true; }\n'
(O/'corridor.udmf').write_text(text)
lumps=[('MAP01',b''),('TEXTMAP',text.encode()),('ENDMAP',b'')];data=b'';directory=b''
for name,blob in lumps:directory+=struct.pack('<II8s',12+len(data),len(blob),name.encode());data+=blob
wad=struct.pack('<4sII',b'PWAD',len(lumps),12+len(data))+data+directory
base='''HardwareShader PostProcess beforebloom {
 Name NRFogV2 Shader "shaders/fog-v2.fp" 330 FogLayer Enabled
 ResolutionScale SCALE
 Uniform vec3 CameraPosition = -24 48 41
 Uniform float FogSigma = 0.0018
 Uniform float FogBeta = 0.008
 Uniform float FogFloor = 0
 Uniform float FogG = 0.35
 Uniform vec3 FogColor = 0.08 0.09 0.10
 Uniform int LightCount = 1
 Uniform int ShaftSteps = 6
'''
for i in range(4):
 base+=f'Uniform vec4 LightPosition{i} = 0 0 0 1\nUniform vec4 LightDirection{i} = 0 0 -1 0.86\nUniform vec4 LightColor{i} = 0 0 0 0.96\n'
base+='}\n'
textures='''WallTexture V2WALL, 256, 256 {
 Patch NRWPLS1, 0, 0
 Patch NRWPOR3, 0, 128
}
'''
with ZipFile(B/'game-08.pk3') as assets:
 for scale,label,count in [(1,'full',1),(.5,'half',1),(.5,'four',4)]:
  with ZipFile(O/('fog-v2-'+label+'.pk3'),'w',ZIP_DEFLATED) as z:
   z.writestr('maps/map01.wad',wad)
   z.writestr('GLDEFS',base.replace('SCALE',str(scale)).replace('LightCount = 1','LightCount = '+str(count)))
   z.writestr('shaders/fog-v2.fp',(O/'fog.fp').read_text())
   controller=(O/'controller.zs').read_text()
   if count==4:
    extra=''.join(f'PPShader.SetUniform4f("NRFogV2", "LightPosition{i}", (164, 240, 144, 720)); PPShader.SetUniform4f("NRFogV2", "LightDirection{i}", (-0.76, -0.25, -0.60, 0.86)); PPShader.SetUniform4f("NRFogV2", "LightColor{i}", (10, 11, 12, 0.96));\n' for i in range(1,4))
    controller=controller.replace('PPShader.SetUniform1f("NRFogV2", "FogFloor", 0);',extra+'PPShader.SetUniform1f("NRFogV2", "FogFloor", 0);')
   z.writestr('ZSCRIPT',controller)
   z.writestr('MAPINFO','gameinfo { AddEventHandlers = "NRFogV2Controller" }\nmap MAP01 "Door-shaft lighting fixture" { sky1 = "SKY1", 0 }')
   z.writestr('TEXTURES',textures)
   for name in ['nrwpls1','nrwpor3','nrfcon1','nrldoor']:z.writestr('textures/'+name+'.png',assets.read('textures/'+name+'.png'))
   z.writestr('FIXTURE-CREDITS.txt','GPL-3.0-or-later fixture code. Existing Null Run texture assets copied unchanged from local game-08.pk3 for this local test; retain original project asset licensing before redistribution. Argon analytic/curl/HG maths: GPL-3.0-or-later. Freedoom IWAD required, not included. Target image is read-only and not included in this PK3.')
