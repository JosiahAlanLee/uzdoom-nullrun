from pathlib import Path
import os,sys,json,struct,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));import numpy as np
O=Path(sys.argv[1]);sys.path.insert(0,str(Path(__file__).resolve().parent));from iqm_tools import matrix,globals_
for kind in sys.argv[2:]:
 a=json.loads((O/(kind+'-combined.json')).read_text());v=[];tri=[];meshes=[]
 for material in a.get('materials',list(dict.fromkeys(q['material'] for q in a['vertices']))):
  group=[t for t in a['triangles'] if a['vertices'][t[0]]['material']==material]
  if not group:continue
  seen={};startv=len(v);startt=len(tri)
  for t in group:
   out=[]
   for vi in t:
    q=a['vertices'][vi];key=tuple(q['position']+q['normal']+q['uv']+sum(q['weights'],[]))
    if key not in seen:seen[key]=len(v);v.append(q)
    out.append(seen[key])
   tri.append(out)
  meshes.append([material,startv,len(v)-startv,startt,len(tri)-startt])
 j=a['joints'];f=np.array(a['frames'],float);text=bytearray(b'\0');names={}
 def name(s):
  if s not in names:names[s]=len(text);text.extend(s.encode()+b'\0')
  return names[s]
 for m in meshes:name(m[0]);name(a.get('material_paths',{}).get(m[0],m[0]+'.png'))
 for q in j:name(q['name'])
 for q in a['animations']:name(q['name'])
 blob=bytearray(124)
 def section(b):
  while len(blob)%4:blob.append(0)
  off=len(blob);blob.extend(b);return off
 ot=section(text);om=section(b''.join(struct.pack('<6I',names[m[0]],names[a.get('material_paths',{}).get(m[0],m[0]+'.png')],*m[1:]) for m in meshes));ott=section(np.array(tri,dtype='<u4').tobytes());oj=section(b''.join(struct.pack('<Ii10f',names[q['name']],q['parent'],*q['trs']) for q in j))
 for anim in a['animations']:
  for ff in range(anim['first_frame']+1,anim['first_frame']+anim['num_frames']):
   for bi in range(len(j)):
    if np.dot(f[ff,bi,3:7],f[ff-1,bi,3:7])<0:f[ff,bi,3:7]*=-1
 lo=f.min(0);hi=f.max(0);scale=(hi-lo)/65535;mask=scale>1e-9;scale[~mask]=0;op=section(b''.join(struct.pack('<iI20f',q['parent'],sum(1<<k for k in range(10) if mask[i,k]),*lo[i],*scale[i]) for i,q in enumerate(j)));oa=section(b''.join(struct.pack('<3IfI',names[q['name']],q['first_frame'],q['num_frames'],q['fps'],int(q['loop'])) for q in a['animations']));quant=np.rint((f-lo)/np.where(mask,scale,1));of=section(quant[:,mask].astype('<u2').tobytes())
 # Per-frame skinned bounds, streaming one pose at a time.
 bind=globals_(dict(joints=j));inv=np.linalg.inv(bind);points=np.array([q['position']+[1] for q in v]);groups={i:[] for i in range(len(j))}
 for vi,q in enumerate(v):
  for bi,w in q['weights']:groups[bi].append((vi,w))
 bb=[]
 for ff in f:
  gg=[]
  for bi,q in enumerate(j):
   m=matrix(ff[bi]);gg.append(m if q['parent']<0 else gg[q['parent']]@m)
  skin=np.array(gg)@inv;posed=np.zeros((len(v),3))
  for bi,pairs in groups.items():
   if pairs:
    ids=np.array([x[0] for x in pairs]);weights=np.array([x[1] for x in pairs]);posed[ids]+=(points[ids]@skin[bi].T)[:,:3]*weights[:,None]
  low=posed.min(0)-.05;high=posed.max(0)+.05;bb.append(struct.pack('<8f',*low,*high,float(np.linalg.norm(np.maximum(abs(low[:2]),abs(high[:2])))),float(np.linalg.norm(np.maximum(abs(low),abs(high))))))
 ob=section(b''.join(bb));arrays=[]
 for typ,size,vals in [(0,3,[q['position'] for q in v]),(1,2,[[q['uv'][0],1-q['uv'][1]] for q in v]),(2,3,[q['normal'] for q in v])]:arrays.append((typ,0,7,size,section(np.array(vals,dtype='<f4').tobytes())))
 ii=[];ww=[]
 for q in v:
  pairs=sorted(q['weights'],key=lambda x:-x[1])[:4];weights=[round(x[1]*255) for x in pairs];weights[0]+=255-sum(weights);ii.append(([int(x[0]) for x in pairs]+[0]*4)[:4]);ww.append((weights+[0]*4)[:4])
 for typ,vals in [(4,ii),(5,ww)]:arrays.append((typ,0,1,4,section(np.array(vals,dtype='u1').tobytes())))
 ov=section(b''.join(struct.pack('<5I',*q) for q in arrays));header=[2,len(blob),0,len(text),ot,len(meshes),om,len(arrays),len(v),ov,len(tri),ott,0,len(j),oj,len(j),op,len(a['animations']),oa,len(f),int(mask.sum()),of,ob,0,0,0,0];blob[:124]=struct.pack('<16s27I',b'INTERQUAKEMODEL\0',*header);p=O/(kind+'-grip.iqm');tmp=p.with_suffix('.stage');tmp.write_bytes(blob);os.replace(tmp,p);print(kind,len(v),len(tri),len(j),len(f),len(blob),flush=True)
