// ============================================================================
// ai-director.zs — Menace Gauge, Score Mood Controller, Occluder Territory &
// Situational Brain, Visitor Area-Guided Stalker & NRAIDirector EventHandler
//
// Job: 20261106-221454-argon-ai-design-r1
// ============================================================================

enum ENROccluderAttack
{
    NR_OCC_ATK_SLAM  = 2, // Front close (< 100 u)
    NR_OCC_ATK_SWEEP = 3, // Front mid (100..160 u) or rear-turn defense (> 120 deg)
    NR_OCC_ATK_FEINT = 4, // 2 headshots in 4 s (140 tics)
    NR_OCC_ATK_BARGE = 5  // Far (> 160 u)
};

enum ENRScoreMood
{
    NR_MOOD_CALM    = 0,
    NR_MOOD_TENSION = 1,
    NR_MOOD_COMBAT  = 2,
    NR_MOOD_AFTER   = 3
};

// ============================================================================
// NROccluderBrain — Territory, Leash, Rear Protection & Situational Attacks
// ============================================================================
class NROccluderBrain play
{
    const LEASH_DIST_U        = 768.0;
    const LEASH_DIST_TICS     = 210; // 6.0 s beyond 768 u
    const LEASH_ROOM_TICS     = 350; // 10.0 s outside home room + doorway sockets
    const HEADSHOT_WIN_TICS   = 140; // 4.0 s window for 2 headshots -> feint-crush
    const TURN_RATE_DEG       = 3.0; // Capped turn speed per tic (never snap-turns)
    const REAR_ARC_DEG        = 120.0;

    Actor Mob;
    NRSensorMemory Memory;
    int HomeRoom;
    Vector3 HomePost;

    int FarFromPostTics;
    int OutOfTerritoryTics;
    bool LeashedReturning;
    bool RearSweepPending;

    Array<int> HeadshotTics;int FeintUntil;
    int LastAttack1;
    int LastAttack2;

    void Init(Actor a, NRSensorMemory mem, NRSoundPool pool)
    {
        Mob = a;
        Memory = mem;
        HomePost = a ? a.Pos : (0, 0, 0);
        HomeRoom = (a && pool) ? pool.FindRoom(a.Pos) : 0;
        FarFromPostTics = 0;
        OutOfTerritoryTics = 0;
        LeashedReturning = false;
        HeadshotTics.Clear();
        LastAttack1 = 0;
        LastAttack2 = 0;
    }

    // Canon: Occluder's shiny head is bait (never reward headshots: 0 damage).
    // Records headshot timestamp so 2 headshots within 4 s (140 tics) trigger ATTACK_FEINT (4).
    int OnHeadshotBaitHit()
    {
        for (int i = HeadshotTics.Size() - 1; i >= 0; i--)
        {
            if ((level.time - HeadshotTics[i]) > HEADSHOT_WIN_TICS)
                HeadshotTics.Delete(i);
        }
        HeadshotTics.Push(level.time);if(HeadshotTics.Size()>=2)FeintUntil=level.time+HEADSHOT_WIN_TICS;
        Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_OCC_HEADBAIT tic=%d mob=%p count4s=%d dmg=0", level.time, Mob, HeadshotTics.Size());
        return 0;
    }

    bool IsInsideTerritory(NRSoundPool pool) const
    {
        if (!Mob || !pool) return true;
        int curRoom = pool.FindRoom(Mob.Pos, HomeRoom);
        if (curRoom == HomeRoom) return true;

        // Also allow doorway sockets directly bordering HomeRoom (within 96 u of portal center)
        if (HomeRoom >= 0 && HomeRoom < pool.Rooms.Size())
        {
            let rm = pool.Rooms[HomeRoom];
            for (int i = 0; i < rm.PortalIds.Size(); i++)
            {
                let portal = pool.Portals[rm.PortalIds[i]];
                if ((Mob.Pos.XY - portal.Pos.XY).Length() <= 96.0)
                    return true;
            }
        }
        return false;
    }

