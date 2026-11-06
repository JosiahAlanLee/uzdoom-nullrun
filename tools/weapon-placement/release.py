"""Serialize GPU checks behind the shared lease, yielding to playtest protection."""
from pathlib import Path
import sys,os,fcntl,time,subprocess,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);PY=sys.executable
with Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(30)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 env=dict(os.environ,OSC_GPU_LOCK_FD=str(lock.fileno()),OPENBLAS_NUM_THREADS='1');print('GPU_LEASE',flush=True)
 for script,args,log in [('record.py',['fork'],'record-fork'),('record.py',['stock'],'record-stock'),('vulkan.py',[],'vulkan'),('audio-plain.py',[],'audio-plain')]:
  with (O/(log+'.log')).open('w') as f:subprocess.run([PY,'-B',str(O/script),*args],stdout=f,stderr=subprocess.STDOUT,env=env,pass_fds=(lock.fileno(),),check=True,timeout=1200)
  print('PASS',log,flush=True)
