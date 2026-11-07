// ============================================================================
// ai-squad.zs — Armature Squad Token Manager, Flank/Exit Slot Solver,
// Committed-Action Barks, Fairness Locks, Light-Damage Cover & Doorway Ambushes
//
// Job: 20261106-221454-argon-ai-design-r1
// ============================================================================

enum ENRArmatureRole
{
    NR_ROLE_IDLE         = 0,
    NR_ROLE_NOTICE_PAUSE = 1, // 21-tic (0.60 s) pause after BARK_FOUND_YOU before first wind-up
    NR_ROLE_ENGAGE       = 2, // Holds engage token (max 2, or max 1 when player HP < 40)
    NR_ROLE_FLANK        = 3, // Moves to 60..150 deg off engager at 96..192 u
    NR_ROLE_HOLD_EXIT    = 4, // Holds nearest doorway socket of active room
    NR_ROLE_COVER        = 5, // Retreats to corner/cover for 53..105 tics (1.5..3.0 s) on light damage
    NR_ROLE_SEARCH       = 6, // Searching LKP after BARK_LOST_YOU
    NR_ROLE_AMBUSH_WAIT  = 7, // Waiting silently at doorway shoulder (88..104 u off centerline)
    NR_ROLE_AMBUSH_LURE  = 8  // Emitting lure noise in adjacent side room
};

enum ENRArmatureBark
{
    NR_BARK_NONE      = 0,
    NR_BARK_FOUND_YOU = 1, // Ceramic double-ratchet alert (> 0.6 s before first attack)
    NR_BARK_ENGAGING  = 2, // Aggressive rush chatter (on engage token commit / rear cue)
    NR_BARK_FLANKING  = 3, // Lateral skitter click (on flank path commit)
    NR_BARK_LOST_YOU  = 4  // Low tension release click (on transition to search)
};

class NRSquadMemberState play
{
    Actor Mob;
    NRSensorMemory Memory;
    int Role;
    bool HasEngageToken;
    bool InWindupOrContact;

    int NoticePauseTics;
    int CoverTics;
    Vector3 GoalPos;
    Vector3 CoverPos;
    int GoalUntil;Vector3 GoalAnchor;

    // Fairness & bark tracking
    int FirstSeenByPlayerTic;
    int LastCueTic;
    int LastBarkKind;

    // Light-damage window (> 20% SpawnHealth in 35 tics -> 70% cover retreat)
    int DmgWindowStartTic;
    int DmgAccum;

    // Ambush state
    bool IdleMuted;
    int AmbushPortalId;
    Vector3 AmbushPost;
    int LureNextPulseTic;

    void Init(Actor a, NRSensorMemory mem)
    {
        Mob = a;
        Memory = mem;
        Role = NR_ROLE_IDLE;
        HasEngageToken = false;
        InWindupOrContact = false;
        NoticePauseTics = 0;
        CoverTics = 0;
        FirstSeenByPlayerTic = -1;
        LastCueTic = -9999;
        LastBarkKind = NR_BARK_NONE;
        DmgWindowStartTic = -9999;
        DmgAccum = 0;
        IdleMuted = false;
        AmbushPortalId = -1;
        LureNextPulseTic = 0;
    }
}

class NRArmatureSquad play
{
    const MAX_SQUAD_SIZE          = 4;
    const TOKENS_NORMAL           = 2;
    const TOKENS_LOW_HP           = 1;
    const LOW_HP_THRESHOLD        = 40;
    const FOUND_YOU_LEAD_TICS     = 21;   // 0.60 s at 35 Hz
    const FOV_FAIRNESS_TICS       = 18;   // 0.51 s (>= 0.50 s) at 35 Hz
    const COVER_MIN_TICS          = 53;   // 1.51 s
    const COVER_MAX_TICS          = 105;  // 3.00 s
    const AMBUSH_COOLDOWN_TICS    = 6300; // 180 s (3 minutes)
    const AMBUSH_STRIKE_DIST      = 48.0;

    int SquadId;
    Array<NRSquadMemberState> Members;
    bool SquadAwake;
    int SquadFirstFoundTic;
    int LastSquadBarkTic;

