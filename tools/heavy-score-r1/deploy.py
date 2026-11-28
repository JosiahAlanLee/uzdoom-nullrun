from pathlib import Path
import shutil,os,subprocess,zipfile
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=O/'trial'
for n in ['uzdoom','uzdoom.pk3']:
 p=T/'fork-runtime'/n;q=p.with_suffix('.stage');shutil.copyfile(O/'build'/n,q);q.chmod(p.stat().st_mode)
 if n=='uzdoom':subprocess.run(['/home/echevarian/dev/shared/codex/e1-flatuv-20261103/patch-tools/bin/patchelf','--set-rpath','$ORIGIN/lib',str(q)],check=True)
 os.replace(q,p)
with zipfile.ZipFile(T/'fork-runtime/uzdoom.pk3') as z:assert 'SetGain' in z.read('zscript/engine/nr_osc.zs').decode()
print('Runtime staged; RPATH ORIGIN/lib; Heavy API resource present')