    // Updates 768 u (6 s) and room+socket (10 s) leashes; returns true if returning to HomePost
    bool UpdateLeash(NRSoundPool pool)
    {
        if (!Mob || Mob.Health <= 0) return false;

        double distPost = (Mob.Pos.XY - HomePost.XY).Length();
        if (distPost > LEASH_DIST_U)
            FarFromPostTics++;
        else
            FarFromPostTics = 0;

        if (!IsInsideTerritory(pool))
            OutOfTerritoryTics++;
        else
            OutOfTerritoryTics = 0;

        if (!LeashedReturning && (FarFromPostTics >= LEASH_DIST_TICS || OutOfTerritoryTics >= LEASH_ROOM_TICS))
        {
            LeashedReturning = true;
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_OCC_LEASH tic=%d mob=%p dist=%.1f farTics=%d outTics=%d",
                level.time, Mob, distPost, FarFromPostTics, OutOfTerritoryTics);
        }
        else if (LeashedReturning && distPost <= 64.0 && OutOfTerritoryTics == 0)
        {
            LeashedReturning = false;
        }
        return LeashedReturning;
    }

    // Rotates toward target at capped TURN_RATE_DEG (never instant-snapping) and reports if player is in rear arc (> 120 deg)
    bool StepRearProtection(Actor target, out double outRelAngleDeg)
    {
        outRelAngleDeg = 0.0;
        if (!Mob || !target) return false;

        double desiredYaw = Mob.AngleTo(target);
        double delta = Actor.deltaangle(Mob.Angle, desiredYaw);
        outRelAngleDeg = abs(delta);
        double step = clamp(delta, -TURN_RATE_DEG, TURN_RATE_DEG);
        Mob.Angle += step;
        return outRelAngleDeg > REAR_ARC_DEG;
    }

    // Situational attack choice replacing AttackSerial % 3 rotation:
    // - 2 headshots in 4 s (140 tics) -> NR_OCC_ATK_FEINT (4) (when dist <= 135 u)
    // - Player in rear arc (> 120 deg) or front mid (100..160 u) -> NR_OCC_ATK_SWEEP (3)
    // - Front close (< 100 u) -> NR_OCC_ATK_SLAM (2)
    // - Far (> 160 u) -> NR_OCC_ATK_BARGE (5)
    // Enforces strict anti-repeat rule: no attack repeated 3 times in a row.
    int ChooseAttack(double dist, double relAngleDeg)
    {
        for (int i = HeadshotTics.Size() - 1; i >= 0; i--)
        {
            if ((level.time - HeadshotTics[i]) > HEADSHOT_WIN_TICS)
                HeadshotTics.Delete(i);
        }

        int choice = NR_OCC_ATK_SLAM;
        if ((HeadshotTics.Size() >= 2 || level.time<FeintUntil) && dist <= 135.0)
        {
            choice = NR_OCC_ATK_FEINT;
            HeadshotTics.Clear();FeintUntil=0;
        }
        else if (relAngleDeg > REAR_ARC_DEG || (dist >= 100.0 && dist <= 160.0))
        {
            choice = NR_OCC_ATK_SWEEP;
        }
        else if (dist < 100.0)
        {
            choice = NR_OCC_ATK_SLAM;
        }
        else
        {
            choice = NR_OCC_ATK_BARGE;
        }

        // Prevent 3-in-a-row repeat
        if (LastAttack1 == choice && LastAttack2 == choice)
        {
            if (choice == NR_OCC_ATK_SLAM)
                choice = NR_OCC_ATK_SWEEP;
            else if (choice == NR_OCC_ATK_SWEEP)
                choice = (dist < 130.0) ? NR_OCC_ATK_SLAM : NR_OCC_ATK_BARGE;
            else if (choice == NR_OCC_ATK_BARGE)
                choice = NR_OCC_ATK_SWEEP;
            else
                choice = NR_OCC_ATK_SWEEP;
        }

        LastAttack2 = LastAttack1;
        LastAttack1 = choice;
        Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_OCC_ATK tic=%d mob=%p choice=%d dist=%.1f ang=%.1f",
            level.time, Mob, choice, dist, relAngleDeg);
        return choice;
    }
}

