"""Execute Argon's unchanged geometry functions on packed IQMs, all rotations."""
from pathlib import Path
import ast,sys,json,math,resource,concurrent.futures,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
O=Path(sys.argv[1]);PHASE=sys.argv[2] if len(sys.argv)>2 else 'after';sys.path.insert(0,str(O/'audit-tools'));import iqm_tools as T
source=(O/'builder/verify_room_shells.py').read_text();tree=ast.parse(source);names={'clip_poly_halfspace_3d','poly_area_3d','tri_prism_clip_area','point_in_polygon_2d','dist_point_to_segment_2d','is_in_doorway_stub_scope','is_vertex_intruding_walkable_volume','is_vertex_blocking_socket_doorway','rotate_xy'};module=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]);NS=dict(math=math,STUB_SOCKET_SCOPE=[]);exec(compile(module,'original-argon-geometry-functions','exec'),NS)
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
def job(p):
 a=T.load(p);P=np.array([v['position'] for v in a['vertices']])/32;tri=P[np.array(a['triangles'])];unique=np.unique(P,axis=0);t=TM[p.name.split('_seed')[0]];fz=t['floor_z_u'];H=(t['ceiling_z_u']-fz)/32;poly=[(x/32,y/32) for x,y in t['footprint_local_u']];pillars=[(x/32,y/32,r/32) for x,y,r in t.get('pillars_local_xy_r',[])];sockets=[(s['pos'][0]/32,s['pos'][1]/32,math.cos(math.radians(s['normal_deg'])),math.sin(math.radians(s['normal_deg'])),s.get('width_u',128)/64,(s.get('floor_z_u',fz)-fz)/32) for s in t['sockets']];rows=[]
 for angle in [0,90,180,270]:
  rad=math.radians(angle);R=np.array([[round(math.cos(rad)),-round(math.sin(rad))],[round(math.sin(rad)),round(math.cos(rad))]]);pp=unique.copy();pp[:,:2]=pp[:,:2]@R.T;tt=tri.copy();tt[:,:,:2]=tt[:,:,:2]@R.T;rpoly=[tuple(R@q) for q in poly];rpill=[(*tuple(R@[x,y]),r) for x,y,r in pillars];rsock=[(*tuple(R@[x,y]),*tuple(R@[nx,ny]),hw,z) for x,y,nx,ny,hw,z in sockets];NS['STUB_SOCKET_SCOPE']=rsock
  outside=sum(NS['is_vertex_intruding_walkable_volume'](*v,rpoly,2.45,H,rpill) for v in pp);doorverts=sum(NS['is_vertex_blocking_socket_doorway'](*v,rsock,H) for v in pp);cross=0;cliparea=0.
  for sx,sy,nx,ny,hw,z in rsock:
   tangent=np.array([-ny,nx]);normal=np.array([nx,ny]);rel=tt[:,:,:2]-[sx,sy];uu=rel@tangent;dd=rel@normal;zz=tt[:,:,2];top=max(H,z+4);mask=(uu.min(1)<=hw)&(uu.max(1)>=-hw)&(dd.min(1)<=.5)&(dd.max(1)>=-.5)&(zz.min(1)<=top)&(zz.max(1)>=z)
   for tr in tt[mask]:
    ar=NS['tri_prism_clip_area'](*map(tuple,tr),sx,sy,nx,ny,hw,.5,z,top)
    if ar>1e-6:cross+=1;cliparea+=ar
  roomside=[v for v in pp if not NS['is_in_doorway_stub_scope'](*v,rsock)];margin=min(min(NS['dist_point_to_segment_2d'](v[0],v[1],*u,*w) for u,w in zip(rpoly,rpoly[1:]+rpoly[:1])) for v in roomside)*32
  rows.append(dict(rotation=angle,intruding_vertices=outside,door_vertices=doorverts,door_crossing_triangles=cross,door_overlap_area_m2=cliparea,wall_margin_u=margin,floor_margin_u=float(pp[:,2].min()*32),ceiling_margin_u=float((H-pp[:,2].max())*32)))
 return dict(file=p.name,passed=all(not r['intruding_vertices'] and not r['door_vertices'] and not r['door_crossing_triangles'] and r['wall_margin_u']>=2-1e-4 and r['floor_margin_u']>=2-1e-4 and r['ceiling_margin_u']>=2-1e-4 for r in rows),rotations=rows)
if __name__=='__main__':
 rows=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
  for r in pool.map(job,sorted((O/PHASE).glob('*.iqm'))):rows.append(r);print(r,flush=True);(O/('ARGON-GEOMETRY-'+PHASE+'.json')).write_text(json.dumps(rows,indent=2))
 assert all(r['passed'] for r in rows)
