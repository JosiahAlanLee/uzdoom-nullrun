import struct,numpy as np
from pathlib import Path

def matrix(t):
 x,y,z,w=t[3:7];d=2/max(1e-30,x*x+y*y+z*z+w*w);m=np.eye(4);m[:3,:3]=[[1-d*(y*y+z*z),d*(x*y-z*w),d*(x*z+y*w)],[d*(x*y+z*w),1-d*(x*x+z*z),d*(y*z-x*w)],[d*(x*z-y*w),d*(y*z+x*w),1-d*(x*x+y*y)]];m[:3,:3]=m[:3,:3]@np.diag(t[7:]);m[:3,3]=t[:3];return m

def load(p):
 b=Path(p).read_bytes();h=struct.unpack_from('<16s27I',b)[1:];txt=b[h[4]:h[4]+h[3]];name=lambda n:txt[n:].split(b'\0')[0].decode();j=[]
 for i in range(h[13]):
  a=struct.unpack_from('<Ii10f',b,h[14]+i*48);j.append(dict(name=name(a[0]),parent=a[1],trs=list(a[2:])))
 poses=[struct.unpack_from('<iI20f',b,h[16]+i*88) for i in range(h[15])];frames=[];k=h[21]
 for f in range(h[19]):
  frame=[]
  for q in poses:
   v=list(q[2:12])
   for c in range(10):
    if q[1]&(1<<c):v[c]+=struct.unpack_from('<H',b,k)[0]*q[12+c];k+=2
   frame.append(v)
  frames.append(frame)
 anims=[]
 for i in range(h[17]):
  a=struct.unpack_from('<3IfI',b,h[18]+20*i);anims.append(dict(name=name(a[0]),first_frame=a[1],num_frames=a[2],fps=a[3],loop=bool(a[4]&1)))
 arrays={}
 for i in range(h[7]):
  typ,flags,fmt,size,off=struct.unpack_from('<5I',b,h[9]+i*20);dt={1:'u1',7:'<f4',4:'<i4',5:'<u4'}[fmt];arrays[typ]=np.frombuffer(b,dtype=dt,count=h[8]*size,offset=off).reshape(h[8],size).copy()
 verts=[]
 for i in range(h[8]):
  weights=[[int(x),float(w)/255] for x,w in zip(arrays.get(4,np.zeros((h[8],4)))[i],arrays.get(5,np.tile([255,0,0,0],(h[8],1)))[i]) if w]
  verts.append(dict(position=arrays[0][i].tolist(),normal=arrays[2][i].tolist(),uv=(arrays[1][i]*[1,-1]+[0,1]).tolist(),weights=weights))
 tris=np.frombuffer(b,dtype='<u4',count=h[10]*3,offset=h[11]).reshape(-1,3).tolist();meshes=[]
 for i in range(h[5]):
  a=struct.unpack_from('<6I',b,h[6]+i*24);meshes.append(dict(name=name(a[0]),material=name(a[1]),first_vertex=a[2],num_vertices=a[3],first_triangle=a[4],num_triangles=a[5]))
 return dict(vertices=verts,triangles=tris,joints=j,frames=frames,animations=anims,meshes=meshes)

def globals_(a,frame=None):
 out=[]
 for i,j in enumerate(a['joints']):
  m=matrix(j['trs'] if frame is None else a['frames'][frame][i]);out.append(m if j['parent']<0 else out[j['parent']]@m)
 return np.array(out)