// ============================================================================
// NRVisitorStalkerBrain — Area-Guided Stalker & Backstage Relief Controller
// ============================================================================
class NRVisitorStalkerBrain play
{
    const HIGH_MENACE_THRESH     = 0.85;
    const HIGH_MENACE_LIMIT_TICS = 875;  // 25.0 s at 35 Hz
    const BACKSTAGE_MIN_TICS     = 1575; // 45.0 s
    const BACKSTAGE_MAX_TICS     = 3150; // 90.0 s

    Vector3 MoveGoal;
    Actor Visitor;
    NRSensorMemory Memory;
    int TargetRoomId;
    int BackstageUntilTic,BackstageStartedTic;bool BackstageLast;
    int HighMenaceAccumTics;
    int WaypointCycleIdx;

    void Init(Actor v, NRSensorMemory mem, NRSoundPool pool)
    {
        Visitor = v;
        Memory = mem;
        TargetRoomId = (v && pool) ? pool.FindRoom(v.Pos) : 0;
        BackstageUntilTic = 0;
        HighMenaceAccumTics = 0;
        WaypointCycleIdx = 0;
    }

    bool IsBackstage() const
    {
        return level.time < BackstageUntilTic;
    }

    // Director updates Visitor's area target (NEVER exact player coordinates).
    // Retreats backstage for 45..90 s when menace > 0.85 for 25 s (875 tics).
    void TickDirectorGuidance(PlayerPawn p, double currentMenace, NRSoundPool pool)
    {
        MoveGoal = Visitor ? Visitor.Pos : (0, 0, 0);
        if (!Visitor || Visitor.Health <= 0 || !p || !pool || pool.Rooms.Size() == 0)
            return;

        let gauge=NRAIDirector.Get().Menace;
        if(IsBackstage()&&level.time-BackstageStartedTic>=BACKSTAGE_MIN_TICS&&gauge.Rolling3MinMean<.45)BackstageUntilTic=level.time;
        if(BackstageLast&&!IsBackstage())Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_BREATHER_RETURN tic=%d duration=%d mean=%.3f",level.time,level.time-BackstageStartedTic,gauge.Rolling3MinMean);
        BackstageLast=IsBackstage();
        int vRoom = pool.FindRoom(Visitor.Pos);
        int pRoom = pool.FindRoom(p.Pos);

        // Track sustained high menace (> 0.85)
        if (!IsBackstage())
        {
            if (currentMenace > HIGH_MENACE_THRESH)
                HighMenaceAccumTics += 1;
            else
                HighMenaceAccumTics = max(0, HighMenaceAccumTics - 1);

            if (HighMenaceAccumTics >= HIGH_MENACE_LIMIT_TICS)
            {
                HighMenaceAccumTics = 0;
                BackstageStartedTic=level.time;
                BackstageUntilTic = level.time + (NRAIDirector.Get().Menace.Rolling3MinMean<.55?BACKSTAGE_MIN_TICS:Random[NRAIVisitor](BACKSTAGE_MIN_TICS, BACKSTAGE_MAX_TICS));
                TargetRoomId = PickBackstageRoom(pRoom, pool);
                Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_VISITOR_BACKSTAGE tic=%d targetRoom=%d until=%d",
                    level.time, TargetRoomId, BackstageUntilTic);
            }
        }

