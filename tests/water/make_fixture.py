#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import json,struct,zipfile,shutil,io
from PIL import Image
flat=io.BytesIO();Image.new("RGB",(64,64),(20,38,31)).save(flat,format="PNG")
import sys
O=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent/'build')
O.mkdir(parents=True,exist_ok=True)
v=[];s=[];d=[];l=[];edges={};lookup={}
def vertex(p):
 if p not in lookup:lookup[p]=len(v);v.append(dict(x=p[0],y=p[1]))
 return lookup[p]
def sector(lo,hi,tag=0,flat='FLOOR4_8'):
 s.append(dict(heightfloor=lo,heightceiling=hi,texturefloor=flat,textureceiling='NRWATER' if flat=='NRWATER' else 'CEIL5_2',lightlevel=160,id=tag));return len(s)-1
def rect(x0,y0,x1,y1,sec,kind=0,target=0,alpha=255):
 pts=[(x0,y0),(x0,y1),(x1,y1),(x1,y0)]
 for a,b in zip(pts,pts[1:]+pts[:1]):
  side=len(d);d.append(dict(sector=sec,texturemiddle='METAL2',texturetop='METAL2',texturebottom='METAL2'))
  if (b,a) in edges:
   q=l[edges[b,a]];q.update(sideback=side,twosided=True,blocking=False);d[q['sidefront']]['texturemiddle']='-';d[side]['texturemiddle']='-'
  else:
   q=dict(v1=vertex(a),v2=vertex(b),sidefront=side,blocking=True)
   if kind:q.update(special=160,arg0=target,arg1=kind,arg2=0,arg3=alpha)
   edges[a,b]=len(l);l.append(q)
controls=[];xs=[-384,0,256,1280,1536];ys=[-512,-384,-40,40,384,512];tag=100
for x0,x1 in zip(xs,xs[1:]):
 for y0,y1 in zip(ys,ys[1:]):
  pool=0<=x0 and x1<=1280 and -384<=y0 and y1<=384
  lo=(-32 if x0==0 else -768) if pool else 32
  tag+=1;rect(x0,y0,x1,y1,sector(lo,256,tag))
  if pool:
   controls.append((lo,0,tag,2,24))
   if y0==-40:controls.append((16,32,tag,1,255))
for i,(lo,hi,target,kind,alpha) in enumerate(controls):rect(2048+i*64,0,2080+i*64,32,sector(lo,hi,flat='NRWATER' if kind==2 else 'FLOOR4_8'),kind,target,alpha)
things=[dict(x=-200,y=0,angle=0,type=1,skill1=True,skill2=True,skill3=True,skill4=True,skill5=True,single=True,coop=True,dm=True)]
fmt=lambda x:json.dumps(x) if isinstance(x,str) else str(x).lower() if isinstance(x,bool) else str(x)
text='namespace="ZDoom";\n'+''.join(n+' { '+' '.join(k+'='+fmt(x)+';' for k,x in row.items())+' }\n' for n,rows in [('vertex',v),('sidedef',d),('linedef',l),('sector',s),('thing',things)] for row in rows)
def wad(name):
 data=b'';entries=[]
 for n,blob in [(name,b''),('TEXTMAP',text.encode()),('ENDMAP',b'')]:entries.append((12+len(data),len(blob),n));data+=blob
 return struct.pack('<4sII',b'PWAD',3,12+len(data))+data+b''.join(struct.pack('<II8s',a,b,c.encode()) for a,b,c in entries)
zs='''version "4.14"
class WaterReview : EventHandler {
 int Phase, PhaseTic; bool Moving;
 override void NetworkProcess(ConsoleEvent e) { if(e.Name=='water_stage'){Phase=e.Args[0];Moving=e.Args[1]!=0;PhaseTic=level.time;} }
 override void WorldTick() {
  if(level.levelnum!=1&&level.levelnum!=48)return;
  let p=players[0].mo;if(!p)return;
  if(Phase>0){
   p.bNOGRAVITY=true;p.bINVULNERABLE=true;
   double wave=Moving?sin((level.time-PhaseTic)*0.6):0.;
   if(Phase==1){p.SetOrigin((-60,220,96+wave*8),false);p.Angle=0;p.Pitch=28;}
   if(Phase==2){p.SetOrigin((600,220,96+wave*8),false);p.Angle=0;p.Pitch=28;}
   if(Phase==3){p.SetOrigin((600,220,-144+wave*24),false);p.Angle=0;p.Pitch=0;}
   if(Phase==4){p.SetOrigin((600,220,-50+wave*24),false);p.Angle=0;p.Pitch=0;}
  }
 }
}
'''
with zipfile.ZipFile(O/'lab.pk3','w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('flats/NRWATER.png',flat.getvalue());z.writestr('maps/MAP01.wad',wad('MAP01'));z.writestr('MAPINFO','map MAP01 "WATER: shallow shelf, deep basin, crossing" { levelnum=1 }\nGameInfo { AddEventHandlers="WaterReview" }');z.writestr('ZSCRIPT',zs)
