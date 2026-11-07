version "4.15.1"
class NRAIReview:EventHandler {int Start,Phase;TrialVisitor Hunter;Vector3 Last;
 void Clear(){let it=ThinkerIterator.Create('LoopMob');Actor a;while(a=Actor(it.Next()))a.Destroy();let d=NRAIDirector.Get();d.Memories.Clear();d.Squads.Clear();d.Occluders.Clear();d.VisitorBrain=null;}
 LoopMob Add(Name type,Vector3 pos,double yaw){let a=LoopMob(Actor.Spawn(type,pos));a.Angle=yaw;a.Room=0;a.health=10000;if(!a.CheckMove(a.Pos.XY)){bool placed=false;for(int r=1;r<=6&&!placed;r++)for(int j=0;j<8&&!placed;j++){Vector2 q=pos.XY+NRAIConst.Dir(j*45,r*16);if(a.CheckMove(q)){a.SetOrigin((q.X,q.Y,pos.Z),false);placed=true;}}Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_FIXTURE_FREE kind=%s placed=%d x=%.3f y=%.3f",type,placed,a.Pos.X,a.Pos.Y);}NRAIDirector.Get().RegisterMonster(a);return a;}
 override void WorldTick(){if(level.time<40)return;let p=LoopPlayer(players[0].mo);let run=LoopRun(EventHandler.Find('LoopRun'));let d=NRAIDirector.Get();if(!p||!run||!d)return;if(Start==0)Start=level.time;int age=level.time-Start,phase=age/1050+1;p.bINVULNERABLE=true;p.health=p.player.health=100;p.Vel=(0,0,0);p.Pitch=0;run.Finished=false;run.Restarting=false;run.ActiveRoom=0;run.RoomEnteredAt=-1000;
 if(phase!=Phase){Phase=phase;Clear();if(Phase==1)Hunter=TrialVisitor(Add('TrialVisitor',(-384,0,0),0));if(Phase==2)for(int i=0;i<4;i++)Add('LoopArm',(128+i*16,-64+i*32,0),180);if(Phase==3)Add('LoopOccluder',(96,-448,0),180);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_REVIEW_PHASE phase=%d tic=%d",Phase,level.time);}
 if(Phase==1){double x=-160+clamp(age-70,0,240);p.SetOrigin((x,0,0),false);p.Angle=180;if(age%35==0)d.SoundPool.EmitSound(p,p.Pos,d.SoundPool.FindRoom(p.Pos),352,NR_SND_RUN,18,true);if(age%35==0&&Hunter)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_REVIEW_HUNTER x=%.3f y=%.3f room=%d",Hunter.Pos.X,Hunter.Pos.Y,d.SoundPool.FindRoom(Hunter.Pos));}
 else if(Phase==2){p.SetOrigin((0,0,0),false);p.Angle=0;}
 else {p.SetOrigin((-32,-448,0),false);p.Angle=0;}
 if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_REVIEW_FRAME tic=%d phase=%d",level.time,Phase);
 }
}