        if (IsBackstage())
        {
            // Stay in a room >= 2 hops off the player's current room
            if (TargetRoomId == pRoom || AreRoomsAdjacent(TargetRoomId, pRoom, pool))
                TargetRoomId = PickBackstageRoom(pRoom, pool);
        }
        else
        {
            // Area-only guidance: send Visitor to player's room when menace < 0.50,
            // or to an adjacent room on the player's route when menace >= 0.50.
            if (currentMenace < 0.50)
            {
                TargetRoomId = pRoom;
            }
            else if (pRoom >= 0 && pRoom < pool.Rooms.Size() && pool.Rooms[pRoom].NeighborRooms.Size() > 0)
            {
                let rmNeighbors=pool.Rooms[pRoom];
                TargetRoomId = rmNeighbors.NeighborRooms[(level.time / 175) % rmNeighbors.NeighborRooms.Size()];
            }
            else
            {
                TargetRoomId = pRoom;
            }
        }

        // 1. If Visitor has direct sight or heard a sound in its own sensor memory (and is not backstage), hunt LKP
        bool directSight = false, justDet = false;
        if (!IsBackstage() && Memory && Memory.UpdatePerception(p, pool, directSight, justDet))
        {
            if (directSight)
            {
                MoveGoal = p.Pos;
                return;
            }
            bool pauseLook = false;
            if (Memory.NextSearchGoal()){MoveGoal=Memory.SearchGoal;return;}
        }

        // 2. Otherwise traverse room-to-room through doorway sockets toward TargetRoomId (never teleporting)
        if (vRoom != TargetRoomId)
        {
            Array<int> portalPath;
            Array<int> roomPath;
            if (pool.ShortestPortalPath(vRoom, TargetRoomId, portalPath, roomPath) && portalPath.Size() > 0)
            {
                let door = pool.Portals[portalPath[0]];
                int nextRoom = roomPath[1];
                Vector3 nextCenter = pool.Rooms[nextRoom].Center;
                // Aim slightly past the doorway threshold into nextRoom
                Vector2 intoNext = door.Pos.XY + (nextCenter.XY - door.Pos.XY) * 0.20;
                MoveGoal = (intoNext.X, intoNext.Y, door.Pos.Z);
                return;
            }
        }

        // 3. Inside TargetRoomId with no sound/LOS cue: patrol room interior around room center
        let rm = pool.Rooms[vRoom];
        double orbitAng = (level.time * 1.5) % 360.0;
        Vector2 patrolXY = rm.Center.XY + NRAIConst.Dir(orbitAng, 48.0);
        MoveGoal = (patrolXY.X, patrolXY.Y, rm.FloorZ);
    }

    bool AreRoomsAdjacent(int r1, int r2, NRSoundPool pool) const
    {
        if (r1 < 0 || r1 >= pool.Rooms.Size()) return false;
        let rm = pool.Rooms[r1];
        for (int i = 0; i < rm.NeighborRooms.Size(); i++)
            if (rm.NeighborRooms[i] == r2) return true;
        return false;
    }

    int PickBackstageRoom(int playerRoom, NRSoundPool pool) const
    {
        int bestRoom=pool.FindRoom(Visitor.Pos),bestHops=999;double bestCost=1e12;
        for(int r=0;r<pool.Rooms.Size();r++){Array<int> pp,rr;if(!pool.ShortestPortalPath(playerRoom,r,pp,rr)||pp.Size()<2)continue;bool open=true;for(int k=0;k<pp.Size();k++)if(pool.Portals[pp[k]].IsClosed())open=false;if(!open)continue;int h,c;double cost=pool.AcousticDistance(Visitor.Pos,pool.FindRoom(Visitor.Pos),pool.Rooms[r].Center,r,h,c);if(pp.Size()<bestHops||(pp.Size()==bestHops&&cost<bestCost)){bestRoom=r;bestHops=pp.Size();bestCost=cost;}}
        return bestRoom;
    }
}

