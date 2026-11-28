from pathlib import Path
import os,sys,json,zipfile,subprocess,time,signal,resource,statistics
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';P=Path(__file__).parent
sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
sys.path.insert(0,str(P));from guard import install
install(Session)
shim=O/'swap-counter.so';subprocess.run(['g++','-shared','-fPIC','-O2',str(P.parent/'ai-r1/swap_counter.cpp'),'-o',str(shim),'-ldl'],check=True)
original=subprocess.Popen
class Observed(original):
 def __init__(self,cmd,*a,**kw):
  env=kw.get('env')
  if env and env.get('NULLRUN_FRAME'):kw['env']=dict(env,LD_PRELOAD=str(shim)+':'+env.get('LD_PRELOAD',''),NRAI_SWAP_LOG=str(Path(env['NULLRUN_FRAME']).parent/'native-swaps.csv'))
  super().__init__(cmd,*a,**kw)
subprocess.Popen=Observed
mp=sys.argv[1] if len(sys.argv)>1 else '61';plans=json.loads((T/'vore-placement.json').read_text())[mp];rows=[]
for j,r in enumerate(plans):
 x,y,z=r['position'];cx=x+140;cy=y+60;yaw=__import__('math').degrees(__import__('math').atan2(y-cy,x-cx))
 zs=f'''version "4.15.1"
 class VorePerf:EventHandler{{int Stage;bool Began;override void WorldTick(){{if(level.time<35)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;p.SetOrigin(({cx},{cy},{z}),false);p.Vel=(0,0,0);p.Angle={yaw};p.Pitch=4;if(!Began){{Began=true;CVar.GetCVar('nr_vore_spindle').SetBool(false);}}}}override void NetworkProcess(ConsoleEvent e){{if(e.Name=='vore_perf_on')CVar.GetCVar('nr_vore_spindle').SetBool(true);}}}}'''
 q=O/'perf-view.pk3'
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as f:f.writestr('ZSCRIPT',zs);f.writestr('MAPINFO','GameInfo{AddEventHandlers="VorePerf"}')
 os.environ.update(V41_CANDIDATE=str(T),NR9_FORK='1',NR9_MAP=mp,NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 0;cl_capfps false;bind f3 "netevent vore_perf_on"')
 s=Session('perf-'+mp+'-'+str(j)+'-'+str(time.time_ns()),20,extra=q);times=[]
 try:
  for label in ['off','on']:
   a=time.monotonic();s.sleep(10);b=time.monotonic();s.command('snap '+label);times.append([label,a+2,b]);
   if label=='off':s.key(1073741884)
 finally:
  try:s.close()
  finally:
   if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
 (s.root/'intervals.json').write_text(json.dumps(times));rows.append(dict(room=r,root=str(s.root),intervals=times))
(O/('FPS-RUNS-'+mp+'.json')).write_text(json.dumps(rows,indent=2));print(rows)
