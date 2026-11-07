from pathlib import Path
import os,sys,json,zipfile,resource,subprocess,time,signal,math,re,struct,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');T=O/'trial';P=Path(__file__).parent
sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
sys.path.insert(0,str(P));from guard import install
install(Session)
# Native swaps, never the image bridge's ~60Hz picture cadence.
shim=O/'swap-counter.so';subprocess.run(['g++','-shared','-fPIC','-O2',str(P.parent/'ai-r1/swap_counter.cpp'),'-o',str(shim),'-ldl'],check=True)
original=subprocess.Popen
class Observed(original):
 def __init__(self,cmd,*a,**kw):
  env=kw.get('env')
  if env and env.get('NULLRUN_FRAME'):kw['env']=dict(env,LD_PRELOAD=str(shim)+':'+env.get('LD_PRELOAD',''),NRAI_SWAP_LOG=str(Path(env['NULLRUN_FRAME']).parent/'native-swaps.csv'))
  super().__init__(cmd,*a,**kw)
subprocess.Popen=Observed
meta=json.loads((T/'generated-metadata.json').read_text())['61'];rooms=meta['layout']['rooms'];chosen=[0,2,3,4,13];views=[]
for i in chosen:
 r=next(r for r in rooms if r['room_id']==i);x,y=r['center'];poly=r['polygon'];a,b=max(zip(poly,poly[1:]+poly[:1]),key=lambda e:math.dist(*e));tx=(a[0]+b[0])/2;ty=(a[1]+b[1])/2;yaw=math.degrees(math.atan2(ty-y,tx-x));views.append(dict(room=i,template=r['template_id'],x=x,y=y,z=r['floor_z'],yaw=yaw))
closeup=os.environ.get('ENV_CLOSEUP')=='1'
if closeup:
 with zipfile.ZipFile(T/'generated-depths.pk3') as z:blob=z.read('maps/MAP61.wad')
 _,num,off=struct.unpack_from('<4sii',blob);lumps={}
 for k in range(num):
  at,size,name=struct.unpack_from('<ii8s',blob,off+k*16);lumps[name.rstrip(b'\0').decode()]=blob[at:at+size]
 text=lumps['TEXTMAP'].decode()
 def props(raw):return dict(re.findall(r'(\w+)\s*=\s*([^;]+);',raw))
 def blocks(kind):return [props(v) for v in re.findall(r'\b'+kind+r'\s*\{([^}]+)\}',text)]
 vv=blocks('vertex');sides=blocks('sidedef');lines=blocks('linedef')
 def inside(p,poly):
  odd=False;x,y=p
  for a,b in zip(poly,poly[1:]+poly[:1]):
   if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:odd=not odd
  return odd
 for v in views:
  r=next(r for r in rooms if r['room_id']==v['room']);secs=next(r for r in meta['sidecar']['rooms'] if r['room_id']==v['room'])['sector_ids'];walls=[]
  for line in lines:
   if int(line.get('sideback','-1'))>=0 or int(sides[int(line['sidefront'])]['sector']) not in secs:continue
   a=vv[int(line['v1'])];b=vv[int(line['v2'])];a=(float(a['x']),float(a['y']));b=(float(b['x']),float(b['y']));walls.append((math.dist(a,b),a,b))
  for length,a,b in sorted(walls,reverse=True):
   nx=-(b[1]-a[1])/length;ny=(b[0]-a[0])/length;mx=(a[0]+b[0])/2;my=(a[1]+b[1])/2
   options=[(mx+nx*48,my+ny*48),(mx-nx*48,my-ny*48)];c=next((q for q in options if inside(q,r['polygon'])),None)
   if c:v.update(x=c[0],y=c[1],yaw=math.degrees(math.atan2(my-c[1],mx-c[0])));break
  else:raise RuntimeError('No interior wall view: '+str(v))
commands=[]
for j,v in enumerate(views):commands.append(f'if(Stage/4=={j})'+'{'+f'p.SetOrigin(({v["x"]},{v["y"]},{v["z"]}),false);p.Angle={v["yaw"]};'+'}')
zs='''version "4.15.1"
class NREnvReview:EventHandler {int Stage;bool Started;void Set(){int mode=Stage%4;CVar.GetCVar('nr_env_lamps').SetBool(mode==1||mode==3);CVar.GetCVar('nr_env_growth').SetBool(mode==2||mode==3);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"ENV_TEST stage=%d roomindex=%d mode=%d tic=%d",Stage,Stage/4,mode,level.time);}
 override void WorldTick(){if(level.time<40)return;let p=players[0].mo;if(!p)return;if(!Started){Started=true;Set();}p.bINVULNERABLE=true;p.health=100;p.Vel=(0,0,0);p.Pitch=-10;
 NR_VIEWS
 let run=LoopRun(EventHandler.Find('LoopRun'));if(run){run.Finished=false;run.Restarting=false;}
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='env_next'){Stage=min(19,Stage+1);Set();}}
}'''.replace('NR_VIEWS','\n'.join(commands))
p=O/'view-only.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="NREnvReview"}')
os.replace(q,p)
os.environ.update(V41_CANDIDATE=str(T),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 0;cl_capfps false;bind f3 "netevent env_next"')
s=Session('environment-'+str(time.time_ns()),20,extra=p)
(s.root/'host-clock.json').write_text(json.dumps(dict(started=s.started)))
try:
 for i,v in enumerate(views):
  for mode,label in enumerate(['off','lamps','growth','both']):
   s.sleep(3 if closeup else 7);s.command(f'snap room{i}-{label}')
   if i*4+mode<19:s.key(1073741884)
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/('CLOSEUP-REVIEW.json' if closeup else 'NATIVE-REVIEW.json')).write_text(json.dumps(dict(root=str(s.root),views=views,seconds_per_state=3 if closeup else 7,resolution=[s.w,s.h]),indent=2));print(s.root)
if closeup:
 R=O/'review';R.mkdir(exist_ok=True)
 for p in s.root.glob('room*.png'):shutil.copyfile(p,R/p.name)
