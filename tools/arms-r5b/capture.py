"""Private same-camera player-eye pose sheet; current native score and no devices."""
from pathlib import Path
import sys,os,time,json,zipfile,struct,fcntl,resource,subprocess,atexit,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);mode=sys.argv[2] if len(sys.argv)>2 else 'probe';sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
rd,wr=os.pipe();xlog=(O/'xvfb.log').open('a');xvfb=subprocess.Popen(['Xvfb','-displayfd',str(wr),'-screen','0','1920x1080x24','-nolisten','tcp','-ac'],pass_fds=(wr,),stdout=xlog,stderr=xlog);os.close(wr);display=os.fdopen(rd).readline().strip();os.environ.update(DISPLAY=':'+display,AR4_X11='1',__GL_SHADER_DISK_CACHE_PATH=str(O/'graphics-cache'),__GL_SHADER_DISK_CACHE='1');atexit.register(xvfb.terminate)
names=['mace','model74','ergonomic','original','hook','sprite']
zs='''version "4.15.1"
class AR4Probe:EventHandler {int Stage;bool Ready;Name Wanted;
 override void WorldLoaded(WorldEvent e){if(level.levelnum!=61)return;let p=players[0].mo;if(!p)return;p.GiveInventory('LoopMagMace',1);p.GiveInventory('Shell',200);let w=Weapon(p.FindInventory('LoopMagMace'));if(w){p.player.ReadyWeapon=w;p.player.PendingWeapon=w;p.player.SetPSprite(PSP_WEAPON,w.FindState('Select'));Wanted='LoopMagMace';Ready=true;}}
 override void WorldTick(){if(level.levelnum!=61)return;let run=LoopRun(EventHandler.Find('LoopRun'));if(run){run.Finished=false;run.Won=false;run.Restarting=false;}let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;p.SetOrigin((128,-1088,64),false);p.Angle=90;p.Pitch=0;p.Vel=(0,0,0);
  for(int k=0;k<2;k++){let it=ThinkerIterator.Create(k==0?'LoopMob':'LDLiving');Actor a;while(a=Actor(it.Next()))a.Destroy();}
  if(!Ready&&level.time>35){Ready=true;p.GiveInventory('Shell',200);Wanted='LoopMagMace';}
  if(Ready&&Wanted!=''&&(!p.player.ReadyWeapon||p.player.ReadyWeapon.GetClassName()!=Wanted)){p.GiveInventory(Wanted,1);let w=Weapon(p.FindInventory(Wanted));if(w)p.player.PendingWeapon=w;}
  if(level.time%35==0&&p.player.ReadyWeapon)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AR4_VIEW tic=%d stage=%d class=%s",level.time,Stage,p.player.ReadyWeapon.GetClassName());
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='ar4_fixed'){CVar.GetCVar('nr_fixed_arms').SetBool(e.Args[0]!=0);return;}if(e.Name!='ar4_weapon')return;Stage=e.Args[0];Wanted=Stage==0?'LoopMagMace':Stage==1?'LoopTransit74':Stage==2?'LoopTransitErgo':Stage==3?'LoopTransit':Stage==4?'NRMechanismFist':'LoopMagMaceSprite';if(Stage>=1&&Stage<=3)CVar.GetCVar('nr_transit_model').SetInt(Stage==3?1:Stage==1?2:3);if(Stage==0||Stage==5)CVar.GetCVar('nr_mace_sprites').SetBool(Stage==5);}
 override void RenderOverlay(RenderEvent e){Screen.DrawText(smallfont,Font.CR_GOLD,12,58,String.Format("ARMS R5B / PRIVATE POSE LAB / VIEW %d / TIC %d",Stage,level.time));}
}'''

text='''namespace="zdoom";
vertex{x=-256;y=-256;}vertex{x=-256;y=256;}vertex{x=256;y=256;}vertex{x=256;y=-256;}
sector{heightfloor=0;heightceiling=192;texturefloor="FLOOR0_1";textureceiling="CEIL1_1";lightlevel=208;}
sidedef{sector=0;texturemiddle="STARTAN3";}sidedef{sector=0;texturemiddle="STARTAN3";}sidedef{sector=0;texturemiddle="STARTAN3";}sidedef{sector=0;texturemiddle="STARTAN3";}
linedef{v1=0;v2=1;sidefront=0;blocking=true;}linedef{v1=1;v2=2;sidefront=1;blocking=true;}linedef{v1=2;v2=3;sidefront=2;blocking=true;}linedef{v1=3;v2=0;sidefront=3;blocking=true;}
thing{x=0;y=0;type=1;angle=90;skill1=true;skill2=true;skill3=true;skill4=true;skill5=true;single=true;}
'''
def wad():
 lumps=[('MAP70',b''),('TEXTMAP',text.encode()),('ENDMAP',b'')];body=bytearray();directory=[]
 for n,b in lumps:directory.append(struct.pack('<II8s',12+len(body),len(b),n.encode().ljust(8,b'\0')));body.extend(b)
 return struct.pack('<4sII',b'PWAD',len(lumps),12+len(body))+body+b''.join(directory)
