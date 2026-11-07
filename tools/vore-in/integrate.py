from pathlib import Path
import os,json,shutil
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';P=Path(__file__).parent
for root in [T,O/'live']:
 for p in root.glob('*load*.json'):
  d=json.loads(p.read_text());changed=False
  if isinstance(d,dict):
   for k,v in d.items():
    if isinstance(v,list) and 'combined.pk3' in v and 'vore-spindle.pk3' not in v:v.append('vore-spindle.pk3');changed=True
  if changed:q=p.with_suffix('.stage');q.write_text(json.dumps(d,indent=2));os.replace(q,p)
D=T/'levelgen/vore';D.mkdir(exist_ok=True)
for n in ['build.py','vore.zs']:shutil.copyfile(P/n,D/n)
shutil.copyfile('/home/echevarian/dev/shared/codex/vore-spindle-rig-20261104/trial-r2/vore-spindle-r2.pk3',D/'vore-spindle-r2.pk3')
p=T/'levelgen/build_depths.py';s=p.read_text();needle="from seed_score import emit;emit(target)"
if 'vore/build.py' not in s:s=s.replace(needle,needle+"\n __import__('subprocess').run([sys.executable,str(Path(__file__).parent/'vore/build.py'),str(target.parent)],check=True)")
q=p.with_suffix('.stage');q.write_text(s);q.chmod(p.stat().st_mode);os.replace(q,p)
for p in [T/'run.sh',T/'run-fork.sh']:
 s=p.read_text().replace('|ai-r1.pk3)', '|ai-r1.pk3|vore-spindle.pk3)');q=p.with_suffix('.stage');q.write_text(s);q.chmod(p.stat().st_mode);os.replace(q,p)
p=O/'live/chain.py';s=p.read_text().replace("['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3','ai-r1.pk3']", "['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3','ai-r1.pk3','vore-spindle.pk3']");q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
# Carry the completed environment engine lineage, without adding unrelated packages to the requested base.
for n in ['uzdoom','uzdoom.pk3']:
 p=T/'fork-runtime'/n;q=p.with_suffix('.stage');shutil.copyfile(O.parent/'env-layers-r1/trial/fork-runtime'/n,q);q.chmod(p.stat().st_mode);os.replace(q,p)
print('appended all load routes; NR_SEED placement hook; current engine binary/resources')
