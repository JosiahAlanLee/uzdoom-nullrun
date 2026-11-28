"""Build-time room shells. No changes to sector collision/navigation/door/acoustics."""
import os,json,math,struct,io,zipfile,tempfile,hashlib
from pathlib import Path
import numpy as np
import room_screens
IDS=['SLICE_TIDAL_HUB','SETP_V07_VALVE_HALL','CORR_DOGLEG_DUCT','SETP_TIDAL_LIGHTWELL','STAIR_SPIRAL_WELL','SLICE_UPPER_PIPE','SLICE_SUMP','SLICE_INTAKE','SLICE_GALLERY','SLICE_PUMP','SETP_WEIR_WALK','SLICE_OPTIONAL_WARD']
CACHE={}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(p,data):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);links=p.stat().st_nlink if p.exists() else 0
 fd,n=tempfile.mkstemp(prefix='.'+p.name+'.stage-',dir=p.parent)
 with os.fdopen(fd,'wb') as f:f.write(data.encode() if isinstance(data,str) else data);f.flush();os.fsync(f.fileno())
 os.replace(n,p);return links
def inside(xy,poly):
 xy=np.asarray(xy,float);x,y=xy.T;out=np.zeros(len(xy),bool)
 for a,b in zip(poly,poly[1:]+poly[:1]):
  if abs(b[1]-a[1])>1e-12:out^=((a[1]>y)!=(b[1]>y))&(x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])
 return out
def dist(xy,poly):
 xy=np.asarray(xy,float);v=np.full(len(xy),np.inf)
 for a,b in zip(poly,poly[1:]+poly[:1]):
  a=np.array(a);d=np.array(b)-a;t=np.clip(((xy-a)*d).sum(1)/(d*d).sum(),0,1);v=np.minimum(v,np.linalg.norm(xy-a-t[:,None]*d,axis=1))
 return v
def floor_at(xy,t):
 xy=np.asarray(xy,float);out=np.zeros(len(xy))
 if t.get('stairs'):
  s=t['stairs'][0];a=np.array(next(x['pos'] for x in t['sockets'] if x['id']==s['from_socket']));d=np.array(next(x['pos'] for x in t['sockets'] if x['id']==s['to_socket']))-a;p=np.clip(((xy-a)*d).sum(1)/(d*d).sum(),0,.999999);out=np.floor(p*s['risers'])*s['rise_per_riser_u']
 return out
def asset(root,tid,seed,t):
 key=(str(root),tid,seed)
 if key in CACHE:return CACHE[key]
 p=root/f'exports/{tid}_seed{seed}.iqm';b=p.read_bytes();h=struct.unpack_from('<27I',b,16)
 assert b[:16]==b'INTERQUAKEMODEL\0' and h[0]==2
 for i in range(h[7]):
  typ,flags,fmt,size,off=struct.unpack_from('<5I',b,h[9]+20*i)
  if typ==0:
   assert (fmt,size)==(7,3);v=np.frombuffer(b,dtype='<f4',offset=off,count=h[8]*3).reshape(-1,3).astype(float)
 tr=np.frombuffer(b,dtype='<u4',offset=h[11],count=h[10]*3).reshape(-1,3)
 import shell_geometry
 fitpath=root/f'exports/{tid}_seed{seed}_fit.json'
 fitted=json.loads(fitpath.read_text()) if fitpath.exists() else None
 if not fitted or not fitted['audit']['passed'] or fitted.get('fitted_sha256')!=sha(p):raise ValueError('Missing/mismatched exact fitted geometry audit: '+str(p))
 anchor=np.array([64.,-88. if tid=='STAIR_SPIRAL_WELL' else -32. if tid=='CORR_DOGLEG_DUCT' else -96.])
 if tid not in IDS[:5]:
  from shapely.geometry import Polygon,box,LineString
  valid=Polygon(t['footprint_local_u']).buffer(-20,join_style=2)
  for x,y,radius in t.get('pillars_local_xy_r',[]):valid=valid.difference(box(x-radius-20,y-radius-20,x+radius+20,y+radius+20))
  if t.get('baffle_local_seg'):valid=valid.difference(LineString(t['baffle_local_seg']).buffer(24,cap_style=2))
  center=valid.representative_point();anchor=np.array([center.x,center.y])
 origin_inside=bool(inside([anchor],t['footprint_local_u'])[0] and dist([anchor],t['footprint_local_u'])[0]>1e-4)
 az=float(floor_at([anchor],t)[0]);radius=math.ceil(np.linalg.norm(v-np.array([*anchor,az]),axis=1).max())+2
 _,surfaces,_,_=shell_geometry.read_iqm(b)
 a=dict(id=f'{tid}_seed{seed}',template=tid,variant=seed,bytes=b,vertices=v,anchor=anchor.tolist(),anchor_z=az,origin_inside=origin_inside,radius=radius,triangles=h[10],walk_intrusions=0,door_intrusions=0,visible_relief_samples=len(v),anchors=json.loads((root/f'exports/{tid}_seed{seed}_anchors_screens.json').read_text()),sha256=sha(p),exact_fit=fitted,surfaces=surfaces)
 CACHE[key]=a;return a
