"""GPL-3.0-or-later. Argon's Chladni plate adapted to room materials."""
import io,json,math,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
IDS=['SLICE_TIDAL_HUB','SETP_V07_VALVE_HALL','SETP_TIDAL_LIGHTWELL','STAIR_SPIRAL_WELL','CORR_DOGLEG_DUCT','SLICE_UPPER_PIPE','SLICE_SUMP','SLICE_INTAKE','SLICE_GALLERY','SLICE_PUMP','SETP_WEIR_WALK','SLICE_OPTIONAL_WARD']
def uid(seed,room):
 assert 0<=room<32
 return (seed%32)*32+room
def thingtype(seed,room):return 31300+uid(seed,room)
SHADER='''// SPDX-License-Identifier: GPL-3.0-or-later
// Argon, ym2612_eskibeat_10min_odyssey_renderer.py:521-543.
// Packed per-material uniforms retain room identity in a shared GL/Vulkan shader.

#ifdef NR_PLATE_UNIFORMS
float nodes(vec2 p,float mm,float nn,float phase,float band) {
 float m=2.0+mod(mm-2.0,6.0), n=2.0+mod(nn-2.0,6.0);
 if(abs(m-n)<0.1)n=2.0+mod(n-1.0,6.0);
 vec2 q=p*0.85;
 float f=cos(m*3.14159265*q.x)*cos(n*3.14159265*q.y)-cos(n*3.14159265*q.x)*cos(m*3.14159265*q.y)+0.35*sin(8.0*length(p)-phase);
 float aa=max(fwidth(f),0.012);
 return max(max(1.0-smoothstep(band-aa,band+aa,abs(f+0.45)),1.0-smoothstep(band-aa,band+aa,abs(f))),1.0-smoothstep(band-aa,band+aa,abs(f-0.45)));
}
vec4 ProcessTexel() {
 float mode_m=nrPlateRoom.x, mode_n=nrPlateRoom.y;
 vec3 tint=vec3(nrPlateRoom.zw,nrPlateTint.x);
 vec2 p=(vTexCoord.st*2.0-1.0)*vec2(1.77,1.0);
 float ripple_phase=uNrPlate.x, sub=clamp(uNrPlate.y,0.0,1.0), band=0.14+0.06*sub;
 float a=nodes(p,mode_m+uNrPlateModes.x,mode_n+2.0*uNrPlateModes.x,ripple_phase,band);
 float b=nodes(p,mode_m+uNrPlateModes.y,mode_n+2.0*uNrPlateModes.y,ripple_phase,band);
 float c=mix(a,b,clamp(uNrPlate.z,0.0,1.0));
 vec3 plate=vec3(0.055)+0.030*clamp(tint,vec3(0),vec3(1))*c+vec3(0.001*sin(timer*0.15));
 return vec4(mix(getTexel(vTexCoord.st).rgb,plate,clamp(uNrPlate.w,0.0,1.0)),1.0);
}
#else
vec4 ProcessTexel(){return getTexel(vTexCoord.st);}
#endif
'''
DRIVE='''class NRChladniDrive:EventHandler {
 int LastFire,LastHealth;double BankBPM;
 override void WorldLoaded(WorldEvent e) {
  BankBPM=96;LastFire=-10000;LastHealth=100;
  if(!CVar.GetCVar("nr_chladni").GetBool()) {let it=ThinkerIterator.Create("NRShellScreen",6);Actor a;while(a=Actor(it.Next()))a.SetStateLabel("Placeholder");}
 }
 override void WorldTick() {
  let p=LoopPlayer(players[0].mo);let run=LoopRun(EventHandler.Find('LoopRun'));let g=NRGenerated(EventHandler.Find('NRGenerated'));
  double beat=0,sub=0;bool playing=false;int mood=0;
  if(p&&run){
   if((players[0].cmd.buttons&BT_ATTACK)||p.health<LastHealth)LastFire=level.time;LastHealth=p.health;
   int room=level.levelnum>=61&&level.levelnum<=63?NRGenerated.RoomAt(p.CurSector.Index())+1:run.ActiveRoom;
   for(int i=0;i<run.Mobs.Size();i++){let mob=run.Mobs[i];if(!mob||mob.health<=0)continue;
    if(level.levelnum>=61&&level.levelnum<=63){if(NRGenerated.RoomAt(mob.CurSector.Index())+1!=room)continue;}else if(mob.Room!=room)continue;
    mood=max(mood,1);if(mob.Awake&&mob.CheckSight(p))mood=max(mood,2);
    if((mob is 'LoopArm'&&(mob.Mode==2||mob.Mode==6)&&mob.Clock>=12)||(mob is 'LoopOccluder'&&mob.Mode==3))mood=3;
   }
   if(level.time-LastFire<420)mood=max(mood,2);
   int age=level.time-p.ImpactAt;double duck=age>=0&&age<39?(age<14?1.:1.-(age-14)/25.):0;
   sub=Clamp(max(mood/3.0,max(duck,1.0-run.RaveBedGain)),0.,1.);
   if(CVar.GetCVar("nr_music_mode").GetInt()==0&&g&&level.levelnum>=61&&level.levelnum<=63){double elapsed=max(0,level.time-g.PlateMusicStartTic)/35.0;beat=(elapsed+.15+.15*floor(elapsed/29.85))*BankBPM/60.0;playing=g.PlateMusicPlaying;}
   else if(CVar.GetCVar("nr_music_mode").GetInt()!=0){beat=NRClock.GetBeat();playing=NRClock.IsRunning();}
  }
  NRPlate.SetDrive(beat,sub,playing,mood);
  if(level.time%35==0&&level.levelnum>=61&&level.levelnum<=63)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"CHLADNI_DRIVE tic=%d beat=%.5f sub=%.4f mood=%d playing=%d external=%d phase=%.5f filtered_sub=%.4f",level.time,beat,sub,mood,playing,NRClock.IsExternal(),NRPlate.GetPhase(),NRPlate.GetSub());
 }
}'''

