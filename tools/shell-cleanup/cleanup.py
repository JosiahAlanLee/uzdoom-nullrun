"""Remove occluded coplanar footprints, preserving every retained face's attributes.

No surface is displaced. Front/smaller detail faces win; backing triangles are
clipped to their visible remainder. Every new vertex is a barycentric point on
its original triangle, so existing wall/door clearance proofs remain applicable.
Opaque shell models are double-sided. Exactly coincident opposite-facing back
sheets are trimmed against their interior-facing counterparts as well.
"""
import os,sys,struct,json,collections
from pathlib import Path
sys.path.insert(0,os.environ.get('NR_SHELL_CLEANUP_VENDOR',str(Path(__file__).resolve().parent.parent/'vendor')))
import numpy as np
from shapely import Polygon,STRtree,union_all,constrained_delaunay_triangles,set_precision

FORMATS={1:'u1',7:'<f4',4:'<i4',5:'<u4'}
def read(path):
 b=Path(path).read_bytes();h=list(struct.unpack_from('<16s27I',b)[1:]);arrays={};meta=[]
 for i in range(h[7]):
  typ,flags,fmt,size,off=struct.unpack_from('<5I',b,h[9]+i*20);arrays[typ]=np.frombuffer(b,dtype=FORMATS[fmt],count=h[8]*size,offset=off).reshape(h[8],size).copy();meta.append((typ,flags,fmt,size))
 return b,h,arrays,meta,[list(struct.unpack_from('<6I',b,h[6]+i*24)) for i in range(h[5])],np.frombuffer(b,dtype='<u4',count=h[10]*3,offset=h[11]).reshape(-1,3).copy()
