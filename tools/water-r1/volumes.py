"""Append non-solid liquid controls; preserve every existing collision element.

Called after each seed build and its music postbuild. Shell DECAY.Tide_Line_Z
is the explicit provisional surface-height source: exports have no water anchor.
"""
from pathlib import Path
import json,zipfile,struct,io,os,copy
import udmf_io
KINDS=['SLICE_SUMP','SETP_WEIR_WALK','SETP_TIDAL_LIGHTWELL']
def wad(text):
 blobs=[('MAP01',b''),('TEXTMAP',text.encode()),('ENDMAP',b'')];offset=12;data=b'';directory=b''
 for n,b in blobs:directory+=struct.pack('<II8s',offset,len(b),n.encode());data+=b;offset+=len(b)
 return struct.pack('<4sII',b'PWAD',3,offset)+data+directory
def textmap(data):
 n,off=struct.unpack_from('<II',data,4)
 for i in range(n):
  start,size,name=struct.unpack_from('<II8s',data,off+i*16)
  if name.rstrip(b'\0')==b'TEXTMAP':return udmf_io.parse_text(data[start:start+size].decode())
 raise ValueError('No TEXTMAP')
def atomic(p,b):
 p=Path(p);links=p.stat().st_nlink if p.exists() else 0;q=p.with_name(p.name+'.water-stage');q.write_bytes(b if isinstance(b,bytes) else b.encode());os.replace(q,p)
def emit(target,assets=None):
 target=Path(target);root=target.parent;trial=Path(os.environ.get('NR_TRIAL_ROOT',str(root)));assets=Path(assets or trial/'shell-assets/exports');metadata=json.loads((root/'generated-metadata.json').read_text());rows=[];proof=[]
 with zipfile.ZipFile(target) as z:entries={n:z.read(n) for n in z.namelist()}
 if 'water-facility-state.json' in entries:raise ValueError('Water already emitted; rebuild from the original generated package')
 for mapnum,meta in metadata.items():
  name=f'maps/MAP{mapnum}.wad';mp=textmap(entries[name]);before=copy.deepcopy(mp);existing=len(mp['sectors'])
  for r in meta['layout']['rooms']:
   k=r['template_id']
   if k not in KINDS:continue
   rid=r['room_id'];variant=101 if (meta['seed']+rid)%2==0 else 202;p=assets/f'{k}_seed{variant}_node_inputs.json';node=json.loads(p.read_text());depth=round(node['node_groups']['DECAY']['Tide_Line_Z']*32,3);bottom=r['floor_z'];top=min(bottom+depth,r['ceil_z']-32);tag=41000+rid
   sectors=next(x['sector_ids'] for x in meta['sidecar']['rooms'] if x['room_id']==rid);targets=sorted({mp['sectors'][i].get('id',0) for i in sectors});assert 0 not in targets
   for target_tag in targets:
    sid=len(mp['sectors']);mp['sectors'].append(dict(heightfloor=bottom,heightceiling=top,texturefloor='FWATER1',textureceiling='FWATER1',lightlevel=128,id=tag))
    # Isolated control box well outside all generated rooms. No playable lines,
    # sectors, textures, slopes, flags, things, doors or routes are edited.
    x=28000+rid*32;y=28000+(int(mapnum)-61)*128;vi=len(mp['vertices']);sd=len(mp['sidedefs']);li=len(mp['linedefs'])
    for dx,dy in [(0,0),(0,8),(8,8),(8,0)]:mp['vertices'].append(dict(x=x+dx,y=y+dy))
    for j in range(4):
     mp['sidedefs'].append(dict(sector=sid,texturemiddle='STARTAN3'));line=dict(v1=vi+j,v2=vi+(j+1)%4,sidefront=sd+j,blocking=True)
     if j==0:line.update(special=160,arg0=target_tag,arg1=2,arg2=2049,arg3=0,arg4=0)
     mp['linedefs'].append(line)
   rows.append(dict(map=int(mapnum),seed=meta['seed'],room=rid,kind=k,bottom=bottom,top=top,depth=top-bottom,control_tag=tag,sectors=sectors,origin=r['origin'],center=r['center'],polygon=r['polygon'],rotation=r['rotation'],source=str(p),source_field='node_groups.DECAY.Tide_Line_Z',note='provisional tide line, not a dedicated water-depth anchor'))
  for key in ['vertices','linedefs','sidedefs','sectors','things']:assert mp[key][:len(before[key])]==before[key]
  proof.append(dict(map=int(mapnum),existing_collision_elements_unchanged=True,non_solid_controls=len(mp['sectors'])-existing));entries[name]=wad(udmf_io.write_text(mp))
 state=dict(schema='nullrun-facility-state/water-r1',water_rooms=rows,collision_proof=proof,warning='tide-line proxy; swimming changes movement physics while solid collision and routes are preserved');entries['water-facility-state.json']=json.dumps(state,indent=2).encode()
 q=target.with_name(target.name+'.water-stage');links=target.stat().st_nlink
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in entries.items():z.writestr(n,b)
 os.replace(q,target);atomic(root/'facility-state.json',json.dumps(state,indent=2));print('Water rooms',[(m['seed'],sum(r['seed']==m['seed'] for r in rows)) for m in metadata.values()])
 if root==trial:atomic(root.parent/'VOLUME-PROOF.json',json.dumps(state,indent=2))
 if (trial/'levelgen/water_runtime.py').exists():
  import water_runtime;water_runtime.emit(root)
 return rows
if __name__=='__main__':
 import sys
 emit(sys.argv[1])
