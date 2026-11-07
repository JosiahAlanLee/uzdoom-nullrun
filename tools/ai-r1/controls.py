from pathlib import Path
import os,sys,zipfile,resource,json,time,signal,re
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');H=O/'tests/mobs';sys.path.insert(0,str(H));from capture_run import Session
from guard import install
install(Session)
mode=sys.argv[1];assert mode in ['map48','save','doors']
p=O/'control-only.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',(Path(__file__).parent/'control.zs').read_bytes());z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRAIControl"}')
os.replace(q,p)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='48' if mode=='map48' else '46' if mode=='doors' else '61',NR_CAPTURE_SIZE='1920x1080',NR_NATIVE_MUSIC='1',V111_STILLS_ONLY='1',V6_TEST_CVARS='bind f5 "save ai-proof";bind f9 "load ai-proof";bind p "pause";bind f3 "netevent ai_flags"')
s=Session('control-'+mode+'-'+str(time.time_ns()),20,extra=p);result=dict(mode=mode,root=str(s.root))
def log():return (s.root/'log-proof.txt').read_text(errors='replace')
try:
 s.sleep(3)
 if mode=='save':
  s.key(1073741884);s.sleep(.5);assert 'AI_FLAGS pass=1' in log() and 'AI_MASTER_RESTORE pass=1' in log()
  s.key(112);s.sleep(.4);before=re.findall(r'AI_SAVE_STATE tic=(\d+) hash=(-?\d+)',log())[-1];s.key(1073741886);s.sleep(1);s.key(112);s.sleep(2);s.key(1073741890);s.sleep(3)
  restored=re.findall(r'AI_SAVE_RESTORED tic=(\d+) hash=(-?\d+)',log());assert restored,'No savegame restore callback';result.update(before=before,restored=restored[-1],state_hash_equal=before[1]==restored[-1][1]);assert result['state_hash_equal'],result
 elif mode=='doors':
  s.sleep(7);result['states']=re.findall(r'AI_REAL_DOOR .*',log());assert len(result['states'])==2 and all('pass=1' in x for x in result['states']),result
 else:
  lines=re.findall(r'AI_MAP48_PATH .*',log());assert len(lines)==5;result['paths']=lines;result['groups']=re.findall(r'AI_MAP48 .*',log());assert all('connected=1' in x for x in lines)
 s.command('snap '+mode)
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/('CONTROL-'+mode+'.json')).write_text(json.dumps(result,indent=2));print(result)
