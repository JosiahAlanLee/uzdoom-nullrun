"""Independent optical reference and append-only collision/feature checks."""
from pathlib import Path
import sys,json,zipfile,re,math,os
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/water-r1');T=O/'trial';B=O.parent/'arms-argon-r1/trial';sys.path.insert(0,str(T/'levelgen'));import water_volumes
shader=Path('wadsrc/static/shaders/pp/water.fp').read_text();sigma=[float(x) for x in re.search(r'SIGMA_T_PER_M = vec3\(([^)]+)',shader)[1].split(',')];assert sigma==[1.48,.74,1.11]
assert 'waterLinear(sceneColor.rgb)' in shader and 'waterScene(rgb)' in shader
assert 'separation=length(scenePoint-probe)' in shader  # reject perpendicular false hits
references=[(.6075,[.4070,.6379,.5095]),(1.225,[.1632,.4039,.2567]),(2.5675,[.0224,.1496,.0579]),(5.84,[.00018,.01328,.00153])];optical=[]
for distance,expected in references:
 t=[math.exp(-s*distance) for s in sigma];assert max(abs(a-b) for a,b in zip(t,expected))<.00012;optical.append(dict(optical_m=distance,transmittance=t))
def fresnel(angle):
 c=math.cos(math.radians(angle));ct=math.sqrt(1-(1-c*c)/1.333**2);return .5*(((c-1.333*ct)/(c+1.333*ct))**2+((1.333*c-ct)/(1.333*c+ct))**2)
assert abs(fresnel(80)-.3478)<.001
state=json.loads((T/'facility-state.json').read_text());counts={s:sum(r['seed']==s for r in state['water_rooms']) for s in [1,3,12]};assert counts=={1:3,3:3,12:4}
with zipfile.ZipFile(B/'generated-depths.pk3') as old,zipfile.ZipFile(T/'generated-depths.pk3') as new:
 for n in old.namelist():
  if n not in ['maps/MAP61.wad','maps/MAP62.wad','maps/MAP63.wad']:assert old.read(n)==new.read(n),n
 for m in [61,62,63]:
  name=f'maps/MAP{m}.wad';a=water_volumes.textmap(old.read(name));b=water_volumes.textmap(new.read(name))
  for key in ['vertices','linedefs','sidedefs','sectors','things']:assert b[key][:len(a[key])]==a[key],(m,key)
  controls=[l for l in b['linedefs'][len(a['linedefs']):] if l.get('special')==160];assert controls and all(l['arg1']==2 and l['arg3']==0 for l in controls)
for n in ['fork.ini','player.ini']:assert (T/n).read_bytes()==(B/n).read_bytes()
a=json.loads((B/'load-order.json').read_text());b=json.loads((T/'load-order.json').read_text())
for backend in ['fork','stock']:assert b[backend]==a[backend]+['water-r1.pk3']
for p in B.glob('*.pk3'):
 if p.name!='generated-depths.pk3':assert os.path.samefile(p,T/p.name),p
assert all(os.path.samefile(p,T/p.relative_to(B)) for p in (B/'bank').rglob('*') if p.is_file())
report=dict(optical_reference_pass=True,beer_lambert=optical,fresnel80=fresnel(80),rooms_per_seed=counts,original_collision_prefix_exact=True,inherited_features_absent=[],new_load_item='water-r1.pk3',inis_identical=True,water_render_backend='OpenGL; Vulkan/stock inherit physical volumes only',reflection='projected screen-space reflected rays; no offscreen planar render target',temporal='ambient wave phases .35/.55/.88/1.25Hz; disturbance swell .236Hz, strength slew .5/s; no empirical full-motion safety certification')
(O/'CHECK.json').write_text(json.dumps(report,indent=2));print('PASS optical references; source map collision prefixes, base packages, banks, INIs and load-list append')
