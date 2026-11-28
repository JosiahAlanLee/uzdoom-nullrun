#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Package existing, read-only creature deliveries into a fixed-camera model lab."""
import argparse, zipfile, struct
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('armature',type=Path);p.add_argument('occluder',type=Path);p.add_argument('output',type=Path);p.add_argument('--map',default='MAP01');a=p.parse_args()
zscript='''version "4.15.1"
class DQArm:Actor {Default {Radius 18;Height 96;+NOGRAVITY +CASTSPRITESHADOW +DECOUPLEDANIMATIONS} States {Spawn:DQAR A -1;Stop;}}
class DQOcc:Actor {Default {Radius 18;Height 96;+NOGRAVITY +CASTSPRITESHADOW +DECOUPLEDANIMATIONS} States {Spawn:DQOC A -1;Stop;}}
class DQCamera:Actor {Default {+NOGRAVITY +NOINTERACTION Height 0;Radius 1;CameraHeight 0;CameraFOV 75;}}
class DQReview:EventHandler {
 ui bool Rendered;
 override void RenderOverlay(RenderEvent e){if(!Rendered){Rendered=true;Console.PrintfEx(PRINT_NONOTIFY,"DQ_RENDER_READY");}}
 Actor Arm,Occ;DQCamera Cam;int Stage,Change;bool Moving;bool Dirty;
 override void WorldLoaded(WorldEvent e){
  if(level.levelnum!=1&&level.levelnum!=49)return;
  Arm=Actor.Spawn('DQArm',(0,0,0));Occ=Actor.Spawn('DQOcc',(0,0,0));Arm.Angle=270;Occ.Angle=270;
  Cam=DQCamera(Actor.Spawn('DQCamera',(100,-100,32)));Cam.Angle=135;
  let lamp=DynamicLight(Actor.Spawn('PointLight',(-80,-100,100)));lamp.args[0]=160;lamp.args[1]=175;lamp.args[2]=180;lamp.args[3]=300;
  Stage=1;Dirty=true;
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='dq_stage'){Stage=e.Args[0];Moving=e.Args[1]!=0;Change=level.time;Dirty=true;}}
 override void WorldTick(){
  if(!Arm)return;
  players[0].camera=Cam;players[0].mo.Alpha=0;players[0].mo.bINVULNERABLE=true;
  if(!Dirty&&!Moving)return;Dirty=false;
  Arm.bINVISIBLE=Stage>2;Occ.bINVISIBLE=Stage<=2;
  Actor target=Stage<=2?Arm:Occ;
  Name clip=Stage==1?'ATTACK_TORSION_RATCHET':Stage==2?'ATTACK_PILEDRIVER':Stage==3?'COIL':'STRIKE';
  int frame=Stage==1?26:Stage==2?30:Stage==3?11:7;
  int last=Stage==1?49:Stage==2?56:Stage==3?11:13;
  if(Stage==5)frame=6;
  if(Moving){int t=(level.time-Change)%(last*2);frame=t<=last?t:last*2-t;}
  target.SetAnimation(clip,framerate:0,startFrame:frame,loopFrame:frame,endFrame:frame,interpolateTics:0,flags:SAF_INSTANT);
  if(Stage<=2){Cam.SetOrigin((74,-74,26),false);Cam.Angle=135;}
  else{Cam.SetOrigin((114,-114,50),false);Cam.Angle=135;}
 }
}
'''
text='namespace="ZDoom";\n'
for x,y in [(-320,-320),(-320,160),(320,160),(320,-320)]:text+=f'vertex {{x={x};y={y};}}\n'
for i in range(4):text+=f'sidedef {{sector=0;texturemiddle="OCCWALL";}}linedef {{v1={i};v2={(i+1)%4};sidefront={i};blocking=true;}}\n'
text+='sector {heightfloor=0;heightceiling=200;texturefloor="OCCFLO";textureceiling="OCCMET";lightlevel=64;fadecolor=1514018;}\nthing {x=480;y=480;type=1;angle=90;skill1=true;skill2=true;skill3=true;skill4=true;skill5=true;single=true;}\n'
data=b'';directory=b''
for n,b in [(a.map,b''),('TEXTMAP',text.encode()),('ENDMAP',b'')]:directory+=struct.pack('<II8s',12+len(data),len(b),n.encode());data+=b
wad=struct.pack('<4sII',b'PWAD',3,12+len(data))+data+directory
with zipfile.ZipFile(a.armature) as arm,zipfile.ZipFile(a.occluder) as occ,zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED) as out:
 for src in [arm,occ]:
  for n in src.namelist():
   if n.startswith('models/') or (src==occ and n.startswith('textures/')):out.writestr(n,src.read(n))
 out.writestr('MODELDEF',arm.read('MODELDEF').decode().replace('AttackModel','DQArm').replace('OCMD','DQAR')+'\n'+occ.read('MODELDEF').decode().replace('OccluderFogModel','DQOcc').replace('OCMD','DQOC'))
 out.writestr('GLDEFS','\n'.join('material texture'+src.read('GLDEFS').decode().split('material texture',1)[1] for src in [arm,occ]))
 out.writestr('sprites/DQARA0.png',occ.read('sprites/OCLPA0.png'));out.writestr('sprites/DQOCA0.png',occ.read('sprites/OCLPA0.png'))
 out.writestr('ZSCRIPT',zscript);out.writestr('maps/'+a.map+'.wad',wad)
 out.writestr('MAPINFO',f'gameinfo {{AddEventHandlers="DQReview"}} map {a.map} "DQS: fists and glossy Occluder" {{levelnum={int(a.map[3:])} nointermission}}')
print(a.output)
