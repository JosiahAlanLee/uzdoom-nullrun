// Adaptation of Argon's design to the shipped Loop actors. No SDK code.
class NRAIHooks play {
 static void StepFlags(LoopMob a){if(!Active()&&a.AIOwnedStep){a.MaxStepHeight=a.AIOriginalStep;a.AIOwnedStep=false;a.AIWalk=false;}}
 static void OwnStep(LoopMob a){if(!a.AIOwnedStep){a.AIOriginalStep=a.MaxStepHeight;a.AIOwnedStep=true;}a.MaxStepHeight=max(a.AIOriginalStep,24);}
 static bool Active(){return NRAIDirector.Enabled();}
 static NRSensorMemory Memory(Actor a){let d=NRAIDirector.Get();return d?d.RegisterMonster(a):null;}
 static int FirstPortal(LoopMob a,NRSoundPool pool,int from,int to){
  for(int b=a.AIBlocked.Size()-1;b>=0;b--)if(a.AIBanUntil[b]<=level.time){a.AIBlocked.Delete(b);a.AIBanUntil.Delete(b);}
  Array<int> prev,via,q;prev.Resize(pool.Rooms.Size());via.Resize(pool.Rooms.Size());for(int i=0;i<prev.Size();i++)prev[i]=-1;prev[from]=from;q.Push(from);int head=0;
  while(head<q.Size()){int room=q[head++];if(room==to)break;for(int k=0;k<pool.Rooms[room].PortalIds.Size();k++){int id=pool.Rooms[room].PortalIds[k];bool blocked=false;for(int b=0;b<a.AIBlocked.Size();b++)if(a.AIBlocked[b]==id&&a.AIBanUntil[b]>level.time)blocked=true;if(blocked)continue;let door=pool.Portals[id];int next=door.RoomU==room?door.RoomV:door.RoomU;if(prev[next]>=0)continue;prev[next]=room;via[next]=id;q.Push(next);}}
  if(prev[to]<0)return -1;int cur=to;while(prev[cur]!=from)cur=prev[cur];return via[cur];
 }
 static bool CycleAround(LoopMob a,NRSoundPool pool,int room,Vector3 goal){
  if(!(a is 'TrialVisitor')&&!(a is 'LoopOccluder'))return false;if((a.Pos.XY-goal.XY).Length()<48)return false;int chosen=-1;double best=1e12;
  for(int k=0;k<pool.Rooms[room].PortalIds.Size();k++){int id=pool.Rooms[room].PortalIds[k];let d=pool.Portals[id];if(d.IsClosed())continue;int next=d.RoomU==room?d.RoomV:d.RoomU;double distance=(a.Pos.XY-d.Pos.XY).Length();if(distance>=best)continue;a.AIBlocked.Push(id);a.AIBanUntil.Push(level.time+1400);bool cycle=FirstPortal(a,pool,next,room)>=0;a.AIBlocked.Delete(a.AIBlocked.Size()-1);a.AIBanUntil.Delete(a.AIBanUntil.Size()-1);if(cycle){chosen=id;best=distance;}}
  if(chosen<0)return false;let door=pool.Portals[chosen];a.AIViaSource=room;a.AIViaRoom=door.RoomU==room?door.RoomV:door.RoomU;a.AIViaPortal=chosen;a.AIViaUntil=level.time+1400;a.AIBlocked.Push(chosen);a.AIBanUntil.Push(level.time+1400);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_ROOM_DETOUR tic=%d id=%d portal=%d",level.time,a.MobId,chosen);return true;
 }
 static bool Detour(LoopMob a,Vector3 goal){
  int WIDTH=17,COUNT=289;Array<int> prev,q;prev.Resize(COUNT);for(int i=0;i<COUNT;i++)prev[i]=-1;int start=144;prev[start]=start;q.Push(start);int head=0,best=start;double closest=(goal.XY-a.Pos.XY).Length();
  while(head<q.Size()){int id=q[head++];int x=id%WIDTH,y=id/WIDTH;Vector2 at=a.Pos.XY+((x-8)*16,(y-8)*16);double dist=(at-goal.XY).Length();if(dist<closest-1){closest=dist;best=id;}
   for(int k=0;k<4;k++){int nx=x+(k==0?1:k==1?-1:0),ny=y+(k==2?1:k==3?-1:0);if(nx<0||nx>=WIDTH||ny<0||ny>=WIDTH)continue;int ni=ny*WIDTH+nx;if(prev[ni]>=0)continue;Vector2 pt=a.Pos.XY+((nx-8)*16,(ny-8)*16);if(!a.CheckMove(pt)||!a.CheckMove((at+pt)*.5))continue;prev[ni]=id;q.Push(ni);}}
  if(best==start||closest>(goal.XY-a.Pos.XY).Length()-8)return false;a.AIDetourPath.Clear();int cur=best;while(cur!=start){a.AIDetourPath.Push(cur);cur=prev[cur];}a.AIDetourIndex=a.AIDetourPath.Size()-1;a.AIDetourOrigin=a.Pos;a.AIDetourUntil=level.time+350;return true;
 }
 static void Walk(LoopMob a,Vector3 goal,double speed){
  let d=NRAIDirector.Get();if(!d||!d.SoundPool)return;let pool=d.SoundPool;int from=pool.FindRoom(a.Pos),to=pool.FindRoom(goal);
  int forced=-1;if(a.AIViaUntil>level.time){if(from==a.AIViaSource){to=a.AIViaRoom;goal=pool.Rooms[to].Center;forced=a.AIViaPortal;}else a.AIViaUntil=0;}
  a.AICurrentPortal=-1;
  if(from!=to){int id=forced>=0?forced:FirstPortal(a,pool,from,to);if(id>=0){let door=pool.Portals[id];a.AICurrentPortal=id;Vector2 n=door.NormalUV*(door.RoomU==from?1:-1);Vector2 approach=door.Pos.XY-n*24;Vector2 step=door.Pos.XY+n*(a.Radius+20);goal=(step.X,step.Y,door.Pos.Z);if((a.Pos.XY-door.Pos.XY).Length()>80)goal=(approach.X,approach.Y,door.Pos.Z);if(door.IsClosed()&&(a.Pos.XY-door.Pos.XY).Length()<96){if(door.DoorSector){int tag=door.DoorSector.GetTag(0);if(tag>0&&(tag<4600||tag>4604))Door_Open(tag,16);}else if(door.PortalLine)a.CheckMonsterUseSpecials(door.PortalLine);}}
   else return;
  }
  if((goal.XY-a.AIStallGoal.XY).Length()>16){a.AIStallAt=level.time;a.AIStallPos=a.Pos;a.AIStallGoal=goal;a.AIDetourPath.Clear();a.AIDetourIndex=-1;}
  if(level.time-a.AIStallAt>=35){if((a.Pos.XY-a.AIStallPos.XY).Length()<8&&!Detour(a,goal)){if(from==to&&a.AICurrentPortal<0)CycleAround(a,pool,from,goal);else if(a.AICurrentPortal>=0){a.AIBlocked.Push(a.AICurrentPortal);a.AIBanUntil.Push(level.time+1400);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_ROUTE_BLOCK tic=%d id=%d portal=%d",level.time,a.MobId,a.AICurrentPortal);}}a.AIStallAt=level.time;a.AIStallPos=a.Pos;}
  if(level.time<a.AIDetourUntil&&a.AIDetourIndex>=0&&a.AIDetourIndex<a.AIDetourPath.Size()){int point=a.AIDetourPath[a.AIDetourIndex];Vector3 waypoint=a.AIDetourOrigin+((point%17-8)*16,(point/17-8)*16,0);if((a.Pos.XY-waypoint.XY).Length()<6)a.AIDetourIndex--;else goal=waypoint;}
  Vector2 delta=goal.XY-a.Pos.XY;if(delta.Length()<6)return;double yaw=atan2(delta.Y,delta.X);a.Angle+=clamp(Actor.deltaangle(a.Angle,yaw),-3.,3.);
  for(int k=0;k<17;k++){double angle=yaw+(k==0?0:((k+1)/2)*20*(k%2?1:-1));Vector2 v=NRAIConst.Dir(angle,min(speed,delta.Length()));if(a.CheckMove(a.Pos.XY+v*2)){a.TryMove(a.Pos.XY+v,0);a.Vel.X=0;a.Vel.Y=0;return;}}
  if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_NAV_STUCK x=%.2f y=%.2f goalx=%.2f goaly=%.2f blocker=%s",a.Pos.X,a.Pos.Y,goal.X,goal.Y,a.BlockingMobj?a.BlockingMobj.GetClassName():'none');
 }
 static bool Tick(LoopMob a,LoopPlayer p){
  if(!Active()||a is 'TrialVisitor')return false;let d=NRAIDirector.Get();if(!d||!d.SoundPool)return false;let mem=Memory(a);if(!mem)return false;
  if(a.HitUntil>level.time)return true;
  OwnStep(a);a.AIWalk=true;
  if(a is 'LoopArm'&&NRAIDirector.Flag('nr_ai_squad')){
   NRArmatureSquad sq;let m=d.FindSquadMember(a,sq);if(!m)return false;
   a.Awake=mem.HasLKP||sq.AmbushActive;a.AIGoal=m.GoalPos;
   if(!a.Awake){a.AIGoal=mem.SpawnPost;if((a.Pos.XY-mem.SpawnPost.XY).Length()>24){a.Clip('WALK',true);Walk(a,mem.SpawnPost,1.0);}else a.Clip('MILL',true);return true;}
   if(m.Role==NR_ROLE_SEARCH){Vector3 g;bool pause;if(mem.NextSearchGoal()){g=mem.SearchGoal;pause=mem.SearchPause;a.AIGoal=g;if(!pause){a.Clip('WALK',true);Walk(a,g,1.51);}}return true;}
   bool attacking=a.Mode==2||a.Mode==6||a.Mode==20||a.Mode==21;
   if(!m.HasEngageToken){if(attacking){Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_CANCEL tic=%d id=%d reason=token mode=%d clock=%d role=%d",level.time,a.MobId,a.Mode,a.Clock,m.Role);a.Mode=0;a.Clock=0;}a.Clip('WALK',true);Walk(a,m.GoalPos,1.51);return true;}
   int hit=a.Mode==6?30:a.Mode==20?24:a.Mode==21?36:26;
   if(!sq.CanCommitAttackWindup(m,p,attacking?max(0,hit-a.Clock-1):26,d.SoundPool)){
    if(attacking){Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_CANCEL tic=%d id=%d reason=fair mode=%d clock=%d pause=%d cover=%d seen=%d cue=%d",level.time,a.MobId,a.Mode,a.Clock,m.NoticePauseTics,m.CoverTics,m.FirstSeenByPlayerTic,m.LastCueTic);a.Mode=0;a.Clock=0;}a.Clip('MILL',true);return true;
   }
   a.Pursuit=2;a.AIGoal=mem.LKP;a.Clock++;int old=a.Mode;a.ArmTick(p);m.InWindupOrContact=a.Mode!=0;
   if(old==0&&a.Mode!=0)d.Menace.NotifyCreatureAttack();return true;
  }
  bool sight,detected;bool aware=mem.UpdatePerception(p,d.SoundPool,sight,detected);
  if(detected){a.AINotice=level.time+21;a.DemoTell("loop/coil");a.A_StartSound("loop/coil",CHAN_VOICE,0,.8);a.Log("AI_FOUND_YOU");}
  if(a is 'LoopOccluder'&&NRAIDirector.Flag('nr_ai_occluder')){
   let b=d.FindOccluderBrain(a);if(!b)return false;bool leash=b.UpdateLeash(d.SoundPool);
   if(leash){a.Mode=0;a.Clock=0;a.Clip('WALK',true);Walk(a,b.HomePost,1.6);return true;}
   if(!aware){a.Clip('READY',true);return true;}a.Awake=true;a.AIGoal=mem.LKP;
   if(level.time<a.AINotice)return true;
   if(a.Mode>=20){a.Clock++;a.CreatureAttackTick(p);return true;}
   double rememberedYaw=atan2(mem.LKP.Y-a.Pos.Y,mem.LKP.X-a.Pos.X);if(abs(Actor.deltaangle(a.Angle,rememberedYaw))>120)b.RearSweepPending=true;
   if(!sight){a.Clip('WALK',true);Walk(a,mem.LKP,1.6);return true;}
   // Seek a reachable solid wall, not a doorway or void. Only before/recovering an attack.
   if(level.time>=a.AIWallAt){a.AIWallAt=level.time+140;a.AIWallGoal=WallPost(a,p);}
   if((a.Pos.XY-a.AIWallGoal.XY).Length()>12&&level.time<a.AIWallAt-1){a.Clip('WALK',true);Walk(a,a.AIWallGoal,1.6);return true;}
   double rel;b.StepRearProtection(p,rel);double dist=a.Distance2D(p);if(dist<=184&&a.CheckSight(p)){int choice=b.ChooseAttack(dist,b.RearSweepPending?180:rel);b.RearSweepPending=false;a.StartCreatureAttack(choice);d.Menace.NotifyCreatureAttack();}else {a.Clip('WALK',true);Walk(a,mem.LKP,1.6);}return true;
  }
  if(!aware)return true;a.Awake=true;a.AIGoal=mem.LKP;if(!sight){a.Clip('WALK',true);Walk(a,mem.LKP,1.5);return true;}return false;
 }
 static Vector3 WallPost(LoopMob a,Actor p){Vector3 best=a.Pos;double score=1e9;for(int i=0;i<16;i++){double yaw=i*22.5;FLineTraceData tr;if(!a.LineTrace(yaw,192,0,TRF_THRUACTORS,40,0,0,tr)||!tr.HitLine||tr.HitLine.backsector)continue;Vector2 cand=tr.HitLocation.XY-NRAIConst.Dir(yaw,max(48,a.Radius+4));if(!a.CheckMove(cand))continue;let d=NRAIDirector.Get();bool door=false;for(int j=0;j<d.SoundPool.Portals.Size();j++)if((cand-d.SoundPool.Portals[j].Pos.XY).Length()<96)door=true;if(door)continue;double cost=(cand-a.Pos.XY).Length();if(cost<score){score=cost;best=(cand.X,cand.Y,a.Pos.Z);}}return best;}
 static bool Muted(Actor a){let d=NRAIDirector.Get();if(!Active()||!d)return false;NRArmatureSquad sq;let m=d.FindSquadMember(a,sq);return m&&m.IdleMuted;}
 static bool Visitor(TrialVisitor a,LoopPlayer p){if(!Active()||!NRAIDirector.Flag('nr_ai_visitor'))return false;let d=NRAIDirector.Get();let mem=Memory(a);if(!d||!mem||!d.VisitorBrain)return false;OwnStep(a);if(a.Mode>0&&a.AIVisitorMode==0)d.Menace.NotifyCreatureAttack();a.AIVisitorMode=a.Mode;Vector3 g;d.VisitorBrain.TickDirectorGuidance(p,d.Menace.Value,d.SoundPool);g=d.VisitorBrain.MoveGoal;a.AIWalk=true;a.AIGoal=g;
  if(mem.HasLKP&&!a.Awake){a.Awake=true;a.NoticeEnd=level.time+65;a.Voice(2);a.Log("AI_VISITOR_FOUND_YOU");}
  if(level.time%18==0&&a.RealMoved>.1){int hops,closed;double path=d.SoundPool.AcousticDistance(a.Pos,mem.CurrentRoom,p.Pos,d.SoundPool.FindRoom(p.Pos),hops,closed);double gain=.65*clamp(1-path/1024.,0.,1.);for(int k=0;k<hops;k++)gain*=.75;for(int k=0;k<closed;k++)gain*=.5;a.A_StartSound("pl/step/limestone4",CHAN_BODY,0,gain,ATTN_NONE);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_HUNTER_STEP tic=%d room=%d",level.time,mem.CurrentRoom);}
  if(a.Mode==0&&(!mem.HasLKP||d.VisitorBrain.IsBackstage())){a.Pose('WALK',true);Walk(a,g,64./35);a.AnimatePose();return true;}return false;
 }
}
