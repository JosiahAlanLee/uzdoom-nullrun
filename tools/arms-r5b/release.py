"""Single-writer serial regeneration and verification; freeze authoring source."""
from pathlib import Path
import fcntl,hashlib,json,os,resource,shutil,subprocess,sys,time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);D=O/'r5b';lock=(D/'GENERATOR.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
resume=Path(sys.argv[3]) if len(sys.argv)>3 and sys.argv[2]=='--resume' else None
R=resume if resume else D/('release-'+str(time.time_ns()));R.mkdir(exist_ok=bool(resume));S=R/'source/tools';S.mkdir(parents=True,exist_ok=bool(resume))
repo=Path(__file__).resolve().parents[2]
for folder in ([] if resume else ['arms-r5b','arms-r4','weapon-rigid']):
 shutil.copytree(repo/'tools'/folder,S/folder,ignore=shutil.ignore_patterns('__pycache__'))
hashes={str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for p in S.rglob('*.py')};(R/'source-sha256.json').write_text(json.dumps(hashes,indent=2));env=dict(os.environ,OPENBLAS_NUM_THREADS='1');env.pop('NR5_GDB',None);stages=[];old=json.loads((R/'stages.json').read_text()) if resume else [];skip={r['stage'] for r in old if r['exit_code']==0};stages=[r for r in old if r['exit_code']==0]
if resume:
 (R/'failed-attempts.json').write_text(json.dumps([r for r in old if r['exit_code']!=0],indent=2));shutil.copyfile(Path(__file__),R/'resume-orchestrator.py')
if resume:
 for name in ['wrist.py','chain.py','skin.py','capture.py','export.py']:
  shutil.copyfile(repo/'tools/arms-r5b'/name,S/'arms-r5b'/name)
 (R/'added-stage-source.json').write_text(json.dumps({n:hashlib.sha256((S/'arms-r5b'/n).read_bytes()).hexdigest() for n in ['wrist.py','chain.py','skin.py','capture.py','export.py']},indent=2))
 # Repack and repeat every runtime/media check after the joint-skin correction.
 skip-={'probe','video','plain','inheritance-after','export'}
 stages=[r for r in stages if r['stage'] in skip]
(R/'FIT-used.json').write_bytes((D/'FIT.json').read_bytes())
commands=[('author','arms-r5b/author.py',str(O)),('trajectory','arms-r5b/trajectory.py',str(O)),('profile','arms-r5b/profile.py',str(O)),('wrist','arms-r5b/wrist.py',str(O)),('chain','arms-r5b/chain.py',str(O)),('pack','weapon-rigid/pack.py',str(D),'mace','model74','ergonomic','original'),('package','arms-r5b/package.py',str(O)),('audit','arms-r5b/audit.py',str(O)),('skin','arms-r5b/skin.py',str(O)),('grasp','arms-r5b/grasp.py',str(O)),('geometry','arms-r4/geometry.py',str(D)),('inheritance','arms-r4/inheritance.py',str(O)),('probe','arms-r5b/capture.py',str(O),'probe'),('video','arms-r5b/capture.py',str(O),'video'),('plain','arms-r4/plain.py',str(O)),('inheritance-after','arms-r4/inheritance.py',str(O)),('export','arms-r5b/export.py',str(O))]
for label,script,*args in commands:
 if label in skip:continue
 with (R/(label+'.log')).open('w') as log:
  print('START',label,flush=True);result=subprocess.run([sys.executable,'-u',str(S/script),*args],stdout=log,stderr=subprocess.STDOUT,env=env)
 stages.append(dict(stage=label,exit_code=result.returncode,log=str(R/(label+'.log'))));(R/'stages.json').write_text(json.dumps(stages,indent=2))
 if result.returncode:raise SystemExit('FAILED '+label+'; inspect '+str(R/(label+'.log')))
 print('PASS',label,flush=True)
(O/'RELEASE.json').write_text(json.dumps(dict(root=str(R),stages=stages,single_writer_lock=str(D/'GENERATOR.lock'),source_snapshot=str(S)),indent=2));print('RELEASE COMPLETE',R,flush=True)
