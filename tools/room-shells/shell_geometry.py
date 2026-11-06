"""Exact whole-triangle room fitting. Units are Doom map units.

All volume operations clip complete polygons against convex half-spaces; no
vertex/midpoint sampling is used to decide intersection. Attributes interpolate
at cut edges. Door diagnostics also use the 13-axis triangle/box SAT.
"""
import sys,math,struct,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
from shapely.geometry import Polygon,Point,box
from shapely.ops import triangulate,nearest_points
from shapely import constrained_delaunay_triangles
MARGIN=3.0
WALK_BAND=7.5  # Strictly inside the supplied 0.24 m (7.68 u) limit after float32 export.
EPS=1e-4

def clip(p,n,d,positive=True):
 if not len(p):return []
 out=[];a=p[-1];da=float(a[:3]@n+d);da=da if positive else -da;da=0. if abs(da)<EPS else da
 for b in p:
  db=float(b[:3]@n+d);db=db if positive else -db;db=0. if abs(db)<EPS else db
  if (da>=0)!=(db>=0):out.append(a+(b-a)*(da/(da-db)))
  if db>=0:out.append(b)
  a,da=b,db
 return out

def area(p):
 return sum(np.linalg.norm(np.cross(p[i][:3]-p[0][:3],p[i+1][:3]-p[0][:3]))*.5 for i in range(1,len(p)-1)) if len(p)>=3 else 0.

def intersect(p,planes):
 for n,d in planes:
  p=clip(p,n,d)
  if len(p)<3:return []
 return p

def subtract(p,planes):
 # Disjoint pieces outside this convex volume, carrying the inside remainder.
 out=[]
 for n,d in planes:
  if len(p)<3:break
  values=np.asarray(p)[:,:3]@n+d
  if values.max()<=EPS:return [p] if not out else out+[p]
  if values.min()>=-EPS:continue
  outside=clip(p,n,d,False)
  if area(outside)>EPS:out.append(outside)
  p=clip(p,n,d)
 return out

def xyplanes(poly):
 pts=list(poly.exterior.coords)[:-1];a=sum(x[0]*y[1]-y[0]*x[1] for x,y in zip(pts,pts[1:]+pts[:1]));sgn=1 if a>0 else -1;out=[]
 for a,b in zip(pts,pts[1:]+pts[:1]):
  n=np.array([-(b[1]-a[1])*sgn,(b[0]-a[0])*sgn,0.]);n/=np.linalg.norm(n);out.append((n,-n@[*a,0]))
 return out

def convexes(poly):
 if poly.is_empty:return []
 if poly.geom_type=='MultiPolygon':return [p for g in poly.geoms for p in convexes(g)]
 if not poly.interiors and abs(poly.convex_hull.area-poly.area)<EPS:return [poly]
 parts=[p for p in constrained_delaunay_triangles(poly).geoms if poly.covers(p.representative_point()) and p.intersection(poly).area>=p.area-EPS]
 assert abs(sum(p.area for p in parts)-poly.area)<.01,'Incomplete convex decomposition'
 return parts

def prism(poly,z0,z1,extra=()):
 return xyplanes(poly)+[(np.array([0.,0.,1.]),-z0),(np.array([0.,0.,-1.]),z1)]+list(extra)