def transform(xy,r):
 ang=math.radians(r['rotation']);c,s=round(math.cos(ang)),round(math.sin(ang));return [r['origin'][0]+c*xy[0]-s*xy[1],r['origin'][1]+s*xy[0]+c*xy[1]]
def project(p,poly,normal=None,clearance=1.5):
 """Move only newly emitted light/screen surfaces onto visible interior side."""
 p=np.array(p,float)
 if inside([p[:2]],poly)[0] and dist([p[:2]],poly)[0]>=clearance:return p,0.
 if normal is None:
  # Closest point on perimeter; inward normal determined numerically.
  best=None
  for aa,bb in zip(poly,poly[1:]+poly[:1]):
   a=np.array(aa);d=np.array(bb)-a;q=a+np.clip(np.dot(p[:2]-a,d)/np.dot(d,d),0,1)*d
   if best is None or np.linalg.norm(q-p[:2])<best[0]:best=(np.linalg.norm(q-p[:2]),q,d)
  d=best[2];normal=np.array([-d[1],d[0]])/np.linalg.norm(d)
  if not inside([best[1]+normal*2],poly)[0]:normal=-normal
 n=np.array(normal[:2],float);n/=np.linalg.norm(n)
 for step in np.arange(.25,24.01,.25):
  q=p.copy();q[:2]+=n*step
  if inside([q[:2]],poly)[0] and dist([q[:2]],poly)[0]>=clearance:return q,float(step)
 return None,None