fixture=O/'pose-lab.pk3';links=fixture.stat().st_nlink if fixture.exists() else 0;temp=fixture.with_suffix('.stage')
with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="AR4Probe"} map MAP70 "ARMS R5B / pose lab" {levelnum=70 pixelratio=1.0}');z.writestr('maps/MAP70.wad',wad())
os.replace(temp,fixture)
# Private map routing only: the actual score package in the candidate is untouched.
score=O/'lab-score.pk3';score_links=score.stat().st_nlink if score.exists() else 0;stage=score.with_suffix('.stage')
with zipfile.ZipFile(O/'trial/score-redo.pk3') as src,zipfile.ZipFile(stage,'w',zipfile.ZIP_DEFLATED) as dst:
 for n in src.namelist():
  data=src.read(n)
  if n=='ZSCRIPT':data=data.replace(b'if(m==1000)',b'if(m==70)return String.Format("music/field61-%d.wav",mix);\n  if(m==1000)',1)
  dst.writestr(n,data)
os.replace(stage,score);os.environ['AR4_SCORE_COPY']=str(score)
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():print('Waiting for playtest',flush=True);time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 os.environ.update(OSC_GPU_LOCK_FD=str(lock.fileno()),V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_NATIVE_MUSIC='1',NR_CAPTURE_SIZE='1920x1080',NR_CAPTURE_SEED='20261106',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;i_pauseinbackground false;con_notifytime 0;screenblocks 12;'+ ';'.join(f'bind f{i+1} "netevent ar4_weapon {i}"' for i in range(6))+';bind f7 \"netevent ar4_fixed 0\";bind f8 \"netevent ar4_fixed 1\"')
 os.environ.pop('V92_USE_LAUNCHER',None);os.environ.pop('AR4_X11',None)
 if mode in ['probe','audio-stock']:os.environ['V111_STILLS_ONLY']='1'
 else:os.environ.pop('V111_STILLS_ONLY',None)
 if 'stock' in mode:os.environ.pop('NR9_FORK',None)
 s=Session('arms-r5b-'+mode+'-'+str(time.time_ns()),35 if mode=='probe' else 20,audio=mode!='probe',extra=fixture)
 snapshot=s.root/'lab-score-used.pk3';snapshot_stage=snapshot.with_suffix('.stage');snapshot_stage.write_bytes(score.read_bytes());os.replace(snapshot_stage,snapshot)
 try:
  s.sleep(3);epoch=s.tic;start_host=time.monotonic()-s.started
  for i,name in enumerate(names if mode in ['probe','audio-stock'] else names[:4]):
   s.key(1073741882+i,.1);s.sleep(1.2);s.key(1073741882+i,.1);s.sleep(1.2);s.command('snap '+name+'-ready')
   if mode!='probe' and i==0:s.command('fire .1');s.sleep(.6);s.command('fire .1');s.sleep(1.5)
   elif mode!='probe' and i in [1,2,3]:s.command('fire .1');s.sleep(1.05)
  if mode=='probe':
   s.key(1073741883,.1);s.sleep(2.5);s.key(1073741888,.1);s.sleep(.5);s.command('snap fixed-mode-off-comparison');s.key(1073741889,.1);s.sleep(.3)
  if mode!='probe':s.sleep(max(0,20.5-(time.monotonic()-s.started-start_host)))
 finally:s.close()
 text=(s.root/'log-proof.txt').read_text(errors='replace');assert not any(x in text for x in ['Script error','VM execution aborted','Execution could not continue'])
 (O/('CAPTURE-'+mode+'.json')).write_text(json.dumps(dict(root=str(s.root),first_tic=epoch,start_host=start_host,mode=mode,fixture_links_before=links,current_score=True,diagnostic_lab=True,private_score_copy=str(score),private_score_links_before=score_links,private_score_sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),private_score_snapshot=str(snapshot),source_score_sha256=hashlib.sha256((O/'trial/score-redo.pk3').read_bytes()).hexdigest()),indent=2));print('CAPTURE_PASS',mode,s.root,flush=True)
