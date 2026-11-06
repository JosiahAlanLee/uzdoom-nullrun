import sys,os,json,time,zipfile,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);job=sys.argv[2];sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
p=O/('fixture-id-'+job+'.pk3');q=p.with_suffix('.stage');d={}
for zpath in [O/'swing-lab.pk3',O/('id-'+job)/'id.pk3']:
 with zipfile.ZipFile(zpath) as z:d.update({n:z.read(n) for n in z.namelist()})
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in d.items():z.writestr(n,b)
os.replace(q,p)
os.environ.update(V41_CANDIDATE=str(O/'capture-trial'),V92_USE_LAUNCHER='1',NR9_FORK='1',NR9_MAP='70',V111_STILLS_ONLY='1',V6_TEST_CVARS='cl_capfps true;vid_maxfps 35;vid_vsync false;con_notifytime 0;bind f6 "netevent lit_weapon 0";bind f7 "netevent lit_weapon 1";bind f8 "netevent lit_weapon 2";bind f9 "netevent lit_weapon 3"')
s=Session('id-'+job+'-'+str(time.time_ns()),35,audio=False,extra=p)
try:
 for name,k in [('mace',1073741887),('original',1073741888),('model74',1073741889)]+([('ergonomic',1073741890)] if job=='r3c' else []):
  s.key(k,.1);s.sleep(.8);s.key(k,.1);s.sleep(2);s.command('snap '+name);s.sleep(.2)
finally:s.close()
(O/('ID-'+job+'.json')).write_text(json.dumps(dict(root=str(s.root)),indent=2));print(s.root)
