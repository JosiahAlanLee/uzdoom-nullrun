"""Cycles per-room/per-family material bake. Source UVMap remains shader input;
new nonoverlapping BakeUV is destination. No lighting baked into albedo."""
import bpy,bmesh,sys,os,json,time,collections
def play_gate():
 if "NR_GPU_LOCK_FD" not in os.environ:
  while Path("/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS").exists():time.sleep(60)
  return
 import fcntl
 fd=int(os.environ["NR_GPU_LOCK_FD"])
 while Path("/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS").exists():
  fcntl.flock(fd,fcntl.LOCK_UN);time.sleep(60);fcntl.flock(fd,fcntl.LOCK_EX)
from pathlib import Path
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P));import build_room_shells as src
bpy.ops.wm.open_mainfile(filepath=str(P/'repaired.blend'))
for im in bpy.data.images:
 if im.source=='FILE':im.filepath=str(P/'textures'/Path(im.filepath).name);im.reload()
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=16;scene.render.bake.margin=8;scene.render.bake.use_selected_to_active=False
if os.environ.get('NR_CPU_BAKE')=='1':scene.cycles.device='CPU'
else:
 prefs=bpy.context.preferences.addons['cycles'].preferences
 for device in ['METAL','OPTIX','CUDA']:
  try:
   prefs.compute_device_type=device;prefs.get_devices()
   if any(d.type==device for d in prefs.devices):
    for d in prefs.devices:d.use=d.type==device
    scene.cycles.device='GPU';break
  except Exception:pass
 else:scene.cycles.device='CPU'
