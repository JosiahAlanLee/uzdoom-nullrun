from pathlib import Path
import os,json,subprocess,resource,fcntl,time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');T=O/'trial'
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 cmd=['prlimit','--as=12884901888:12884901888','--',str(T/'fork-runtime/uzdoom'),'-norun','-noautoload','-nosound','-stdout','-iwad',str(T/'freedoom2.wad'),'-file',*[str(T/f) for f in json.loads((T/'load-order.json').read_text())['fork']],'-config',str(T/'fork.ini')]
 env=dict(os.environ,SDL_VIDEODRIVER='offscreen',LD_LIBRARY_PATH=str(T/'fork-runtime/lib'),HOME=str(O/'compile-home'));(O/'compile-home').mkdir(exist_ok=True)
 import shutil
 private=O/'compile-home/fork-private.ini';q=private.with_suffix('.stage');shutil.copyfile(T/'fork.ini',q);os.replace(q,private);cmd[cmd.index('-config')+1]=str(private)
 with (O/'SCRIPT-COMPILE.log').open('w') as log:
  r=subprocess.Popen(cmd,env=env,cwd=O/'compile-home',stdout=log,stderr=log);deadline=time.monotonic()+40
  while r.poll() is None:
   text=(O/'SCRIPT-COMPILE.log').read_text(errors='replace')
   if 'Script error' in text or 'JIT error' in text or time.monotonic()>deadline:
    time.sleep(.5);r.kill();r.wait();break
   time.sleep(.2)
 print('exit',r.returncode);print((O/'SCRIPT-COMPILE.log').read_text()[-15000:])

text=(O/"SCRIPT-COMPILE.log").read_text(errors="replace")
assert r.returncode==57 and "Script error" not in text and "JIT error" not in text, "Script compilation failed"
