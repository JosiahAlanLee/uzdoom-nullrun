from pathlib import Path
import os,sys,subprocess,time,fcntl,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);S=Path(__file__).resolve().parent
with Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 env=dict(os.environ,OSC_GPU_LOCK_FD=str(lock.fileno()),OPENBLAS_NUM_THREADS='1');print('GPU_LEASE',flush=True)
 for state in (sys.argv[2:] or ['before','after']):
  with (O/('record-'+state+'.log')).open('w') as f:subprocess.run([sys.executable,'-B',str(S/'record.py'),str(O),state],check=True,pass_fds=(lock.fileno(),),env=env,stdout=f,stderr=subprocess.STDOUT,timeout=1200)
  print('PASS',state,flush=True)
