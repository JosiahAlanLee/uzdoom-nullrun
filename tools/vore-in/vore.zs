// Gameplay adapter for Codex's accepted 99-bone r2 IQM. No other mob is replaced.
class NRVoreSpore:Actor {
 int Age;double LaunchYaw,Travel;Vector3 Born;
 Default {Radius 5;Height 10;Speed 2.4;Damage (24);RenderStyle "Normal";Projectile;+NOGRAVITY +NOBLOOD;}
 States {Spawn:VSFM A 1;Loop;Death:VSFM A 1 {A_StartSound("loop/body",CHAN_BODY);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_SPORE_STOP tic=%d age=%d travel=%.2f",level.time,Age,Travel);} TNT1 A 0;Stop;}
 override void PostBeginPlay(){Super.PostBeginPlay();Born=Pos;}
 override void Tick(){
  if(InStateSequence(CurState,FindState('Death'))){Super.Tick();return;}
  Age++;if(Age>105){Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_SPORE_EXPIRE tic=%d travel=%.2f",level.time,Travel);Destroy();return;}
  if(tracer&&Age<=53&&CheckSight(tracer)){
   double want=AngleTo(tracer);want=LaunchYaw+clamp(deltaangle(LaunchYaw,want),-25.,25.);
   Angle+=clamp(deltaangle(Angle,want),-1.,1.);
   double vz=clamp((tracer.Pos.Z+28-Pos.Z)/max(12.,Distance2D(tracer)/2.4),-.7,.7);Vel.Z=vz;
  }
  Vel.X=cos(Angle)*2.4;Vel.Y=sin(Angle)*2.4;Travel+=2.4;
  Super.Tick();
 }
}
class NRVoreSpindle:Actor {
 int PoseTic,AttackTic,CoolUntil,LastNotice;bool Attacking,Dead;NRSensorMemory Memory;
 Default {Health 220;Radius 32;Height 48;Mass 350;PainChance 0;RenderRadius 80;+SOLID +SHOOTABLE +ISMONSTER +COUNTKILL +NOBLOOD +DONTTHRUST +DECOUPLEDANIMATIONS;}
 States {Spawn:VSPD A -1;Stop;Death:VSPD A -1;Stop;}
 override void PostBeginPlay(){Super.PostBeginPlay();CoolUntil=level.time+70;SetAnimation('idle',framerate:35,flags:SAF_INSTANT);}
 void Release(){
  if(!target||!CheckSight(target))return;
  let s=NRVoreSpore(Spawn('NRVoreSpore',Pos+(cos(Angle)*37,sin(Angle)*37,32),ALLOW_REPLACE));
  if(s){s.target=self;s.tracer=target;s.Angle=Angle;s.LaunchYaw=s.Angle;s.Vel=(cos(s.Angle)*2.4,sin(s.Angle)*2.4,0);}
  A_StartSound("vore/launch",CHAN_WEAPON,1,false,ATTN_NORM);
  let d=NRAIDirector.Get();if(d&&d.SoundPool)d.SoundPool.EmitSound(self,Pos,d.SoundPool.FindRoom(Pos),900,NR_SND_BARK,35,false);
  Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_LAUNCH tic=%d tell=%d sound_radius=900 spore_range=252",level.time,level.time-LastNotice);
 }
 override void Tick(){
  Super.Tick();if(Health<=0){if(!Dead){Dead=true;Attacking=false;bSOLID=false;SetAnimation('collapse',framerate:35,flags:SAF_INSTANT);}return;}
  if(!CVar.GetCVar('nr_vore_spindle').GetBool()){bINVISIBLE=true;bSOLID=false;bSHOOTABLE=false;Attacking=false;if(Memory){let offdir=NRAIDirector.Get();if(offdir)for(int i=offdir.Memories.Size()-1;i>=0;i--)if(offdir.Memories[i]==Memory)offdir.Memories.Delete(i);Memory=null;SetAnimation('idle',framerate:35,flags:SAF_INSTANT);}return;}bINVISIBLE=false;bSOLID=true;bSHOOTABLE=true;
  let d=NRAIDirector.Get();let p=players[0].mo;
  if(!Memory&&d&&d.SoundPool){Memory=new('NRSensorMemory');Memory.Init(self,NR_ARCH_OCCLUDER,d.SoundPool);d.Memories.Push(Memory);}
  if(Attacking){AttackTic++;
   if(AttackTic==50)Release();
   if(AttackTic>=112){Attacking=false;CoolUntil=level.time+105;SetAnimation('idle',framerate:35,flags:SAF_INSTANT);}
   return;
  }
  if(!p||p.Health<=0||level.time%4!=0||level.time<CoolUntil)return;
  bool sight=false,noticed=false,known=false;
  if(Memory&&d&&NRAIDirector.Enabled())known=Memory.UpdatePerception(p,d.SoundPool,sight,noticed);
  else {sight=Distance2D(p)<448&&CheckSight(p);known=sight;}
  if(known&&Memory&&Memory.HasLKP){double want=atan2(Memory.LKP.Y-Pos.Y,Memory.LKP.X-Pos.X);Angle+=clamp(deltaangle(Angle,want),-8.,8.);}
  // Territorial: no navigation, pursuit or position changes. Sound turns the ribs,
  // but launch requires current direct sight and a local target within 448 units.
  if(sight&&Distance2D(p)<=448&&Distance2D(p)>64){target=p;Angle=AngleTo(p);Attacking=true;AttackTic=0;LastNotice=level.time;SetAnimation('launch',framerate:35,flags:SAF_INSTANT);A_StartSound("vore/tell",CHAN_BODY);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_TELL tic=%d x=%.2f y=%.2f",level.time,Pos.X,Pos.Y);}
 }
}
class NRVorePlacement:EventHandler {
 bool Placed;Array<NRVoreSpindle> Residents;
 void Put(double x,double y,double z,double yaw,int room){
  if(Residents.Size()>=clamp(CVar.GetCVar('nr_vore_spindle_count').GetInt(),0,2))return;
  let a=NRVoreSpindle(Actor.Spawn('NRVoreSpindle',(x,y,z)));if(!a)return;a.Angle=yaw;
  if(!a.CheckPosition(a.Pos.XY)){a.Destroy();Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_REJECT room=%d blocked=1",room);return;}
  Residents.Push(a);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_SPAWN map=%d room=%d x=%.2f y=%.2f z=%.2f height=%.2f radius=%.2f",level.levelnum,room,x,y,z,a.Height,a.Radius);
 }
 override void WorldTick(){if(Placed||level.time<8)return;Placed=true;if(!CVar.GetCVar('nr_vore_spindle').GetBool())return;NR_PLACEMENTS}
}
