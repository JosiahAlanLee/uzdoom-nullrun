"""Side-by-side native A/B/reference stills and Argon's percentile measures.
ROIs have different geometry/camera composition; numbers are descriptive,
not an exposure-equivalence or a calibrated photosensitivity certification.
"""
from pathlib import Path
import json,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from PIL import Image,ImageDraw
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/water-r1');A=Path('/home/echevarian/dev/shared/argon/20261107-015141-argon-water-r1');R=O/'review';R.mkdir(exist_ok=True);(R/'stills').mkdir(exist_ok=True);samples=json.loads((O/'RESULTS-stills.json').read_text());kinds={'SLICE_SUMP':'sump','SETP_WEIR_WALK':'weir','SETP_TIDAL_LIGHTWELL':'lightwell'};view={'steep':'above_steep','grazing':'above_grazing','below':'under_surface'};data=[];weights=np.array([.2126,.7152,.0722])
def measure(p,key):
 im=Image.open(p).convert('RGB');s=np.asarray(im,dtype=float)/255.;lin=np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4);h,w=lin.shape[:2];top=lin[:h//2];bottom=lin[h//2:]
 if key=='lightwell_above_steep':bottom=np.concatenate([bottom[:,:int(w*.24)],bottom[:,int(w*.8):]],axis=1)
 if key=='sump_above_steep':bottom=bottom[:,int(w*.46):]
 lb=bottom@weights;lt=top@weights;p10,p28,p90=np.percentile(lb,[10,28,90]);murk=bottom[(lb>=p10)&(lb<=p28)].mean(0);refl=bottom[lb>=p90].mean(0);source=top[lt>=np.percentile(lt,90)].mean(0)
 return dict(murk_rgb= murk.tolist(),murk_g_over_b=float(murk[1]/max(1e-8,murk[2])),reflection_ratio=float(refl@weights/max(1e-8,source@weights)))
for kind,short in kinds.items():
 for v,suffix in view.items():
  rows=[s for s in samples if s['kind']==kind and s['view']==v];off=next(x for x in rows if not x['water']);on=next(x for x in rows if x['water']);ref=A/'renders'/f'{short}_{suffix}.png';key=f'{short}_{suffix}'
  sheet=Image.new('RGB',(1920,390),'#111111');d=ImageDraw.Draw(sheet)
  for i,(label,p) in enumerate([('engine OFF',Path(off['path'])),('engine ON',Path(on['path'])),('Argon Cycles R1',ref)]):
   im=Image.open(p).convert('RGB');im.thumbnail((640,360));sheet.paste(im,(640*i,30));d.text((640*i+10,8),f'{kind}/{v}: '+label,fill='white')
  sheet.save(R/f'{short}-{v}-AB-reference.png')
  for s in rows:shutil.copyfile(s['path'],R/'stills'/Path(s['path']).name)
  data.append(dict(kind=kind,view=v,engine=measure(on['path'],key),argon=measure(ref,key),warning='same percentile algorithm; unlike room geometry, exposure and composition'))
(O/'IMAGE-MEASURES.json').write_text(json.dumps(data,indent=2));print('Compared9 engine A/B/reference views; native18still originals retained')
