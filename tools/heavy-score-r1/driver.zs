version "4.15.1"
class NRHeavyDriver:EventHandler {
 int LastMap;int StartTic;Array<int> SeenRooms;int LastKind,GeneratedTotal;
 override void WorldLoaded(WorldEvent e){if(!e.IsSaveGame){StartTic=level.time;LastMap=level.levelnum;SeenRooms.Clear();LastKind=0;GeneratedTotal=1;}}
 override void WorldTick(){
  let ai=NRAIDirector(EventHandler.Find('NRAIDirector'));let run=LoopRun(EventHandler.Find('LoopRun'));let gen=NRGenerated(EventHandler.Find('NRGenerated'));
  double menace=ai&&ai.Menace?ai.Menace.Value:0;int mood=ai&&ai.Menace?ai.Menace.ScoreMood:0;
  double intensity=mood==2?1:mood==1?.55:mood==3?.35:.2;
  int seed=level.levelnum,room=0,section=clamp(level.levelnum-1,0,6);if(level.levelnum==1000)section=0;int generatedRoom=-1,totalRooms=1;
  if(level.levelnum==46&&run){seed=run.Seed;section=clamp(run.ActiveRoom,0,4);room=run.ActiveRoom==2||run.ActiveRoom==3?2:0;}
  else if(level.levelnum>=61&&level.levelnum<=63&&gen){seed=gen.Seed;section=1+(level.levelnum-61);}
  else if(level.levelnum==48){room=3;section=2;}
  ROOM_KIND_CASES
  if(generatedRoom>=0&&SeenRooms.Find(generatedRoom)==SeenRooms.Size())SeenRooms.Push(generatedRoom);
  if(generatedRoom>=0){LastKind=room;GeneratedTotal=totalRooms;}
  if(level.levelnum>=61&&level.levelnum<=63){room=LastKind;section=clamp(1+level.levelnum-61+int(3.*SeenRooms.Size()/max(1,GeneratedTotal)),0,6);}
  if(run&&level.levelnum==46&&run.Finished)section=6;
  if(ai&&ai.SoundPool&&level.time-ai.SoundPool.LastPlayerGunfireTic<105)intensity=1;
  double duck=1;let lp=LoopPlayer(players[0].mo);if(lp){int age=level.time-lp.ImpactAt;if(age>=0&&age<39)duck*=1.-.86*(age<14?1.:1.-(age-14)/25.);}
  NRHeavy.SetGain(duck);
  let p=players[0].mo;if(p&&p.health<=0)intensity=.12;
  NRHeavy.SetInputs(section,intensity,menace,room,abs(seed)%10000000);
  if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_HEAVY_INPUT map=%d section=%d intensity=%.3f menace=%.3f room=%d seed=%d",level.levelnum,section,intensity,menace,room,abs(seed)%10000000);
 }
}
