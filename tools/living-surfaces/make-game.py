#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the standalone living-surfaces proof PK3 (requires Pillow, numpy)."""
import argparse,io,struct,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--size',type=int,choices=(256,512),default=256);a=p.parse_args()
a.output.parent.mkdir(parents=True,exist_ok=True)
gldefs=f'''simulationtexture LPLASTER {{ stepshader "shaders/cracks.frag" displayshader "shaders/cracks-display.frag" resolution {a.size} updaterate 15 parameter scale 10 parameter width .06 }}
simulationtexture LSLUDGE {{ stepshader "shaders/sludge.frag" displayshader "shaders/sludge-display.frag" resolution {a.size} updaterate 15 parameter viscosity .02 }}
'''
# Clockwise vertices, right-hand sidedefs face the single room.
verts=[(-256,-384),(-256,384),(256,384),(256,-384)]
text=['namespace="zdoom";']
for x,y in verts:text.append(f'vertex {{ x={x}; y={y}; }}')
for i in range(4):
 texture='LPLASTER' if i==1 else 'LSTONE'
 text.append(f'sidedef {{ sector=0; texturemiddle="{texture}"; }}')
 text.append(f'linedef {{ v1={i}; v2={(i+1)%4}; sidefront={i}; blocking=true; }}')
# Two unreachable annex cells exercise front/back upper/middle/lower UVs.
annex=[(1024,-128),(1024,0),(1024,128),(1536,128),(1536,0),(1536,-128)]
for x,y in annex:text.append(f'vertex {{ x={x}; y={y}; }}')
for i in range(6):
 sector=2 if i in (1,2,3) else 1
 text.append(f'sidedef {{ sector={sector}; texturemiddle="LSTONE"; }}')
 text.append(f'linedef {{ v1={4+i}; v2={4+(i+1)%6}; sidefront={4+i}; blocking=true; }}')
text.append('sidedef { sector=1; texturetop="LPLASTER"; texturemiddle="LPLASTER"; texturebottom="LPLASTER"; }')
text.append('sidedef { sector=2; texturetop="LPLASTER"; texturemiddle="LPLASTER"; texturebottom="LPLASTER"; }')
text.append('linedef { v1=5; v2=8; sidefront=10; sideback=11; twosided=true; }')
text+=['sector { heightfloor=0; heightceiling=256; texturefloor="LSLUDGE"; textureceiling="LSTONE"; lightlevel=208; }',
       'thing { x=0; y=170; height=0; angle=90; type=1; skill1=true; skill2=true; skill3=true; skill4=true; skill5=true; single=true; coop=true; dm=true; }']
text.append('sector { heightfloor=0; heightceiling=256; texturefloor="LSTONE"; textureceiling="LSTONE"; lightlevel=160; }')
text.append('sector { heightfloor=64; heightceiling=192; texturefloor="LSTONE"; textureceiling="LSTONE"; lightlevel=160; }')
# WAD wrapper: map marker, TEXTMAP, ENDMAP. No prebuilt nodes required by UZDoom.
lumps=[('MAP01',b''),('TEXTMAP','\n'.join(text).encode()),('ENDMAP',b'')]
body=bytearray();directory=bytearray()
for name,data in lumps:
 directory+=struct.pack('<ii8s',12+len(body),len(data),name.encode().ljust(8,b'\0'));body+=data
wad=struct.pack('<4sii',b'PWAD',len(lumps),12+len(body))+body+directory
with zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED) as z:
 for path in sorted((root/'game').rglob('*')):
  if path.is_file():z.write(path,str(path.relative_to(root/'game')))
 z.writestr('GLDEFS',gldefs);z.writestr('maps/MAP01.wad',wad)
 rng=np.random.default_rng(719)
 for name,color,shape in [('LPLASTER',(.62,.59,.51),(256,512)),('LSLUDGE',(.14,.22,.10),(512,512)),('LSTONE',(.22,.24,.21),(128,128))]:
  h,w=shape;noise=rng.normal(0,.006,(h,w,1));arr=np.clip(np.array(color)[None,None,:]+noise,0,1)
  stream=io.BytesIO();Image.fromarray((arr*255).astype('uint8')).save(stream,format='PNG');z.writestr(f'textures/{name}.png',stream.getvalue())
 for name in ('COPYING','NOTICE.md'):z.write(root/name,'living-surfaces/'+name)
print(a.output)
