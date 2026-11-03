version "4.14"
class UVPoint : Actor
{
 Default { +NOGRAVITY +NOINTERACTION Scale .25; }
 States { Spawn: UVPT A -1; Stop; }
}
class FlatUVProof : EventHandler
{
 void LogUV(Sector sec, int plane, Vector3 pos, string label)
 {
  let [ok,uv]=SimTexture.FlatUV(sec,plane,pos);
  let tex=sec.GetTexture(plane);
  Console.Printf("FLATUV %s %d %d %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f",
   label,plane,ok,pos.x,pos.y,uv.x,uv.y,sec.GetXScale(plane),sec.GetYScale(plane),sec.GetXOffset(plane),sec.GetYOffset(plane),sec.GetAngle(plane),Screen.GetTextureWidth(tex),Screen.GetTextureHeight(tex),pos.z);
 }
 override void WorldTick()
 {
  if(level.time!=5) return;
  let sec=level.Sectors[0];
  for(int p=0;p<2;p++)
  {
   double sx=sec.GetXScale(p),sy=sec.GetYScale(p),ox=sec.GetXOffset(p),oy=sec.GetYOffset(p),ang=sec.GetAngle(p);
   for(int i=0;i<3;i++) LogUV(sec,p,(64*i-80,32*i+16,p*128),"udmf");
   sec.SetAngle(p,0); sec.SetXScale(p,1); sec.SetYScale(p,1); sec.SetXOffset(p,0); sec.SetYOffset(p,0);
   LogUV(sec,p,(-31,83,p*128),"identity");
   sec.SetAngle(p,45); sec.SetXScale(p,-2); sec.SetYScale(p,.5); sec.SetXOffset(p,-35); sec.SetYOffset(p,19);
   LogUV(sec,p,(91,-53,p*128),"mirrored");
   sec.SetBase(p,13,17); LogUV(sec,p,(91,-53,p*128),"base"); sec.SetBase(p,0,0);
   sec.SetXScale(p,0); LogUV(sec,p,(91,-53,p*128),"zero-scale");
   sec.SetAngle(p,ang); sec.SetXScale(p,sx); sec.SetYScale(p,sy); sec.SetXOffset(p,ox); sec.SetYOffset(p,oy);
  }
  let [a,u]=SimTexture.FlatUV(null,0,(0,0,0));
  let [b,v]=SimTexture.FlatUV(sec,-1,(0,0,0));
  let [c,w]=SimTexture.FlatUV(sec,2,(0,0,0));
  Console.Printf("FLATUV_INVALID %d",!a&&!b&&!c&&u==(0,0)&&v==(0,0)&&w==(0,0));
 }
 override void NetworkProcess(ConsoleEvent e)
 {
  if(e.Name=="flatuv_view") { players[0].mo.Pitch=e.Args[0]==0?30:-30; return; }
  if(e.Name!="flatuv_seed") return;
  players[0].mo.A_StartSound("proof/sfx",CHAN_AUTO,CHANF_UI);

  let sec=level.Sectors[0];
  for(int p=0;p<2;p++) for(int i=0;i<3;i++)
  {
   Vector3 pos=(64*i-80,32*i+16,p*128);
   let [ok,uv]=SimTexture.FlatUV(sec,p,pos);
   if(e.Args[0]!=0) uv=(sec.GetXScale(p)*(pos.x+sec.GetXOffset(p))/Screen.GetTextureWidth(sec.GetTexture(p)),sec.GetYScale(p)*(-pos.y+sec.GetYOffset(p))/Screen.GetTextureHeight(sec.GetTexture(p)));
   bool seeded=ok && SimTexture.Seed(TexMan.GetName(sec.GetTexture(p)),uv.x,uv.y,.018,0,1);
   Actor.Spawn("UVPoint",(pos.x,pos.y,p==0?0:120));
   Console.Printf("FLATUV_SEED %d %d %d",p,i,seeded);
  }
 }
}
