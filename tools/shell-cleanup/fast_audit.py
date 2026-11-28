"""Vectorized exact equivalent of the supplied sampled coplanar.py detector."""
import collections,numpy as np

def audit(P,tris,tol=.5):
 P=np.asarray(P,dtype=np.float64);tris=np.asarray(tris);A,B,C=P[tris[:,0]],P[tris[:,1]],P[tris[:,2]];N=np.cross(B-A,C-A);area=.5*np.linalg.norm(N,axis=1);ok=area>.05;N[ok]/=(2*area[ok])[:,None];sg=np.sign(N[np.arange(len(N)),abs(N).argmax(1)]);sg[sg==0]=1;Nc=N*sg[:,None];Dc=np.einsum('ij,ij->i',Nc,A);keys=collections.defaultdict(list)
 for i in np.where(ok)[0]:keys[(tuple(np.round(Nc[i]*50).astype(int)),int(np.floor(Dc[i]/tol)))].append(i)
 lo=np.minimum(np.minimum(A,B),C);hi=np.maximum(np.maximum(A,B),C);pairs=[];ov=0.;opp=0
 for key,ids in keys.items():
  cand=np.array(ids+keys.get((key[0],key[1]+1),[]))
  for x,i in enumerate(cand[:-1]):
   js=cand[x+1:];mask=(abs(Dc[i]-Dc[js])<=tol)&np.all(lo[i]<=hi[js]+.01,axis=1)&np.all(lo[js]<=hi[i]+.01,axis=1);js=js[mask]
   if not len(js):continue
   shared=(tris[i][None,:,None]==tris[js,None,:]).sum((1,2));js=js[shared<2]
   if not len(js):continue
   pts=np.stack([(A[js]+B[js]+C[js])/3,.6*A[js]+.2*B[js]+.2*C[js],.2*A[js]+.6*B[js]+.2*C[js],.2*A[js]+.2*B[js]+.6*C[js]],axis=1);pts-=Nc[i]*(np.einsum('ijk,k->ij',pts,Nc[i])-Dc[i])[:,:,None]
   v0=C[i]-A[i];v1=B[i]-A[i];v2=pts-A[i];d00=v0@v0;d01=v0@v1;d11=v1@v1;d02=v2@v0;d12=v2@v1;inv=1/(d00*d11-d01*d01+1e-12);u=(d11*d02-d01*d12)*inv;v=(d00*d12-d01*d02)*inv;hits=((u>.02)&(v>.02)&(u+v<.98)).sum(1)
   for j,h in zip(js[hits>0],hits[hits>0]):pairs.append((int(i),int(j)));ov+=min(area[i],area[j])*int(h)/4;opp+=int(N[i]@N[j]<0)
 return dict(pairs=len(pairs),same=len(pairs)-opp,opposite=opp,overlap_area=float(ov),surface_area=float(area[ok].sum()),pair_indices=pairs)