def choose_modes(m,n,chosen,ordered=None):
 # Search all fifteen unordered pairs. Cycling only n can exhaust one m's
 # five partners while other valid pairs remain.
 for dm in range(6):
  mm=2+(m-2+dm)%6
  for dn in range(6):
   nn=2+(n-2+dn)%6
   if mm!=nn and tuple(sorted((mm,nn))) not in chosen:return mm,nn
 if ordered is not None:
  # Reverse-mode figures are the same nodal family at a different ripple phase.
  # Prefer all fifteen families, then use the remaining legal ordered modes.
  for dm in range(6):
   mm=2+(m-2+dm)%6
   for dn in range(6):
    nn=2+(n-2+dn)%6
    if mm!=nn and (mm,nn) not in ordered:return mm,nn
 raise ValueError('too many screen rooms for six integer modes (30 ordered pairs)')

def decorate(entries,rows,table):
 assert table is not None,'room table required before screen material compilation'
 baseline_path=Path(__file__).resolve().parent.parent/'chladni-baseline-profiles.json'
 baseline={(r['seed'],r['room']):r for r in json.loads(baseline_path.read_text())} if baseline_path.exists() else {}
 report=[];seen=set();seen_modes={};seen_ordered={};decl=[];models=[];nums=[];forkdefs=[];stockanim=[];stockimages={};stockmodels=[]
 # Reserve inherited figures before assigning any new room, so adding kinds
 # cannot consume an existing room's pair and silently change its figure.
 for row in rows:
  old=baseline.get((row['seed'],row['room']))
  if row['placed'] and row['screens'] and old and old['template']==row['template']:
   seen_modes.setdefault(row['seed'],set()).add(tuple(sorted((old['m'],old['n']))));seen_ordered.setdefault(row['seed'],set()).add((old['m'],old['n']))
 # Existing room-shell art and old placeholder animation stay intact.
 for r in rows:
  if not r['placed'] or not r['screens']:continue
  ix=uid(r['seed'],r['room'])
  if ix in seen:continue
  seen.add(ix);family=IDS.index(r['template']);tab=next(x for rr in table['rooms'].values() for x in rr.values() if x.get('seed')==r['seed'] and x.get('room')==r['room'] and x.get('template')==r['template'])
  width,height=r['dimensions'][:2];ratio=width/height;decay=tab['rt60_seconds'];m=2+(round(ratio*3)+math.floor(decay*2)+r['seed']+family)%6;n=2+(math.floor(decay*3)+r['seed']*2+r['seed']//6+r['room']+family)%6
  if m==n:n=2+(n-1)%6
  chosen=seen_modes.setdefault(r['seed'],set());ordered=seen_ordered.setdefault(r['seed'],set())
  old=baseline.get((r['seed'],r['room']))
  if old and old['template']==r['template']:m,n=old['m'],old['n']
  else:m,n=choose_modes(m,n,chosen,ordered)
  chosen.add(tuple(sorted((m,n))));ordered.add((m,n))
  lights=r['lights'];total=sum(x['source']['intensity_lumens'] for x in lights);tint=[sum(x['source']['color_rgb'][k]*x['source']['intensity_lumens'] for x in lights)/max(1,total) for k in range(3)];peak=max(tint) or 1;tint=[x/peak for x in tint]
  name=f'NRCPS{ix}';tex=f'NC{ix:03X}00';decl.append(f'class {name}:NRShellScreen {{States{{Spawn:RSSC B -1 Bright;Stop; Placeholder:RSSC A -1 Bright;Stop;}}}}');nums.append(f'{31300+ix}={name}')
  model=f'Model {name} {{Path "models/room-shells" Model 0 "screen.obj" Skin 0 "{tex}" Model 1 "screen.obj" Skin 1 "RSSC00" Scale 1 1 1 FrameIndex RSSC B 0 0 FrameIndex RSSC B 1 -1 FrameIndex RSSC A 0 -1 FrameIndex RSSC A 1 0}}';models.append(model);stockmodels.append(model)
  yy,xx=np.mgrid[-1:1:288j,-1.77:1.77:512j];rr=np.hypot(xx,yy);base=np.cos(m*np.pi*xx*.85)*np.cos(n*np.pi*yy*.85)-np.cos(n*np.pi*xx*.85)*np.cos(m*np.pi*yy*.85)
  for frame in range(16):
   tn=f'NC{ix:03X}{frame:02X}';entries[f'textures/{tn}.png']=entries[f'textures/RSSC{frame:02d}.png'];forkdefs.append(f'hardwareShader texture {tn} {{shader "shaders/chladni.fp" plateparams {m} {n} '+ ' '.join(f'{x:.8f}' for x in tint)+'}')
   f=base+.35*np.sin(8*rr-frame*2*np.pi/16);nod=np.maximum.reduce([np.clip((.16+.025-abs(f-level))/.05,0,1) for level in [-.45,0,.45]]);rgb=.055+.03*nod[:,:,None]*np.array(tint);b=io.BytesIO();Image.fromarray(np.uint8(np.clip(rgb,0,1)*255)).save(b,format='PNG');stockimages[f'textures/{tn}.png']=b.getvalue()
  stockanim.append(f'texture {tex} range NC{ix:03X}0F tics 6')
  # Fork carries the original18-tic placeholder frames behind its shader.
  entries['ANIMDEFS']+=f'\ntexture {tex} range NC{ix:03X}0F tics 18'.encode()
  report.append(dict(seed=r['seed'],room=r['room'],template=r['template'],actor=name,type=31300+ix,texture=tex,m=m,n=n,tint=tint,footprint_ratio=ratio,decay_seconds=decay,drive_plain='native NRGenerated bank-start96BPM (nr4-0 source,150ms loop overlap) + LoopRun threat/ImpactAt/RaveBedGain',drive_live='OSC v2 NRClock + compat-equivalent mob threat/ImpactAt; no host sub envelope',screens=len(r['screens'])))
 entries['MODELDEF']+=('\n'+'\n'.join(models)).encode();entries['MAPINFO']+=('\nGameInfo {AddEventHandlers="NRChladniDrive"}\nDoomEdNums {\n'+'\n'.join(nums)+'\n}').encode();entries['GLDEFS']+=('\n'+'\n'.join(forkdefs)).encode();entries['shaders/chladni.fp']=SHADER.encode();entries['chladni-drive.zs']=DRIVE.encode();entries['chladni-rooms.json']=json.dumps(report,indent=2).encode();entries['CREDITS-CHLADNI.txt']=b'Chladni nodal algorithm by Argon, GPL-3.0-or-later. Adapted from ym2612_eskibeat_10min_odyssey_renderer.py lines521-543 and argon_chladni_cymatic_luthier.py. UZDoom port and room/music mapping by Codex for Josiah,2026-11-05. Source provenance in trial/source-chladni/.'
 return dict(report=report,decl=decl,stockimages=stockimages,stockanim=stockanim)