short={t:t.removeprefix('SLICE_').removeprefix('SETP_').removeprefix('CORR_').lower() for t in ['SLICE_TIDAL_HUB', 'SLICE_INTAKE', 'SLICE_GALLERY', 'SLICE_UPPER_PIPE', 'SLICE_PUMP', 'SLICE_SUMP', 'SLICE_OPTIONAL_WARD', 'SETP_V07_VALVE_HALL', 'SETP_TIDAL_LIGHTWELL', 'SETP_WEIR_WALK', 'CORR_DOGLEG_DUCT', 'STAIR_SPIRAL_WELL']}
targets=json.loads((P/'targets.json').read_text());out=P/'baked';out.mkdir(exist_ok=True)
report=[]
for tid,seed in targets:
 play_gate()
 start=time.time();id=f'{tid}_seed{seed}';source=bpy.data.objects['Shell_'+id];obj=src.create_evaluated_static_mesh_object(source,'BakeSource');mesh=obj.data
 # Keep source evaluated attributes, UVs and procedural graphs, not GLB approximations.
 groups=collections.defaultdict(list)
 for face in mesh.polygons:
  material=mesh.materials[face.material_index] if face.material_index<len(mesh.materials) else None
  if material and 'HydraPy' in material.name:continue # separate live screen actor owns this display
  groups['kit'].append(face.index)
 objects=[];record={'id':id,'device':scene.cycles.device,'samples':16,'resolution':2048,'families':{},'albedo_mode':'unlit Base Color graph / EMIT','source_faces':len(mesh.polygons),'source_material_families':[m.name for m in mesh.materials if m and 'Mat_Shell_' in m.name]}
 for family,faces in groups.items():
  stem=short[tid]+str(seed)+'_'+family
  part=bpy.data.objects.new(stem,mesh.copy());scene.collection.objects.link(part)
  bm=bmesh.new();bm.from_mesh(part.data);bm.faces.ensure_lookup_table();keep=set(faces);bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.index not in keep],context='FACES');bm.to_mesh(part.data);bm.free()
  bpy.ops.object.select_all(action='DESELECT');part.select_set(True);bpy.context.view_layer.objects.active=part
  uv=part.data.uv_layers.new(name='BakeUV');part.data.uv_layers.active=uv;uv.active_render=True
  bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(angle_limit=1.15192,island_margin=.005,area_weight=.5);bpy.ops.object.mode_set(mode='OBJECT')
  # The source normal map must retain its original tangent basis while baking.
  mats=[]
  for m in part.data.materials:
   if m:
    m=m.copy()
    for n in list(m.node_tree.nodes):
     if n.type=='NORMAL_MAP':n.uv_map='UVMap'
     if n.type=='ATTRIBUTE' and n.attribute_name=='UVMap':
      uvnode=m.node_tree.nodes.new('ShaderNodeUVMap');uvnode.uv_map='UVMap'
      for connection in list(n.outputs['Vector'].links):m.node_tree.links.new(uvnode.outputs['UV'],connection.to_socket)
   mats.append(m)
  for slot,material in enumerate(mats):part.data.materials[slot]=material
  for other in scene.objects:
   if other.type=='MESH':other.hide_render=other!=part
  files={}
  for kind in (['albedo'] if os.environ.get('NR_ALBEDO_ONLY') else ['albedo','normal','roughness','ao','metallic']):
   play_gate()
   image=bpy.data.images.new(stem+'_'+kind,2048,2048,alpha=False);image.colorspace_settings.name='sRGB' if kind=='albedo' else 'Non-Color'
   replacements=[]
   for m in set(x for x in part.data.materials if x):
    nt=m.node_tree;node=nt.nodes.new('ShaderNodeTexImage');node.image=image;nt.nodes.active=node
    if kind in ['albedo','metallic']:
     bs=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None);output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL');old=output.inputs['Surface'].links[0].from_socket
     emit=nt.nodes.new('ShaderNodeEmission')
     channel=bs.inputs['Base Color' if kind=='albedo' else 'Metallic'] if bs else None
     if channel and channel.is_linked:nt.links.new(channel.links[0].from_socket,emit.inputs['Color'])
     elif channel:
      value=channel.default_value;emit.inputs['Color'].default_value=value if kind=='albedo' else (*([value]*3),1)
     nt.links.new(emit.outputs[0],output.inputs['Surface']);replacements.append((nt,output,old,emit))
   kwargs={'type':{'albedo':'EMIT','normal':'NORMAL','roughness':'ROUGHNESS','ao':'AO','metallic':'EMIT'}[kind]}
   # Emit the base-color graph; diffuse contribution is zero on fully metallic surfaces.
   bpy.ops.object.bake(**kwargs)
   image.filepath_raw=str(out/(stem+'_'+kind+'.png'));image.file_format='PNG';image.save();files[kind]=Path(image.filepath_raw).name
   for nt,output,old,emit in replacements:nt.links.new(old,output.inputs['Surface']);nt.nodes.remove(emit)
   # Remove target images from materials before the next bake.
   for m in set(x for x in part.data.materials if x):
    for n in list(m.node_tree.nodes):
     if n.type=='TEX_IMAGE' and n.image==image:m.node_tree.nodes.remove(n)
   bpy.data.images.remove(image)
  # One engine surface per family, using its nonoverlapping baked UVs.
  material=bpy.data.materials.new(stem+'_albedo.png');part.data.materials.clear();part.data.materials.append(material)
  for f in part.data.polygons:f.material_index=0
  part.data.uv_layers.active=part.data.uv_layers['BakeUV'];part.data.uv_layers['BakeUV'].active_render=True
  record['families'][family]={'faces':len(part.data.polygons),'files':files};objects.append(part)
  print('BAKED',id,family,flush=True)
 bpy.ops.object.select_all(action='DESELECT')
 for p in objects:p.select_set(True)
 bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join();combined=objects[0];combined.data.uv_layers.active=combined.data.uv_layers['BakeUV']
 src.export_iqm_v2(combined,str(out/(id+'.iqm')))
 record['seconds']=time.time()-start;report.append(record);(out/'bake-report.json').write_text(json.dumps(report,indent=2));print('ROOM_DONE',id,record['seconds'],flush=True)
 bpy.data.objects.remove(combined,do_unlink=True);bpy.data.objects.remove(obj,do_unlink=True)
