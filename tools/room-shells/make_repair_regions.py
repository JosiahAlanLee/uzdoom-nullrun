from pathlib import Path
import sys,json
O=Path(__file__).resolve().parent;sys.path.insert(0,str(O/'trial/levelgen/vendor'))
from shapely.geometry import Polygon,Point,box,LineString
from shapely import constrained_delaunay_triangles
from shapely.ops import triangulate
R=O/'source-r4';data=json.loads((R/'chunk_library.json').read_text());out={}
for t in data['templates']:
 if not (R/'exports'/f'{t["id"]}_seed101.iqm').exists():continue
 p=Polygon(t['footprint_local_u']);inner=p.buffer(-3,join_style=2);band=inner.difference(p.buffer(-7.5,join_style=2))
 for x,y,r in t.get('pillars_local_xy_r',[]):
  solid=box(x-r,y-r,x+r,y+r)
  # Match converter's four-unit inward nudge for wall-engaged pillars.
  if p.boundary.distance(solid)<1:
   center=Point(x,y);q=p.buffer(-(r+4.01),join_style=2);near=__import__('shapely.ops',fromlist=['nearest_points']).nearest_points(q,center)[0];dx,dy=near.x-x,near.y-y
   length=(dx*dx+dy*dy)**.5
   if length:dx*=4/length;dy*=4/length
   solid=box(x-r+dx,y-r+dy,x+r+dx,y+r+dy)
  inner=inner.difference(solid.buffer(3,join_style=2));ring=Point(x,y).buffer(r+7.5,quad_segs=32).difference(Point(x,y).buffer(r+3,quad_segs=32));band=band.union(ring).intersection(inner)
 if t.get('baffle_local_seg'):
  a,b=t['baffle_local_seg']
  if not (p.boundary.distance(Point(a))<1 and p.boundary.distance(Point(b))<1):
   solid=LineString([a,b]).buffer(4,cap_style=2);inner=inner.difference(solid.buffer(3,join_style=2));band=band.intersection(inner)
 def mesh(poly):
  faces=[tri for tri in constrained_delaunay_triangles(poly).geoms if poly.covers(tri.representative_point()) and tri.intersection(poly).area>=tri.area-1e-5];assert abs(sum(x.area for x in faces)-poly.area)<.01,(t['id'],poly.area,sum(x.area for x in faces));verts=[];indices=[]
  for tri in faces:k=len(verts);verts.extend([[x/32,y/32,0] for x,y in list(tri.exterior.coords)[:3]]);indices.append([k,k+1,k+2])
  return dict(vertices=verts,faces=indices)
 out[t['id']]=dict(inside=mesh(inner),band=mesh(band),headroom=(t['ceiling_z_u']-t['floor_z_u'])/32,sockets=t['sockets'],floor=t['floor_z_u'])
(R/'repair-regions.json').write_text(json.dumps(out))
