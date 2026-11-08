from pathlib import Path
import os,json,zipfile,re
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=Path(__import__('sys').argv[1]) if len(__import__('sys').argv)>1 else O/'trial';P=Path(__file__).parent
meta=json.loads((T/'generated-metadata.json').read_text());cases=[]
def kind(k):
 if 'SUMP' in k:return 5
 if any(x in k for x in ['WEIR','TIDAL_LIGHTWELL']):return 2
 if any(x in k for x in ['STAIR','SHAFT']):return 3
 if any(x in k for x in ['CORR','PIPE','DUCT']):return 1
 if any(x in k for x in ['GALLERY','WARD']):return 4
 return 0
for m,v in meta.items():
 for r in v['sidecar']['rooms']:
  checks='||'.join(f'pSector=={i}' for i in r['sector_ids']);cases.append(f'if(level.levelnum=={m}&&({checks}))'+'{'+f'room={kind(r["template_id"])};generatedRoom={r["room_id"]};totalRooms={len(v["sidecar"]["rooms"])};'+'}')
zs=(P/'driver.zs').read_text().replace('ROOM_KIND_CASES','int pSector=players[0].mo?players[0].mo.CurSector.Index():-1;\n'+'\n'.join(cases))
p=T/'heavy-score.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRHeavyDriver"}');z.writestr('chladni-drive.zs',(P/'chladni-drive.zs').read_text())
os.replace(q,p)
if len(__import__('sys').argv)>1:raise SystemExit(0)
for root in [T,O/'live']:
 for p in root.glob('*load*.json'):
  d=json.loads(p.read_text());changed=False
  if isinstance(d,dict):
   for route,names in d.items():
    if route=='fork' and isinstance(names,list) and 'combined.pk3' in names and 'heavy-score.pk3' not in names:names.append('heavy-score.pk3');changed=True
  if changed:q=p.with_suffix('.stage');q.write_text(json.dumps(d,indent=2));os.replace(q,p)
p=T/'fork.ini';s=p.read_text();s=re.sub(r'^nr_music_mode=.*$', 'nr_music_mode=2',s,flags=re.M) if 'nr_music_mode=' in s else s.replace('[GlobalSettings]','[GlobalSettings]\nnr_music_mode=2');q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
print('Fork default Heavy2; live1 and stock stems0 retained')
