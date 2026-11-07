version "4.15.1"
class NRAIControl:EventHandler {
 bool Ready;int FlagAt,FlagPhase,FlagIndex,DoorStart;bool FlagsGood;LoopMob Listener;
 int HashState(){let d=NRAIDirector.Get();int h=d.Memories.Size()*97+d.Squads.Size()*31+d.Occluders.Size()*17;for(int i=0;i<d.Memories.Size();i++){let m=d.Memories[i];if(m.Owner)h+=LoopMob(m.Owner).MobId;h+=int(m.LKP.X*7+m.LKP.Y*11)+m.Archetype*19+m.SpawnRoom*23+(m.HasLKP?997:0);}return h;}
 override void WorldLoaded(WorldEvent e){if(e.IsSaveGame)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_SAVE_RESTORED tic=%d hash=%d",level.time,HashState());}
 override void WorldTick(){if(level.time<40)return;let d=NRAIDirector.Get();let p=LoopPlayer(players[0].mo);if(!d||!p)return;
 if(level.levelnum==46){if(!Ready){Ready=true;DoorStart=level.time;let it=ThinkerIterator.Create('LoopMob');Actor a;while(a=Actor(it.Next()))a.Destroy();p.SetOrigin((336,0,0),false);Listener=LoopMob(Actor.Spawn('LoopArm',(556,0,0)));Listener.Angle=0;Door_Close(4601,64);}p.bINVULNERABLE=true;p.Vel=(0,0,0);Listener.SetOrigin((556,0,0),false);int age=level.time-DoorStart;if(age==100||age==280){let pool=d.SoundPool;pool.Events.Clear();pool.EmitSound(p,p.Pos,0,352,NR_SND_RUN,18,true);bool heard=pool.HearBest(Listener,1,1);bool closed=pool.Portals[0].IsClosed();Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_REAL_DOOR age=%d closed=%d heard=%d pass=%d",age,closed,heard,age==100?(closed&&!heard):(!closed&&heard));if(age==100)Door_Open(4601,64);}return;}
 if(level.levelnum==48){if(!Ready){Ready=true;int maxgroup=0;for(int i=0;i<level.Sectors.Size();i++)maxgroup=max(maxgroup,level.Sectors[i].PortalGroup);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_MAP48 nodes=%d portals=%d maxgroup=%d",d.SoundPool.Rooms.Size(),d.SoundPool.Portals.Size(),maxgroup);
  for(int i=0;i<5;i++){Vector3 from=i==0?(-96,-96,0):i==1?(300,-96,0):i==2?(608,-256,-64):i==3?(1200,96,0):(1920,96,128);Vector3 to=i==0?(300,-96,0):i==1?(608,-256,-64):i==2?(1200,96,0):i==3?(1920,96,128):(2040,272,128);int a=d.SoundPool.FindRoom(from),b=d.SoundPool.FindRoom(to),h,c;double dist=d.SoundPool.AcousticDistance(from,a,to,b,h,c);Array<int> pp,rr;bool connected=d.SoundPool.ShortestPortalPath(a,b,pp,rr);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_MAP48_PATH pair=%d connected=%d raw=%d hops=%d closed=%d distance=%.3f direct=%.3f",i,connected,pp.Size(),h,c,dist,(to.XY-from.XY).Length());}
 }return;}
 if(!Ready){Ready=true;let it=ThinkerIterator.Create('LoopMob');Actor a;while(a=Actor(it.Next()))a.Destroy();d.Memories.Clear();d.Squads.Clear();d.Occluders.Clear();d.VisitorBrain=null;p.SetOrigin((-100,0,0),false);let v=LoopMob(Actor.Spawn('TrialVisitor',(-352,0,0)));v.Room=0;v.MobId=771;d.RegisterMonster(v);d.SoundPool.EmitSound(p,p.Pos,d.SoundPool.FindRoom(p.Pos),800,NR_SND_M74,18,true);}
 p.bINVULNERABLE=true;p.Vel=(0,0,0);let run=LoopRun(EventHandler.Find('LoopRun'));if(run){run.Finished=false;run.ActiveRoom=0;}
 if(FlagAt>0&&level.time>=FlagAt){Name n=FlagIndex==0?'nr_ai_sound':FlagIndex==1?'nr_ai_squad':FlagIndex==2?'nr_ai_ambush':FlagIndex==3?'nr_ai_occluder':FlagIndex==4?'nr_ai_visitor':'nr_ai_menace';
 if(FlagPhase==1){let a=LoopMob(d.Memories[0].Owner);bool restored=!a.AIOwnedStep&&abs(a.MaxStepHeight-a.AIOriginalStep)<.001;FlagsGood=restored&&!NRAIHooks.Active()&&!NRAIDirector.Flag('nr_ai_sound');Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_MASTER_RESTORE pass=%d step=%.2f",FlagsGood,a.MaxStepHeight);CVar.GetCVar('nr_ai_director').SetBool(true);FlagPhase=2;}
 else if(FlagPhase==2){CVar.GetCVar(n).SetBool(false);FlagPhase=3;}
 else if(FlagPhase==3){FlagsGood=FlagsGood&&!NRAIDirector.Flag(n);CVar.GetCVar(n).SetBool(true);FlagPhase=4;}
 else {FlagsGood=FlagsGood&&NRAIDirector.Flag(n);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_FLAG_CHECK name=%s pass=%d",n,FlagsGood);FlagIndex++;FlagPhase=2;if(FlagIndex>=6){FlagAt=0;Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_FLAGS pass=%d",FlagsGood);}}
 if(FlagAt>0)FlagAt=level.time+2;
 }
 if(level.time%7==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_SAVE_STATE tic=%d hash=%d",level.time,HashState());
 }
 override void NetworkProcess(ConsoleEvent e){if(e.Name!='ai_flags')return;CVar.GetCVar('nr_ai_director').SetBool(false);FlagsGood=true;FlagPhase=1;FlagIndex=0;FlagAt=level.time+2;}
}
