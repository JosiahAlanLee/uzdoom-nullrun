"""Native integration capture. Source assets/poses are never changed."""
from pathlib import Path
import os,sys,resource,shutil,json,zipfile,time,fcntl,atexit
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'arms-argon-r2';T=O/'trial';B=R/'arms-r5';mode=sys.argv[1] if len(sys.argv)>1 else 'stills'
# Own private copy of the capture harness. Keep the trial display settings.
(O/'evidence').mkdir(exist_ok=True)
H=O/'tests/mobs';H.mkdir(parents=True,exist_ok=True)
for n in ['observer-only.pk3']:
 if not (H/n).exists():shutil.copyfile(B/'tests/mobs'/n,H/n)
if not (O/'safeio.py').exists():shutil.copyfile(B/'safeio.py',O/'safeio.py')
s=(B/'tests/mobs/capture_run.py').read_text();start=s.index('  for key,value in ');end=s.index('  if off:',start);s=s[:start]+s[end:];s=s.replace("cmd+=['+gl_distfog','70','+gl_light_shadowmap','true','+gl_light_shadowmap_actors','true']","cmd+=[]")
(H/'capture_run.py').write_text(s);sys.path.insert(0,str(H));from capture_run import Session
zs='''version "4.15.1"
class ArgonArmsProbe:EventHandler {Name Wanted;bool Ready;
 override void WorldLoaded(WorldEvent e){if(level.levelnum!=61)return;Wanted='LoopTransit74';let p=players[0].mo;if(!p)return;p.GiveInventory('LoopTransit74',1);p.GiveInventory('Shell',200);let w=Weapon(p.FindInventory('LoopTransit74'));if(w){p.player.ReadyWeapon=w;p.player.PendingWeapon=w;p.player.SetPSprite(PSP_WEAPON,w.FindState('Select'));Ready=true;}}
 override void WorldTick(){if(level.levelnum!=61)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;p.SetOrigin((128,-1088,64),false);p.Angle=90;p.Pitch=0;p.Vel=(0,0,0);
  let run=LoopRun(EventHandler.Find('LoopRun'));if(run){run.Finished=false;run.Won=false;run.Restarting=false;}
  for(int k=0;k<2;k++){let it=ThinkerIterator.Create(k==0?'LoopMob':'LDLiving');Actor a;while(a=Actor(it.Next()))a.Destroy();}
  if(!Ready&&level.time>35){Ready=true;p.GiveInventory('Shell',200);}
  if(Ready&&Wanted!=''&&(!p.player.ReadyWeapon||p.player.ReadyWeapon.GetClassName()!=Wanted)){p.GiveInventory(Wanted,1);let w=Weapon(p.FindInventory(Wanted));if(w)p.player.PendingWeapon=w;}
  if(level.time%7==0&&p.player.ReadyWeapon){let w=LoopTransit(p.player.ReadyWeapon);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"ARGON_VIEW tic=%d class=%s fireage=%d",level.time,p.player.ReadyWeapon.GetClassName(),w?level.time-w.FireAt:-1);}
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name!='argon_weapon')return;Wanted=e.Args[0]==0?'LoopTransit74':e.Args[0]==1?'LoopTransitErgo':e.Args[0]==2?'LoopTransit':'LoopMagMace';if(e.Args[0]<3)CVar.GetCVar('nr_transit_model').SetInt(e.Args[0]==0?2:e.Args[0]==1?3:1);}
}'''
fixture=O/'capture-only.pk3';previous_links=fixture.stat().st_nlink if fixture.exists() else 0;q=fixture.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="ArgonArmsProbe"}')
os.replace(q,fixture)
# No synthetic lab map, private score route, pose or model changes.
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():print('Waiting for playtest',flush=True);time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 os.environ.update(OSC_GPU_LOCK_FD=str(lock.fileno()),V41_CANDIDATE=str(T),NR9_FORK='1',NR9_MAP='61',NR_NATIVE_MUSIC='1',NR_CAPTURE_SIZE='1920x1080',NR_CAPTURE_SEED='20261107',V6_TEST_CVARS=';'.join(f'bind f{i+1} "netevent argon_weapon {i}"' for i in range(4))+';bind f5 "pause";bind f9 "r_drawplayersprites false";bind f10 "hud_toggled true";bind f11 "hud_toggled false";bind f12 "r_drawplayersprites true"')
 for n in ['AR4_SCORE_COPY','NR5_GDB','V92_USE_LAUNCHER','C71_TIC_LOCK','C71_FAST_SAMPLE','AR4_X11']:os.environ.pop(n,None)
 if mode=='stills':os.environ['V111_STILLS_ONLY']='1'
 else:os.environ.pop('V111_STILLS_ONLY',None)
 session=Session('argon-'+mode+'-'+str(time.time_ns()),20,audio=True,extra=fixture);records=[]
 def snap(label):
  session.command('snap '+label);records.append(dict(label=label,tic=session.tic,host=time.monotonic()-session.started))
 def pair(label):
  session.key(1073741886,.025);session.sleep(.15);snap(label+'-default')
  session.key(1073741891,.025);session.sleep(.15);snap(label+'-nohud')
  session.key(1073741890,.025);session.sleep(.15);snap(label+'-background')
  session.key(1073741893,.025);session.key(1073741892,.025);session.key(1073741886,.025)
 try:
  session.sleep(4);epoch=session.tic;start=time.monotonic()
  for i,k in enumerate(['model74','ergonomic','original','mace']):
   session.key(1073741882+i,.06);session.sleep(2.0)
   if mode=='stills':
    pair(k+'-ready');session.send('KEY 1 1073742048');session.sleep(.16 if i<3 else .30);session.send('KEY 0 1073742048');pair(k+('-mid-fire' if i<3 else '-swing-load'));session.sleep(.32 if i<3 else .13);pair(k+('-mid-pump' if i<3 else '-swing-contact'));session.sleep(1.2)
   else:
    session.key(1073742048,.06);session.sleep(1.0)
    if i==3:session.key(1073742048,.06);session.sleep(1.2)
  if mode!='stills':session.sleep(max(0,20.6-(time.monotonic()-start)))
 finally:session.close()
 (O/('CAPTURE-'+mode+'.json')).write_text(json.dumps(dict(root=str(session.root),first_tic=epoch,records=records,default_display=True,exception='resolution 1920x1080; private fixed-camera inventory fixture; wave audio and offscreen display',source_assets_unchanged=True),indent=2));print('CAPTURE PASS',session.root,flush=True)
