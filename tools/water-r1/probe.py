"""Native1080p A/B stills and uncapped per-render timing, no framebuffer polling."""
from pathlib import Path
import os,sys,json,zipfile,time,subprocess,threading,fcntl,resource,socket,signal,re,statistics,math
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/water-r1');T=O/'trial';mode=sys.argv[1] if len(sys.argv)>1 else 'stills';maps=[int(x) for x in sys.argv[2:]] or ([61] if mode=='stills' else [61,62,63]);(O/'graphics-cache').mkdir(exist_ok=True);allrooms=json.loads((T/'facility-state.json').read_text())['water_rooms'];metadata=json.loads((T/'generated-metadata.json').read_text());results=[]
if (O/('RESULTS-'+mode+'.json')).exists():results=[r for r in json.loads((O/('RESULTS-'+mode+'.json')).read_text()) if r.get('map') not in maps] if mode=='bench' else []
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as gpu:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():print('Waiting for player',flush=True);time.sleep(60)
  fcntl.flock(gpu,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(gpu,fcntl.LOCK_UN)
 for mapnum in maps:
  assert not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists()
  rooms=[r for r in allrooms if r['map']==mapnum];root=O/'evidence'/f'{mode}-{mapnum}-{time.time_ns()}';root.mkdir(parents=True);select='';views='';route=''
  sys.path.insert(0,str(T/'levelgen'));import levelgen_to_udmf as conv
  lv=conv.LevelData(metadata[str(mapnum)]['layout'])
  for i,r in enumerate(rooms):
   cx,cy=r['center'];ceil=next(x['ceil_z'] for x in metadata[str(mapnum)]['layout']['rooms'] if x['room_id']==r['room']);width=min(max(x[0] for x in r['polygon'])-min(x[0] for x in r['polygon']),max(x[1] for x in r['polygon'])-min(x[1] for x in r['polygon']));dy=min(80,width*.3);views+=f'if(Room=={i}){{if(Thing)Thing.SetOrigin(({cx}+8*cos(level.time/35.*36),{cy}+32*sin(level.time/35.*36),{r["top"]-44}),false);Cam.SetOrigin(({cx},{cy-dy},View==0?{min(ceil-16,r["top"]+64)}:View==1?{r["top"]+6}:{r["bottom"]+8}),false);Cam.Angle=90;Cam.Pitch=View==0?48:View==1?10:0;}}'
   # Walk from the central route point toward every connected doorway and back.
   rr=lv.rooms[r['room']];doors=[d for d in metadata[str(mapnum)]['layout']['doors'] if r['room'] in (d['u'],d['v'])];points=[]
   for d in doors:
    slot=d['socket_u' if d['u']==r['room'] else 'socket_v'];x,y=rr['sockets'][slot]['pos'];dx=cx-x;dy_=cy-y;length=max(1,math.hypot(dx,dy_));points.extend([(x+dx/length*28,y+dy_/length*28),(cx,cy)])
   route+=f'if(Room=={i}){{p.SetOrigin(({cx},{cy},{r["bottom"]}),false);'
   for x,y in points:route+=f'GoalX.Push({x});GoalY.Push({y});'
   route+='}'
  zs='''version "4.15.1"
class WaterReviewCamera:Actor {Default {+NOINTERACTION +NOGRAVITY} States {Spawn:TNT1 A -1;Stop;}}
class WaterProbe:EventHandler {
 Actor Cam,Thing;int Room,View;bool Announced,Walking;int RouteAt,RouteStep;Array<double> GoalX,GoalY;
 ui Array<double> Times;ui bool Measuring,PrintedSize;
 override void WorldLoaded(WorldEvent e){Room=0;View=0;}
 void Place(){if(!Cam)return;'''+views+'''}
 override void WorldTick(){if(!Cam&&level.time>=35){Cam=Actor.Spawn('WaterReviewCamera',(0,0,64));players[0].camera=Cam;}if(!Cam)return;let p=players[0].mo;if(p)p.bINVULNERABLE=true;let run=LoopRun(EventHandler.Find('LoopRun'));if(run){run.Finished=false;run.Won=false;run.Restarting=false;}
  if(!Walking)Place();
  if(!Announced&&level.time>3){Announced=true;Console.PrintfEx(PRINT_NONOTIFY,"WATER_READY map=%d",level.levelnum);}
  if(Walking&&p){if(RouteStep>=GoalX.Size()){Walking=false;p.Vel=(0,0,0);players[0].camera=Cam;Console.PrintfEx(PRINT_NONOTIFY,"WATER_ROUTE_PASS room=%d tic=%d",Room,level.time);return;}
   Vector2 delta=(GoalX[RouteStep],GoalY[RouteStep])-p.Pos.XY;double dist=delta.Length();if(dist<8){RouteStep++;}else{p.Angle=delta.Angle();p.Vel=(delta.X/dist*3.,delta.Y/dist*3.,p.Vel.Z);}
   if(level.time-RouteAt>1400){Walking=false;players[0].camera=Cam;Console.PrintfEx(PRINT_NONOTIFY,"WATER_ROUTE_FAIL room=%d step=%d",Room,RouteStep);}
  }
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name=='wthing'){if(!Thing)Thing=Actor.Spawn('NRWaterDisturbance',Cam.Pos);Place();}if(e.Name=='wroom'){Room=e.Args[0];Place();}if(e.Name=='wview'){View=e.Args[0];Place();}if(e.Name=='wroute'){let p=players[0].mo;if(!p)return;GoalX.Clear();GoalY.Clear();'''+route+'''RouteStep=0;RouteAt=level.time;Walking=true;players[0].camera=p;}}
 override void ConsoleProcess(ConsoleEvent e){if(e.Name=='perf_start'){Times.Clear();Measuring=true;}if(e.Name=='perf_stop'){Measuring=false;for(int i=0;i<Times.Size();i++)Console.PrintfEx(PRINT_NONOTIFY,"WATER_STAMP %.9f",Times[i]);Console.PrintfEx(PRINT_NONOTIFY,"WATER_TIMES_DONE");}}
 override void RenderOverlay(RenderEvent e){if(!PrintedSize){PrintedSize=true;Console.PrintfEx(PRINT_NONOTIFY,"WATER_RENDER_SIZE w=%d h=%d",Screen.GetWidth(),Screen.GetHeight());}if(Measuring)Times.Push(MSTimeF());}
}'''
  fixture=root/'fixture.pk3'
  with zipfile.ZipFile(fixture,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="WaterProbe"}')
  cfg=root/'controls.cfg';settings='cl_capfps false;vid_maxfps '+('0' if mode=='bench' else '60')+';vid_vsync false;i_pauseinbackground false;vid_activeinbackground true;vid_lowerinbackground false;bind f1 "netevent wview 0";bind f2 "netevent wview 1";bind f3 "netevent wview 2";bind f4 "nr_water false";bind f5 "nr_water true";bind f6 "event perf_start";bind f7 "event perf_stop";bind f8 "netevent wroute";bind f10 "screenshot '+str(root/'shot.png')+'";bind f12 quit;bind b "nr_water_bigthing true;netevent wthing";' 
  settings+=';'.join(f'bind {i+1} "netevent wroom {i}"' for i in range(len(rooms)))+';';cfg.write_text(settings);ini=root/'player.ini';settings_ini=(T/'fork.ini').read_text()
  for key,value in [('win_w','1920'),('win_h','1080'),('vid_defwidth','1920'),('vid_defheight','1080')]:settings_ini=re.sub('^'+key+'=.*$',key+'='+value,settings_ini,flags=re.M)
  ini.write_text(settings_ini);home=root/'home';home.mkdir()
  env=dict(os.environ,HOME=str(home),SDL_VIDEODRIVER='offscreen',LD_LIBRARY_PATH=str(T/'fork-runtime/lib'),LD_PRELOAD='/lib/x86_64-linux-gnu/libasound.so.2:/lib/x86_64-linux-gnu/libdbus-1.so.3:/lib/x86_64-linux-gnu/libglib-2.0.so.0:/home/echevarian/dev/shared/codex/nullrun-fork-integration-20261102/capture-fixed.so',NULLRUN_FRAME=str(root/'unused-frame'),NULLRUN_NO_CAPTURE='1',PULSE_SERVER='unix:/nonexistent',ALSA_CONFIG_PATH='/nonexistent',XDG_CONFIG_HOME=str(root/'config'),XDG_CACHE_HOME=str(root/'cache'),XDG_DATA_HOME=str(root/'data'),__GL_SHADER_DISK_CACHE='1',__GL_SHADER_DISK_CACHE_PATH=str(O/'graphics-cache'))
  for n in ['C71_TIC_LOCK','C71_FAST_SAMPLE','C71_LOGFILE']:env.pop(n,None)
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  files=[str(T/n) for n in json.loads((T/'load-order.json').read_text())['fork']]
  cmd=[str(T/'fork-runtime/uzdoom'),'-nosound','-stdout','-noautoload','-nointro','-window','-width','1920','-height','1080','-iwad',str(T/'freedoom2.wad'),'-config',str(ini),'-savedir',str(root/'saves'),'-port',str(port),'-rngseed','20261107','-file',*files,str(fixture),'-warp',str(mapnum),'+exec',str(cfg),'+gl_distfog','70','+gl_light_shadowmap','true','+gl_light_shadowmap_actors','true','+gl_light_shadowmap_models','true','+snd_occlusion','true','+snd_occlusion_strength','.4']
  (root/'command.json').write_text(json.dumps(cmd,indent=2));launch=['stdbuf','-oL','-eL',*cmd]
  if os.environ.get('WATER_GDB'):launch=['gdb','--batch','-ex','run','-ex','bt','--args',*launch]
  p=subprocess.Popen(launch,cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_AS,(12*1024**3,12*1024**3)));lines=[];stamps=[];ready=threading.Event();done=threading.Event();log=(root/'engine.log').open('w')
  def reader():
   for line in p.stdout:
    lines.append(line);log.write(line);log.flush()
    if 'WATER_READY' in line:ready.set()
    if line.startswith('WATER_STAMP '):stamps.append(float(line.split()[1]))
    if 'WATER_TIMES_DONE' in line:done.set()
  thread=threading.Thread(target=reader);thread.start()
  def key(k):p.stdin.write(f'KEY 1 {k}\n');p.stdin.flush();time.sleep(.10);p.stdin.write(f'KEY 0 {k}\n');p.stdin.flush();time.sleep(.14)
  def check():
   assert p.poll() is None,root
   if any(any(t in x for t in ['Script error','VM execution aborted','Execution could not continue','Unable to resolve','Shader compilation failed']) for x in lines):raise RuntimeError('Script failure '+str(root))
  try:
   deadline=time.monotonic()+120
   while not ready.wait(.2):check();assert time.monotonic()<deadline,root
   time.sleep(2)
   assert any('WATER_RENDER_SIZE w=1920 h=1080' in x for x in lines),root
   for i,r in enumerate(rooms):
    key(ord(str(i+1)));key(1073741883);time.sleep(1)
    for on in ([False,True] if mode in ['stills','bench'] else []):
     key(1073741886 if on else 1073741885);time.sleep(1.2);check()
     if mode=='bench':
      stamps.clear();done.clear();key(1073741887);time.sleep(5);key(1073741888);assert done.wait(30);samples=[1000/(b-a) for a,b in zip(stamps,stamps[1:]) if b>a];assert len(samples)>100;ss=sorted(samples);row=dict(map=mapnum,seed=r['seed'],room=r['room'],kind=r['kind'],water=on,median=statistics.median(samples),p05=ss[int(.05*(len(ss)-1))],samples=len(samples),resolution=[1920,1080],render_size_verified=True,root=str(root));results.append(row);print(row,flush=True)
     else:
      for j,v in enumerate(['steep','grazing','below']):
       key(1073741882+j);time.sleep(.8);shot=root/'shot.png';assert not shot.exists();key(1073741891);deadline=time.monotonic()+10
       while not shot.exists():check();assert time.monotonic()<deadline;time.sleep(.1)
       from PIL import Image
       assert Image.open(shot).size==(1920,1080)
       label=f'seed{r["seed"]}-{r["kind"]}-{r["room"]}-{v}-'+('on' if on else 'off')+'.png';os.replace(shot,root/label);results.append(dict(seed=r['seed'],room=r['room'],kind=r['kind'],view=v,water=on,path=str(root/label)));print(label,flush=True)
    if mode=='hook' and i==len(rooms)-1:
     key(1073741884);time.sleep(1);key(1073741891);time.sleep(.3);os.replace(root/'shot.png',root/'hook-before.png');key(98);time.sleep(3);key(1073741891);time.sleep(.3);os.replace(root/'shot.png',root/'hook-after.png');results.append(dict(root=str(root),test='actor-driven effect, nr_water_bigthing enabled only in private fixture',before='hook-before.png',after='hook-after.png'));print('HOOK CAPTURED',root,flush=True)
    if mode=='route':
     key(1073741889);deadline=time.monotonic()+45
     while not any('WATER_ROUTE_' in x and f'room={i} ' in x for x in lines):check();assert time.monotonic()<deadline;time.sleep(.2)
     line=next(x for x in lines if 'WATER_ROUTE_' in x and f'room={i} ' in x);results.append(dict(seed=r['seed'],room=r['room'],kind=r['kind'],passed='WATER_ROUTE_PASS' in line,log=line.strip(),root=str(root)));print(line,flush=True)
   key(1073741893);p.wait(timeout=15);assert p.returncode==0
  finally:
   if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
   thread.join(timeout=5);log.close()
  (O/('RESULTS-'+mode+'.json')).write_text(json.dumps(results,indent=2));print('MAP COMPLETE',mapnum,flush=True)