    // Global/shared ambush tracking set by NRAIDirector
    int MetArmatureCount;
    int LastAmbushTic;
    bool AmbushActive;
    int ActiveAmbushPortalId;

    void Init(int id)
    {
        SquadId = id;
        Members.Clear();
        SquadAwake = false;
        SquadFirstFoundTic = -9999;
        LastSquadBarkTic = -9999;
        MetArmatureCount = 0;
        LastAmbushTic = -9999;
        AmbushActive = false;
        ActiveAmbushPortalId = -1;
    }

    int GetMaxEngageTokens(PlayerPawn p) const
    {
        if (!p || p.Health < LOW_HP_THRESHOLD)
            return TOKENS_LOW_HP;
        return TOKENS_NORMAL;
    }

    // Plays one of the 4 distinct Armature barks ONLY AFTER the member's role/path is committed.
    void EmitCommittedBark(NRSquadMemberState m, int barkKind, NRSoundPool pool)
    {
        if (!m || !m.Mob || m.Mob.Health <= 0 || barkKind == NR_BARK_NONE)
            return;

        // Enforce that the member has already committed to the corresponding role
        if (barkKind == NR_BARK_FOUND_YOU && m.Role != NR_ROLE_NOTICE_PAUSE && m.Role != NR_ROLE_ENGAGE) return;
        if (barkKind == NR_BARK_ENGAGING  && m.Role != NR_ROLE_ENGAGE) return;
        if (barkKind == NR_BARK_FLANKING  && m.Role != NR_ROLE_FLANK && m.Role != NR_ROLE_HOLD_EXIT) return;
        if (barkKind == NR_BARK_LOST_YOU  && m.Role != NR_ROLE_SEARCH) return;

        m.LastCueTic = level.time;
        m.LastBarkKind = barkKind;
        LastSquadBarkTic = level.time;

        // Distinct pitch/sound mapping using existing Null Run sound channels + log tag for bot tests
        if (barkKind == NR_BARK_FOUND_YOU)
        {
            m.Mob.A_StartSound("loop/tick", CHAN_VOICE, CHANF_OVERLAP, 1.0, ATTN_NORM, 1.18);
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_BARK tic=%d squad=%d mob=%p kind=FOUND_YOU role=%d", level.time, SquadId, m.Mob, m.Role);
        }
        else if (barkKind == NR_BARK_ENGAGING)
        {
            m.Mob.A_StartSound("loop/coil", CHAN_VOICE, CHANF_OVERLAP, 0.55, ATTN_NORM, 1.35);
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_BARK tic=%d squad=%d mob=%p kind=ENGAGING role=%d", level.time, SquadId, m.Mob, m.Role);
        }
        else if (barkKind == NR_BARK_FLANKING)
        {
            m.Mob.A_StartSound("loop/tick", CHAN_VOICE, CHANF_OVERLAP, 0.75, ATTN_NORM, 0.92);
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_BARK tic=%d squad=%d mob=%p kind=FLANKING role=%d", level.time, SquadId, m.Mob, m.Role);
        }
        else if (barkKind == NR_BARK_LOST_YOU)
        {
            m.Mob.A_StartSound("loop/creak", CHAN_VOICE, CHANF_OVERLAP, 0.45, ATTN_NORM, 0.78);
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_BARK tic=%d squad=%d mob=%p kind=LOST_YOU role=%d", level.time, SquadId, m.Mob, m.Role);
        }

        if (pool)
            pool.EmitSound(m.Mob, m.Mob.Pos, m.Memory ? m.Memory.CurrentRoom : -1, 256.0, NR_SND_BARK, 14, false);
    }

