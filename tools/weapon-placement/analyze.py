"""Measure rendered color-ID pass; brightness is a requested material test only."""
from pathlib import Path
import sys,json,numpy as np,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image
from scipy.ndimage import label
O=Path(sys.argv[1]);out={}
for job in ['r2','r3c']:
 p=O/('ID-'+job+'.json')
 if not p.exists():continue
 root=Path(json.loads(p.read_text())['root']);out[job]={}
 for p in root.glob('*.png'):
  a=np.array(Image.open(p))[:,:,:3].astype(float);stats={}
  for name,i in [('weapon',0),('L',1),('R',2)]:
   mask=(a[:,:,i]>100)&(a[:,:,(i+1)%3]<20)&(a[:,:,(i+2)%3]<20);lab,n=label(mask);counts=np.bincount(lab.ravel());counts[0]=0;mask=counts[lab]>20;yy,xx=np.where(mask)
   if len(xx):stats[name]={'pixels':len(xx),'bbox_center':[(xx.min()+xx.max())/2/1920,(yy.min()+yy.max())/2/1080],'centre':[xx.mean()/1920,yy.mean()/1080]}
  out[job][p.stem]=stats;print(job,p.stem,[(k,[round(v,4) for v in q['bbox_center']], [round(v,4) for v in q['centre']]) for k,q in stats.items()])
(O/'SCREEN-MEASUREMENTS.json').write_text(json.dumps(out,indent=2))