def volumes(t):
 poly=Polygon(t['footprint_local_u']);inner=poly.buffer(-MARGIN,join_style=2);walk=poly.buffer(-WALK_BAND,join_style=2)
 solids=[]
 for x,y,r in t.get('pillars_local_xy_r',[]):
  solid=box(x-r,y-r,x+r,y+r)
  if poly.boundary.distance(solid)<1:
   center=Point(x,y);safe=poly.buffer(-(r+4.01),join_style=2);q=nearest_points(safe,center)[0];dx,dy=q.x-x,q.y-y;length=math.hypot(dx,dy)
   if length:dx*=4/length;dy*=4/length
   solid=box(x-r+dx,y-r+dy,x+r+dx,y+r+dy)
  solids.append(solid)
 if t.get('baffle_local_seg'):
  a,b=map(np.array,t['baffle_local_seg'])
  if not (poly.boundary.distance(Point(*a))<1 and poly.boundary.distance(Point(*b))<1):
   n=np.array([-(b-a)[1],(b-a)[0]],float);n*=4/np.linalg.norm(n);solids.append(Polygon([a+n,b+n,b-n,a-n]))
 for solid in solids:
  inner=inner.difference(solid.buffer(MARGIN,join_style=2));walk=walk.difference(solid.buffer(WALK_BAND,join_style=2))

 bands=[(0.,[])]
 if t.get('stairs'):
  s=t['stairs'][0];a=np.array(next(q['pos'] for q in t['sockets'] if q['id']==s['from_socket']));d=np.array(next(q['pos'] for q in t['sockets'] if q['id']==s['to_socket']))-a;n=np.array([*d,0.])/np.dot(d,d);offset=-a@d/np.dot(d,d)
  bands=[(k*s['rise_per_riser_u'],[(n,offset-k/s['risers']),(-n,-offset+(k+1)/s['risers'])]) for k in range(s['risers'])]
 interior=[prism(p,fl+MARGIN,t['ceiling_z_u']-MARGIN,extra) for fl,extra in bands for p in convexes(inner)]
 forbidden=[prism(p,fl+.64,fl+78.4,extra) for fl,extra in bands for p in convexes(walk)]
 doors=[]
 for s in t['sockets']:
  rad=math.radians(s['normal_deg']);n=np.array([math.cos(rad),math.sin(rad),0.]);v=np.array([-n[1],n[0],0]);center=np.array([*s['pos'],s.get('floor_z_u',0)+41.92]);half=np.array([16.,s.get('width_u',128)/2-.96,41.28]);basis=np.array([n,v,[0.,0.,1.]])
  pl=[]
  for k in range(3):pl.extend([(basis[k],half[k]-basis[k]@center),(-basis[k],half[k]+basis[k]@center)])
  doors.append((pl,center,half,basis,s['id']))
 return inner,interior,forbidden,doors

def triangle_box(triangle,center,half,basis=np.eye(3)):
 """Separating-axis theorem: 3 box axes, triangle normal, 9 edge crosses."""
 v=(np.asarray(triangle)-center)@basis.T;edges=np.roll(v,-1,axis=0)-v;axes=[*np.eye(3),np.cross(edges[0],edges[1])]+[np.cross(e,a) for e in edges for a in np.eye(3)]
 for axis in axes:
  if axis@axis<1e-18:continue
  projection=v@axis;radius=abs(axis)@half
  if projection.min()>radius+EPS or projection.max()<-radius-EPS:return False
 return True

def read_iqm(data):
 h=list(struct.unpack_from('<27I',data,16));text=data[h[4]:h[4]+h[3]];meshes=[]
 for i in range(h[5]):
  m=struct.unpack_from('<6I',data,h[6]+i*24);meshes.append(dict(name=text[m[0]:].split(b'\0')[0].decode(),material=text[m[1]:].split(b'\0')[0].decode(),first=m[4],count=m[5]))
 arrays={}
 for i in range(h[7]):
  typ,flags,fmt,size,off=struct.unpack_from('<5I',data,h[9]+20*i)
  if typ in [0,1,2,3]:arrays[typ]=np.frombuffer(data,dtype='<f4',offset=off,count=h[8]*size).reshape(-1,size).astype(float)
 tr=np.frombuffer(data,dtype='<u4',offset=h[11],count=h[10]*3).reshape(-1,3)
 return h,meshes,arrays,tr

def write_iqm(meshes,verts,tris):
 # Static IQM has no skeleton/animation; StaticArchitecture never animates it.
 text=bytearray(b'\0');offsets={}
 for m in meshes:
  for k in ['name','material']:
   s=m[k]
   if s not in offsets:offsets[s]=len(text);text.extend(s.encode()+b'\0')
 while len(text)%4:text.append(0)
 n=len(verts);h=[2,0,0,len(text),124,len(meshes),124+len(text),4,n,124+len(text)+24*len(meshes),len(tris),0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0];cur=h[9]+80;arr=[]
 v=np.array(verts,dtype='<f4');sizes=[3,2,3,4];col=0
 for typ,size in enumerate(sizes):arr.append((typ,0,7,size,cur));cur+=n*size*4
 h[11]=cur;cur+=12*len(tris);h[1]=cur
 out=bytearray(struct.pack('<16s27I',b'INTERQUAKEMODEL\0',*h));out.extend(text)
 for m in meshes:out.extend(struct.pack('<6I',offsets[m['name']],offsets[m['material']],0,n,m['first'],m['count']))
 for a in arr:out.extend(struct.pack('<5I',*a))
 for size in sizes:out.extend(v[:,col:col+size].tobytes());col+=size
 out.extend(np.array(tris,dtype='<u4').tobytes());assert len(out)==cur
 return bytes(out)