    // Updates when each Armature enters the player's 90-degree front FOV (for the 0.5s fairness rule)
    void UpdatePlayerFOVTracking(PlayerPawn p)
    {
        if (!p) return;
        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            if (!m.Mob || m.Mob.Health <= 0) continue;
            double relAng = NRAIConst.AbsAng(p.Angle, p.AngleTo(m.Mob));
            if (relAng <= 45.0 && p.CheckSight(m.Mob))
            {
                if (m.FirstSeenByPlayerTic < 0)
                    m.FirstSeenByPlayerTic = level.time;
            }
        }
    }

    // Returns true if the member is permitted to begin or land a melee wind-up this tic:
    // 1) Must hold an engage token.
    // 2) At least 0.60 s (21 tics) must have elapsed since the squad's BARK_FOUND_YOU cue before contact.
    // 3) Contact must not land within 0.50 s (18 tics) of first entering the player's view.
    // 4) If behind the player (> 90 deg off player yaw), an audible cue must precede the attack.
    bool CanCommitAttackWindup(NRSquadMemberState m, PlayerPawn p, int windupHitTics, NRSoundPool pool)
    {
        if (!m || !m.Mob || !p || !m.HasEngageToken) return false;
        if (m.NoticePauseTics > 0 || m.CoverTics > 0) return false;

        int hitTic = level.time + windupHitTics;

        // Rule 1: found_you precedes any first attack by >= 0.60 s (21 tics)
        if (SquadFirstFoundTic > 0 && (hitTic - SquadFirstFoundTic) < FOUND_YOU_LEAD_TICS)
            return false;

        // Rule 2: no attack lands within 0.50 s (18 tics) of attacker first entering player's view
        if (m.FirstSeenByPlayerTic >= 0 && (hitTic - m.FirstSeenByPlayerTic) < FOV_FAIRNESS_TICS)
            return false;

        // Rule 3: attack from behind (> 90 deg off player view) always follows a cue
        double angFromPlayerView = NRAIConst.AbsAng(p.Angle, p.AngleTo(m.Mob));
        if (angFromPlayerView > 90.0)
        {
            if (LoopMob(m.Mob).Mode==0&&(level.time - m.LastCueTic) > 70)
            {
                m.Role = NR_ROLE_ENGAGE;
                EmitCommittedBark(m, NR_BARK_ENGAGING, pool);
            }
            if ((hitTic - m.LastCueTic) < FOV_FAIRNESS_TICS)
                return false;
        }

        return true;
    }

    // Light damage reaction: taking > 20% SpawnHealth in 1.0 s (35 tics) -> 70% chance to back off to cover for 1.5..3.0 s
    void OnMemberDamaged(Actor victim, int damage, PlayerPawn p, NRSoundPool pool)
    {
        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            if (m.Mob != victim || !victim || victim.Health <= 0) continue;

            if ((level.time - m.DmgWindowStartTic) > 35)
            {
                m.DmgWindowStartTic = level.time;
                m.DmgAccum = 0;
            }
            m.DmgAccum += damage;

            int thresh = max(1, int(ceil(victim.SpawnHealth() * 0.20)));
            if (m.DmgAccum > thresh && m.CoverTics <= 0)
            {
                m.DmgAccum = 0;
                if (FRandom[NRAICover](0.0, 1.0) < 0.70)
                {
                    m.HasEngageToken = false;
                    m.InWindupOrContact = false;
                    m.Role = NR_ROLE_COVER;
                    m.CoverTics = Random[NRAICover](COVER_MIN_TICS, COVER_MAX_TICS);
                    m.CoverPos = FindCoverPoint(m, p, pool);
                    m.GoalPos = m.CoverPos;
                    Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_COVER tic=%d squad=%d mob=%p tics=%d", level.time, SquadId, victim, m.CoverTics);
                }
            }
            break;
        }
    }

    Vector3 FindCoverPoint(NRSquadMemberState m, PlayerPawn p, NRSoundPool pool) const
    {
        if (!m || !m.Mob) return (0, 0, 0);
        double awayYaw = p ? (p.AngleTo(m.Mob)) : (m.Mob.Angle + 180.0);

        // Prefer stepping laterally behind a doorway jamb or corner out of player's direct line of sight
        for (int step = 0; step < 6; step++)
        {
            double delta = (step % 2 == 0 ? 1 : -1) * (35.0 + step * 20.0);
            Vector2 cand = m.Mob.Pos.XY + NRAIConst.Dir(awayYaw + delta, 112.0);
            if (m.Mob.CheckMove(cand))
                return (cand.X, cand.Y, m.Mob.Pos.Z);
        }
        Vector2 fallback = m.Mob.Pos.XY + NRAIConst.Dir(awayYaw, 80.0);
        return (fallback.X, fallback.Y, m.Mob.Pos.Z);
    }

    // Pinch-point Doorway Ambush & Side-Room Lure setup:
    // - Only after the player has met an Armature at least once (MetArmatureCount >= 1)
    // - At most once per 3 minutes (6300 tics)
    // - 1..2 Armatures posted 88..104 u off doorway centerline (24..40 u past the +/-64 u jamb) and 28 u deep into far room
    //   (validated with CheckMove + occluded from 160 u on approach side; rejects flush 128 u corridors)
    // - 1 Armature in an adjacent side room emitting periodic lure noise
    bool TrySetupDoorwayAmbush(PlayerPawn p, NRSoundPool pool)
    {
        if (!p || !pool || AmbushActive) return false;
        // A trap is a lost-contact plan, never a cancellation of a fair visible
        // melee wind-up. Keep committed attack/recovery timing intact.
        for(int k=0;k<Members.Size();k++){let a=LoopMob(Members[k].Mob);if(!a||a.Health<=0)continue;if(a.CheckSight(p)||Members[k].InWindupOrContact||a.Mode==2||a.Mode==6||a.Mode>=20)return false;}
        if (MetArmatureCount < 1) return false;
        if (LastAmbushTic > 0 && (level.time - LastAmbushTic) < AMBUSH_COOLDOWN_TICS) return false;
        if (Members.Size() < 2) return false;

        int pRoom = pool.FindRoom(p.Pos);
        if (pRoom < 0 || pRoom >= pool.Rooms.Size()) return false;

        let rm = pool.Rooms[pRoom];
        for (int i = 0; i < rm.PortalIds.Size(); i++)
        {
            int pid = rm.PortalIds[i];
            let portal = pool.Portals[pid];
            int farRoom = (portal.RoomU == pRoom) ? portal.RoomV : portal.RoomU;
            double signN = (portal.RoomU == pRoom) ? 1.0 : -1.0;
            Vector2 n = portal.NormalUV * signN;
            Vector2 t = (-n.Y, n.X); // Wall tangent

            // Verify farRoom has at least one other doorway into a side room for the lure
            int sidePortalId = -1;
            let farNode = pool.Rooms[farRoom];
            for (int k = 0; k < farNode.PortalIds.Size(); k++)
            {
                if (farNode.PortalIds[k] != pid)
                {
                    sidePortalId = farNode.PortalIds[k];
                    break;
                }
            }
            if (sidePortalId < 0) continue;

            // Find 1..2 valid jamb-cleared shoulder posts (88..104 u off doorway axis, 28 u into farRoom)
            Array<NRPoint> validPosts;
            for (int s = -1; s <= 1; s += 2)
            {
                for (int offIdx = 0; offIdx < 3; offIdx++)
                {
                    double latOff = 88.0 + offIdx * 8.0; // 24..40 u past +/-64 u door jamb
                    Vector2 cand = portal.Pos.XY + n * 28.0 + t * (s * latOff);
                    if (Members[0].Mob && Members[0].Mob.CheckMove(cand) && HiddenPost(portal.Pos.XY-n*160,cand,portal.Pos.Z))
                    {
                        validPosts.Push(NRAIConst.Point((cand.X, cand.Y, portal.Pos.Z)));
                        break;
                    }
                }
            }
            if (validPosts.Size() == 0) continue; // Rejects flush 128 u corridors without wall shoulders

            // Assign 1..2 ambushers and 1 side-room lure
            AmbushActive = true;
            ActiveAmbushPortalId = pid;
            LastAmbushTic = level.time;

            int postCount = min(validPosts.Size(), min(2, Members.Size() - 1));
            for (int mIdx = 0; mIdx < Members.Size(); mIdx++)
            {
                let m = Members[mIdx];
                m.HasEngageToken = false;
                if (mIdx < postCount)
                {
                    m.Role = NR_ROLE_AMBUSH_WAIT;
                    m.IdleMuted = true;
                    m.AmbushPortalId = pid;
                    m.AmbushPost = validPosts[mIdx].V;
                    m.GoalPos = validPosts[mIdx].V;
                }
                else if (mIdx == postCount)
                {
                    let sideP = pool.Portals[sidePortalId];
                    m.Role = NR_ROLE_AMBUSH_LURE;
                    m.IdleMuted = false;
                    m.AmbushPortalId = pid;
                    int sideRoom=sideP.RoomU==farRoom?sideP.RoomV:sideP.RoomU;Vector2 intoSide=sideP.Pos.XY+sideP.NormalUV*(sideP.RoomU==farRoom?64:-64);m.GoalPos=(intoSide.X,intoSide.Y,pool.Rooms[sideRoom].FloorZ);
                    m.LureNextPulseTic = level.time + 35;
                }
                else {m.Role=NR_ROLE_HOLD_EXIT;m.IdleMuted=true;m.GoalPos=m.Mob.Pos;}
            }
            Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_AMBUSH_SETUP tic=%d squad=%d portal=%d posts=%d", level.time, SquadId, pid, postCount);
            return true;
        }
        return false;
    }

    bool HiddenPost(Vector2 eye,Vector2 post,double z){let a=Members[0].Mob;FLineTraceData tr;Vector2 d=post-eye;return a.LineTrace(atan2(d.Y,d.X),d.Length(),0,TRF_ABSPOSITION|TRF_THRUACTORS,z+40,eye.X,eye.Y,tr)&&tr.Distance<d.Length()-1;}

    // Main per-tic squad coordination step
    void TickSquad(PlayerPawn p, NRSoundPool pool)
    {
        // Prune dead members
        for (int i = Members.Size() - 1; i >= 0; i--)
        {
            if (!Members[i].Mob || Members[i].Mob.Health <= 0)
                Members.Delete(i);
        }
        if (Members.Size() == 0 || !p || p.Health <= 0) return;

        UpdatePlayerFOVTracking(p);

        // Handle active doorway ambush state
        if (AmbushActive && ActiveAmbushPortalId >= 0 && ActiveAmbushPortalId < pool.Portals.Size())
        {
            let portal = pool.Portals[ActiveAmbushPortalId];
            double pDistToDoor = (p.Pos.XY - portal.Pos.XY).Length();

            // Lure member emits periodic ceramic tap in side room
            for (int i = 0; i < Members.Size(); i++)
            {
                let m = Members[i];
                if (m.Role == NR_ROLE_AMBUSH_LURE && level.time >= m.LureNextPulseTic)
                {
                    m.LureNextPulseTic = level.time + 70;
                    m.Mob.A_StartSound("loop/tick", CHAN_VOICE, CHANF_OVERLAP, 0.85, ATTN_NORM, 1.0);
                    pool.EmitSound(m.Mob, m.Mob.Pos, pool.FindRoom(m.Mob.Pos), NRAIConst.RAD_LURE, NR_SND_LURE, 24, false);
                }
            }

            // Trigger strike when player is within 48 u of threshold
            bool posted=false;for(int k=0;k<Members.Size();k++)if(Members[k].Role==NR_ROLE_AMBUSH_WAIT&&(Members[k].Mob.Pos.XY-Members[k].AmbushPost.XY).Length()<24)posted=true;
            if (posted&&pDistToDoor <= AMBUSH_STRIKE_DIST)
            {
                AmbushActive = false;
                SquadAwake = true;
                SquadFirstFoundTic = level.time;
                for (int i = 0; i < Members.Size(); i++)
                {
                    let m = Members[i];
                    m.IdleMuted = false;
                    m.Role = (i == 0) ? NR_ROLE_ENGAGE : NR_ROLE_FLANK;
                    if (m.Memory)
                    {
                        m.Memory.HasLKP = true;
                        m.Memory.LKP = p.Pos;
                        m.Memory.LKPUntilTic = level.time + NRAIConst.MEM_ARMATURE_TICS;
                    }
                }
                Members[0].Role = NR_ROLE_ENGAGE;
                EmitCommittedBark(Members[0], NR_BARK_FOUND_YOU, pool);
                Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_AMBUSH_STRIKE tic=%d squad=%d dist=%.1f", level.time, SquadId, pDistToDoor);
            }
            return;
        }

        // Check perception across all members to wake squad or refresh shared LKP
        bool anyDirectSight = false;
        bool anyHasLKP = false;
        Vector3 sharedLKP = p.Pos;
        int sharedLKPRoom = pool ? pool.FindRoom(p.Pos) : 0;

        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            bool directSight = false, justDetected = false;
            if (m.Memory && m.Memory.UpdatePerception(p, pool, directSight, justDetected))
            {
                anyHasLKP = true;
                sharedLKP = m.Memory.LKP;
                sharedLKPRoom = m.Memory.LKPRoom;
                if (directSight) anyDirectSight = true;
            }
        }

        if (anyHasLKP && !SquadAwake)
        {
            SquadAwake = true;
            SquadFirstFoundTic = level.time;
            MetArmatureCount++;

            // Commit to notice pause first, then emit BARK_FOUND_YOU (>= 0.6 s before first attack)
            for (int i = 0; i < Members.Size(); i++)
            {
                if(NRAIDirector.Flag('nr_ai_menace')){let d=NRAIDirector.Get();if(!d.Menace.FirstEncounterCompleted[0]&&d.Menace.LessonActor[0]!=Members[i].Mob)continue;}
                Members[i].Role = NR_ROLE_NOTICE_PAUSE;
                Members[i].NoticePauseTics = FOUND_YOU_LEAD_TICS;
                if (Members[i].Memory)
                {
                    Members[i].Memory.HasLKP = true;
                    Members[i].Memory.LKP = sharedLKP;
                    Members[i].Memory.LKPRoom = sharedLKPRoom;
                    Members[i].Memory.LKPUntilTic = level.time + NRAIConst.MEM_ARMATURE_TICS;
                }
            }
            EmitCommittedBark(Members[0], NR_BARK_FOUND_YOU, pool);
            return;
        }

        if(!anyHasLKP){SquadAwake=false;for(int k=0;k<Members.Size();k++){Members[k].HasEngageToken=false;Members[k].Role=NR_ROLE_IDLE;}return;}

        // If player broke contact and all members entered search, emit BARK_LOST_YOU once after committing to search
        if (!anyDirectSight && anyHasLKP)
        {
            bool newlySearching = false;
            for (int i = 0; i < Members.Size(); i++)
            {
                let m = Members[i];
                m.HasEngageToken = false;
                if (m.Role != NR_ROLE_SEARCH && m.CoverTics <= 0)
                {
                    m.Role = NR_ROLE_SEARCH;
                    newlySearching = true;
                }
            }
            if (newlySearching)
                EmitCommittedBark(Members[0], NR_BARK_LOST_YOU, pool);
            return;
        }

        // Step notice pause & cover timers
        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            if (m.NoticePauseTics > 0) m.NoticePauseTics--;
            if (m.CoverTics > 0)
            {
                m.CoverTics--;
                m.HasEngageToken = false;
            }
        }

        // Enforce engage token cap (max 2, or max 1 when player HP < 40)
        int maxTokens = GetMaxEngageTokens(p);
        int activeTokens = 0;
        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            if (m.HasEngageToken)
            {
                if (activeTokens < maxTokens && m.CoverTics <= 0)
                {
                    activeTokens++;
                }
                else
                {
                    // Preempt surplus token immediately when player HP drops < 40
                    m.HasEngageToken = false;
                    m.InWindupOrContact = false;
                    let actor=LoopMob(m.Mob);if(actor&&(actor.Mode==2||actor.Mode==6||actor.Mode==20||actor.Mode==21)){Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_TOKEN_REVOKE tic=%d id=%d mode=%d clock=%d",level.time,actor.MobId,actor.Mode,actor.Clock);actor.Mode=0;actor.Clock=0;}
                    m.Role = NR_ROLE_FLANK;
                }
            }
        }

        // Allocate free tokens to closest ready members
        while (activeTokens < maxTokens)
        {
            int bestIdx = -1;
            double bestDist = 1e9;
            for (int i = 0; i < Members.Size(); i++)
            {
                let m = Members[i];
                if (!m.Memory.HasLKP || m.HasEngageToken || m.CoverTics > 0 || m.NoticePauseTics > 0) continue;
                double d = m.Mob.Distance2D(p);
                if (d < bestDist)
                {
                    bestDist = d;
                    bestIdx = i;
                }
            }
            if (bestIdx < 0) break;

            let chosen = Members[bestIdx];
            chosen.HasEngageToken = true;
            chosen.Role = NR_ROLE_ENGAGE;
            chosen.GoalPos = chosen.Memory.LKP;
            EmitCommittedBark(chosen, NR_BARK_ENGAGING, pool);
            activeTokens++;
        }

        // Compute primary engager angle around player for non-token flankers (60..150 deg at 96..192 u)
        double primaryAng = p.Angle;
        for (int i = 0; i < Members.Size(); i++)
        {
            if (Members[i].HasEngageToken)
            {
                primaryAng = p.AngleTo(Members[i].Mob);
                break;
            }
        }

        int flankOrdinal = 0;
        int pRoom = pool ? pool.FindRoom(p.Pos) : 0;
        for (int i = 0; i < Members.Size(); i++)
        {
            let m = Members[i];
            if (m.HasEngageToken)
            {
                m.GoalPos = m.Memory.LKP;
                continue;
            }
            if (m.CoverTics > 0 || m.NoticePauseTics > 0) continue;

            flankOrdinal++;
            // Commit a reachable slot long enough to arrive; don't chase a rotating
            // goal every tic as the primary attacker moves around the player.
            if(level.time<m.GoalUntil&&(p.Pos.XY-m.GoalAnchor.XY).Length()<48&&(m.Role==NR_ROLE_FLANK||m.Role==NR_ROLE_HOLD_EXIT))continue;
            // First 2 non-token members take distinct reachable 60..150 degree flank slots;
            // additional non-token members or obstructed flankers hold the nearest doorway exit socket.
            bool assignedFlank = false;
            if (flankOrdinal <= 2)
            {
                // Pick the closest distinct flank in the accepted 60..150 degree
                // band. A fixed +95 first slot forced actors through the engage pack.
                Vector2 chosen;double bestCost=1e12;
                for(int side=0;side<2;side++)for(int turn=0;turn<7;turn++)for(int rTry=0;rTry<3;rTry++){
                    double targetAng=primaryAng+(side==0?1:-1)*(60+turn*15);
                    Vector2 cand=p.Pos.XY+NRAIConst.Dir(targetAng,108+rTry*32);
                    double cost=(cand-m.Mob.Pos.XY).Length();if(cost>=bestCost||cost>190||!m.Mob.CheckMove(cand))continue;
                    bool distinct=true;for(int j=0;j<i;j++)if(Members[j].Role==NR_ROLE_FLANK&&!Members[j].HasEngageToken){Vector2 other=Members[j].GoalPos.XY-p.Pos.XY;if(abs(Actor.deltaangle(targetAng,atan2(other.Y,other.X)))<60)distinct=false;}
                    if(!distinct)continue;chosen=cand;bestCost=cost;
                }
                if(bestCost<1e12){bool wasFlanking=m.Role==NR_ROLE_FLANK;m.Role=NR_ROLE_FLANK;m.GoalPos=(chosen.X,chosen.Y,p.Pos.Z);m.GoalUntil=level.time+140;m.GoalAnchor=p.Pos;if(!wasFlanking)EmitCommittedBark(m,NR_BARK_FLANKING,pool);assignedFlank=true;}

            }

            if (!assignedFlank)
            {
                // Hold nearest room exit socket
                m.Role = NR_ROLE_HOLD_EXIT;
                m.GoalPos = FindNearestRoomExit(m.Mob.Pos, pRoom, pool);m.GoalUntil=level.time+140;m.GoalAnchor=p.Pos;
            }
        }
    }

    Vector3 FindNearestRoomExit(Vector3 fromPos, int roomId, NRSoundPool pool) const
    {
        if (!pool || roomId < 0 || roomId >= pool.Rooms.Size())
            return fromPos;
        let rm = pool.Rooms[roomId];
        double bestDist = 1e9;
        Vector3 bestPos = rm.Center;
        for (int i = 0; i < rm.PortalIds.Size(); i++)
        {
            let portal = pool.Portals[rm.PortalIds[i]];
            double d = (portal.Pos.XY - fromPos.XY).Length();
            if (d < bestDist)
            {
                bestDist = d;
                bestPos = portal.Pos;
            }
        }
        return bestPos;
    }
}
