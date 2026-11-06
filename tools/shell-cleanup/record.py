"""Actual walking strafes; consecutive native tic stills and replayed surface masks."""
from pathlib import Path
import sys,os,time,json,re,resource,threading
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);state=sys.argv[2];sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
os.environ.update(V41_CANDIDATE=str(O/('capture-'+state)),V92_USE_LAUNCHER='1',NR9_FORK='1',NR9_MAP='61',NR_NATIVE_MUSIC='1',NR_CAPTURE_SEED='20261106',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;vid_dontdowait true;i_pauseinbackground false;con_notifytime 0;cl_run false;'+ ';'.join(f'bind f{i+1} "netevent zf_stage {i}"' for i in range(6))+';bind f8 "netevent zf_mask"')
s=Session('zfight-'+state+'-'+str(time.time_ns()),35,audio=True,extra=O/'review-fixture.pk3');probes={};selected=[]
def until(tic):
 while s.tic<tic:s.sleep(.002)
def stage(i):s.key(1073741882+i,.08);s.sleep(.7)
def press(key,down):s.send(f'KEY {int(down)} {key}')
def samples(room,label,n=12):
 rows=[];last=-1
 for _ in range(n):
  while s.tic==last:s.sleep(.002)
  with s.piclock:
   tick=s.tic;name=f'probe-{room}-{label}-{tick}';s.snapshots[name]=s.frame.copy()
  rows.append(dict(tic=tick,name=name));last=tick;s.sleep(.002)
 probes.setdefault(room,[]).extend(rows)
def console(command):
 s.key(96,.08)
 for char in command:s.send('TEXT '+char)
 s.sleep(.15);s.key(13,.08);s.key(96,.08);s.sleep(.3)
def trace():
 text=(s.root/'log-proof.txt').read_text(errors='replace');out={}
 for m in re.finditer(r'ZF_FRAME tic=(\d+) stage=(\d+) x=([\d.e+-]+) y=([\d.e+-]+) z=([\d.e+-]+) eye=([\d.e+-]+) angle=([\d.e+-]+) pitch=([\d.e+-]+)',text):
  tic,room,*v=m.groups();out[int(tic)]=dict(stage=int(room),position=[float(x) for x in v[:3]],eye=float(v[3]),angle=float(v[4]),pitch=float(v[5]))
 return out
try:
 assert (s.w,s.h)==(1920,1080);s.sleep(3);stage(0);clip_start_host=time.monotonic()-s.started;clip_start_tic=s.tic
 # Fifteen game seconds in each of two placed rooms; ordinary walking input.
 for room in [0,1]:
  if room:stage(room)
  target=clip_start_tic+(room+1)*525;key=97;press(key,True);nextflip=s.tic+18
  while s.tic<target:
   if s.tic>=nextflip:press(key,False);key=100 if key==97 else 97;press(key,True);nextflip+=18
   s.sleep(.003)
  press(key,False)
 # Six independent onset/coasting probes. All player movement uses engine physics.
 for room in range(6):
  stage(room);press(97,True);samples(room,'onset',12);until(s.tic+10);press(97,False);samples(room,'coast',16);s.sleep(.1)
 texttrace=trace()
 for room,rows in probes.items():
  options=[]
  for a,b in zip(rows,rows[1:]):
   if b['tic']!=a['tic']+1 or a['tic'] not in texttrace or b['tic'] not in texttrace:continue
   pa,pb=texttrace[a['tic']],texttrace[b['tic']]
   if pa['stage']!=room or pb['stage']!=room:continue
   dist=sum((x-y)**2 for x,y in zip([*pa['position'][:2],pa['eye']],[*pb['position'][:2],pb['eye']]))**.5
   if .01<dist<1:options.append((dist,a,b,pa,pb))
  assert options,('no consecutive sub-unit walking pair',room,rows)
  # The first eligible pair avoids choosing the result based on image differences.
  dist,a,b,pa,pb=options[0];selected.append(dict(room=room,camera_delta_u=dist,a=a,b=b,pose_a=pa,pose_b=pb))
  s.snapshots[f'room-{room}-a']=s.snapshots[a['name']];s.snapshots[f'room-{room}-b']=s.snapshots[b['name']]
 for name in list(s.snapshots):
  if name.startswith('probe-'):del s.snapshots[name]
finally:s.close()
text=(s.root/'log-proof.txt').read_text(errors='replace');assert 'Unknown command' not in text and 'ZF_MASK actors=0' not in text
assert 'Opened device Wave File Writer' in text and 'Using nosound' not in text;assert not any(x in text for x in ['Script error','VM execution aborted','Execution could not continue'])
(O/('RECORD-'+state+'.json')).write_text(json.dumps(dict(root=str(s.root),clip_start_host=clip_start_host,clip_start_tic=clip_start_tic,pairs=selected,resolution=[s.w,s.h],clip_seconds=30,music='inherited new score, native mode',fixture='NPCs cleared only in private diagnostic; engine walking physics retained'),indent=2));print('PASS_RECORD',state,s.root,flush=True)