def fit(data,t):
 h,meshes,arrays,tr=read_iqm(data);v=np.concatenate([arrays[i] for i in range(4)],axis=1);inner,interior,walk,doors=volumes(t);original=v[:,:3].copy()
 # Offset boundary/outside vertices onto the 3-u inset; no uniform scaling.
 for p in v:
  pt=Point(*p[:2])
  if not inner.covers(pt):q=nearest_points(inner,pt)[0];p[:2]=q.x,q.y
 from room_shells import floor_at
 floors=floor_at(v[:,:2],t);v[:,2]=np.minimum(t['ceiling_z_u']-MARGIN,np.maximum(floors+MARGIN,v[:,2]))
 output=[];triangles=[];outmeshes=[];door_cuts=0;walk_cuts=0
 for mesh in meshes:
  first=len(triangles)
  for tri in tr[mesh['first']:mesh['first']+mesh['count']]:
   source=list(v[tri]);parts=[]
   if area(source)<EPS:continue
   for pl in interior:
    if any((v[tri,:3]@n+d).max()<-EPS for n,d in pl):continue
    p=intersect(source,pl)
    if area(p)>EPS:parts.append(p)
   for pl in walk+[d[0] for d in doors]:
    after=[]
    for p in parts:
     values=np.asarray(p)[:,:3]
     if any((values@n+d).max()<=EPS for n,d in pl):after.append(p);continue
     after+=subtract(p,pl)
    parts=after
    if not parts:break
   for p in parts:
    for j in range(1,len(p)-1):
     q=np.array([p[0],p[j],p[j+1]])
     if area(q)<=EPS:continue
     norms=np.linalg.norm(q[:,5:8],axis=1);q[:,5:8]/=np.maximum(norms[:,None],1e-12)
     # Derive the tangent from the baked UVs instead of the old constant (1,0,0).
     e1=q[1,:3]-q[0,:3];e2=q[2,:3]-q[0,:3];uv1=q[1,3:5]-q[0,3:5];uv2=q[2,3:5]-q[0,3:5];det=uv1[0]*uv2[1]-uv1[1]*uv2[0]
     if abs(det)>1e-12:
      tangent=(e1*uv2[1]-e2*uv1[1])/det;bitangent=(e2*uv1[0]-e1*uv2[0])/det
      for vertex in q:
       tan=tangent-vertex[5:8]*(tangent@vertex[5:8]);tan/=max(np.linalg.norm(tan),1e-12);vertex[8:11]=tan;vertex[11]=1. if np.cross(vertex[5:8],tan)@bitangent>=0 else -1.
     k=len(output);output.extend(q);triangles.append([k,k+1,k+2])
  outmeshes.append(dict(mesh,first=first,count=len(triangles)-first))
 new=write_iqm([m for m in outmeshes if m['count']],output,triangles)
 return new,dict(margin_u=MARGIN,method='nearest inset boundary displacement + complete triangle/convex-volume clipping; doorway SAT; no source surface scaling',source_triangles=len(tr),output_triangles=len(triangles),displaced_vertices=int((np.linalg.norm(original-v[:,:3],axis=1)>EPS).sum()))

def audit(data,t):
 h,meshes,arrays,tr=read_iqm(data);v=arrays[0];inner,interior,walk,doors=volumes(t);errors=[];areaout=0.
 for i,idx in enumerate(tr):
  p=list(v[idx]);a=area(p);covered=sum(area(intersect(p,pl)) for pl in interior)
  if covered<a-max(1e-3,a*1e-5):errors.append(['outside',i,a-covered])
  for j,pl in enumerate(walk):
   if any((v[idx]@n+d).max()<=EPS for n,d in pl):continue
   overlap=area(intersect(p,pl))
   if overlap>1e-3:errors.append(['walk',i,j,overlap]);break
  for pl,c,half,basis,name in doors:
   if triangle_box(v[idx],c,half,basis):
    overlap=area(intersect(p,pl))
    if overlap>1e-3:errors.append(['door',i,name,overlap]);break
 return dict(passed=not errors,triangles=len(tr),errors=errors[:30],error_count=len(errors),margin_u=MARGIN,method='whole-triangle halfspace intersection and triangle/box 13-axis SAT; area tolerance 0.001 u²')
