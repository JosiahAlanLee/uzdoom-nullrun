from pathlib import Path
import os,json,zipfile,struct,math,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';P=Path(__file__).parent
# Also deployable into levelgen/vore: build ROOT regenerates placement with seed metadata.
if len(__import__('sys').argv)>1:T=Path(__import__('sys').argv[1])
source=P/'vore-spindle-r2.pk3'
if not source.exists():source=Path('/home/echevarian/dev/shared/codex/vore-spindle-rig-20261104/trial-r2/vore-spindle-r2.pk3')
meta=json.loads((T/'generated-metadata.json').read_text());plans={};calls=[]
for k,v in meta.items():
 rooms=v['layout']['rooms'];eligible=sorted([r for r in rooms if r['template_id'] in ['SLICE_SUMP','SETP_WEIR_WALK','SETP_TIDAL_LIGHTWELL']],key=lambda r:(r['template_id']!='SLICE_SUMP',r['room_id']))[:2];rows=[]
 for r in eligible:
  x,y=r['center'];poly=r['polygon'];# Edge station: away from the room's central route, 64u from both walls.
  a=min(poly,key=lambda q:(q[0],q[1]));lo=[min(q[i] for q in poly) for i in range(2)];hi=[max(q[i] for q in poly) for i in range(2)];px=lo[0]+64;py=lo[1]+64
  yaw=math.degrees(math.atan2(y-py,x-px));row=dict(room=r['room_id'],kind=r['template_id'],position=[px,py,r['floor_z']],yaw=yaw,seed=v['seed']);rows.append(row)
  calls.append(f"if(level.levelnum=={k})Put({px},{py},{r['floor_z']},{yaw},{r['room_id']});")
 plans[k]=rows
# The Loop has two authored water strips; use far-side dry banks, outside the central walking line.
plans['46']=[]
for i in [1,2]:
 calls.append(f'if(level.levelnum==46)Put({672 if i==1 else 1152},-80,0,150,{i});');plans['46'].append(dict(room=i,kind='LOOP_WATER_BANK',position=[672 if i==1 else 1152,-80,0],yaw=150,seed='Loop run'))
zs=(P/'vore.zs').read_text().replace('NR_PLACEMENTS','\n'.join(calls))
q=T/'vore-spindle.pk3.stage'
with zipfile.ZipFile(source) as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n in src.namelist():
  if n.startswith(('models/','sprites/')):z.writestr(n,src.read(n))
 z.writestr('ZSCRIPT','version "4.15.1"\n'+zs)
 z.writestr('CVARINFO','server bool nr_vore_spindle = true;\nserver int nr_vore_spindle_count = 2;\n')
 z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRVorePlacement"}')
 z.writestr('MODELDEF','Model NRVoreSpindle {Path "models/vore-spindle" Model 0 "vore-spindle.iqm" Scale .32 .32 .32 AngleOffset 90 BaseFrame FrameIndex VSPD A 0 0}\nModel NRVoreSpore {Path "models/vore-spindle" Model 0 "fungal-mass.iqm" Scale .18 .18 .18 AngleOffset 90 BaseFrame FrameIndex VSFM A 0 0}')
 z.writestr('GLDEFS',src.read('GLDEFS'))
 z.writestr('SNDINFO','vore/tell sounds/loop/coil.wav\nvore/launch sounds/loop/plate.wav\n$rolloff vore/tell linear 160 900\n$rolloff vore/launch linear 160 1200\n')
 z.writestr('placement.json',json.dumps(plans,indent=2))
print('replace package linkcount', (T/'vore-spindle.pk3').stat().st_nlink if (T/'vore-spindle.pk3').exists() else 0);os.replace(q,T/'vore-spindle.pk3')
(T/'vore-placement.json').write_text(json.dumps(plans,indent=2));print(json.dumps(plans,indent=2))
