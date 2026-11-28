"""Replay measured camera poses using private MODELDEF-only color-ID skins."""
from pathlib import Path
import os,sys,time,json,zipfile,re,io,resource,fcntl
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image
O=Path(sys.argv[1]);sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
with Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 os.environ['OSC_GPU_LOCK_FD']=str(lock.fileno())
 for state in (sys.argv[2:] or ['before','after']):
  record=json.loads((O/('RECORD-'+state+'.json')).read_text());poses=[row['pose_'+end] for row in record['pairs'] for end in ['a','b']];clauses=[]
  for i,p in enumerate(poses):
   x,y,z=p['position'];clauses.append(f'if(Stage=={i}){{p.SetOrigin(({x:.12f},{y:.12f},{z:.12f}),false);p.Angle={p["angle"]:.9f};p.Pitch={p["pitch"]:.9f};p.player.viewz={p["eye"]:.12f};}}')
  script='''version "4.15.1"
class ZFMaskReplay:EventHandler {int Stage;
 override void WorldTick(){if(level.levelnum!=61)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;for(int k=0;k<2;k++){let it=ThinkerIterator.Create(k==0?'LoopMob':'LDLiving');Actor a;while(a=Actor(it.Next()))a.Destroy();}'''+''.join(clauses)+'''p.Vel=(0,0,0);p.ClearInterpolation();}
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='zf_pose')Stage=e.Args[0];}}
'''
  with zipfile.ZipFile(O/('capture-'+state)/'shells.pk3') as z:md=z.read('MODELDEF').decode()
  def modify(m):
   text=m.group(0)
   if re.match(r'Model\s+NRRoomShell\d+\s*\{',text):text=text.replace('FrameIndex', 'ZF_FIRST_FRAME',1);skin=' '+' '.join(f'Skin {model} "ZFID" '+ ' '.join(f'SurfaceSkin {model} {surf} "ZFID"' for surf in range(2)) for model in range(3));text=text.replace('ZF_FIRST_FRAME',skin+' FrameIndex',1)
   return text
  md=re.sub(r'Model\s+\w+\s*\{[^}]*\}',modify,md)
  entries={'ZSCRIPT':script.encode(),'MAPINFO':b'GameInfo{AddEventHandlers="ZFMaskReplay"}','MODELDEF':md.encode(),'TEXTURES':b'Texture ZFID,8,8 {Patch "models/zfight-mask/id.png",0,0}','GLDEFS':b'brightmap texture "ZFID" {map "models/zfight-mask/white.png"}'}
  for n,c in [('id',(255,0,255)),('white',(255,255,255))]:
   b=io.BytesIO();Image.new('RGB',(8,8),c).save(b,format='PNG');entries['models/zfight-mask/'+n+'.png']=b.getvalue()
  fixture=O/('mask-'+state+'.pk3');old_links=fixture.stat().st_nlink if fixture.exists() else 0;print('MASK_PACKAGE_LINKS',state,old_links,flush=True);temp=fixture.with_suffix('.stage')
  with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
   for n,b in entries.items():z.writestr(n,b)
  os.replace(temp,fixture)
  keys=['1','2','3','4','5','6','7','8','9','0','f1','f2'];codes=[ord(k) for k in keys[:10]]+[1073741882,1073741883]
  os.environ.update(V41_CANDIDATE=str(O/('capture-'+state)),V92_USE_LAUNCHER='1',NR9_FORK='1',NR9_MAP='61',NR_NATIVE_MUSIC='1',NR_CAPTURE_SEED='20261106',V111_STILLS_ONLY='1',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;i_pauseinbackground false;con_notifytime 0;'+ ';'.join(f'bind {key} "netevent zf_pose {i}"' for i,key in enumerate(keys)))
  s=Session('mask-'+state+'-'+str(time.time_ns()),35,audio=False,extra=fixture)
  try:
   s.sleep(3)
   for i,code in enumerate(codes):s.key(code,.08);s.sleep(.25);s.command(f'snap mask-{i//2}-'+('a' if i%2==0 else 'b'))
  finally:s.close()
  (O/('MASK-'+state+'.json')).write_text(json.dumps(dict(root=str(s.root),source_record=record['root'],poses=poses,method='same measured camera poses; only IQM shell MODELDEF skins changed in private fixture; no shipped MODELDEF changes'),indent=2));print('MASK',state,s.root,flush=True)
