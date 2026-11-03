version "4.15.1"
class NRAntiShaftController : EventHandler {
 bool FogSetup;int FogStartAt;
 override void WorldTick() {
  if(level.levelnum!=46||level.time<3)return;
  let run=LoopRun(EventHandler.Find('LoopRun'));
  if(!run||run.Lamps.Size()<3)return;
  if(FogSetup&&FogStartAt==run.StartAt)return;
  FogSetup=true;FogStartAt=run.StartAt;
  if(run&&run.Lamps.Size()>=3){
   run.Lamps[1].SetOrigin((840,-160,100),false);
   run.Lamps[2].SetOrigin((1280,-140,100),false);
   let it=ThinkerIterator.Create('LoopLamp');Actor a;
   while(a=Actor(it.Next())){
    if(abs(a.Pos.X-704)<1)a.SetOrigin((840,-160,100),false);
    else if(abs(a.Pos.X-1152)<1)a.SetOrigin((1280,-140,100),false);
   }
  }
  // Plain sector fog remains on stock. Fork replaces its dense core with the
  // depth fog so native sector extinction does not double the new extinction.
  for(int r=1;r<=2;r++)for(int water=0;water<2;water++){
   double y=water?-160:-96;
   level.PointInSector((r*448+160,y)).SetFogDensity(0);
   level.PointInSector((r*448+96,y)).SetFogDensity(0);
   level.PointInSector((r*448+416,y)).SetFogDensity(0);
  }
 }
 override void RenderOverlay(RenderEvent e) {
  if(level.levelnum!=46){PPShader.SetEnabled("NRAntiShafts",false);return;}
  let p=players[consoleplayer].mo;if(!p)return;
  PPShader.SetUniform3f("NRAntiShafts","CameraPosition",(p.Pos.X,p.Pos.Y,p.Pos.Z+players[consoleplayer].viewheight));
  // Density is masked in world space, including when viewed from a doorway.
  PPShader.SetEnabled("NRAntiShafts",true);
  PPShader.SetUniform1f("NRAntiShafts","FogSigma",0.0022);
  PPShader.SetUniform1f("NRAntiShafts","FogKnee",1.8);
 }
}
