import json,struct,copy
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from rig_math import rigid,unit,basis,normmat

def glb(path):
 b=Path(path).read_bytes();n=struct.unpack_from('<I',b,12)[0];g=json.loads(b[20:20+n]);off=20+n;nb=struct.unpack_from('<I',b,off)[0];data=b[off+8:off+8+nb]
 def acc(i):
  a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];dt={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']];sz={'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']];return np.frombuffer(data,dtype=dt,count=a['count']*sz,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,sz).copy()
 verts=[];tri=[]
 for primitive in g['meshes'][0]['primitives']:
  v=acc(primitive['attributes']['POSITION']);nn=acc(primitive['attributes']['NORMAL']);uv=acc(primitive['attributes']['TEXCOORD_0']);ix=acc(primitive['indices']).reshape(-1,3);base=len(verts)
  # Convert glTF(+Yup) to raw author(+Zup), before HUD conversion.
  for p,n,t in zip(v,nn,uv):verts.append(dict(position=[float(p[0]),float(-p[2]),float(p[1])],normal=[float(n[0]),float(-n[2]),float(n[1])],uv=t.tolist(),material=['steel','brass','rubber'][primitive['material']]))
  tri.extend((ix+base).tolist())
 # Orient every closed part outward; the supplied box faces/normals point inward.
 parent=list(range(len(verts)))
 def find(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 def union(i,j):parent[find(i)]=find(j)
 seen={}
 for i,v in enumerate(verts):
  key=tuple(round(x,6) for x in v['position'])
  if key in seen:union(i,seen[key])
  else:seen[key]=i
 for t in tri:union(t[0],t[1]);union(t[0],t[2])
 groups={}
 for i,v in enumerate(verts):groups.setdefault(find(i),[]).append(i)
 for k,vv in groups.items():
  for i in vv:verts[i]['component']=k
 centres={k:np.mean([verts[i]['position'] for i in vv],axis=0) for k,vv in groups.items()}
 for t in tri:
  pp=np.array([verts[i]['position'] for i in t]);nn=np.cross(pp[1]-pp[0],pp[2]-pp[0])
  if nn@(pp.mean(0)-centres[find(t[0])])<0:t[1],t[2]=t[2],t[1];nn=-nn
  for i in t:verts[i]['normal']=(nn/max(1e-12,np.linalg.norm(nn))).tolist()
 sockets={n['name']:np.array([n['translation'][0],-n['translation'][2],n['translation'][1]]) for n in g['nodes'][1:]}
 return verts,tri,sockets,g

def build(O,source):
 a=copy.deepcopy(source);verts,tri,sockets,g=glb(O/'inputs/transit_original_ergonomic_fp.glb');ids={j['name']:i for i,j in enumerate(a['joints'])}
 # PCA grip axis matches the actual box, correcting the mirrored node tilt in the supplied GLB.
 grip_axis=np.array([np.sin(.28),0,np.cos(.28)]);rawgrip=sockets['Att_Grip']
 def measured_radius(socket,axis):
  components=set(v['component'] for v in verts if v['material']=='rubber');component=min(components,key=lambda k:np.linalg.norm(np.mean([v['position'] for v in verts if v['component']==k],axis=0)-sockets[socket]));pp=np.array([v['position'] for v in verts if v['component']==component])-sockets[socket];axis=unit(axis);return float(np.linalg.norm(pp-(pp@axis)[:,None]*axis,axis=1).max())
 r=measured_radius('Att_Grip',grip_axis);fore_radius=measured_radius('Att_Foregrip',[-np.sin(.18),0,np.cos(.18)]);u=1.5417939761164106/r
 R=np.array([[0,-1,0],[1,0,0],[0,0,1]],float);R=Rotation.from_euler('x',8,degrees=True).as_matrix()@R;T=rigid(R*u,np.array([7.,38.,-12.])-R@rawgrip*u)
 centres={k:np.mean([v['position'] for v in verts if v['component']==k],axis=0) for k in set(v['component'] for v in verts)}
 pump_components=[k for k,p in centres.items() if .13<p[0]<.26 and p[2]<.005]
 for v in verts:v['pump']=v['component'] in pump_components
 a['ergo_raw_vertices']=verts;a['ergo_raw_triangles']=tri;a['ergo_T']=T.tolist();a['ergo_sockets']={k:v.tolist() for k,v in sockets.items()};a['ergo_grip_axis']=grip_axis.tolist();a['ergo_foregrip_axis']=[-np.sin(.18),0,np.cos(.18)]
 return a,dict(hud_units_per_metre=u,scale_vs_32u_per_metre=u/32,raw_grip_radius_m=r,grip_radius_hud_u=r*u,foregrip_radius_hud_u=fore_radius*u,raw_sockets={k:v.tolist() for k,v in sockets.items()},input_socket_orientation_corrected='grip axis follows actual +16degree box pitch; input node orientation had the opposite tilt')
