import numpy as np
from scipy.spatial.transform import Rotation,Slerp

def unit(v):return v/max(1e-12,np.linalg.norm(v))
def trs(m):
 s=np.linalg.norm(m[:3,:3],axis=0);r=m[:3,:3]/np.maximum(s,1e-12);return [*m[:3,3],*(Rotation.from_matrix(r).as_quat() if min(s)>1e-9 else [0,0,0,1]),*s]
def normmat(m):
 m=m.copy();s=np.linalg.norm(m[:3,:3],axis=0)
 if min(s)>1e-9:m[:3,:3]/=s
 return m

def rigid(r,p):
 m=np.eye(4);m[:3,:3]=r;m[:3,3]=p;return m

def basis(y,x):
 y=unit(y);x=unit(x-y*np.dot(x,y));return np.column_stack([x,y,np.cross(x,y)])
def arm(s,w,py,px,old_e,U=30.,F=12.9599965858463):
 v=w-s;d=np.linalg.norm(v);n=unit(v);dc=np.clip(d,abs(U-F)+1e-6,U+F-1e-6);aa=(U*U-F*F+dc*dc)/(2*dc);rad=np.sqrt(max(0,U*U-aa*aa));c=s+aa*n
 opt=-py+n*np.dot(n,py)
 if np.linalg.norm(opt)<1e-7:opt=px-n*np.dot(px,n)
 opt=unit(opt);pole=old_e-c;pole=unit(pole-n*np.dot(pole,n))
 if np.linalg.norm(pole)<.1:pole=opt
 # Preserve the old pole whenever it obeys the wrist cone; otherwise rotate toward the nearest valid pole.
 def result(q):
  e=c+rad*q;axis=unit(w-e);angle=np.degrees(np.arccos(np.clip(axis@py,-1,1)));return e,axis,angle
 e,axis,angle=result(pole)
 if angle>52:
  theta=np.arctan2(np.dot(n,np.cross(pole,opt)),np.clip(np.dot(pole,opt),-1,1));lo,hi=0.,1.
  for _ in range(18):
   t=(lo+hi)/2;q=Rotation.from_rotvec(n*theta*t).apply(pole)
   if result(q)[2]>52:lo=t
   else:hi=t
  pole=Rotation.from_rotvec(n*theta*hi).apply(pole);e,axis,angle=result(pole)
 return e,basis(e-s,px),basis(axis,px),angle,d

def min_flex(s,w,py,U=30.,F=12.9599965858463):
 d=np.linalg.norm(w-s);n=unit(w-s);dc=np.clip(d,abs(U-F)+1e-7,U+F-1e-7);a=(U*U-F*F+dc*dc)/(2*dc);r=np.sqrt(max(0,U*U-a*a));pn=np.clip(py@n,-1,1);dot=((dc-a)*pn+r*np.sqrt(max(0,1-pn*pn)))/F
 return np.degrees(np.arccos(np.clip(dot,-1,1))),d
