"""Native HD review through inherited launchers, ordinary keys, isolated audio."""
import sys,os,json,time,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(__file__).resolve().parent;sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
mode=sys.argv[1] if len(sys.argv)>1 else 'fork';ref=mode=='reference'
os.environ.update(V41_CANDIDATE=str(O/'capture-trial'),V92_USE_LAUNCHER='1',NR9_MAP='70',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;i_pauseinbackground false;con_notifytime 0;bind f6 "netevent lit_weapon 0";bind f7 "netevent lit_weapon 1";bind f8 "netevent lit_weapon 2";bind f9 "netevent lit_weapon 3";bind f10 "netevent lit_reload";bind f11 "netevent nr_weapon_inspect";bind f12 "toggle nr_weapon_placement";bind f4 "toggle nr_lamp_mode 0 1"')
if mode!='stock':os.environ['NR9_FORK']='1'
else:os.environ.pop('NR9_FORK',None)
if mode=='fork' and not (O/'ID-FINAL.ok').exists():
 import subprocess
 subprocess.run([sys.executable,'-B','/home/echevarian/dev/uzdoom-nullrun-codex/tools/weapon-placement/measure-render.py',str(O),'r3c'],check=True,pass_fds=(int(os.environ['OSC_GPU_LOCK_FD']),))
 (O/'ID-FINAL.ok').touch()
s=Session('placement-'+mode+'-'+str(time.time_ns()),35,audio=not ref,extra=O/('reference-lab.pk3' if ref else 'swing-lab.pk3'));snaps=[]
def select(k):s.key(k,.1);s.sleep(.6);s.key(k,.1);s.sleep(2)
def snap(n):s.command('snap '+n);snaps.append(n)
try:
 assert (s.w,s.h)==(1920,1080)
 select(1073741887);snap('mace-ready');epoch=time.monotonic();start_host=epoch-s.started
 if not ref:
  def wait(t):s.sleep(max(0,t-(time.monotonic()-epoch)))
  wait(.8);s.send('KEY 1 1073742048');s.sleep(.09);s.send('KEY 0 1073742048');wait(1.8);s.send('KEY 1 1073742048');s.sleep(.09);s.send('KEY 0 1073742048');wait(4)
 for name,key in [('model74',1073741889),('ergonomic',1073741890),('original',1073741888)]:
  if ref and name=='ergonomic':continue
  select(key);snap(name+'-held')
  if not ref and name!='original':
   s.send('KEY 1 1073742048');s.sleep(.09);s.send('KEY 0 1073742048');s.sleep(.5)
 if not ref:
  s.sleep(max(0,15.5-(time.monotonic()-epoch)))
  select(1073741890);s.key(1073741885,.1);s.sleep(.6);snap('ergonomic-room-only');s.key(1073741885,.1);s.sleep(.4)
  s.key(1073741893,.1);s.sleep(.6);select(1073741889);s.key(1073741893,.1);s.sleep(.6);select(1073741890);snap('ergonomic-restored')
finally:s.close()
text=(s.root/'log-proof.txt').read_text(errors='replace');assert not any(x in text for x in ['Script error','VM execution aborted','Execution could not continue'])
if not ref:
 assert 'Opened device Wave File Writer' in text and 'Using nosound' not in text
 assert 'R3C_LAB_SCORE native/loop-v3.wav ok=1' in text
 for cls in ['LoopTransit74','LoopTransitErgo']:
  for state in [0,1]:assert 'R3C_PLACEMENT class='+cls+' fixed='+str(state) in text,(cls,state)

(O/('RECORD-'+mode+'.json')).write_text(json.dumps(dict(root=str(s.root),clip_start_host=start_host,snapshots=snaps,resolution=[s.w,s.h],audio='inherited mace-r3b native score/bank, unchanged' if not ref else 'nosound reference stills'),indent=2));print('PASS_RECORD',mode,s.root,flush=True)
