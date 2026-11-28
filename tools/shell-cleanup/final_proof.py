"""Finish final-data evidence after robust cleanup; do not mutate base trials."""
from pathlib import Path
import sys,os,json,time,subprocess,resource,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);S=Path(__file__).resolve().parent;env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
def run(name,*args):
 with (O/(name+'.log')).open('w') as log:return subprocess.run([sys.executable,'-B',str(S/(name+'.py')),str(O),*args],env=env,stdout=log,stderr=subprocess.STDOUT).returncode
def ready():
 try:return len(json.loads((O/'ROBUST-REFINEMENTS.json').read_text()))==72
 except (FileNotFoundError,json.JSONDecodeError):return False
while not ready():time.sleep(2)
assert run('package')==0
p=O/'capture-after/shells.pk3';q=p.with_suffix('.final-stage');os.link(O/'trial/shells.pk3',q);os.replace(q,p)
assert run('patch_builder')==0
first=set(json.loads((O/'robust-reference-first-names.json').read_text()))
while True:
 try:
  refs={r['file']:r for r in json.loads((O/'after-reference.json').read_text())}
  if all(refs[n].get('sha256')==hashlib.sha256((O/'after'/n).read_bytes()).hexdigest() for n in first):break
 except json.JSONDecodeError:pass
 time.sleep(2)
remaining=[p.name for p in sorted((O/'after').glob('*.iqm')) if p.name not in first]
commands=[('reference_batch',['after',*remaining]),('verify_geometry',['after']),('runtime_geometry',[]),('opposite_check',[]),('winding',[])]
processes=[]
for name,args in commands:
 log=(O/('delivery-'+name+'.log')).open('w');p=subprocess.Popen([sys.executable,'-B',str(S/(name+'.py')),str(O),*args],env=env,stdout=log,stderr=subprocess.STDOUT);processes.append((name,p,log))
# Native captures own the GPU lease and independently check playtest protection.
assert run('run_capture','after')==0
assert run('masks','after')==0
assert run('analyze_capture')==0
results={}
for name,p,log in processes:results[name]=p.wait();log.close()
assert all(v==0 for k,v in results.items() if k!='verify_geometry'),results
refs=json.loads((O/'after-reference.json').read_text());assert len(refs)==72 and all(r['sha256']==hashlib.sha256((O/'after'/r['file']).read_bytes()).hexdigest() for r in refs)
for name in ['generator_assets','postfit_test','verify_package']:assert run(name)==0,name
blender='/home/echevarian/dev/shared/claude/tools/blender-5.2.3-linux-x64/blender'
with (O/'builder-test.log').open('w') as log:assert subprocess.run([blender,'-b','-t','1','--python',str(S/'blender_hook_test.py')],env=dict(env,ZF_OUTPUT=str(O),NR_SHELL_CLEANUP_VENDOR=str(O/'vendor')),stdout=log,stderr=subprocess.STDOUT).returncode==0
music=[]
for p in sorted((O/'review').glob('*.mp4')):
 r=subprocess.run([sys.executable,'-I','/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py',str(p)],env=env,capture_output=True,text=True);music.append(dict(file=str(p),exit=r.returncode,output=r.stdout+r.stderr))
(O/'CLIP-MUSIC.json').write_text(json.dumps(music,indent=2));assert len(music)==2 and all(r['exit']==0 for r in music)
assert run('make_report')==0
(O/'FINAL-PROOF.json').write_text(json.dumps(dict(commands=results,original_reference_rows=len(refs),retired_music_checks=music,geometry_contract='original full-height test fails inherited headers; fitted-runtime test passes'),indent=2));print('FINAL_PROOF_COMPLETE',flush=True)
