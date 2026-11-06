import bpy,json,sys,math
from pathlib import Path
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R));import build_room_shells as builder
bpy.ops.wm.open_mainfile(filepath=str(R/'room-shells.blend'))
for im in bpy.data.images:
 if im.source=='FILE':im.filepath=str(R/'textures'/Path(im.filepath).name)
regions=json.loads((R/'repair-regions.json').read_text())
for tid,cfg in regions.items():
 refs={}
 for kind in ['inside','band']:
  m=bpy.data.meshes.new('Inset_'+tid+'_'+kind);m.from_pydata(cfg[kind]['vertices'],[],cfg[kind]['faces']);ob=bpy.data.objects.new(m.name,m);bpy.context.scene.collection.objects.link(ob);ob.hide_render=True;ob.hide_set(True);refs[kind]=ob
 for seed in [101,202]:
  ob=bpy.data.objects['Shell_'+tid+'_seed'+str(seed)];ng=bpy.data.node_groups.new('08_R4_EXACT_INSET_'+tid+str(seed),'GeometryNodeTree');ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
  def node(typ):return ng.nodes.new(typ)
  def link(a,b):ng.links.new(a,b)
  def mathn(op,a,b):
   n=node('ShaderNodeMath');n.operation=op
   for i,v in enumerate([a,b]):
    if isinstance(v,(float,int)):n.inputs[i].default_value=v
    else:link(v,n.inputs[i])
   return n.outputs[0]
  inp=node('NodeGroupInput');out=node('NodeGroupOutput');pos=node('GeometryNodeInputPosition');sep=node('ShaderNodeSeparateXYZ');link(pos.outputs[0],sep.inputs[0]);flat=node('ShaderNodeCombineXYZ');link(sep.outputs['X'],flat.inputs['X']);link(sep.outputs['Y'],flat.inputs['Y']);near={}
  for kind in refs:
   info=node('GeometryNodeObjectInfo');info.inputs['Object'].default_value=refs[kind];info.transform_space='ORIGINAL';prox=node('GeometryNodeProximity');prox.target_element='FACES';link(info.outputs['Geometry'],prox.inputs['Target']);link(flat.outputs[0],prox.inputs['Source Position']);near[kind]=prox.outputs['Position']
  switch=node('GeometryNodeSwitch');switch.input_type='VECTOR';link(mathn('LESS_THAN',sep.outputs['Z'],2.45),switch.inputs['Switch']);link(near['inside'],switch.inputs['False']);link(near['band'],switch.inputs['True']);xy=node('ShaderNodeSeparateXYZ');link(switch.outputs[0],xy.inputs[0]);combine=node('ShaderNodeCombineXYZ');link(xy.outputs['X'],combine.inputs['X']);link(xy.outputs['Y'],combine.inputs['Y']);link(mathn('MINIMUM',mathn('MAXIMUM',sep.outputs['Z'],3/32),cfg['headroom']-3/32),combine.inputs['Z']);setpos=node('GeometryNodeSetPosition');link(inp.outputs['Geometry'],setpos.inputs['Geometry']);link(combine.outputs[0],setpos.inputs['Position']);tri=node('GeometryNodeTriangulate');link(setpos.outputs['Geometry'],tri.inputs['Mesh'])
  # Conservative complete-face envelope against full socket prisms. A subsequent
  # independent exact triangle clip audit must pass; vertex sampling is not a gate.
  corners=[]
  for j in range(3):
   co=node('GeometryNodeCornersOfFace');co.inputs['Sort Index'].default_value=j
   ix=node('GeometryNodeInputIndex');link(ix.outputs[0],co.inputs['Face Index']);vertex=node('GeometryNodeVertexOfCorner');link(co.outputs['Corner Index'],vertex.inputs['Corner Index']);field=node('GeometryNodeFieldAtIndex');field.data_type='FLOAT_VECTOR';field.domain='POINT';link(vertex.outputs['Vertex Index'],field.inputs['Index']);link(pos.outputs[0],field.inputs['Value']);corners.append(field.outputs['Value'])
  selection=0.
  for socket in cfg['sockets']:
   angle=math.radians(socket['normal_deg']);axes=[(math.cos(angle),math.sin(angle),0),(-math.sin(angle),math.cos(angle),0),(0,0,1)];p=socket['pos'];center=[p[0]/32,p[1]/32,0];ranges=[(-.55,.55),(-socket.get('width_u',128)/64-.03,socket.get('width_u',128)/64+.03),((socket.get('floor_z_u',cfg['floor'])-cfg['floor'])/32-.03,max(cfg['headroom'],4)+2.01)]
   hit=1.
   for axis,(low,high) in zip(axes,ranges):
    vals=[]
    for corner in corners:
     dot=node('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT';link(corner,dot.inputs[0]);dot.inputs[1].default_value=axis;vals.append(mathn('SUBTRACT',dot.outputs['Value'],sum(a*b for a,b in zip(axis,center))))
    mn=mathn('MINIMUM',vals[0],mathn('MINIMUM',vals[1],vals[2]));mx=mathn('MAXIMUM',vals[0],mathn('MAXIMUM',vals[1],vals[2]));hit=mathn('MULTIPLY',hit,mathn('MULTIPLY',mathn('GREATER_THAN',mx,low),mathn('LESS_THAN',mn,high)))
   selection=mathn('MAXIMUM',selection,hit)
  delete=node('GeometryNodeDeleteGeometry');delete.domain='FACE';delete.mode='ALL';link(tri.outputs['Mesh'],delete.inputs['Geometry']);link(selection,delete.inputs['Selection']);link(delete.outputs['Geometry'],out.inputs['Geometry']);mod=ob.modifiers.new('08_R4_INSET_AND_DOORS','NODES');mod.node_group=ng
  print('REPAIRED',tid,seed,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(R/'repaired.blend'))
