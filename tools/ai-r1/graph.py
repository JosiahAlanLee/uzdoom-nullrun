from pathlib import Path
import json
def generate(meta):
 s='''// Generated from the shipped room/door sidecar; no inferred trim-sector hops.
 class NRAIGraph play {
  static void Room(NRSoundPool p,int id,double x,double y,double z,double ceiling){let n=new('NRRoomNode');n.RoomId=id;n.Center=(x,y,z);n.FloorZ=z;n.CeilZ=ceiling;n.MinX=1e9;n.MinY=1e9;n.MaxX=-1e9;n.MaxY=-1e9;p.Rooms.Push(n);}
  static void Sec(NRSoundPool p,int room,int sec){if(sec<0||sec>=level.Sectors.Size())return;let n=p.Rooms[room];n.SectorIds.Push(sec);let s=level.Sectors[sec];for(int k=0;k<s.Lines.Size();k++){Vector2 v=s.Lines[k].v1.p;n.MinX=min(n.MinX,v.X);n.MaxX=max(n.MaxX,v.X);n.MinY=min(n.MinY,v.Y);n.MaxY=max(n.MaxY,v.Y);}}
  static void Door(NRSoundPool p,int u,int v,double x,double y,double z,int lineidx){let d=new('NRRoomPortal');d.RoomBoundary=true;d.EdgeId=p.Portals.Size();d.RoomU=u;d.RoomV=v;d.Pos=(x,y,z);Vector2 a=p.Rooms[v].Center.XY-p.Rooms[u].Center.XY;d.NormalUV=a.Length()>.1?a.Unit():(1,0);if(lineidx>=0&&lineidx<level.Lines.Size()){d.PortalLine=level.Lines[lineidx];d.NormalUV=(d.PortalLine.delta.Y,-d.PortalLine.delta.X).Unit();if((p.Rooms[v].Center.XY-d.Pos.XY) dot d.NormalUV<0)d.NormalUV=-d.NormalUV;}p.Portals.Push(d);p.Rooms[u].PortalIds.Push(d.EdgeId);p.Rooms[v].PortalIds.Push(d.EdgeId);p.Rooms[u].NeighborRooms.Push(v);p.Rooms[v].NeighborRooms.Push(u);}
  static bool Load(NRSoundPool p){
 '''
 for mp,m in meta.items():
  side=m['sidecar'];s+=f' if(level.levelnum=={mp}){{\n'
  for r in side['rooms']:
   x,y=r['center'];i=r['room_id'];s+=f'Room(p,{i},{x},{y},{r["floor_z"]},{r["ceil_z"]});\n'
   for sec in r['sector_ids']:s+=f'Sec(p,{i},{sec});\n'
  for d in side['doors']:
   x,y=d['door_pos'];s+=f'Door(p,{d["u"]},{d["v"]},{x},{y},{d["door_z"]},{d["lines"][0]["line"]});\n'
  s+='return true;}\n'
 s+=''' if(level.levelnum==46){for(int r=0;r<4;r++)Room(p,r,r*448+224,0,0,144);for(int k=0;k<level.Sectors.Size();k++){Vector2 c=level.Sectors[k].centerspot;Sec(p,clamp(int(c.X/448),0,3),k);}for(int r=0;r<3;r++){Door(p,r,r+1,(r+1)*448,0,0,-1);let it=SectorTagIterator.Create(4601+r);int k=it.Next();if(k>=0)p.Portals[r].DoorSector=level.Sectors[k];}return true;}return false;}}
 '''
 return s

if __name__=="__main__":
 P=Path(__file__).parent/"src";R=Path("/home/echevarian/dev/shared/codex/nullrun-combined-20261104");meta=json.loads((R/"demo-v1-7-rc3/trial/generated-metadata.json").read_text());(P/"ai-graph.zs").write_text(generate(meta))
