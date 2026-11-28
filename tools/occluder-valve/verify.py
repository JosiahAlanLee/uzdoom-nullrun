from pathlib import Path
import os,sys,shutil,resource,zipfile,json,time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'demo-v1-7-rc3';B=R/'demo-v1-7-rc2';H=O/'tests/mobs';H.mkdir(parents=True,exist_ok=True)
for n in ['capture_run.py','observer-only.pk3']:shutil.copyfile(B/'tests/mobs'/n,H/n)
shutil.copyfile(B/'safeio.py',O/'safeio.py');(O/'evidence').mkdir(exist_ok=True)
zs='''version "4.15.1"
class ValveProbe:EventHandler {LoopOccluder Mob;int Stage;
 override void WorldTick(){if(level.time<36)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;p.SetOrigin((128,-1088,64),false);p.Angle=90;p.Pitch=0;p.Vel=(0,0,0);
 let run=LoopRun(EventHandler.Find('LoopRun'));if(!run)return;run.Finished=true;run.ActiveRoom=0;
 if(!Mob){let it=ThinkerIterator.Create('LoopMob');Actor a;while(a=Actor(it.Next()))a.Destroy();Mob=LoopOccluder(Actor.Spawn('LoopOccluder',(128,-928,64)));Mob.Room=0;Mob.Angle=90;Mob.health=10000;}
 if(!Mob)return;Mob.Vel=(0,0,0);Mob.Angle=90;Mob.Mode=0;Mob.WeakUntil=Stage%2==1?level.time+2:0;Mob.Clip(Stage%2==1?'ATTACK_SLAM':'READY',true);Mob.UpdateValve();
 if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VALVE_PROBE stage=%d actors=%d open=%d servo=%d",Stage,Mob.Valve!=null,level.time<Mob.WeakUntil,Mob.IsActorPlayingSound(CHAN_ITEM,"feel/servo"));
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name!='valve_probe'||!Mob)return;Stage=e.Args[0];CVar.GetCVar('nr_occluder_valve').SetInt(Stage>=2);if(Stage==1){let p=players[0].mo;let run=LoopRun(EventHandler.Find('LoopRun'));run.Finished=false;Mob.WeakUntil=level.time+35;Mob.LastHitZ=49;Mob.TracedPoint=false;int before=Mob.health;int got=Mob.DamageMobj(p,p,10,'Blunt',DMG_THRUSTLESS);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VALVE_DAMAGE raw=10 dealt=%d delta=%d valve=%d",got,before-Mob.health,Mob.Valve!=null);run.Finished=true;}}
}'''
p=O/'probe.pk3'
with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="ValveProbe"}')
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',NR_NATIVE_MUSIC='1',V6_TEST_CVARS=';'.join(f'bind f{i+1} "netevent valve_probe {i}"' for i in range(4)))
sys.path.insert(0,str(H));from capture_run import Session
os.environ['V111_STILLS_ONLY']='1'
s=Session('valve-'+str(time.time_ns()),20,audio=True,extra=p)
try:
 s.sleep(3)
 for i,label in enumerate(['off-idle','off-attack','on-idle','on-attack']):
  s.key(1073741882+i,.06);s.sleep(1);s.command('snap '+label)
finally:s.close()
(O/'CAPTURE.json').write_text(json.dumps(dict(root=str(s.root)),indent=2));print(s.root)
