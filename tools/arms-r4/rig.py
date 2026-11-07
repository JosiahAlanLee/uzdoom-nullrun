"""One v3 skin, fixed shoulder anchors, rigid segments and bounded hinges.

Coordinates are HUD map units: +Y forward, +Z up, +X right. Elbow flexion is
180 minus the photographed inside angle. Forearm pronation is rigid rotation
about its own axis; it is not wrist bending or skin twist/stretch.
"""
import numpy as np
from scipy.spatial.transform import Rotation
SCALE=4.;F=12.9599981308;U=np.linalg.norm([-1,13,-7]);SHOULDERS={s:np.array([(-6 if s=='L' else 6),-2.,-8.]) for s in ['L','R']}
UP={s:np.array(v,float)/np.linalg.norm(v) for s,v in [('L',[4,14,-4.8]),('R',[10,10,-2.8])]}
BASE={}
for s in ['L','R']:
 v=np.array([.6,1,.45] if s=='L' else [-1,1,0.]);z=v-UP[s]*(v@UP[s]);z/=np.linalg.norm(z);BASE[s]=np.column_stack([np.cross(UP[s],z),UP[s],z])
CENTRE=np.array([0.,5.679993557507167,-2.0799943685108344]);PALM=np.array([0.,1.55999946594,0.])
def r(axis,deg):return Rotation.from_euler(axis,deg,degrees=True).as_matrix()
def rigid(R,p):
 m=np.eye(4);m[:3,:3]=R;m[:3,3]=p;return m
def arm(side,inside,prone=0,flex=0,deviation=0,centre=None,grasp_axis=0):
 shoulder=rigid(BASE[side],SHOULDERS[side]);e=SHOULDERS[side]+UP[side]*U;fore=BASE[side]@r('x',180-inside)@r('y',prone);w=e+fore[:,1]*F;wr=fore@r('x',flex)@r('z',deviation);palm=w+wr@PALM;grip=palm+wr@(CENTRE if centre is None else centre)
 return dict(shoulder=shoulder,forearm=rigid(fore,e),wrist=rigid(wr,w),palm=rigid(wr,palm),centre=grip,axis=wr[:,grasp_axis])
READY={'gun':dict(L=150.,R=80.),'mace':dict(L=120.,R=90.)}
