from pathlib import Path
import os,sys,zipfile,json,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-r4');B=O.parent/'demo-v1-6-rc2/trial';T=O/'trial'
def clone(src,dst):
 dst.mkdir(parents=True,exist_ok=True)
 for p in src.iterdir():
  if p.name.startswith(('session-','log-','__pycache__')):continue
  q=dst/p.name
  if q.exists() or q.is_symlink():continue
  if p.is_dir():clone(p,q)
  elif p.is_symlink() and not p.exists():q.symlink_to(os.readlink(p))
  else:os.link(p.resolve(),q)
clone(B,T)
for n in ['input','review','evidence','tests/mobs']:(O/n).mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import load
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:
 for kind in ['mace','original','model74','ergonomic']:
  p=O/'input'/(kind+'.iqm');p.write_bytes(z.read('models/weaponlit/rigid/'+kind+'.iqm'));a=load(p)
  for m in a['meshes']:
   for v in a['vertices'][m['first_vertex']:m['first_vertex']+m['num_vertices']]:v['material']=m['name']
  (O/'input'/(kind+'.json')).write_text(json.dumps(a))
 for n in z.namelist():
  if n.endswith(('.zs','MODELDEF','CVARINFO')):(O/'input'/n.replace('/','_')).write_bytes(z.read(n))
V=Path('/home/echevarian/dev/shared/codex/player-arms-20261103/v3');a=load(V/'hands.iqm');(O/'input/v3.json').write_text(json.dumps(a))
M=O.parent/'mace-r3c'
for n in ['safeio.py','safe_artifacts.py']:shutil.copy2(M/n,O/n)
for n in ['capture_run.py','observer-only.pk3']:shutil.copy2(M/'tests/mobs'/n,O/'tests/mobs'/n)
print(O)

# Private capture helper adaptations, keeping shipped launchers untouched.
p=O/'tests/mobs/capture_run.py';s=p.read_text();s=s.replace("SDL_VIDEODRIVER='offscreen'", "SDL_VIDEODRIVER='x11' if os.environ.get('AR4_X11') else 'offscreen'")
s=s.replace("[str(self.candidate/n) for n in json.loads((self.candidate/'load-order.json').read_text())", "[(os.environ['AR4_SCORE_COPY'] if n=='score-redo.pk3' and os.environ.get('AR4_SCORE_COPY') else str(self.candidate/n)) for n in json.loads((self.candidate/'load-order.json').read_text())")
p.write_text(s.replace("'-threads','2'","'-threads','4'"))
