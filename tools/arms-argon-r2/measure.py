"""Measure native captured silhouettes against their same-tic empty frame."""
from pathlib import Path
import json,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import label
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-argon-r2');S=Path('/home/echevarian/dev/shared/argon/20261107-025456-argon-arms-repair-r2');meta=json.loads((O/'CAPTURE-stills.json').read_text());P=Path(meta['root']);R=O/'review';R.mkdir(exist_ok=True);(R/'masks').mkdir(exist_ok=True);(R/'stills').mkdir(exist_ok=True);gold=json.loads((S/'frame_report.json').read_text());rows=[]
for i in range(0,len(meta['records']),3):
 rec=meta['records'][i:i+3];assert len({r['tic'] for r in rec})==1
 name=rec[0]['label'].removesuffix('-default');assert Image.open(P/(name+'-nohud.png')).size==(1920,1080);a=np.asarray(Image.open(P/(name+'-nohud.png')).convert('RGB'),dtype=np.int16);b=np.asarray(Image.open(P/(name+'-background.png')).convert('RGB'),dtype=np.int16);delta=np.max(abs(a-b),axis=2);raw=delta>12;lab,n=label(raw);counts=np.bincount(lab.ravel());keep=counts>=64;keep[0]=False;mask=keep[lab];y,x=np.nonzero(mask)
 row=dict(frame=name,tic=rec[0]['tic'],coverage=float(mask.mean()),cx=float((x.mean()+.5)/1920) if len(x) else None,cy=float((y.mean()+.5)/1080) if len(y) else None,overall_ymin=float(y.min()/1080) if len(y) else None,mask_pixels=int(mask.sum()),crosshair_pixels=int(mask[454:627,864:1056].sum()),threshold=12,component_min_pixels=64)
 # Centreline of the uppermost barrel/sight silhouette. Extrapolation from
 # its first100px is a screen-space proxy, not an engine ballistic-ray test.
 if not name.startswith('mace') and len(x):
  xy=[]
  for yy in range(int(y.min())+4,min(1080,int(y.min())+95)):
   xx=np.flatnonzero(mask[yy])
   if len(xx)>1:xy.append((yy/1080,(xx.min()+xx.max()+1)/2/1920))
  coeff=np.polyfit(np.array(xy)[:,0],np.array(xy)[:,1],1);axis=float(np.polyval(coeff,.5));row.update(barrel_axis_x_at_y05_proxy=axis,barrel_axis_through_crosshair_box_proxy=.45<=axis<=.55)
 else:row.update(barrel_axis_x_at_y05_proxy=None,barrel_axis_through_crosshair_box_proxy=None)
 if name.endswith('-ready'):row['argon_ready']=gold['weapons'][name.removesuffix('-ready')]['ready_metrics']
 rows.append(row);Image.fromarray((mask*255).astype('uint8')).save(R/'masks'/(name+'.png'))
 for suffix in ['default','nohud']:shutil.copyfile(P/(name+'-'+suffix+'.png'),R/'stills'/(name+'-'+suffix+'.png'))
 print(name,'cov',round(row['coverage']*100,3),'centre',row['cx'],row['cy'],'top',row['overall_ymin'],'axis',row['barrel_axis_x_at_y05_proxy'],flush=True)
(O/'ENGINE-MEASURES.json').write_text(json.dumps(dict(method='same-tic no-HUD minus r_drawplayersprites=false; max-channel difference >12/255, components >=64px; axes upper-silhouette centreline extrapolation, not ballistic test',source=meta['root'],rows=rows),indent=2))
sheet=Image.new('RGB',(1920,1080));d=ImageDraw.Draw(sheet)
for i,k in enumerate(['model74','ergonomic','original','mace']):
 p=Image.open(P/(k+'-ready-default.png'));p.thumbnail((960,540));sheet.paste(p,(i%2*960,i//2*540));d.text((i%2*960+12,i//2*540+60),k,fill='white')
sheet.save(R/'ready-contact-sheet.png');shutil.copyfile(S/'contact_sheet.png',R/'argon-raster-contact-sheet.png')
