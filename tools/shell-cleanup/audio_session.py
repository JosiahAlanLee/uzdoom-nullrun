"""Private Wave Writer tests through both plain launchers, real input."""
from pathlib import Path
import os,sys,time,fcntl,resource,json
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(60)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 os.environ['OSC_GPU_LOCK_FD']=str(lock.fileno());rows=[]
 for kind in ['fork','stock']:
  os.environ.update(V41_CANDIDATE=str(O/'capture-after'),V92_USE_LAUNCHER='1',NR9_MAP='61',NR_NATIVE_MUSIC='1',V111_STILLS_ONLY='1',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;i_pauseinbackground false;con_notifytime 0;bind f +attack')
  if kind=='fork':os.environ['NR9_FORK']='1'
  else:os.environ.pop('NR9_FORK',None)
  s=Session('audio-'+kind+'-'+str(time.time_ns()),35,audio=True)
  try:s.sleep(5);s.command('f 2');s.sleep(4);s.command('w 1');s.sleep(3)
  finally:s.close()
  text=(s.root/'engine.log').read_text(errors='replace')+(s.root/'log-proof.txt').read_text(errors='replace');assert 'Opened device Wave File Writer' in text and 'Using nosound' not in text
  import soundfile as sf,numpy as np
  x,sr=sf.read(s.root/'native.wav',dtype='float32');r=dict(runtime=kind,root=str(s.root),samples=len(x),rate=sr,rms=float(np.sqrt(np.mean(x*x))),music_events=[l for l in text.splitlines() if 'NRSCORE' in l][-5:],sfx_real_input='f bound to primary attack, 2 seconds; 1 second walk',advancing_tics=s.tic)
  assert r['rms']>0 and r['music_events'];rows.append(r);print(r,flush=True);(O/'AUDIO.json').write_text(json.dumps(rows,indent=2))
