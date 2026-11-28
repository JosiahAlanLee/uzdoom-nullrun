from pathlib import Path
import os,sys,json,time,signal,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
sys.path.insert(0,str(Path(__file__).parent));from guard import install
install(Session)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',CORNER_FILES=json.dumps([str(O/'probe/probe.pk3')]),V6_TEST_CVARS='vid_maxfps 120;cl_capfps false;nr_env_growth_strength 0.9;bind f4 "nr_env_growth_strength 0.7";bind f5 "nr_env_growth_strength 0.5"')
s=Session('binding-probe-'+str(time.time_ns()),20,extra=O/'probe/view.pk3')
try:
 for name,key in [('uniform',None),('field',1073741885),('world',1073741886)]:
  if key:s.key(key)
  s.sleep(2);s.command('snap '+name)
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/'PROBE-RUN.json').write_text(json.dumps(dict(root=str(s.root)),indent=2));print(s.root)
