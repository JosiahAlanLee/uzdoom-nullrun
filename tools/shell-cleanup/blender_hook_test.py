"""Tiny export-only Blender integration fixture; no render or bake."""
import bpy,sys,os,json
from pathlib import Path
O=Path(os.environ['ZF_OUTPUT']);sys.path.insert(0,str(O/'builder'))
import build_room_shells as builder
mesh=bpy.data.meshes.new('overlap-fixture')
# Two same-facing identical sheets and a smaller partly-overlapping detail.
mesh.from_pydata([(0,0,1),(2,0,1),(0,2,1),(0,0,1),(2,0,1),(0,2,1),(.5,.2,1),(1.5,.2,1),(.5,1.2,1)],[],[(0,1,2),(3,4,5),(6,7,8)])
mesh.materials.append(bpy.data.materials.new('fixture'));obj=bpy.data.objects.new('fixture',mesh);bpy.context.collection.objects.link(obj)
p=O/'builder-test/SLICE_TIDAL_HUB_seed101.iqm';p.parent.mkdir(exist_ok=True)
result=builder.export_iqm_v2(obj,str(p))
assert result['cleanup']['audit']['same']==0
assert result['cleanup']['passes'][0]['fully_hidden_triangles']>=1
(O/'BUILDER-TEST.json').write_text(json.dumps(result,indent=2));print('EXPORT_HOOK_PASS',result)
