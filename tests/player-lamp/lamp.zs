// SPDX-License-Identifier: GPL-3.0-or-later
version "4.15.1"
// Standalone actor: the engine reserves slot 4 only for this class + camera master.
class NRPlayerLamp : SpotLight {
 Default { Args 32,23,14,128; DynamicLight.SpotInnerAngle 35; DynamicLight.SpotOuterAngle 105; +DYNAMICLIGHT.ATTENUATE }
}
class NRPlayerLampControl : EventHandler {
 NRPlayerLamp Lamp; Actor Holder; bool Ready;
 Vector3 P0,P1,P2,P3; double Y0,Y1,Y2,Y3,T0,T1,T2,T3,Radius0,Gain;
 static double GunDrop(Actor p) {
  let s=NRWeightState(p.FindInventory('NRWeightState'));
  return s?18.*clamp(s.Pain,0.,1.):0.;
 }
 static double Turn(double from,double to) {return ((to-from+180.)%360.+360.)%360.-180.;}
 override void WorldTick() {
  let p=players[consoleplayer].mo;if(!p||!p.player)return;
  if(Holder!=p){if(Lamp)Lamp.Destroy();Lamp=null;Holder=p;Ready=false;Gain=0;}
  if(!Lamp){Lamp=NRPlayerLamp(Actor.Spawn('NRPlayerLamp',p.Pos));if(!Lamp)return;Lamp.master=p;}
  let modecv=CVar.GetCVar('nr_lamp_mode');int mode=clamp(modecv.GetInt(),0,2);
  let rcv=CVar.GetCVar('nr_lamp_radius');double radius=clamp(rcv.GetFloat(),96.,320.);
  bool lit=mode>0&&p.Health>0&&(mode==2||p.player.ReadyWeapon is 'LoopTransit');
  // A 4-pole 0.75Hz filter and a 60deg/s target slew suppress gun/camera jitter.
  // This is an attenuation filter, not a mathematical brick-wall guarantee.
  double a=.125966;double drop=mode==1?GunDrop(p):0.;
  double yaw=p.Angle,pitch=p.Pitch;
  let s=NRWeightState(p.FindInventory('NRWeightState'));
  if(mode==2&&s){yaw-=s.LastYaw;pitch-=s.LastPitch;}
  if(mode==1){
   pitch+=drop*.8;
   let ps=p.player.GetPSprite(PSP_WEAPON);
   double lowered=ps?max(0.,ps.Y-32.-drop):0.;
   pitch+=lowered*.4;
   Vector2 bob=p.BobWeapon(0.);yaw+=bob.X*.15;pitch+=bob.Y*.15;
  }
  Vector3 f=(cos(pitch)*cos(yaw),cos(pitch)*sin(yaw),-sin(pitch));
  Vector3 right=(sin(yaw),-cos(yaw),0);
  Vector3 target=(p.Pos.X,p.Pos.Y,p.player.viewz);
  if(mode==1){target=NRPointAim.Muzzle(p)+right*2.-(0,0,drop*.35);}
  target-=p.Pos; // Filter the mount, never leave the lamp behind its carrier.
  if(!Ready){Ready=true;P0=target;P1=target;P2=target;P3=target;Y0=yaw;Y1=yaw;Y2=yaw;Y3=yaw;T0=pitch;T1=pitch;T2=pitch;T3=pitch;Radius0=radius;}
  // Each stage uses a wrapped angle difference, avoiding +/-180deg handoffs.
  P0+=(target-P0)*a;P1+=(P0-P1)*a;P2+=(P1-P2)*a;P3+=(P2-P3)*a;
  Y0+=clamp(Turn(Y0,yaw)*a,-60./35.,60./35.);Y1+=Turn(Y1,Y0)*a;Y2+=Turn(Y2,Y1)*a;Y3+=Turn(Y3,Y2)*a;
  T0+=clamp((pitch-T0)*a,-60./35.,60./35.);T1+=(T0-T1)*a;T2+=(T1-T2)*a;T3+=(T2-T3)*a;
  Radius0+=(radius-Radius0)*a;
  Gain+=clamp((lit?1.:0.)-Gain,-.02,.02);
  // Extreme local mount changes fade rather than snapping the emitter.
  if((P3-target).Length()>64.)Gain=max(0.,Gain-.04);
  Vector3 eye=(p.Pos.X,p.Pos.Y,p.player.viewz),source=p.Pos+P3;
  Vector3 ray=source-eye;double reach=ray.Length();FLineTraceData hit;
  // A Transit muzzle can extend beyond the player's collision radius. Keep
  // its light on the eye side of opaque walls instead of leaking through.
  if(reach>1.&&p.LineTrace(atan2(ray.Y,ray.X),reach,-atan2(ray.Z,ray.XY.Length()),TRF_THRUACTORS,p.player.viewz-p.Pos.Z,0,0,hit))
   source=eye+ray.Unit()*max(0.,(hit.HitLocation-eye).Length()-2.);
  Lamp.SetOrigin(source,false);Lamp.Angle=Y3;Lamp.Pitch=clamp(T3,-85.,85.);
  Lamp.Args[0]=int(32*Gain);Lamp.Args[1]=int(23*Gain);Lamp.Args[2]=int(14*Gain);Lamp.Args[3]=int(Radius0*.5);
  let trace=CVar.GetCVar('nr_lamp_trace');
  if(trace&&trace.GetBool())Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"PILOT clock=%d mode=%d gain=%.5f rawyaw=%.6f rawpitch=%.6f yaw=%.6f pitch=%.6f x=%.5f y=%.5f z=%.5f drop=%.5f",level.time,mode,Gain,yaw,pitch,Y3,T3,Lamp.Pos.X,Lamp.Pos.Y,Lamp.Pos.Z,drop);
 }
 override void WorldUnloaded(WorldEvent e){if(Lamp)Lamp.Destroy();Lamp=null;Holder=null;Ready=false;}
}
// Direct in-game panel avoids the opaque legacy menu background. When opened
// from an existing menu, retain that parent's visual treatment on both sides.
class NRLampOptionsMenu : OptionMenu {
 override int DrawCaption(String title,int y,bool drawit) {
  if(mParentMenu)return Super.DrawCaption(title,y,drawit);
  let plain=new('DoomMenuDelegate');
  return plain.DrawCaption(title,Font.GetFont('NRMenuSmall'),y,drawit);
 }
}