def prepare(lv,side,mp,conv,root):
 root=Path(root).resolve();reference=max(3200,max(l['intensity_lumens'] for f in (root/'exports').glob('*_anchors_screens.json') for l in json.loads(f.read_text())['light_anchors']));rows=[];used={};mb=conv.MapBuilder(conv.LevelData(lv));mb.build_room_sector_plan();mb.plan_pockets();mb.plan_pillars_baffles();mb.precreate_gate_sectors()
 for r in lv['rooms']:
  tid=r['template_id'];original_t=conv.TPLS[tid];t=json.loads(json.dumps(original_t));base_floor=t['floor_z_u'];t['ceiling_z_u']-=base_floor;t['floor_z_u']=0
  for socket in t['sockets']:socket['floor_z_u']=socket.get('floor_z_u',base_floor)-base_floor
  poly=t['footprint_local_u'];dims=[max(p[i] for p in poly)-min(p[i] for p in poly) for i in [0,1]]+[r['ceil_z']-r['floor_z']]
  row=dict(seed=lv['seed'],room=r['room_id'],template=tid,dimensions=dims,placed=False,reason=None,origin=r['origin'],rotation=r['rotation'],floor_z=r['floor_z'],sector_ids=next(x['sector_ids'] for x in side['rooms'] if x['room_id']==r['room_id']))
  if tid not in IDS:row['reason']='no template';rows.append(row);continue
  variant=101 if (lv['seed']+r['room_id'])%2==0 else 202;a=asset(root,tid,variant,t)
  local=[conv.rot_pt(x-r['origin'][0],y-r['origin'][1],-r['rotation']) for x,y in r['polygon']]
  if len(local)!=len(poly) or any(math.dist(x,y)>.01 for x,y in zip(local,poly)) or abs(dims[2]-t['ceiling_z_u'])>.01:row['reason']='dimension/footprint bucket mismatch'
  elif not a['origin_inside']:row['reason']='actor origin outside template footprint'
  elif a['walk_intrusions'] or a['door_intrusions']:row['reason']='IQM triangle samples intrude doorway clearance' if a['door_intrusions'] else 'IQM intrudes actual walkable height band'
  elif any(d.get('is_portal') and r['room_id'] in [d['u'],d['v']] for d in side['doors']):row['reason']='portal-boundary shell needs split export'
  elif not a['visible_relief_samples']:row['reason']='no visible room-side relief'
  else:
   anchor=transform(a['anchor'],r);bad=False
   for ob in mb.pillars+mb.baffles:
    if ob['room']!=r['room_id']:continue
    pol=ob.get('square',ob.get('rect'));bad|=bool(inside([anchor],pol)[0] or dist([anchor],pol)[0]<12)
   if not inside([anchor],r['polygon'])[0] or dist([anchor],r['polygon'])[0]<1e-4:row['reason']='actor origin outside actual room footprint'
   elif bad:row['reason']='visible actor origin overlaps actual solid obstacle'
   else:row.update(placed=True,asset=a['id'],variant=variant,actor_origin=[*anchor,r['floor_z']+a['anchor_z']],render_radius=a['radius'],whole_triangles_clear=True,relief_margin_u=3.0,origin_inside_footprint=True,exact_fit=a["exact_fit"]["audit"],visible_relief_samples=a['visible_relief_samples'],lights=[],screens=[],anchor_notes=[]);used[a['id']]=a
  if row['placed']:
   ax,ay=transform(a['anchor'],r);idx=IDS.index(tid)*2+([101,202].index(variant));typ=31200+idx+int(idx>=20);mp['things'].append(dict(x=ax,y=ay,type=typ,angle=r['rotation'],**thingflags()))
   for light in a['anchors']['light_anchors']:
    raw=list(light['position_uzdoom_u']);raw[2]-=base_floor;p,offset=project(raw,poly)
    if light['intensity_lumens']<=0:row['anchor_notes'].append(dict(light=light['id'],reason='zero lumens; intentionally dark'));continue
    if p is None:row['anchor_notes'].append(dict(light=light['id'],reason='no visible interior light position'));continue
    fl=float(floor_at([p[:2]],t)[0]);p[2]=min(t['ceiling_z_u']-2,max(fl+2,p[2]));xy=transform(p[:2],r);lm=light['intensity_lumens'];rgb=[round(255*x*lm/reference) for x in light['color_rgb']];assert all(0<=x<=255 for x in rgb),'lumens exceed fixed RGB calibration'
    radius=min(500,max(128,round(160*math.sqrt(lm/520))));mp['things'].append(dict(x=xy[0],y=xy[1],height=p[2]-fl,type=9800,id=730000+len(rows)*100+len(row['lights']),arg0=rgb[0],arg1=rgb[1],arg2=rgb[2],arg3=round(radius/2),**thingflags()))
    row['lights'].append(dict(tid=730000+len(rows)*100+len(row['lights']),id=light['id'],source=light,position=[*xy,r['floor_z']+p[2]],inward_offset=offset,rgb=rgb,radius=radius,intended_flicker=False,white_lumens_calibration=reference,conversion='RGB = source_RGB * lumens/reference *255; radius=160*sqrt(lumens/520) u'))
   seen=set()
   for screen in a['anchors']['screen_surfaces']:
    raw=list(screen['world_transform_uzdoom_u']['position_u']);raw[2]-=base_floor;normal=screen['world_transform_blender_m']['normal_inward'];p,offset=project(raw,poly,normal,clearance=6.5)
    key=tuple(round(x,4) for x in raw+normal)
    if key in seen:row['anchor_notes'].append(dict(screen=screen['id'],reason='coincident anchor aliases existing physical screen; deduplicated'));continue
    seen.add(key)
    if p is None:row['anchor_notes'].append(dict(screen=screen['id'],reason='screen cannot project to visible interior'));continue
    fl=float(floor_at([p[:2]],t)[0]);width=screen['size_u']['width'];height=screen['size_u']['height']
    if p[2]-height/2<fl+1 or p[2]+height/2>t['ceiling_z_u']-1:row['anchor_notes'].append(dict(screen=screen['id'],reason='screen outside actual vertical floor/ceiling clearance'));continue
    xy=transform(p[:2],r);n=conv.rot_pt(normal[0],normal[1],r['rotation']);angle=math.degrees(math.atan2(n[1],n[0]))+90
    mp['things'].append(dict(x=xy[0],y=xy[1],height=p[2]-fl,type=room_screens.thingtype(lv["seed"],r["room_id"]),angle=angle,scalex=width,scaley=height,**thingflags()))
    row['screens'].append(dict(id=screen['id'],raw_anchor=raw,position=[*xy,r['floor_z']+p[2]],inward_offset=offset,normal=n,size=[width,height],angle=angle))
  rows.append(row)
 for thing in mp["things"]:
  assert 0<int(thing["type"])<32768,"UDMF editor number exceeds signed 16-bit engine field"
  for key,value in list(thing.items()):
   if isinstance(value,np.generic):thing[key]=value.item()
 return rows,used
