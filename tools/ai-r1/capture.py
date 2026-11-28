from pathlib import Path
import os,sys,zipfile,resource,json,time,signal,re
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');H=O/'tests/mobs';sys.path.insert(0,str(H));from capture_run import Session
from guard import install
install(Session)
p=O/'review-only.pk3'
with zipfile.ZipFile(p.with_suffix('.stage'),'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',(Path(__file__).parent/'review.zs').read_bytes());z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRAIReview"}')
os.replace(p.with_suffix('.stage'),p)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 0;cl_capfps false');os.environ.pop('V111_STILLS_ONLY',None)
s=Session('review-'+str(time.time_ns()),20,audio=True,extra=p)
try:
 start=time.monotonic();first=s.tic
 for label in ['visitor-door','armature-pack','occluder-wall']:
  s.sleep(28);s.command('snap '+label)
 s.sleep(max(0,90-(time.monotonic()-start)))
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
text=(s.root/'log-proof.txt').read_text();assert all(('AI_REVIEW_PHASE phase='+str(i)) in text for i in [1,2,3]),'Missing review scene transition';assert re.search(r'AI_REVIEW_HUNTER[^\n]*room=0',text),'Missing actual hunter demonstration'
assert 'AI_REVIEW_WALL pass=1' in text,'No observed movement back toward a wall'
(O/'CAPTURE.json').write_text(json.dumps(dict(root=str(s.root),first_tic=first,seconds=time.monotonic()-start),indent=2));print(s.root)