def cleanup_iqm(path,template,tolerance=.5):
 b,h,arrays,meta,meshes,tris=read(path);P=arrays[0].astype(float);tp=P[tris];cross=np.cross(tp[:,1]-tp[:,0],tp[:,2]-tp[:,0]);areas=np.linalg.norm(cross,axis=1)/2;N=cross/np.maximum(areas[:,None]*2,1e-30);axis=abs(N).argmax(1);sg=np.sign(N[np.arange(len(N)),axis]);sg[sg==0]=1;Nc=N*sg[:,None];Dc=np.einsum('ij,ij->i',Nc,tp[:,0]);groups=collections.defaultdict(list)
 for i in range(len(tris)):
  if areas[i]>1e-8:groups[tuple(np.round(Nc[i]*50).astype(int))].append(i)
 footprint=Polygon(template['footprint_local_u']);rep=footprint.representative_point();centre=np.array([rep.x,rep.y,(template['ceiling_z_u']-template['floor_z_u'])/2]);parts={};stats=collections.Counter();stats['source_triangles']=len(tris);mi=np.zeros(len(tris),int)
 for k,m in enumerate(meshes):mi[m[4]:m[4]+m[5]]=k
 for key,ids in groups.items():
  refn=Nc[ids[0]];aux=np.eye(3)[np.argmin(abs(refn))];uu=np.cross(refn,aux);uu/=np.linalg.norm(uu);vv=np.cross(refn,uu);refbasis=np.column_stack([uu,vv]);polys=[Polygon(tp[i]@refbasis) for i in ids];tree=STRtree(polys);ref=float(refn@centre)
  order=sorted(range(len(ids)),key=lambda k:(round(abs((centre-tp[ids[k],0])@Nc[ids[k]]),3),not (arrays[2][tris[ids[k]]].mean(0)@(centre-tp[ids[k]].mean(0))>0),areas[ids[k]],ids[k]));ranks={k:r for r,k in enumerate(order)}
  for k in order:
   i=ids[k];nn=Nc[i];aux=np.eye(3)[np.argmin(abs(nn))];uu=np.cross(nn,aux);uu/=np.linalg.norm(uu);vv=np.cross(nn,uu);basis=np.column_stack([uu,vv]);poly=Polygon(tp[i]@basis);block=[];opposite=False
   for other in tree.query(polys[k].buffer(.05)):
    q=int(other);j=ids[q]
    if ranks[q]>=ranks[k] or abs(Dc[i]-Dc[j])>tolerance:continue
    same=N[i]@N[j]>0
    # Measure plane coincidence relative to a face vertex, not the origin:
    # tiny re-triangulation normal errors otherwise amplify at large coordinates.
    # Opposite thin box faces remain distinct. Only coincident redundant sheets
    # can be removed; no blanket deletion of away-facing component geometry.
    if not same and (N[i]@N[j]>-.999999 or max(abs((tp[j]-tp[i,0])@N[i]).max(),abs((tp[i]-tp[j,0])@N[j]).max())>1e-4):continue
    otherpoly=Polygon(tp[j]@basis)
    if poly.intersection(otherpoly).area<=1e-9:continue
    block.append(otherpoly);opposite|=not same
   if not block:parts[i]=[tp[i]];continue
   result=poly.difference(union_all(block));lost=poly.area-result.area
   if lost<=1e-8:parts[i]=[tp[i]];continue
   stats['trimmed_triangles']+=1;stats['opposite_trimmed']+=int(opposite)
   if result.is_empty or result.area<1e-8:parts[i]=[];stats['fully_hidden_triangles']+=1;continue
   pieces=[];base=tp[i];uv=base@basis;matrix=np.vstack([uv.T,np.ones(3)])
   for geom in constrained_delaunay_triangles(result).geoms:
    xy=np.asarray(geom.exterior.coords)[:3];w=np.linalg.solve(matrix,np.column_stack([xy,np.ones(3)]).T).T;pts=w@base
    if np.cross(pts[1]-pts[0],pts[2]-pts[0])@N[i]<0:pts=pts[[0,2,1]]
    if np.linalg.norm(np.cross(pts[1]-pts[0],pts[2]-pts[0]))>1e-8:pieces.append(pts)
   parts[i]=pieces
 # Rebuild per-material contiguous vertex ranges, preserving seams and UVs.
 output={t:[] for t in arrays};outtri=[];outmesh=[];max_reconstruction=0.
 for mesh in meshes:
  firstv=len(output[0]);firstt=len(outtri);seen={}
  for i in range(mesh[4],mesh[4]+mesh[5]):
   base=tp[i];u=base[1]-base[0];v=base[2]-base[0];mat=np.column_stack([u,v]);pinv=np.linalg.pinv(mat)
   for piece in parts.get(i,[]):
    out=[]
    for point in piece:
     vv=pinv@(point-base[0]);w=np.array([1-vv.sum(),*vv]);max_reconstruction=max(max_reconstruction,float(np.linalg.norm(w@base-point)));vals={}
     for typ,data in arrays.items():
      if typ==0:value=point
      elif np.issubdtype(data.dtype,np.floating):
       value=w@data[tris[i]]
       if typ in [2,3]:
        value[:3]/=max(1e-20,np.linalg.norm(value[:3]))
        if typ==3 and len(value)>3:value[3]=data[tris[i][np.argmax(w)],3]
      else:value=data[tris[i][np.argmax(w)]]
      vals[typ]=np.asarray(value,dtype=data.dtype)
     token=tuple((typ,vals[typ].tobytes()) for typ in sorted(vals))
     if token not in seen:
      seen[token]=len(output[0])
      for typ in output:output[typ].append(vals[typ])
     out.append(seen[token])
    if len(set(out))==3:outtri.append(out)
  outmesh.append(mesh[:2]+[firstv,len(output[0])-firstv,firstt,len(outtri)-firstt])
 assert h[25]==0,'Custom IQM extensions need explicit relocation'
 blob=bytearray(124)
 def section(data):
  while len(blob)%4:blob.append(0)
  off=len(blob);blob.extend(data);return off
 # Preserve live metadata only, not obsolete vertex buffers from prior passes.
 for offset,count,stride in [(4,h[3],1),(14,h[13],48),(16,h[15],88),(18,h[17],20),(21,h[19]*h[20],2),(22,h[19],32),(24,h[23],1)]:
  old=h[offset];h[offset]=section(b[old:old+count*stride]) if count and old else 0
 h[5]=len(outmesh);h[6]=section(b''.join(struct.pack('<6I',*m) for m in outmesh));h[8]=len(output[0]);h[10]=len(outtri);h[11]=section(np.array(outtri,dtype='<u4').tobytes());h[12]=0;desc=[]
 for typ,flags,fmt,size in meta:desc.append((typ,flags,fmt,size,section(np.array(output[typ],dtype=FORMATS[fmt]).tobytes())))
 h[9]=section(b''.join(struct.pack('<5I',*a) for a in desc));h[1]=len(blob);blob[:124]=struct.pack('<16s27I',b'INTERQUAKEMODEL\0',*h);p=Path(path);old_links=p.stat().st_nlink;tmp=p.with_name(p.name+'.cleanup-stage');tmp.write_bytes(blob);os.replace(tmp,p)
 stats.update(output_triangles=len(outtri),output_vertices=len(output[0]));return dict(stats,vertices_moved=0,max_barycentric_reconstruction=max_reconstruction,old_link_count=old_links,method='visible-footprint subtraction; no offsets; UV/normal/tangent interpolation')
def clean_until_clear(path, template, max_passes=8):
 """Repeat after re-triangulation until the unchanged detector's test is clear.

 Plane buckets can change on newly split triangles; cap and fail rather than
 silently exporting a residual layer. Uses float64 like the reference script.
 """
 from fast_audit import audit
 passes=[]
 for _ in range(max_passes):
  passes.append(cleanup_iqm(path,template))
  _,_,arrays,_,_,triangles=read(path)
  result=audit(arrays[0],triangles)
  pairs=result.pop('pair_indices');points=arrays[0].astype(float)[triangles]
  normals=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0]);normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-30)
  result['exact_opposite_coincident']=int(sum(normals[i]@normals[j]<-.999999 and max(abs((points[j]-points[i,0])@normals[i]).max(),abs((points[i]-points[j,0])@normals[j]).max())<=1e-4 for i,j in pairs))
  if result['same']==0 and result['exact_opposite_coincident']==0:
   return dict(passes=passes,audit=result,output_vertices=passes[-1]['output_vertices'],output_triangles=passes[-1]['output_triangles'])
 raise RuntimeError(f"Cleanup did not converge: {path}: {result}")

if __name__=='__main__':
 import resource
 resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
 templates={t['id']:t for t in json.loads(Path(sys.argv[2]).read_text())['templates']}
 tid=Path(sys.argv[1]).name.split('_seed')[0]
 print(json.dumps(clean_until_clear(sys.argv[1],templates[tid]),indent=2))