// ============================================================================
// NRMenaceGauge — [0..1] Pacing Gauge, Score Moods & Solo First-Encounter Gate
// ============================================================================
class NRMenaceGauge play
{
    double Value;            // Current smoothed menace in [0.0 .. 1.0]
    double InstantTarget;    // Unsmoothed target menace this tic
    int ScoreMood;           // 0 = calm, 1 = tension, 2 = combat, 3 = after
    int CombatAfterglowTics; // Holds NR_MOOD_AFTER for 5 s (175 tics) after combat ends
    Array<int> AttackTics10s;

    // 3-minute (6300 tic) rolling average tracker (sampled once per 35 tics = 180 samples)
    double Samples1Hz[180];
    int SampleCursor;
    int SampleCount;
    double Rolling3MinMean;

    // Solo first-encounter flags indexed by ENRCreatureArchetype
    bool FirstEncounterCompleted[5];
    Actor LessonActor[5];int LessonUntil[5];

    void Init()
    {
        Value = 0.42;
        InstantTarget = 0.42;
        ScoreMood = NR_MOOD_CALM;
        CombatAfterglowTics = 0;
        AttackTics10s.Clear();
        SampleCursor = 0;
        SampleCount = 0;
        Rolling3MinMean = 0.42;
        for (int i = 0; i < 180; i++) Samples1Hz[i] = 0.42;
        for (int k = 0; k < 5; k++){FirstEncounterCompleted[k] = false;LessonActor[k]=null;LessonUntil[k]=0;}
    }

    void NotifyCreatureAttack()
    {
        AttackTics10s.Push(level.time);
        CombatAfterglowTics = 175; // 5.0 s afterglow
    }

    // Enforces that the player's first encounter with each creature archetype is alone
    bool CanWakeCreatureForFirstEncounter(int archetype, int activeOtherArchetypesInRoom)
    {
        if (archetype < 0 || archetype >= 5) return true;
        if (FirstEncounterCompleted[archetype]) return true;
        if (activeOtherArchetypesInRoom > 0) return false;
        FirstEncounterCompleted[archetype] = true;
        return true;
    }