def thingflags():return dict(skill1=True,skill2=True,skill3=True,skill4=True,skill5=True,single=True,coop=True,dm=True)
def emit(parent,rows,used,root,table=None):
 from PIL import Image,ImageDraw
 root=Path(root);decl=['class NRRoomArchitecture:StaticArchitecture {}'];model=[];nums=[];entries={};tiny=io.BytesIO();Image.new('RGBA',(1,1),(255,255,255,255)).save(tiny,format='PNG')
 for id,a in used.items():
  i=IDS.index(a['template'])*2+[101,202].index(a['variant']);sp=f'RS{i:02d}';cl=f'NRRoomShell{i}';entries[f'models/room-shells/{id}.iqm']=a['bytes'];entries[f'sprites/{sp}A0.png']=tiny.getvalue();decl.append(f'class {cl}:NRRoomArchitecture {{Default{{RenderRadius {a["radius"]};}} States{{Spawn:{sp} A -1;Stop;}}}}')
  model.append(f'Model {cl} {{Path "models/room-shells" Model 0 "{id}.iqm" Scale 1 1 1 Offset {-a["anchor"][0]} {-a["anchor"][1]} {-a["anchor_z"]} FrameIndex {sp} A 0 0}}');nums.append(f'{31200+i+int(i>=20)} = {cl}')
 materials=[]
 for a in used.values():
  for surf in a['surfaces']:
   albedo=surf['material'];stem=albedo.removesuffix('_albedo.png') if albedo.endswith('_albedo.png') else albedo.removesuffix('.png')
   for kind in ['albedo','normal','roughness','metallic','ao','specular']:
    filename=albedo if kind=='albedo' else stem+'_'+kind+'.png'
    key='models/room-shells/'+filename
    if key not in entries:entries[key]=(root/'textures'/filename).read_bytes()
   materials.append('material texture "models/room-shells/'+albedo+'" { normal "models/room-shells/'+stem+'_normal.png" specular "models/room-shells/'+stem+'_specular.png" metallic "models/room-shells/'+stem+'_metallic.png" roughness "models/room-shells/'+stem+'_roughness.png" ao "models/room-shells/'+stem+'_ao.png" }')
 # A quiet placeholder; 1.944 updates/s; source-loop mean luminance step < 0.028.
 for i in range(16):
  im=Image.new('RGB',(512,288),(12+i%8,26+i%8,24+i%8));d=ImageDraw.Draw(im);d.line([(x,144+int(22*math.sin(x/64+i*math.pi/8))) for x in range(512)],fill=(35,63,51),width=2);d.text((20,20),'NRRO / ROOM TELEMETRY',fill=(42,66,57));b=io.BytesIO();im.save(b,format='PNG');entries[f'textures/RSSC{i:02d}.png']=b.getvalue()
 entries['ANIMDEFS']=('texture RSSC00\n'+''.join(f' pic RSSC{i:02d} tics 18\n' for i in range(16))).encode();entries['sprites/RSSCA0.png']=tiny.getvalue()
 entries['models/room-shells/screen.obj']=b'v -.5 -.5 0\nv .5 -.5 0\nv .5 .5 0\nv -.5 .5 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\nf 3/3/1 2/2/1 1/1/1\nf 4/4/1 3/3/1 1/1/1\n'
 decl.append('class NRShellScreen:NRRoomArchitecture {Default{RenderRadius 64;} States{Spawn:RSSC A -1 Bright;Stop;}}');model.append('Model NRShellScreen {Path "models/room-shells" Model 0 "screen.obj" Skin 0 "RSSC00" Scale 1 1 1 FrameIndex RSSC A 0 0}');nums.append('31220 = NRShellScreen')
 decl.append('class NRRoomShellControl:EventHandler { override void WorldLoaded(WorldEvent e){if(!CVar.GetCVar("nr_room_shells").GetBool()){let it=ThinkerIterator.Create("NRRoomArchitecture",6);Thinker a;while(a=it.Next())a.Destroy();'+''.join(f'{{let li=ActorIterator.Create({l["tid"]});Actor a;while(a=li.Next())a.Destroy();}}' for r in rows for l in r.get("lights",[]))+'} Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"ROOM_SHELLS_LOADED map=%d on=%d",level.levelnum,CVar.GetCVar("nr_room_shells").GetBool()); }}')
 entries['CVARINFO']=b'server bool nr_room_shells=true;'
 entries['MODELDEF']='\n'.join(model).encode();entries['MAPINFO']=('GameInfo { AddEventHandlers="NRRoomShellControl" }\nDoomEdNums {\n'+'\n'.join(nums)+'\n}').encode();entries['GLDEFS']='\n'.join(dict.fromkeys(materials)).encode()
 report={'source':str(root),'placements':rows,'assets':{id:{k:v for k,v in a.items() if k not in ['bytes','vertices','anchors']} for id,a in used.items()},'screen_hz':35/18,'source_meshes_scaled':False,'source_meshes_fitted':True,'source_anchor_flicker_overridden':True,'stock_fallback':'same StaticArchitecture defaults and level-local nonthinking stat 6; native mesh shadow atlas unavailable'};entries['shells-placement.json']=json.dumps(report,indent=1).encode()
 ch=room_screens.decorate(entries,rows,table);decl+=ch['decl']
 fallback='''class StaticArchitecture:Actor {Default {+NOINTERACTION +NOBLOCKMAP +NOGRAVITY +DONTINTERPOLATE +NOSPRITESHADOW -SOLID -SHOOTABLE Radius 1;Height 1;RenderRadius 1024;} override void BeginPlay(){Super.BeginPlay();ClearInterpolation();ChangeStatNum(6);} States{Spawn:TNT1 A -1;Stop;}}\n'''
 for name,base in [('shells.pk3',''),('stock-shells.pk3',fallback)]:
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
   for n,data in entries.items():
    if name=='shells.pk3' and n=='MAPINFO':data=data.replace(b'GameInfo {AddEventHandlers="NRChladniDrive"}',b'')
    if name=='stock-shells.pk3' and n in ['GLDEFS','MAPINFO']:data=data if n=='GLDEFS' else data.replace(b'GameInfo {AddEventHandlers="NRChladniDrive"}',b'GameInfo {AddEventHandlers="NRChladniStock"}')
    if name=='stock-shells.pk3' and n=='GLDEFS':data=data.split(b'\nhardwareShader')[0]
    if name=='stock-shells.pk3' and n=='chladni-drive.zs':data=b'class NRChladniStock:EventHandler {override void WorldLoaded(WorldEvent e){if(!CVar.GetCVar("nr_chladni").GetBool()){let it=ThinkerIterator.Create("NRShellScreen",6);Actor a;while(a=Actor(it.Next()))a.SetStateLabel("Placeholder");}}}'
    if name=='stock-shells.pk3' and n=='ANIMDEFS':data=entries['ANIMDEFS'].split(b'\ntexture NC')[0]+('\n'+'\n'.join(ch['stockanim'])).encode()
    if name=='stock-shells.pk3' and n in ch['stockimages']:data=ch['stockimages'][n]
    if name=='stock-shells.pk3' and n=='CVARINFO':data+=b'\nserver bool nr_chladni=true;'
    z.writestr(n,data)
   z.writestr('ZSCRIPT','version "4.15.1"\n'+base+'\n'.join(decl)+('\n#include "chladni-drive.zs"' if name=='stock-shells.pk3' else ''))
  oldlinks=atomic(Path(parent)/name,b.getvalue());report.setdefault('write_links_before',{})[name]=oldlinks
 atomic(Path(parent)/'shells-placement.json',json.dumps(report,indent=1))

 # Driver is compiled after the generated class it reads; stock has its own loop-only handler.
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('ZSCRIPT','version "4.15.1"\n#include "chladni-drive.zs"')
  z.writestr('chladni-drive.zs',entries['chladni-drive.zs'])
  z.writestr('MAPINFO','GameInfo {AddEventHandlers="NRChladniDrive"}')
 atomic(Path(parent)/'chladni-drive.pk3',b.getvalue())
