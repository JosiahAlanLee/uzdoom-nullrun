#!/usr/bin/env python3
"""Generate deterministic MAP46 acoustic stimuli over the existing Loop v7 trial."""
from pathlib import Path
import argparse,zipfile,wave,struct,math,random
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args()
O=a.output;O.mkdir(parents=True,exist_ok=True)
rng=random.Random(4321);broad=O/'probe.wav';sync=O/'sync.wav'
for path,mode,duration in [(broad,'noise',1.),(sync,'chirp',.25)]:
 with wave.open(str(path),'wb') as w:
  w.setparams((1,2,48000,0,'NONE','not compressed'))
  for start in range(0,int(48000*duration),4800):
   samples=[]
   for i in range(start,min(start+4800,int(48000*duration))):
    t=i/48000;env=min(1.,t/.01,(duration-t)/.01);v=rng.uniform(-.5,.5) if mode=='noise' else .4*math.sin(2*math.pi*(700*t+1500*t*t));samples.append(int(32767*v*env))
   w.writeframes(struct.pack('<'+'h'*len(samples),*samples))
script='''version "4.15.1"
class R3Emitter:Actor {Default {+NOINTERACTION +NOGRAVITY} States {Spawn:TNT1 A -1;Stop;}}
class R3Acoustics:EventHandler {
 Actor Emitter;int StartAt;ui bool Ready;bool Setup;
 override void OnRegister(){SetOrder(100000);}
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='r3_start'){StartAt=level.time;Console.PrintfEx(PRINT_NONOTIFY,"R3_START tic=%d",level.time);players[0].mo.A_StartSound("r3/sync",CHAN_AUTO,CHANF_UI,1,ATTN_NONE);}}
 override void WorldTick(){
  if(level.levelnum!=46)return;let p=players[0].mo;if(!p)return;
  let run=LoopRun(EventHandler.Find('LoopRun'));if(!run)return;
  run.Finished=true;run.Won=false;run.CardAge=0;
  if(!Setup){Setup=true;p.TakeInventory('LoopTransit',99);p.player.ReadyWeapon=null;p.player.PendingWeapon=WP_NOCHANGE;p.player.SetPSprite(PSP_WEAPON,null);for(int i=0;i<run.Mobs.Size();i++)if(run.Mobs[i])run.Mobs[i].Destroy();run.Mobs.Clear();Emitter=Actor.Spawn('R3Emitter',(560,96,0));Door_Close(4601,64);Door_Close(4611,64);}
  if(run.Bed){run.Bed.A_SoundVolume(CHAN_BODY,0);run.Bed.A_SoundVolume(CHAN_VOICE,0);}
  p.player.ReadyWeapon=null;p.player.PendingWeapon=WP_NOCHANGE;p.player.SetPSprite(PSP_WEAPON,null);
  if(StartAt==0||level.time-StartAt>18)for(int c=1;c<8;c++)p.A_StopSound(c);
  p.bINVULNERABLE=true;p.bNOGRAVITY=true;p.SetOrigin((400,96,0),false);p.Vel=(0,0,0);p.Angle=0;p.Pitch=0;
  SetMusicVolume(0);
  if(StartAt==0)return;int age=level.time-StartAt;
  if(age==1)Console.PrintfEx(PRINT_NONOTIFY,"R3_CLOSED tic=%d",level.time);
  if(age==35||age==245||age==385){Emitter.A_StartSound("v7/search",CHAN_VOICE,0,.65,.22);Console.PrintfEx(PRINT_NONOTIFY,"R3_MUTTER age=%d",age);}
  if(age==105||age==280||age==455){Emitter.A_StartSound("wp/transit/fire",CHAN_WEAPON,0,.8,.22);Console.PrintfEx(PRINT_NONOTIFY,"R3_SHOT age=%d",age);}
  if(age==140||age==315||age==490||age==735){Emitter.A_StartSound("r3/probe",CHAN_BODY,0,.5,.22);Console.PrintfEx(PRINT_NONOTIFY,"R3_PROBE age=%d",age);}
  if(age==210){Door_Open(4601,8);Console.PrintfEx(PRINT_NONOTIFY,"R3_OPENING age=%d",age);}
  if(age==350)Console.PrintfEx(PRINT_NONOTIFY,"R3_OPEN age=%d",age);
  if(age==560){Emitter.SetOrigin((400,80,0),false);Console.PrintfEx(PRINT_NONOTIFY,"R3_SAME_ROOM age=%d",age);}
  if(age==595||age==665){Emitter.A_StartSound("loop/tick",CHAN_VOICE,0,.8,.22);Console.PrintfEx(PRINT_NONOTIFY,"R3_TICK age=%d",age);}
  if(age==805)Console.PrintfEx(PRINT_NONOTIFY,"R3_DONE age=%d",age);
 }
 override void RenderOverlay(RenderEvent e){if(!Ready&&level.time>105){Ready=true;Console.PrintfEx(PRINT_NONOTIFY,"R3_READY");}}
}
'''
with zipfile.ZipFile(O/'acoustics-fixture.pk3','w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('ZSCRIPT',script);z.writestr('MAPINFO','GameInfo { AddEventHandlers="R3Acoustics" }');z.writestr('SNDINFO','r3/probe sounds/r3/probe.wav\nr3/sync sounds/r3/sync.wav\n$pitchshift r3/probe 0\n$pitchshift r3/sync 0\n');z.write(broad,'sounds/r3/probe.wav');z.write(sync,'sounds/r3/sync.wav')
print(O/'acoustics-fixture.pk3')