    bool Admit(NRSensorMemory mem,Array<NRSensorMemory> memories){
     if(!mem||mem.Archetype<0||mem.Archetype>=5)return true;int arch=mem.Archetype;
     for(int i=0;i<5;i++){if(LessonActor[i]&&(LessonActor[i].Health<=0||level.time>=LessonUntil[i])){FirstEncounterCompleted[i]=true;LessonActor[i]=null;}if(LessonActor[i]&&LessonActor[i]!=mem.Owner)return false;}
     if(FirstEncounterCompleted[arch])return true;
     for(int i=0;i<memories.Size();i++){let other=memories[i];if(other!=mem&&other.HasLKP&&other.Owner&&other.Owner.Health>0&&other.Owner.Distance2D(mem.Owner)<512)return false;}
     if(!LessonActor[arch]){LessonActor[arch]=mem.Owner;LessonUntil[arch]=level.time+140;Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_LESSON tic=%d archetype=%d owner=%p until=%d",level.time,arch,mem.Owner,LessonUntil[arch]);}return true;
    }

    void TickGauge(PlayerPawn p, NRSoundPool pool, Array<NRSensorMemory> memories, NRVisitorStalkerBrain visitorBrain)
    {
        if (!p || p.Health <= 0) return;

        // Prune attacks older than 10 s (350 tics)
        for (int i = AttackTics10s.Size() - 1; i >= 0; i--)
        {
            if ((level.time - AttackTics10s[i]) > 350)
                AttackTics10s.Delete(i);
        }

        int pRoom = pool ? pool.FindRoom(p.Pos) : 0;
        double minAcoustDist = 9999.0;
        int minHops = 99;
        bool playerSeesThreat = false;
        bool anyThreatAwake = false;

        for (int i = 0; i < memories.Size(); i++)
        {
            let mem = memories[i];
            if (!mem || !mem.Owner || mem.Owner.Health <= 0) continue;
            bool backstage=visitorBrain&&visitorBrain.Visitor==mem.Owner&&visitorBrain.IsBackstage();

            int hops = 0, closed = 0;
            double d = pool ? pool.AcousticDistance(mem.Owner.Pos, mem.CurrentRoom, p.Pos, pRoom, hops, closed)
                            : mem.Owner.Distance2D(p);
            if (d < minAcoustDist) minAcoustDist = d;
            if (hops < minHops) minHops = hops;

            if (mem.HasLKP&&!backstage) anyThreatAwake = true;

            double relAng = NRAIConst.AbsAng(p.Angle, p.AngleTo(mem.Owner));
            if (d <= 640.0 && relAng <= 50.0 && p.CheckSight(mem.Owner))
                playerSeesThreat = true;
        }

        // 1. Path distance < 384 u term (0.0 .. 0.48) + nearby hop pressure when stalker is active
        double proxTerm = clamp(1.0 - (minAcoustDist / 384.0), 0.0, 1.0) * 0.48;
        bool visitorHunting = (visitorBrain && visitorBrain.Visitor && !visitorBrain.IsBackstage());
        if (visitorHunting && minHops <= 2)
            proxTerm = max(proxTerm, (minHops <= 1) ? 0.34 : 0.24);

        // 2. Player LOS on creature (0.0 or 0.28)
        double losTerm = playerSeesThreat ? 0.28 : 0.0;

        // 3. Attacks in last 10 s (0.0 .. 0.30)
        double atkTerm = min(0.30, AttackTics10s.Size() * 0.10);

        // 4. Player health deficit (0.0 .. 0.22) + baseline sector dread
        double hpDeficit = clamp((100.0 - p.Health) / 100.0, 0.0, 1.0);
        double hpTerm = hpDeficit * 0.22;
        double sectorFloor = (visitorBrain&&visitorBrain.Visitor&&visitorBrain.Visitor.Health>0) ? .20 : anyThreatAwake ? .14 : .04;

        InstantTarget = clamp(proxTerm + losTerm + atkTerm + hpTerm + sectorFloor, 0.0, 1.0);

        // Asymmetric leaky integrator: rises quickly on contact (0.035), decays steadily (0.008)
        double alpha = (InstantTarget > Value) ? 0.035 : 0.008;
        Value = clamp(Value + alpha * (InstantTarget - Value), 0.0, 1.0);

        // Update 1 Hz rolling 3-minute (180 s) window mean
        if ((level.time % 35) == 0)
        {
            Samples1Hz[SampleCursor] = Value;
            SampleCursor = (SampleCursor + 1) % 180;
            if (SampleCount < 180) SampleCount++;
            double sum = 0.0;
            for (int s = 0; s < SampleCount; s++) sum += Samples1Hz[s];
            Rolling3MinMean = sum / double(max(1, SampleCount));
        }

        // Update ScoreMood (0 = calm, 1 = tension, 2 = combat, 3 = after)
        int prevMood = ScoreMood;
        if (AttackTics10s.Size() > 0 || (playerSeesThreat && Value >= 0.65))
        {
            ScoreMood = NR_MOOD_COMBAT;
            CombatAfterglowTics = 175;
        }
        else if (CombatAfterglowTics > 0)
        {
            CombatAfterglowTics--;
            ScoreMood = NR_MOOD_AFTER;
        }
        else if (Value >= 0.36 || anyThreatAwake)
        {
            ScoreMood = NR_MOOD_TENSION;
        }
        else
        {
            ScoreMood = NR_MOOD_CALM;
        }

        if (ScoreMood != prevMood)
        {
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_MOOD tic=%d from=%d to=%d menace=%.3f mean3m=%.3f",
                level.time, prevMood, ScoreMood, Value, Rolling3MinMean);
        }
    }
}

