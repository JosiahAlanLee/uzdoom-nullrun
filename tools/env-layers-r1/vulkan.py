from pathlib import Path
import os,sys,json,subprocess,resource,time,fcntl,signal,zipfile,shutil,re
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');T=O/'trial';R=O/'vulkan';R.mkdir(exist_ok=True);marker=Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS')
if marker.exists():raise SystemExit('PLAYTEST: Vulkan deferred')
p=R/'view.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT','version "4.15.1"\nclass NREnvVkView:EventHandler{override void WorldTick(){let p=players[0].mo;if(p){p.SetOrigin((0,0,0),false);p.Angle=0;p.Pitch=0;p.Vel=(0,0,0);p.bINVULNERABLE=true;}}}');z.writestr('MAPINFO','GameInfo{AddEventHandlers="NREnvVkView"}')
os.replace(q,p);ini=(T/'fork.ini').read_text();ini=re.sub(r'^vid_preferbackend=.*$','vid_preferbackend=1',ini,flags=re.M);(R/'private.ini').write_text(ini)
with Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX)
 if marker.exists():raise SystemExit('PLAYTEST: Vulkan deferred after lock')
 env=dict(os.environ,HOME=str(R),SDL_VIDEODRIVER='x11',LD_LIBRARY_PATH=str(T/'fork-runtime/lib'),LD_PRELOAD='/lib/x86_64-linux-gnu/libasound.so.2:/lib/x86_64-linux-gnu/libdbus-1.so.3:/lib/x86_64-linux-gnu/libglib-2.0.so.0:/home/echevarian/dev/shared/codex/nullrun-cistern-v9-2-20261103/capture-next.so',NULLRUN_FRAME=str(R/'unused-frame'),NULLRUN_INPUT='1',NULLRUN_NO_CAPTURE='1',XDG_CONFIG_HOME=str(R/'config'),XDG_DATA_HOME=str(R/'data'),XDG_CACHE_HOME=str(R/'cache'))
 cmd=['prlimit','--as=12884901888:12884901888','--',str(T/'fork-runtime/uzdoom'),'-iwad',str(T/'freedoom2.wad'),'-file',*[str(T/f) for f in json.loads((T/'load-order.json').read_text())['fork']],str(p),'-config',str(R/'private.ini'),'-noautoload','-nosound','-stdout','-window','-width','1920','-height','1080','-warp','61','+vid_preferbackend','1','+bind','f3','screenshot','+screenshot_dir',str(R),'+vid_vsync','false']
 with (R/'engine.log').open('w') as log:
  game=subprocess.Popen(cmd,cwd=R,env=env,stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  def text():return (R/'engine.log').read_text(errors='replace')
  def wait(seconds):
   until=time.monotonic()+seconds
   while time.monotonic()<until:
    if marker.exists():raise RuntimeError('PLAYTEST appeared')
    assert game.poll() is None,text()[-2500:];time.sleep(.1)
  try:
   deadline=time.monotonic()+180
   while 'DQ_RENDER_READY' not in text():wait(.2);assert time.monotonic()<deadline,text()[-2500:]
   assert 'Vulkan device:' in text(),'Vulkan backend not selected';wait(3)
   game.stdin.write(b'KEY 1 1073741884\n');game.stdin.flush();wait(.2);game.stdin.write(b'KEY 0 1073741884\n');game.stdin.flush();wait(2);game.stdin.write(b'QUIT\n');game.stdin.flush();game.wait(timeout=20)
  finally:
   if game.poll() is None:os.killpg(game.pid,signal.SIGTERM);game.wait(timeout=20)
 assert game.returncode==0 and not any(s in text() for s in ['Script error','VM execution aborted','Compile failed','Failed to compile'])
 pictures=list(R.glob('*.png'));assert pictures,'No native Vulkan screenshot'
 (O/'VULKAN.json').write_text(json.dumps(dict(exit=game.returncode,backend='Vulkan',pictures=[str(p) for p in pictures]),indent=2));print('Vulkan material render and native screenshot PASS')
