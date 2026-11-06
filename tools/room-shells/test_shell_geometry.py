"""Large-triangle regression and exact origin containment negative controls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from shell_geometry import triangle_box,intersect,area,prism,Polygon
from room_shells import inside
tri=np.array([[-4.,-1,0],[4.,-1,0],[0.,6,0]])
center=np.array([-1.,.2,0]);half=np.array([.1,.1,.1])
samples=np.concatenate([tri,tri.mean(0)[None,:],(tri+np.roll(tri,1,axis=0))/2])
assert not np.any(np.all(abs(samples-center)<=half,axis=1))
assert triangle_box(tri,center,half),'Large triangle must intersect despite all samples missing'
assert not triangle_box(tri,center+[20,0,0],half)
assert area(intersect(list(tri),prism(Polygon([[-1.1,.1],[-.9,.1],[-.9,.3],[-1.1,.3]]),-.1,.1)))>.03
polygon=[[-160,-64],[160,-64],[160,64],[-32,64],[-32,224],[-160,224]]
assert not inside([[64,-96]],polygon)[0],'Old hard-coded dogleg origin is outside'
assert inside([[64,-32]],polygon)[0]
assert not inside([[0,100]],polygon)[0],'Concavity must exclude the empty footprint corner'
print('PASS: large triangle/box missed by samples; separated box; exact clipped area; concave origin controls')

from room_screens import choose_modes
partners={tuple(sorted((2,n))) for n in range(3,8)}
m,n=choose_modes(2,3,partners)
assert tuple(sorted((m,n))) not in partners and m!=n
all_pairs={(m,n) for m in range(2,8) for n in range(m+1,8)}
assert len(all_pairs)==15
try:choose_modes(2,3,all_pairs)
except ValueError:pass
else:raise AssertionError('The fifteen-pair guard must remain enforced')
print('PASS: exhausted single-mode partners use another pair; all fifteen unordered families are searched')

ordered={(m,n) for m,n in all_pairs}
m,n=choose_modes(2,3,all_pairs,ordered)
assert (m,n) not in ordered and 2<=m<=7 and 2<=n<=7 and m!=n
all_ordered={(m,n) for m in range(2,8) for n in range(2,8) if m!=n}
assert len(all_ordered)==30
try:choose_modes(2,3,all_pairs,all_ordered)
except ValueError:pass
else:raise AssertionError('The finite thirty-mode guard must remain enforced')
print('PASS: overflow uses remaining legal ordered modes; finite thirty-mode guard enforced')
