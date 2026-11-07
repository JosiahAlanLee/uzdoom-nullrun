from pathlib import Path
import json,os,shutil
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');T=O/'trial';P=Path(__file__).parent
# Append, never remove or reorder inherited route entries.
for root in [T,O/'live']:
 for p in root.glob('*load*.json'):
  d=json.loads(p.read_text());changed=False
  if isinstance(d,dict):
   for k,v in d.items():
    if isinstance(v,list) and all(isinstance(n,str) for n in v) and 'combined.pk3' in v:
     n='env-layers-stock.pk3' if k=='stock' else 'env-layers.pk3'
     if n not in v:v.append(n);changed=True
  if changed:q=p.with_suffix('.stage');q.write_text(json.dumps(d,indent=2));os.replace(q,p)
# Deploy reproducible build-time inputs beside the generator, all own copies.
D=T/'levelgen/environment';D.mkdir(exist_ok=True)
for n in ['facility_state.py','growth_bake.py','lamps.json','chunk_library.json']:shutil.copyfile(O/'inputs'/n,D/n)
for n in ['package.py','lamps.zs','growth.fp']:shutil.copyfile(P/n,D/n)
# package.py is parameterized to the per-build folder rather than this tool's output.
p=D/'package.py';s=p.read_text().replace("O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1')",'O=Path(__file__).parent').replace("O/'inputs/lamps.json'","O/'lamps.json'").replace("T/'growth' if (T/'growth').exists() else O/'growth'","T/'growth'");q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
script='''from pathlib import Path
import subprocess,sys,os,resource,json
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
root=Path(sys.argv[1]);here=Path(__file__).parent/'environment';env=dict(os.environ,OPENBLAS_NUM_THREADS='1')
subprocess.run([sys.executable,str(here/'facility_state.py'),'--metadata',str(root/'generated-metadata.json'),'--chunk-lib',str(here/'chunk_library.json'),'--lamps',str(here/'lamps.json'),'--output',str(root/'facility-state.json'),'--seed',str(json.loads((root/'generated-metadata.json').read_text())['61']['seed'])],env=env,check=True)
subprocess.run([sys.executable,str(here/'growth_bake.py'),'--facility-state',str(root/'facility-state.json'),'--out-dir',str(root/'growth')],env=env,check=True)
subprocess.run([sys.executable,str(here/'package.py'),str(root)],env=env,check=True)
'''
p=T/'levelgen/build_environment.py';q=p.with_suffix('.stage');q.write_text(script);os.replace(q,p)
p=T/'levelgen/build_depths.py';s=p.read_text();needle=" temp.replace(target);room_shells.emit"
# Hook after seed_score.emit, so both prebuilt and NR_SEED have actual metadata.
if 'build_environment.py' not in s:s=s.replace("from seed_score import emit;emit(target)","from seed_score import emit;emit(target)\n subprocess.run([sys.executable,str(Path(__file__).with_name('build_environment.py')),str(target.parent)],check=True)")
if 'import subprocess' not in s:s=s.replace('import sys,','import subprocess\nimport sys,',1)
if s.startswith('import subprocess\n#!'):
 lines=s.splitlines(True);s=lines[1]+lines[0]+''.join(lines[2:])
q=p.with_suffix('.stage');q.write_text(s);q.chmod((O.parent/'zfight-r2/trial/levelgen/build_depths.py').stat().st_mode);os.replace(q,p)
for p in [T/'run.sh',T/'run-fork.sh']:
 s=p.read_text();s=s.replace('shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3)', 'shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3|env-layers.pk3|env-layers-stock.pk3)')
 q=p.with_suffix('.stage');q.write_text(s);q.chmod(p.stat().st_mode);os.replace(q,p)
p=O/'live/chain.py';s=p.read_text().replace("['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3']", "['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3','env-layers.pk3','env-layers-stock.pk3']");q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
print('Routes and NR_SEED build hook integrated')
