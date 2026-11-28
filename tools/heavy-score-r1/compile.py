from pathlib import Path
import os,json,subprocess,fcntl,time,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=O/'trial';marker=Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS')
if marker.exists():raise SystemExit('PLAYTEST: compile deferred')
with Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX)
 if marker.exists():raise SystemExit('PLAYTEST: compile deferred after lock')
 for mode in ['fork','stock']:
  run=O/('compile-'+mode);run.mkdir(exist_ok=True);cmd=['stdbuf','-oL','-eL','prlimit','--as=12884901888:12884901888','--',str(T/('fork-runtime/uzdoom' if mode=='fork' else 'runtime-binary/uzdoom')),'-iwad',str(T/'freedoom2.wad'),'-file',*[str(T/n) for n in json.loads((T/'load-order.json').read_text())[mode]],'-config',str(run/'private.ini'),'-errorlog',str(run/'errors.txt'),'-norun','-nosound','-noautoload','-stdout']
  env=dict(os.environ,SDL_VIDEODRIVER='offscreen',LD_LIBRARY_PATH=str(T/('fork-runtime/lib' if mode=='fork' else 'stock-lib')),XDG_CONFIG_HOME=str(run/'config'),XDG_DATA_HOME=str(run/'data'),XDG_CACHE_HOME=str(run/'cache'))
  with (run/'output.log').open('w') as f:
   p=subprocess.Popen(cmd,cwd=run,env=env,stdout=f,stderr=subprocess.STDOUT);deadline=time.monotonic()+120
   while p.poll() is None:
    if marker.exists() or time.monotonic()>deadline:p.kill();p.wait();raise RuntimeError('PLAYTEST or compile timeout')
    time.sleep(.2)
  s=(run/'output.log').read_text();print(mode,p.returncode,s[-2000:],flush=True);assert p.returncode==57 and 'Script error' not in s and 'JIT error' not in s