// ============================================================================
// NRAIDirector — EventHandler entry point & hook facade for C5Enemy / LoopMob
// ============================================================================
class NRAIDirector : EventHandler
{
 static bool Enabled(){return CVar.GetCVar('nr_ai_director').GetBool();}
 static bool Flag(Name n){return Enabled()&&CVar.GetCVar(n).GetBool();}
    NRSoundPool SoundPool;
    NRMenaceGauge Menace;
    Array<NRSensorMemory> Memories;
    Array<NRArmatureSquad> Squads;
    Array<NROccluderBrain> Occluders;
    NRVisitorStalkerBrain VisitorBrain;

    double PrevPlayerVelZ;

    static NRAIDirector Get()
    {
        return NRAIDirector(EventHandler.Find('NRAIDirector'));
    }

    override void WorldLoaded(WorldEvent e)
    {
        if(e.IsSaveGame&&SoundPool&&Menace)return;
        SoundPool = new('NRSoundPool');
        SoundPool.InitFromLevel();

        Menace = new('NRMenaceGauge');
        Menace.Init();

        Memories.Clear();
        Squads.Clear();
        Occluders.Clear();
        VisitorBrain = null;
        PrevPlayerVelZ = 0.0;
        let it=ThinkerIterator.Create('LoopMob');Actor a;while(a=Actor(it.Next()))RegisterMonster(a);
    }

    override void WorldThingSpawned(WorldEvent e)
    {
        if (!Enabled() || !e.Thing || !e.Thing.bIsMonster) return;
        RegisterMonster(e.Thing);
    }

    override void WorldThingDamaged(WorldEvent e)
    {
        if (!Enabled() || !e.Thing || !SoundPool) return;
        PlayerPawn p = players[consoleplayer].mo;

        for (int i = 0; i < Squads.Size(); i++)
            Squads[i].OnMemberDamaged(e.Thing, e.Damage, p, SoundPool);
    }

    override void WorldLineActivated(WorldEvent e)
    {
        if (!Flag('nr_ai_sound') || !SoundPool || !e.ActivatedLine) return;
        Vector2 mid = e.ActivatedLine.v1.p + e.ActivatedLine.delta * 0.5;
        double fz = e.ActivatedLine.frontsector ? e.ActivatedLine.frontsector.floorplane.ZAtPoint(mid) : 0.0;
        Vector3 pos = (mid.X, mid.Y, fz);
        SoundPool.EmitSound(e.Thing, pos, SoundPool.FindRoom(pos), NRAIConst.RAD_DOOR, NR_SND_DOOR, 24, true);
    }

    override void WorldTick()
    {
        if (!Enabled() || !SoundPool || !Menace) return;
        SoundPool.TickPool();

        PlayerPawn p = players[consoleplayer].mo;
        if (!p || p.Health <= 0) return;

        // Detect step/ledge landing & brisk movement from player velocity/input
        bool landed = (PrevPlayerVelZ < -3.5 && abs(p.Vel.Z) < 0.5);
        PrevPlayerVelZ = p.Vel.Z;
        bool brisk = (p.Vel.XY.Length() > 3.1) || ((p.player.cmd.buttons & BT_SPEED) != 0);
        if(Flag('nr_ai_sound'))SoundPool.SamplePlayerNoise(p, brisk, landed);

        // Step Armature squads (and opportunistically set doorway ambushes when eligible)
        for (int i = 0; i < Squads.Size(); i++)
        {
            if(Flag('nr_ai_ambush')&&level.time%35==0)Squads[i].TrySetupDoorwayAmbush(p, SoundPool);
            if(Flag('nr_ai_squad'))Squads[i].TickSquad(p, SoundPool);
        }

        // Step Menace gauge & Visitor stalker guidance
        if(Flag('nr_ai_menace'))Menace.TickGauge(p, SoundPool, Memories, VisitorBrain);

    }

