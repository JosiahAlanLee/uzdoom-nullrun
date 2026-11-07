from pathlib import Path
import os,json,zipfile,sys,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'water-r1';T=O/'trial';P=Path(__file__).parent
rows=json.loads((T/'facility-state.json').read_text())['water_rooms'];lookup='';switch=''
for m in [61,62,63]:
 lookup+=f'if(level.levelnum=={m}){{';switch+=f'if(level.levelnum=={m}){{'
 for r in rows:
  if r['map']!=m:continue
  for s in r['sectors']:lookup+=f'if(sectorindex=={s})return {list(["SLICE_SUMP","SETP_WEIR_WALK","SETP_TIDAL_LIGHTWELL"]).index(r["kind"])};'
  bottom=round(r['bottom']);top=round(r['top']);switch+=f'Ceiling_MoveToValue({r["control_tag"]},32767,active?{abs(top)}:{abs(bottom)},active?{int(top<0)}:{int(bottom<0)});'
 lookup+='}';switch+='}'
zs=(P/'water.zs').read_text().replace('/*ROOM_LOOKUP*/',lookup).replace('/*VOLUME_SWITCH*/',switch)
# Package is present in both routes; it guards fork-only cvars on stock.
p=T/'water-r1.pk3';links=p.stat().st_nlink if p.exists() else 0;q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('ZSCRIPT','version "4.15.1"\n'+zs);z.writestr('CVARINFO','server bool nr_water = true;\nserver bool nr_water_bigthing = false;\nserver float nr_water_effect_x = 0;\nserver float nr_water_effect_y = 0;\nserver float nr_water_effect_z = 0;\nserver float nr_water_effect_strength = 0;\nserver float nr_water_advection_x = 0;\nserver float nr_water_advection_y = 0;\nserver float nr_water_advection_z = 0;\n');z.writestr('MAPINFO','GameInfo {AddEventHandlers="NRWaterDirector"}');z.writestr('facility-state.json',json.dumps(rows,indent=2))
os.replace(q,p)
# NR_SEED needs the dynamically generated lookup/controls in the same load slot.
# The seed postbuild emits a sibling water-r1.pk3 via this generator helper.
p=T/'levelgen/water_runtime.py';q=p.with_name(p.name+'.stage');q.write_text('from pathlib import Path\nimport json,os,zipfile\n'+"SOURCE="+repr((P/'water.zs').read_text())+'\n'+'''
def emit(root):
 root=Path(root);rows=json.loads((root/'facility-state.json').read_text())['water_rooms'];lookup='';switch=''
 for m in [61,62,63]:
  lookup+=f'if(level.levelnum=={m}){{';switch+=f'if(level.levelnum=={m}){{'
  for r in rows:
   if r['map']!=m:continue
   for s in r['sectors']:lookup+=f'if(sectorindex=={s})return '+str(['SLICE_SUMP','SETP_WEIR_WALK','SETP_TIDAL_LIGHTWELL'].index(r['kind']))+';'
   b=round(r['bottom']);t=round(r['top']);switch+=f'Ceiling_MoveToValue({r["control_tag"]},32767,active?{abs(t)}:{abs(b)},active?{int(t<0)}:{int(b<0)});'
  lookup+='}';switch+='}'
 zs=SOURCE.replace('/*ROOM_LOOKUP*/',lookup).replace('/*VOLUME_SWITCH*/',switch);p=root/'water-r1.pk3';q=p.with_suffix('.water-stage');links=p.stat().st_nlink if p.exists() else 0
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('ZSCRIPT','version "4.15.1"\\n'+zs);z.writestr('CVARINFO','server bool nr_water = true;\\nserver bool nr_water_bigthing = false;\\nserver float nr_water_effect_x = 0;\\nserver float nr_water_effect_y = 0;\\nserver float nr_water_effect_z = 0;\\nserver float nr_water_effect_strength = 0;\\nserver float nr_water_advection_x = 0;\\nserver float nr_water_advection_y = 0;\\nserver float nr_water_advection_z = 0;\\n');z.writestr('MAPINFO','GameInfo {AddEventHandlers="NRWaterDirector"}');z.writestr('facility-state.json',json.dumps(rows,indent=2))
 os.replace(q,p)
''');os.replace(q,p)
p=T/'levelgen/water_volumes.py';q=p.with_name(p.name+'.stage');q.write_bytes((P/'volumes.py').read_bytes());os.replace(q,p)
# Append only; preserve all inherited ordering and flags.
p=T/'load-order.json';order=json.loads(p.read_text())
for k in ['fork','stock']:
 if 'water-r1.pk3' not in order[k]:order[k].append('water-r1.pk3')
q=p.with_name(p.name+'.stage');q.write_text(json.dumps(order,indent=2));os.replace(q,p)
for p in T.glob('run*.sh'):
 s=p.read_text();new=s.replace('shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3)', 'shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3|water-r1.pk3)')
 if new!=s:q=p.with_name(p.name+'.stage');q.write_text(new);q.chmod(p.stat().st_mode);os.replace(q,p)
print('Water runtime/package emitted, nr_water1 / bigthing0; stock cvars guarded')
