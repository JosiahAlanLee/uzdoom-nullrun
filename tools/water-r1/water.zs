class NRWaterDisturbance : Actor {
 double Strength;
 Default { +NOINTERACTION +NOGRAVITY Radius 1;Height 1; }
 override void PostBeginPlay(){Super.PostBeginPlay();Strength=1.;}
 States { Spawn:TNT1 A -1;Stop; }
}
class NRWaterDirector : EventHandler {
 bool Initialized,WasWater;double Amount;Vector3 Center,Drift,Advection;
 static void Param(Name key,double value){let c=CVar.GetCVar(key);if(c)c.SetFloat(value);}
 static double Approach(double a,double b,double step){return a+clamp(b-a,-step,step);}
 override void WorldLoaded(WorldEvent e){Initialized=false;Amount=0;Param('nr_water_effect_strength',0);}
 override void WorldTick(){
  bool active=CVar.GetCVar('nr_water').GetBool();
  if(!Initialized||active!=WasWater){ApplyVolumes(active);WasWater=active;Initialized=true;}
  let p=players[0].camera;Vector3 targetDrift=(.480,-.320,-.256);if(p){int kind=KindAt(p.CurSector.Index());if(kind==1)targetDrift=(0,2.720,-.160);if(kind==2)targetDrift=(-.704,.896,.384);}
  Drift.X=Approach(Drift.X,targetDrift.X,.05);Drift.Y=Approach(Drift.Y,targetDrift.Y,.05);Drift.Z=Approach(Drift.Z,targetDrift.Z,.05);
  Advection+=Drift/35.;
  Param('nr_water_advection_x',Advection.X);Param('nr_water_advection_y',Advection.Y);Param('nr_water_advection_z',Advection.Z);
  double target=0;let it=ThinkerIterator.Create('NRWaterDisturbance');let a=NRWaterDisturbance(it.Next());
  if(a&&active&&CVar.GetCVar('nr_water_bigthing').GetBool()){
   target=clamp(a.Strength,0.,1.);if(Amount==0)Center=a.Pos;else{Center.X=Approach(Center.X,a.Pos.X,1.);Center.Y=Approach(Center.Y,a.Pos.Y,1.);Center.Z=Approach(Center.Z,a.Pos.Z,1.);}
  }
  Amount=Approach(Amount,target,1./70.);Param('nr_water_effect_x',Center.X);Param('nr_water_effect_y',Center.Y);Param('nr_water_effect_z',Center.Z);Param('nr_water_effect_strength',Amount);
 }
 static clearscope int KindAt(int sectorindex){/*ROOM_LOOKUP*/return -1;}
 void ApplyVolumes(bool active){/*VOLUME_SWITCH*/}
}
