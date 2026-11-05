# CPU mesh/animation export only; no render or bake, no source writes.
import bpy,json,sys,math
from pathlib import Path
from mathutils import Matrix
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/magmace-lit-r1')
for kind,src in [('mace','magmace-grip-r2/magmace.blend'),('model74','transit-r2/transit.blend')]:
 bpy.ops.wm.open_mainfile(filepath='/home/echevarian/dev/shared/claude/argon-web-pack-magmace-20261105/builds/'+src)
 arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE');scene=bpy.context.scene
 if arm.animation_data:arm.animation_data.action=None;arm.animation_data.use_nla=False
 arm.data.pose_position='REST';bpy.context.view_layer.update();bones=list(arm.data.bones);ids={b.name:i+1 for i,b in enumerate(bones)}
 def trs(m):
  t,q,s=m.decompose();return list(t)+[q.x,q.y,q.z,q.w]+list(s)
 joints=[dict(name=arm.name,parent=-1,trs=trs(arm.matrix_world))]+[dict(name=b.name,parent=ids[b.parent.name] if b.parent else 0,trs=trs(b.parent.matrix_local.inverted()@b.matrix_local if b.parent else b.matrix_local)) for b in bones]
 vertices=[];triangles=[]
 for ob in scene.objects:
  if ob.type!='MESH':continue
  me=ob.data;me.calc_loop_triangles();mw=ob.matrix_world.copy();nm=mw.to_3x3().inverted().transposed();uv=me.uv_layers.active
  for tri in me.loop_triangles:
   idx=[]
   for li in tri.loops:
    vi=me.loops[li].vertex_index;v=me.vertices[vi];p=mw@v.co;n=(nm@me.loops[li].normal).normalized();w=[[ids[ob.vertex_groups[g.group].name],g.weight] for g in v.groups if ob.vertex_groups[g.group].name in ids and g.weight>0]
    if not w:w=[[ids.get(ob.parent_bone,0),1.]]
    idx.append(len(vertices));vertices.append(dict(position=list(p),normal=list(n),uv=list(uv.data[li].uv) if uv else [0,0],weights=w,material=kind))
   triangles.append(idx)
 sockets={ob.name:list(ob.matrix_world.translation) for ob in scene.objects if ob.name.startswith('Att_')};frames=[];animations=[]
 arm.data.pose_position='POSE'
 for act in bpy.data.actions:
  if act.name.startswith(('Camera','Light')):continue
  arm.animation_data.action=act
  if hasattr(act,'slots') and act.slots:arm.animation_data.action_slot=act.slots[0]
  first=len(frames);lo,hi=map(int,act.frame_range)
  for f in range(lo,hi+1):
   scene.frame_set(f);frames.append([trs(arm.matrix_world)]+[trs(arm.pose.bones[b.parent.name].matrix.inverted()@arm.pose.bones[b.name].matrix if b.parent else arm.pose.bones[b.name].matrix) for b in bones])
  animations.append(dict(name=act.name,first_frame=first,num_frames=len(frames)-first,fps=scene.render.fps,loop=act.name in ['HOLD','IDLE']))
 out=dict(vertices=vertices,triangles=triangles,joints=joints,frames=frames,animations=animations,sockets=sockets,source=src)
 (O/(kind+'-raw.json')).write_text(json.dumps(out));print(kind,len(vertices),len(triangles),'sockets',sockets,'animations',animations,flush=True)
