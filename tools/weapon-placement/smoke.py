import os,sys,json,time,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
os.environ.update(V41_CANDIDATE=str(O/'capture-trial'),V92_USE_LAUNCHER='1',NR9_FORK='1',NR9_MAP='70',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;con_notifytime 0;bind f6 "netevent lit_weapon 0";bind f7 "netevent lit_free";bind f8 "netevent lit_weapon 2";bind f9 "netevent lit_weapon 3";bind f10 "netevent lit_reload";bind f11 "netevent nr_weapon_inspect"')
s=Session('r3c-smoke-'+str(time.time_ns()),35,audio=False,extra=O/'swing-lab.pk3')
try:
 for name,k in [('mace',1073741887),('model74',1073741889),('ergonomic',1073741890)]:
  s.key(k,.1);s.sleep(.8);s.key(k,.1);s.sleep(2);s.command('snap '+name);s.sleep(.2)
finally:s.close()
(O/'SMOKE.json').write_text(json.dumps(dict(root=str(s.root)),indent=2));print(s.root)
