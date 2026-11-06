"""Build separate diagnostic color-ID meshes; never ship them in the game trial."""
import sys,json,copy,os,resource,subprocess,zipfile,io
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image
O=Path(sys.argv[1]);job=sys.argv[2];D=O/('id-'+job);D.mkdir(exist_ok=True);R=O.parent
for kind in (sys.argv[3:] or ['mace','original','model74','ergonomic']):
 p=(O if job=='r3c' else R/'weapons-r2')/(kind+'-combined.json')
 if not p.exists():continue
 a=json.loads(p.read_text());names=[j['name'] for j in a['joints']]
 for v in a['vertices']:
  bn=names[max(v['weights'],key=lambda x:x[1])[0]]
  v['material']='weapon' if v['material'] not in ['hands','props'] else 'left' if bn.startswith('L_') and bn.split('_')[1] not in ['shoulder','forearm'] else 'right' if bn.startswith('R_') and bn.split('_')[1] not in ['shoulder','forearm'] else 'other'
 a['materials']=['weapon','left','right','other'];a['material_paths']={k:'models/id/'+k+'.png' for k in a['materials']};(D/(kind+'-combined.json')).write_text(json.dumps(a))
if len(sys.argv)>3 or not (D/'packed.ok').exists():subprocess.run([sys.executable,'-B',str(Path(__file__).resolve().parents[1]/'weapon-rigid/pack.py'),str(D),*[k for k in (sys.argv[3:] or ['mace','original','model74','ergonomic']) if (D/(k+'-combined.json')).exists()]],check=True)
(D/'packed.ok').touch()
entries={};md='';mapping={'mace':('LoopMagMace','NVMC','Scale 1 -1 1 Offset 0 0 0'),'original':('LoopTransit','LTWP','Scale 8 -8 8 Offset 0 -35.2 -15.2'),'model74':('LoopTransit74','NV74','Scale 8 -8 8 Offset 0 -35.2 -15.2'),'ergonomic':('LoopTransitErgo','NV75','Scale 8 -8 8 Offset 0 -35.2 -15.2')}
# Read actual inherited sprite names and transforms rather than assuming them.
with zipfile.ZipFile(O/'trial/magmace-lit.pk3') as z:source=z.read('MODELDEF').decode()
import re
for kind,(cl,sprite,transform) in mapping.items():
 if not (D/(kind+'-grip.iqm')).exists():continue
 block=re.search(r'Model\s+'+cl+r'\s*\{([^}]+)\}',source,re.I).group(1);frame=re.search(r'FrameIndex\s+(\w+)\s+(\w+)\s+0\s+0',block,re.I);sprite,letter=frame.group(1,2)
 entries['models/id/'+kind+'.iqm']=(D/(kind+'-grip.iqm')).read_bytes();md+='Model '+cl+' { FORCECULLBACKFACES Path "models/id" Model 0 "'+kind+'.iqm" SurfaceSkin 0 0 "weapon.png" SurfaceSkin 0 1 "left.png" SurfaceSkin 0 2 "right.png" SurfaceSkin 0 3 "other.png" '+transform+' AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex '+sprite+' '+letter+' 0 0}\n'
for k,c in [('weapon',(255,0,0)),('left',(0,255,0)),('right',(0,0,255)),('other',(0,0,0)),('white',(255,255,255))]:
 b=io.BytesIO();Image.new('RGB',(8,8),c).save(b,format='PNG');entries['models/id/'+k+'.png']=b.getvalue()
entries['MODELDEF']=md.encode();entries['GLDEFS']='\n'.join('brightmap texture "models/id/'+k+'.png" { map "models/id/white.png" }' for k in ['weapon','left','right','other']).encode()
p=D/'id.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in entries.items():z.writestr(n,b)
os.replace(q,p);print(p)
