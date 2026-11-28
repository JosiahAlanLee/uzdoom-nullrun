"""Stage the exact requested held-pose template as a self-contained Mac job."""
from pathlib import Path
import sys,os,shutil,json,subprocess,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);D=O/'heldpose-release-mac';D.mkdir(exist_ok=True);source=Path('/home/echevarian/dev/shared/claude/render-queue/done/heldpose-mace-r3b')
body=(source/'scene.py').read_text().replace("('OPTIX', 'CUDA', 'METAL', 'HIP')","('METAL', 'OPTIX', 'CUDA', 'HIP')");body=body.replace('near = np.linalg.norm(out - hc, axis=1) <= 1.6 * hd','near = np.ones(len(out), dtype=bool)');(D/'scene-body.py').write_text(body);shutil.copy2(source/'iqm_tools.py',D/'iqm_tools.py')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import load
params=[]
for k in ['mace','model74','ergonomic','original']:
 shutil.copy2(O/(k+'-grip.iqm'),D/(k+'-grip.iqm'));a=load(D/(k+'-grip.iqm'));params.append(dict(iqm=k+'-grip.iqm',frame=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD'),frames=3,res=1080,samples=64,label=k))
(D/'jobs.json').write_text(json.dumps(params,indent=2));(D/'scene.py').write_text('''from pathlib import Path
import json,os
D=Path(__file__).resolve().parent
for p in json.loads((D/'jobs.json').read_text()):
 (D/'params.json').write_text(json.dumps(p));exec(compile((D/'scene-body.py').read_text(),str(D/'scene-body.py'),'exec'),{'__file__':str(D/'scene-body.py')})
 for f in D.glob('turn-*.png'):os.replace(f,D/(p['label']+'-'+f.name))
''')
print(D,flush=True)
