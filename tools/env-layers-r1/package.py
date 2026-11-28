from pathlib import Path
import json,zipfile,os,resource,shutil,subprocess,sys,math
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');T=Path(sys.argv[1]) if len(sys.argv)>1 else O/'trial';P=Path(__file__).parent;data=json.loads((T/'facility-state.json').read_text());G=T/'growth' if (T/'growth').exists() else O/'growth'
types=['low_pressure_sodium','high_pressure_sodium','magnetic_ballast_cw','mercury_vapour','faded_yellow_bars'];states=['on','aged','dead','sodium_warmup'];code=[];fields=[]
for m,lvl in data['levels'].items():
 b=lvl['bounds_u'];fields.append(f'if(int(uNrEnvironment.x)=={m})'+'{'+f'bounds=vec4({b["min_x_u"]:.1f},{b["min_y_u"]:.1f},{b["max_x_u"]:.1f},{b["max_y_u"]:.1f});uv=(p.xy-bounds.xy)/(bounds.zw-bounds.xy);if(all(greaterThanEqual(uv,vec2(0)))&&all(lessThanEqual(uv,vec2(1))))field=texture(growth{m},uv);'+'}')
 code.append(f'if(level.levelnum=={m})'+'{')
 palette=json.loads((O/'inputs/lamps.json').read_text())['palette']
 for r in lvl['rooms']:
  for f in r['fittings']:
   x,y,z=f['position_u'];rgb=f['uzdoom_rgb_255'];radius=f['uzdoom_radius_u'];warm=f['sodium_warmup'];warm=warm.get('duration_sec',60) if isinstance(warm,dict) else 60
   if f['state']=='sodium_warmup':
    lum=f['nominal_lumens'];rgb=[round(v*lum/3200*255) for v in palette[f['lamp_type']]['srgb_01']];radius=round(160*math.sqrt(lum/520))
   code.append(f'Fitting(({x},{y},{z}),{f["tid"]},{types.index(f["lamp_type"])},{states.index(f["state"])},({rgb[0]},{rgb[1]},{rgb[2]}),{radius},{warm},{f["ballast_hum_gain"]});')
 code.append('}')
# Resolve an actual inherited ballast cue, never invent one if the bank lacks it.
hum=None
for pk in T.glob('*.pk3'):
 with zipfile.ZipFile(pk) as z:
  for n in z.namelist():
   if n.upper()=='SNDINFO':
    for line in z.read(n).decode(errors='replace').splitlines():
     if 'ballast' in line.lower() and not line.lstrip().startswith(('$','//')):hum=line.split()[0]
zs=(P/'lamps.zs').read_text().replace('NR_FITTINGS','\n'.join(code)).replace('NR_BALLAST_HUM',f'if(Type==2&&State!=2&&Blend>.01&&!Lamp.IsActorPlayingSound(CHAN_BODY))Lamp.A_StartSound("{hum}",CHAN_BODY,CHANF_LOOP,HumGain*Blend*.15);if(!on)Lamp.A_StopSound(CHAN_BODY);' if hum else '')
shader=(P/'growth.fp').read_text().replace('NR_LEVEL_FIELDS','\n'.join(fields));skin='models/room-shells/shell_kit_basecolor.png'
gld=f'material texture "{skin}" {{ normal "models/room-shells/shell_kit_normal.png" specular "models/room-shells/shell_kit_specular.png" glossiness 16.0 specularlevel 1.15 shader "shaders/env-growth.fp" '+''.join(f'texture growth{m} "env/growth{m}.png" ' for m in data['levels'])+'texture growthDetail "env/detail.png" }'
for stock in [False,True]:
 p=T/('env-layers-stock.pk3' if stock else 'env-layers.pk3');q=p.with_suffix('.stage')
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('ZSCRIPT','version "4.15.1"\n'+zs);z.writestr('CVARINFO','server bool nr_env_lamps=true;\nserver bool nr_env_growth=true;\nserver float nr_env_growth_strength=0.65;\n');z.writestr('MAPINFO','GameInfo{AddEventHandlers="NREnvironment"}');z.writestr('facility-state.json',json.dumps(data))
  if not stock:
   z.writestr('GLDEFS',gld);z.writestr('shaders/env-growth.fp',shader)
   for m,lvl in data['levels'].items():z.write(G/f'growth_density_map{m}_seed{lvl["seed"]}.png',f'env/growth{m}.png')
   z.write(G/'growth_triplanar_detail.png','env/detail.png')
 os.replace(q,p)
(T/'environment-binding-plan.json').write_text(json.dumps(dict(hum=hum,levels={m:l['summary'] for m,l in data['levels'].items()},stock_growth='requires fork material uniform; stock retains base shells and lamp states'),indent=2))
print('Environment packages staged; ballast cue:',hum)
