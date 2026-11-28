class NRChladniDrive:EventHandler {
 int LastFire,LastHealth;double BankBPM;
 override void WorldLoaded(WorldEvent e) {
  BankBPM=96;LastFire=-10000;LastHealth=100;
  if(!CVar.GetCVar("nr_chladni").GetBool()) {let it=ThinkerIterator.Create("NRShellScreen",6);Actor a;while(a=Actor(it.Next()))a.SetStateLabel("Placeholder");}
 }
 override void WorldTick() {
  let p=LoopPlayer(players[0].mo);let run=LoopRun(EventHandler.Find('LoopRun'));let g=NRGenerated(EventHandler.Find('NRGenerated'));
  double beat=0,sub=0;bool playing=false;int mood=0;
  if(p&&run){
   if((players[0].cmd.buttons&BT_ATTACK)||p.health<LastHealth)LastFire=level.time;LastHealth=p.health;
   int room=level.levelnum>=61&&level.levelnum<=63?NRGenerated.RoomAt(p.CurSector.Index())+1:run.ActiveRoom;
   for(int i=0;i<run.Mobs.Size();i++){let mob=run.Mobs[i];if(!mob||mob.health<=0)continue;
    if(level.levelnum>=61&&level.levelnum<=63){if(NRGenerated.RoomAt(mob.CurSector.Index())+1!=room)continue;}else if(mob.Room!=room)continue;
    mood=max(mood,1);if(mob.Awake&&mob.CheckSight(p))mood=max(mood,2);
    if((mob is 'LoopArm'&&(mob.Mode==2||mob.Mode==6)&&mob.Clock>=12)||(mob is 'LoopOccluder'&&mob.Mode==3))mood=3;
   }
   if(level.time-LastFire<420)mood=max(mood,2);
   int age=level.time-p.ImpactAt;double duck=age>=0&&age<39?(age<14?1.:1.-(age-14)/25.):0;
   sub=Clamp(max(mood/3.0,max(duck,1.0-run.RaveBedGain)),0.,1.);
   if(CVar.GetCVar("nr_music_mode").GetInt()==0&&g&&level.levelnum>=61&&level.levelnum<=63){double elapsed=max(0,level.time-g.PlateMusicStartTic)/35.0;beat=(elapsed+.15+.15*floor(elapsed/29.85))*BankBPM/60.0;playing=g.PlateMusicPlaying;}
   else if(CVar.GetCVar("nr_music_mode").GetInt()==2){beat=NRHeavy.GetBeat();playing=NRHeavy.IsPlaying();}
   else if(CVar.GetCVar("nr_music_mode").GetInt()!=0){beat=NRClock.GetBeat();playing=NRClock.IsRunning();}
  }
  NRPlate.SetDrive(beat,sub,playing,mood);
  if(level.time%35==0&&level.levelnum>=61&&level.levelnum<=63)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"CHLADNI_DRIVE tic=%d beat=%.5f sub=%.4f mood=%d playing=%d external=%d phase=%.5f filtered_sub=%.4f",level.time,beat,sub,mood,playing,NRClock.IsExternal(),NRPlate.GetPhase(),NRPlate.GetSub());
 }
}