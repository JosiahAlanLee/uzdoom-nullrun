"""Map-unit anatomy and one HUD camera; +Y forward,+Z up,+X right."""
import numpy as np
from scipy.spatial.transform import Rotation
U=10.6;F=8.6;HS=6.1/3.439999911717116;FS=8.6/3.24000000953675
PALM=np.array([0.,.39,0.])*HS
CENTRE=np.array([0.,1.42,-.52])*HS
S={s:np.array([(-6.4 if s=='L' else 6.4),-2.5,-7.]) for s in ['L','R']}
FOV=70.;OFFSET=np.array([1.5,10.,6.4])
def unit(x):return np.array(x)/max(np.linalg.norm(x),1e-12)
def r(axis,deg):return Rotation.from_euler(axis,deg,degrees=True).as_matrix()
def rigid(R,p):
 m=np.eye(4);m[:3,:3]=R;m[:3,3]=p;return m
def basis(x,y):
 x=unit(x);y=unit(np.array(y)-x*(x@np.array(y)));return np.column_stack([x,y,np.cross(x,y)])
def project(p,fov=FOV,offset=OFFSET):
 p=np.asarray(p)+offset;return np.column_stack([.5+p[:,0]/p[:,1]*.75/(2*np.tan(np.radians(fov/2))),.5-p[:,2]/p[:,1]*.75/(2*np.tan(np.radians(fov/2)))*16/9])
def shoulder(side,offset):return S[side]+np.array(offset)
def solve(side,target,WR,pole,offset=(0,0,0)):
 sh=shoulder(side,offset);W=np.array(target)-WR@(PALM+CENTRE);d=np.linalg.norm(W-sh);n=unit(W-sh);dc=np.clip(d,np.sqrt(U*U+F*F-2*U*F*np.cos(np.radians(30)))+.001,U+F-.001);W=sh+n*dc
 a=(U*U-F*F+dc*dc)/(2*dc);rr=np.sqrt(max(0,U*U-a*a));mid=sh+n*a
 base=np.array([(-.4 if side=='L' else .4),0,-1.]);pp=unit(base-n*(base@n));pp=Rotation.from_rotvec(n*np.radians(pole)).apply(pp);E=mid+rr*pp
 up=unit(E-sh);fw=unit(W-E);z=unit(fw-up*(up@fw));SR=np.column_stack([np.cross(up,z),up,z]);inside=180-np.degrees(np.arccos(np.clip(up@fw,-1,1)));FR=SR@r('x',180-inside)
 py,fx,dv=Rotation.from_matrix(FR.T@WR).as_euler('YXZ',degrees=True)
 return dict(shoulder=rigid(SR,sh),forearm=rigid(FR,E),wrist=rigid(WR,W),palm=rigid(WR,W+WR@PALM)),dict(inside=inside,flex=fx,deviation=dv,pronation=py,reach_margin=U+F-d,reach_error=abs(d-dc))
def grip_rotation(axis,roll):
 axis=unit(axis);hint=[0,1,0] if abs(axis[1])<.9 else [0,0,1]
 return basis(axis,hint)@r('x',roll)