    // Registers an enemy actor into the appropriate sensor memory and squad/brain controller
    NRSensorMemory RegisterMonster(Actor a)
    {
        if (!a || !SoundPool) return null;
        if(!(a is 'LoopMob'))return null;
        for (int i = 0; i < Memories.Size(); i++)
            if (Memories[i].Owner == a) return Memories[i];

        string cn = a.GetClassName();
        int arch = NR_ARCH_ARMATURE;
        if (cn == "LoopOccluder") arch = NR_ARCH_OCCLUDER;
        else if (cn == "TrialVisitor") arch = NR_ARCH_VISITOR;
        else if (cn == "C5Hollow") arch = NR_ARCH_HOLLOW;
        else if (cn == "C5Stone") arch = NR_ARCH_STONE;

        let mem = new('NRSensorMemory');
        mem.Init(a, arch, SoundPool);
        Memories.Push(mem);

        if (arch == NR_ARCH_ARMATURE && (cn == "LoopArm" || cn == "C5Arm"))
        {
            AssignToSquad(a, mem);
        }
        else if (arch == NR_ARCH_OCCLUDER)
        {
            let ob = new('NROccluderBrain');
            ob.Init(a, mem, SoundPool);
            Occluders.Push(ob);
        }
        else if (arch == NR_ARCH_VISITOR)
        {
            VisitorBrain = new('NRVisitorStalkerBrain');
            VisitorBrain.Init(a, mem, SoundPool);
        }
        return mem;
    }

    void AssignToSquad(Actor a, NRSensorMemory mem)
    {
        // Group Armatures within 640 u into squads of 2..4
        for (int i = 0; i < Squads.Size(); i++)
        {
            let sq = Squads[i];
            if (sq.Members.Size() < NRArmatureSquad.MAX_SQUAD_SIZE && sq.Members.Size() > 0)
            {
                if (sq.Members[0].Mob && sq.Members[0].Mob.Distance2D(a) <= 640.0)
                {
                    let ms = new('NRSquadMemberState');
                    ms.Init(a, mem);
                    sq.Members.Push(ms);
                    return;
                }
            }
        }
        let newSq = new('NRArmatureSquad');
        newSq.Init(Squads.Size());
        let ms = new('NRSquadMemberState');
        ms.Init(a, mem);
        newSq.Members.Push(ms);
        Squads.Push(newSq);
    }

    // ------------------------------------------------------------------------
    // Hook Helpers for C5Enemy, LoopMob, LoopArm, LoopOccluder, TrialVisitor
    // ------------------------------------------------------------------------

    static void EmitWeaponSound(Actor shooter, bool isMace)
    {
        let dir = Get();
        if (!Flag('nr_ai_sound') || !dir || !dir.SoundPool || !shooter) return;
        double rad = isMace ? NRAIConst.RAD_MACE : NRAIConst.RAD_M74;
        int kind = isMace ? NR_SND_MACE : NR_SND_M74;
        dir.SoundPool.EmitSound(shooter, shooter.Pos, dir.SoundPool.FindRoom(shooter.Pos), rad, kind, 24, true);
    }

    static void EmitServiceSound(Actor user)
    {
        let dir = Get();
        if (!Flag('nr_ai_sound') || !dir || !dir.SoundPool || !user) return;
        dir.SoundPool.EmitSound(user, user.Pos, dir.SoundPool.FindRoom(user.Pos), NRAIConst.RAD_SERVICE, NR_SND_SERVICE, 16, true);
    }

    NRSquadMemberState FindSquadMember(Actor a, out NRArmatureSquad outSquad)
    {
        outSquad = null;
        for (int i = 0; i < Squads.Size(); i++)
        {
            let sq = Squads[i];
            for (int j = 0; j < sq.Members.Size(); j++)
            {
                if (sq.Members[j].Mob == a)
                {
                    outSquad = sq;
                    return sq.Members[j];
                }
            }
        }
        return null;
    }

    NROccluderBrain FindOccluderBrain(Actor a)
    {
        for (int i = 0; i < Occluders.Size(); i++)
            if (Occluders[i].Mob == a) return Occluders[i];
        return null;
    }
}
