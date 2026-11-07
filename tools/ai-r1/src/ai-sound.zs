// ============================================================================
// ai-sound.zs — World Sound-Event Pool, Acoustic Room-Portal Graph, Hearing,
// Rear-Sense & Last-Known-Position (LKP) Search for Null Run (UZDoom 5.0.3)
//
// Job: 20261106-221454-argon-ai-design-r1
// Replaces C5Enemy.Notice()'s MoveNoise * 180 approximation and LoopMob's
// unconditional wakeup with a 64-slot world sound pool attenuated along the
// room-doorway graph.
// ============================================================================

enum ENRSoundKind
{
    NR_SND_NONE     = 0,
    NR_SND_CROUCH   = 1, // 28 u (or 48 u spec; see REVIEW.md #2)
    NR_SND_WALK     = 2, // 160 u (careful walk ~2.65 m/s)
    NR_SND_RUN      = 3, // 352 u (brisk walk / run ~4.0 m/s)
    NR_SND_FALL     = 4, // 256 u (step/ledge landing)
    NR_SND_M74      = 5, // 800 u + 105-tic (3 s) combat deafness window
    NR_SND_MACE     = 6, // 448 u (Mag-Mace swing / impact)
    NR_SND_DOOR     = 7, // 320 u (door / latch / valve activation)
    NR_SND_SERVICE  = 8, // 96 u  (reload / service / med-stitch)
    NR_SND_LURE     = 9, // 192 u (Armature side-room ambush lure tap)
    NR_SND_BARK     = 10 // 256 u (Armature squad vocal/ceramic cue)
};

enum ENRCreatureArchetype
{
    NR_ARCH_ARMATURE = 0,
    NR_ARCH_OCCLUDER = 1,
    NR_ARCH_VISITOR  = 2,
    NR_ARCH_HOLLOW   = 3,
    NR_ARCH_STONE    = 4
};

class NRPoint play {Vector3 V;}
class NRAIConst play
{
 static NRPoint Point(Vector3 v){let p=new('NRPoint');p.V=v;return p;}
 static double AbsAng(double a,double b){return abs(Actor.deltaangle(a,b));}
 static Vector2 Dir(double a,double len=1){return (cos(a)*len,sin(a)*len);}
    // Base sound radii in map units (32 u = 1 m)
    const RAD_CROUCH_TUNED = 28.0;  // Keeps crouch < 48 u rear-sense for Visitor (28 * 1.25 = 35 u)
    const RAD_CROUCH_SPEC  = 48.0;  // Raw spec value (see REVIEW.md #2)
    const RAD_WALK         = 160.0;
    const RAD_RUN          = 352.0;
    const RAD_FALL         = 256.0;
    const RAD_M74          = 800.0;
    const RAD_MACE         = 448.0;
    const RAD_DOOR         = 320.0;
    const RAD_SERVICE      = 96.0;
    const RAD_LURE         = 192.0;

    // Hearing sensitivities
    const SENS_VISITOR     = 1.25;
    const SENS_ARMATURE    = 1.00;
    const SENS_OCCLUDER    = 0.80;

    // Attenuation factors
    const ATTEN_CLOSED_DOOR   = 0.50;
    const ATTEN_ROOM_BOUNDARY = 0.75;
    const ATTEN_GUNFIRE_DAMP  = 0.55; // Applied to footsteps for 3 s (105 tics) after M74 shot
    const GUNFIRE_WINDOW_TICS = 105;

    // LKP Memory persistence (35 Hz tics)
    const MEM_ARMATURE_TICS = 700;  // 20 s
    const MEM_VISITOR_TICS  = 1400; // 40 s
    const MEM_OCCLUDER_TICS = 280;  // 8 s

    // Search budgets (35 Hz tics)
    const SEARCH_ARM_MIN_TICS = 525;  // 15 s
    const SEARCH_ARM_MAX_TICS = 1050; // 30 s
    const SEARCH_VIS_MIN_TICS = 1050; // 30 s
    const SEARCH_VIS_MAX_TICS = 3150; // 90 s

    // Rear-sense & investigation latency
    const REAR_SENSE_DIST     = 48.0;
    const REAR_SENSE_HALF_ANG = 120.0; // > 120 deg off facing = rear 120-deg cone
    const REAR_SENSE_TICS     = 35;    // 1.0 s
    const SOUND_COMMIT_TICS   = 12;    // 0.34 s (< 2.0 s target)
}

class NRSoundEvent play
{
    Vector3 Pos;
    int RoomId;
    double BaseRadius;
    int Kind;
    Actor Source;
    bool FromPlayer;
    int CreatedTic;
    int ExpireTic;
}

class NRRoomPortal play
{
    int EdgeId;
    int RoomU;
    int RoomV;
    Vector3 Pos;
    Vector2 NormalUV;
    Sector DoorSector;
    bool ForcedClosed;
    bool RoomBoundary,DoorSlab;
    Line PortalLine;

    bool IsClosed() const
    {
        if (ForcedClosed) return true;
        if(PortalLine&&PortalLine.frontsector&&PortalLine.backsector){double c=min(PortalLine.frontsector.ceilingplane.ZAtPoint(Pos.XY),PortalLine.backsector.ceilingplane.ZAtPoint(Pos.XY));double f=max(PortalLine.frontsector.floorplane.ZAtPoint(Pos.XY),PortalLine.backsector.floorplane.ZAtPoint(Pos.XY));return c-f<40;}
        if (!DoorSector) return false;
        double openH = DoorSector.ceilingplane.ZAtPoint(Pos.XY) - DoorSector.floorplane.ZAtPoint(Pos.XY);
        return openH < 40.0;
    }
}

class NRRoomNode play
{
    int RoomId;
    Array<int> SectorIds;
    Vector3 Center;
    double MinX, MaxX, MinY, MaxY;
    double FloorZ, CeilZ;
    Array<int> PortalIds;
    Array<int> NeighborRooms;
}

// ============================================================================
// NRSoundPool — 64-slot world sound pool + room-portal acoustic pathfinder
// ============================================================================
class NRSoundPool play
{
    Vector3 HeardPos;int HeardRoom,HeardKind;Actor HeardSource;
    const MAX_SOUND_EVENTS = 64;
    Array<NRSoundEvent> Events;
    Array<NRRoomNode> Rooms;
    Array<NRRoomPortal> Portals;
    int LastPlayerGunfireTic;
    bool UseSpecCrouch48; // False = tuned 28 u; True = spec 48 u

    void InitFromLevel()
    {
        Events.Clear();
        Rooms.Clear();
        Portals.Clear();
        LastPlayerGunfireTic = -9999;
        UseSpecCrouch48 = CVar.GetCVar('nr_ai_crouch48').GetBool();

        // Discover rooms from level sectors or LoopRun/NRDirector conventions.
        // Group contiguous playable sectors into room nodes and detect doorway portals
        // (two-sided lines with length in [96..160] or shared ceiling drops).
        if(!NRAIGraph.Load(self))BuildSectorRoomGraph();
    }

    void BuildSectorRoomGraph()
    {
        // Build initial coarse room nodes from non-tiny playable sectors
        int nextRoomId = 0;
        Array<int> secToRoom;
        secToRoom.Resize(level.Sectors.Size());
        for (int i = 0; i < level.Sectors.Size(); i++) secToRoom[i] = -1;

        for (int i = 0; i < level.Sectors.Size(); i++)
        {
            Sector s = level.Sectors[i];
            if (s.Lines.Size() < 3) continue;
            double minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
            for (int l = 0; l < s.Lines.Size(); l++)
            {
                Vector2 v1 = s.Lines[l].v1.p;
                Vector2 v2 = s.Lines[l].v2.p;
                minX = min(minX, min(v1.X, v2.X));
                maxX = max(maxX, max(v1.X, v2.X));
                minY = min(minY, min(v1.Y, v2.Y));
                maxY = max(maxY, max(v1.Y, v2.Y));
            }
            if ((maxX-minX)<1 || (maxY-minY)<1)continue;

            let node = new('NRRoomNode');
            node.RoomId = nextRoomId;node.SectorIds.Push(i);
            node.MinX = minX;
            node.MaxX = maxX;
            node.MinY = minY;
            node.MaxY = maxY;
            node.FloorZ = s.floorplane.ZAtPoint((s.centerspot.X, s.centerspot.Y));
            node.CeilZ = s.ceilingplane.ZAtPoint((s.centerspot.X, s.centerspot.Y));
            node.Center = (s.centerspot.X, s.centerspot.Y, node.FloorZ);
            Rooms.Push(node);
            secToRoom[i] = nextRoomId;
            nextRoomId++;
        }

        // Fallback single room if map has no large sectors
        if (Rooms.Size() == 0)
        {
            let fallback = new('NRRoomNode');
            fallback.RoomId = 0;
            fallback.MinX = -4096; fallback.MaxX = 4096;
            fallback.MinY = -4096; fallback.MaxY = 4096;
            fallback.Center = (0, 0, 0);
            Rooms.Push(fallback);
            return;
        }

        // Connect adjacent rooms across two-sided doorway lines (width <= 192 u)
        int edgeId = 0;
        for (int i = 0; i < level.Lines.Size(); i++)
        {
            Line ln = level.Lines[i];
            if (!ln.frontsector || !ln.backsector) continue;
            int ru = secToRoom[ln.frontsector.Index()];
            int rv = secToRoom[ln.backsector.Index()];
            if (ru < 0 || rv < 0 || ru == rv) continue;

            double len = ln.delta.Length();
            if(len<1)continue;

            // Check if a portal between ru and rv already exists nearby
            Vector2 mid = ln.v1.p + ln.delta * 0.5;
            bool dup = false;
            for (int p = 0; p < Portals.Size(); p++)
            {
                if (((Portals[p].RoomU == ru && Portals[p].RoomV == rv) ||
                     (Portals[p].RoomU == rv && Portals[p].RoomV == ru)) &&
                    (Portals[p].Pos.XY - mid).Length() < 96.0)
                {
                    dup = true;
                    break;
                }
            }
            if (dup) continue;

            let portal = new('NRRoomPortal');
            portal.EdgeId = edgeId++;
            portal.RoomU = ru;
            portal.RoomV = rv;
            double fz = ln.frontsector.floorplane.ZAtPoint(mid);
            portal.Pos = (mid.X, mid.Y, fz);
            Vector2 diff = Rooms[rv].Center.XY - Rooms[ru].Center.XY;
            double dlen = diff.Length();
            portal.NormalUV = dlen > 1.0 ? diff / dlen : (1.0, 0.0);
            double ff=ln.frontsector.floorplane.ZAtPoint(mid),bf=ln.backsector.floorplane.ZAtPoint(mid);double fc=ln.frontsector.ceilingplane.ZAtPoint(mid),bc=ln.backsector.ceilingplane.ZAtPoint(mid);
            portal.PortalLine=ln;portal.DoorSector=fc-ff<bc-bf?ln.frontsector:ln.backsector;
            portal.DoorSlab=min(fc-ff,bc-bf)<40||portal.DoorSector.SeqName!='';
            portal.RoomBoundary=portal.DoorSlab||(abs(fc-bc)>=32&&abs(ff-bf)<8)||abs(ff-bf)>=64;
            Portals.Push(portal);

            Rooms[ru].PortalIds.Push(portal.EdgeId);
            Rooms[ru].NeighborRooms.Push(rv);
            Rooms[rv].PortalIds.Push(portal.EdgeId);
            Rooms[rv].NeighborRooms.Push(ru);
        }
    }

    int FindRoom(Vector3 pos, int hintRoom = -1) const
    {
        if (Rooms.Size() == 0) return 0;
        int si=level.PointInSector(pos.XY).Index();for(int r=0;r<Rooms.Size();r++)for(int k=0;k<Rooms[r].SectorIds.Size();k++)if(Rooms[r].SectorIds[k]==si)return r;
        if (hintRoom >= 0 && hintRoom < Rooms.Size())
        {
            let hr = Rooms[hintRoom];
            if (pos.X >= hr.MinX && pos.X <= hr.MaxX && pos.Y >= hr.MinY && pos.Y <= hr.MaxY)
                return hintRoom;
        }
        int bestId = 0;
        double bestDist = 1e12;
        for (int i = 0; i < Rooms.Size(); i++)
        {
            let rm = Rooms[i];
            if (pos.X >= rm.MinX && pos.X <= rm.MaxX && pos.Y >= rm.MinY && pos.Y <= rm.MaxY)
            {
                double dz = abs(pos.Z - rm.FloorZ);
                if (dz < bestDist)
                {
                    bestDist = dz;
                    bestId = i;
                }
            }
        }
        if (bestDist < 1e11) return bestId;

        for (int i = 0; i < Rooms.Size(); i++)
        {
            double d = (pos - Rooms[i].Center).Length();
            if (d < bestDist)
            {
                bestDist = d;
                bestId = i;
            }
        }
        return bestId;
    }

    // BFS shortest doorway chain between startRoom and goalRoom
    bool ShortestPortalPath(int startRoom, int goalRoom, out Array<int> outPortals, out Array<int> outRooms) const
    {
        outPortals.Clear();
        outRooms.Clear();
        if (startRoom < 0 || goalRoom < 0 || startRoom >= Rooms.Size() || goalRoom >= Rooms.Size())
            return false;
        if (startRoom == goalRoom)
        {
            outRooms.Push(startRoom);
            return true;
        }

        int n = Rooms.Size();
        Array<int> prevRoom;
        Array<int> prevPortal;
        Array<int> queue;
        prevRoom.Resize(n);
        prevPortal.Resize(n);
        for (int i = 0; i < n; i++)
        {
            prevRoom[i] = -1;
            prevPortal[i] = -1;
        }

        prevRoom[startRoom] = startRoom;
        queue.Push(startRoom);
        int head = 0;
        bool found = false;

        while (head < queue.Size())
        {
            int cur = queue[head++];
            if (cur == goalRoom)
            {
                found = true;
                break;
            }
            let rm = Rooms[cur];
            for (int i = 0; i < rm.NeighborRooms.Size(); i++)
            {
                int nb = rm.NeighborRooms[i];
                int pid = rm.PortalIds[i];
                if (prevRoom[nb] < 0)
                {
                    prevRoom[nb] = cur;
                    prevPortal[nb] = pid;
                    queue.Push(nb);
                }
            }
        }

        if (!found) return false;

        Array<int> revPortals;
        Array<int> revRooms;
        int step = goalRoom;
        while (step != startRoom)
        {
            revRooms.Push(step);
            revPortals.Push(prevPortal[step]);
            step = prevRoom[step];
        }
        revRooms.Push(startRoom);

        for (int i = revRooms.Size() - 1; i >= 0; i--) outRooms.Push(revRooms[i]);
        for (int i = revPortals.Size() - 1; i >= 0; i--) outPortals.Push(revPortals[i]);
        return true;
    }

    // Computes acoustic path distance along doorway sockets (prevents 2D Euclidean wall-bleed)
    double AcousticDistance(Vector3 src, int srcRoom, Vector3 dst, int dstRoom,
                            out int outHops, out int outClosedDoors) const
    {
        outHops = 0;
        outClosedDoors = 0;
        if (srcRoom == dstRoom)
            return (dst.XY - src.XY).Length();

        Array<int> portalPath;
        Array<int> roomPath;
        if (!ShortestPortalPath(srcRoom, dstRoom, portalPath, roomPath) || portalPath.Size() == 0)
        {
            // Disconnected graph fallback: treat as 3-hop attenuated distance if within same map
            outHops = 99;
            return 1e12;
        }

        outHops = 0;Sector lastClosed,lastBoundary;
        double totalDist = 0.0;
        Vector2 cur = src.XY;
        for (int i = 0; i < portalPath.Size(); i++)
        {
            let p = Portals[portalPath[i]];
            totalDist += (p.Pos.XY - cur).Length();
            cur = p.Pos.XY;
            if(p.RoomBoundary&&(!p.DoorSlab||p.DoorSector!=lastBoundary)){outHops++;lastBoundary=p.DoorSector;}
            if(p.IsClosed()&&(!p.DoorSector||p.DoorSector!=lastClosed)){outClosedDoors++;lastClosed=p.DoorSector;}
        }
        totalDist += (dst.XY - cur).Length();
        return totalDist;
    }

    void EmitSound(Actor source, Vector3 pos, int roomId, double baseRadius,
                   int kind, int ttlTics = 18, bool fromPlayer = true)
    {
        if (roomId < 0) roomId = FindRoom(pos);
        if (kind == NR_SND_M74 && fromPlayer)
            LastPlayerGunfireTic = level.time;

        // Coalesce with existing recent sound of the same kind in the same room within 32 u
        for (int i = 0; i < Events.Size(); i++)
        {
            let ev = Events[i];
            if (ev.Kind == kind && ev.RoomId == roomId && (ev.Pos.XY - pos.XY).Length() < 32.0)
            {
                ev.Pos = pos;
                ev.BaseRadius = max(ev.BaseRadius, baseRadius);
                ev.Source = source;
                ev.CreatedTic = level.time;
                ev.ExpireTic = level.time + ttlTics;
                return;
            }
        }

        if (Events.Size() >= MAX_SOUND_EVENTS)
            Events.Delete(0);

        let ev = new('NRSoundEvent');
        ev.Pos = pos;
        ev.RoomId = roomId;
        ev.BaseRadius = baseRadius;
        ev.Kind = kind;
        ev.Source = source;
        ev.FromPlayer = fromPlayer;
        ev.CreatedTic = level.time;
        ev.ExpireTic = level.time + ttlTics;
        Events.Push(ev);
    }

    void TickPool()
    {
        for (int i = Events.Size() - 1; i >= 0; i--)
        {
            if (Events[i].ExpireTic <= level.time)
                Events.Delete(i);
        }
    }

    // Samples player movement/landing noise directly from velocity & crouch/run state,
    // fixing LoopPlayer's hardcoded MoveNoise=0.45 and C5Enemy.Notice()'s MoveNoise > 1 bug.
    void SamplePlayerNoise(PlayerPawn p, bool isBriskRunning, bool didLandStep)
    {
        if (!p || p.Health <= 0) return;
        int pRoom = FindRoom(p.Pos);

        if (didLandStep)
        {
            EmitSound(p, p.Pos, pRoom, NRAIConst.RAD_FALL, NR_SND_FALL, 20, true);
            return;
        }

        double speed2d = p.Vel.XY.Length();
        if (speed2d < 0.25) return; // Standing still

        // Emit footstep pulses every 10 tics so pool stays fresh without per-tic spam
        if ((level.time % 10) != 0) return;

        bool crouched = (p.player && p.player.crouchfactor < 0.75);
        if (crouched)
        {
            double rad = UseSpecCrouch48 ? NRAIConst.RAD_CROUCH_SPEC : NRAIConst.RAD_CROUCH_TUNED;
            EmitSound(p, p.Pos, pRoom, rad, NR_SND_CROUCH, 14, true);
        }
        else if (isBriskRunning || speed2d > 3.1)
        {
            EmitSound(p, p.Pos, pRoom, NRAIConst.RAD_RUN, NR_SND_RUN, 18, true);
        }
        else
        {
            EmitSound(p, p.Pos, pRoom, NRAIConst.RAD_WALK, NR_SND_WALK, 16, true);
        }
    }

    // Evaluates all active sound events for a listener creature, applying sensitivity,
    // closed-door halving (0.5^closed), room-boundary decay (0.75^hops), and the 3s gunfire window.
    bool HearBest(Actor listener, int listenerRoom, double sensitivity)
    {
        HeardPos = (0, 0, 0);
        HeardRoom = -1;
        HeardKind = NR_SND_NONE;
        HeardSource = null;
        if (!listener) return false;

        if (listenerRoom < 0) listenerRoom = FindRoom(listener.Pos);
        bool inGunfireWindow = (level.time - LastPlayerGunfireTic) <= NRAIConst.GUNFIRE_WINDOW_TICS;

        double bestMargin = -1.0;
        NRSoundEvent bestEv = null;

        for (int i = 0; i < Events.Size(); i++)
        {
            let ev = Events[i];
            if (ev.ExpireTic <= level.time) continue;
            if (ev.Source == listener || !ev.FromPlayer) continue;

            double effSens = sensitivity;
            if (inGunfireWindow && (ev.Kind == NR_SND_CROUCH || ev.Kind == NR_SND_WALK))
                effSens *= NRAIConst.ATTEN_GUNFIRE_DAMP;

            int hops = 0, closedDoors = 0;
            double dist = AcousticDistance(ev.Pos, ev.RoomId, listener.Pos, listenerRoom, hops, closedDoors);

            double atten = 1.0;
            for (int h = 0; h < hops; h++) atten *= NRAIConst.ATTEN_ROOM_BOUNDARY;
            for (int c = 0; c < closedDoors; c++) atten *= NRAIConst.ATTEN_CLOSED_DOOR;

            double effRadius = ev.BaseRadius * effSens * atten;
            if (dist <= effRadius)
            {
                double margin = effRadius - dist;
                if (margin > bestMargin)
                {
                    bestMargin = margin;
                    bestEv = ev;
                }
            }
        }

        if (bestEv)
        {
            HeardPos = bestEv.Pos;
            HeardRoom = bestEv.RoomId;
            HeardKind = bestEv.Kind;
            HeardSource = bestEv.Source;
            return true;
        }
        return false;
    }
}

// ============================================================================
// NRSensorMemory — Per-creature LKP memory, rear-sense & sub-optimal search
// ============================================================================
class NRSensorMemory play
{
    Vector3 SearchGoal;bool SearchPause;
    Actor Owner;
    int Archetype;
    int CurrentRoom;
    Vector3 SpawnPost;
    int SpawnRoom;

    bool HasLKP;
    Vector3 LKP;
    int LKPRoom;
    int LKPUntilTic;
    int LastSeenTic;
    int PendingSoundTic;
    Vector3 PendingSoundPos;
    int PendingSoundRoom;

    int RearSenseTics;

    // Search state
    bool InSearch;
    int SearchEndTic;
    int SearchIdx;
    int SpotPauseTics;
    Array<NRPoint> SearchPts;
    Array<int> SearchSpotFlags;

    void Init(Actor a, int arch, NRSoundPool pool)
    {
        Owner = a;
        Archetype = arch;
        SpawnPost = a ? a.Pos : (0, 0, 0);
        SpawnRoom = (a && pool) ? pool.FindRoom(a.Pos) : 0;
        CurrentRoom = SpawnRoom;
        HasLKP = false;
        InSearch = false;
        RearSenseTics = 0;
        PendingSoundTic = -1;
    }

    double GetSensitivity() const
    {
        if (Archetype == NR_ARCH_VISITOR) return NRAIConst.SENS_VISITOR;
        if (Archetype == NR_ARCH_OCCLUDER) return NRAIConst.SENS_OCCLUDER;
        return NRAIConst.SENS_ARMATURE;
    }

    int GetMemoryDurationTics() const
    {
        if (Archetype == NR_ARCH_VISITOR) return NRAIConst.MEM_VISITOR_TICS;
        if (Archetype == NR_ARCH_OCCLUDER) return NRAIConst.MEM_OCCLUDER_TICS;
        return NRAIConst.MEM_ARMATURE_TICS;
    }

    // Updates sight, rear-sense (48 u within 1.0 s), and world sound hearing.
    // Returns true if the creature has an active target/LKP to act on.
    bool UpdatePerception(PlayerPawn p, NRSoundPool pool, out bool outDirectSight, out bool outJustDetected)
    {
        outDirectSight = false;
        outJustDetected = false;
        if (!Owner || Owner.Health <= 0 || !p || p.Health <= 0 || !pool)
            return false;

        CurrentRoom = pool.FindRoom(Owner.Pos, CurrentRoom);
        int pRoom = pool.FindRoom(p.Pos);

        double dist2D = Owner.Distance2D(p);
        double relAng = NRAIConst.AbsAng(Owner.Angle, Owner.AngleTo(p));
        bool canSee = (dist2D <= 960.0) && (relAng <= 80.0) && Owner.CheckSight(p);

        // 1. Direct visual acquisition
        if (canSee)
        {
            let director=NRAIDirector.Get();if(!HasLKP&&NRAIDirector.Flag('nr_ai_menace')&&director&&!director.Menace.Admit(self,director.Memories))return false;
            if (!HasLKP) outJustDetected = true;
            outDirectSight = true;
            HasLKP = true;
            LKP = p.Pos;
            LKPRoom = pRoom;
            LastSeenTic = level.time;
            LKPUntilTic = level.time + GetMemoryDurationTics();
            InSearch = false;
            PendingSoundTic = -1;
            RearSenseTics = 0;
            return true;
        }

        // 2. Rear-sense check: silent player within 48 u behind (> 120 deg off facing) detected within 35 tics (1.0 s)
        if (dist2D <= NRAIConst.REAR_SENSE_DIST && relAng > NRAIConst.REAR_SENSE_HALF_ANG && Owner.CheckSight(p))
        {
            RearSenseTics++;
            if (RearSenseTics >= NRAIConst.REAR_SENSE_TICS)
            {
                let director=NRAIDirector.Get();if(!HasLKP&&NRAIDirector.Flag('nr_ai_menace')&&director&&!director.Menace.Admit(self,director.Memories))return false;
                if (!HasLKP) outJustDetected = true;
                HasLKP = true;
                LKP = p.Pos;
                LKPRoom = pRoom;
                LKPUntilTic = level.time + GetMemoryDurationTics();
                InSearch = false;
                RearSenseTics = 0;
                return true;
            }
        }
        else
        {
            RearSenseTics = max(0, RearSenseTics - 1);
        }

        // 3. World sound pool query (commits within SOUND_COMMIT_TICS = 12 tics < 2.0 s)
        Vector3 heardPos;
        int heardRoom, heardKind;
        Actor heardSrc;
        if (pool.HearBest(Owner, CurrentRoom, GetSensitivity()))
        {
            PendingSoundPos = pool.HeardPos;
            PendingSoundRoom = pool.HeardRoom;
            if (PendingSoundTic < 0)
                PendingSoundTic = level.time + NRAIConst.SOUND_COMMIT_TICS;
        }

        if (PendingSoundTic >= 0 && level.time >= PendingSoundTic)
        {
            let director=NRAIDirector.Get();if(!HasLKP&&NRAIDirector.Flag('nr_ai_menace')&&director&&!director.Menace.Admit(self,director.Memories))return false;
            if (!HasLKP) outJustDetected = true;
            HasLKP = true;
            if((LKP.XY-PendingSoundPos.XY).Length()>32||LKPRoom!=PendingSoundRoom)InSearch=false;
            LKP = PendingSoundPos;
            LKPRoom = PendingSoundRoom;
            LKPUntilTic = level.time + GetMemoryDurationTics();
            PendingSoundTic = -1;
            if(!InSearch)BeginSearchAroundLKP(pool);
            return true;
        }

        // 4. Active LKP memory / ongoing search
        if (HasLKP)
        {
            if (level.time <= LKPUntilTic || (InSearch&&level.time<SearchEndTic))
            {
                if (!InSearch && (level.time - LastSeenTic) > 18)
                    BeginSearchAroundLKP(pool);
                return true;
            }
            HasLKP = false;
            InSearch = false;
        }
        return false;
    }

    // Builds 4..8 search points around LKP in sub-optimal order:
    // visible points first (half marked as spot-from-here), followed by interleaved occluded points.
    void BeginSearchAroundLKP(NRSoundPool pool)
    {
        SearchPts.Clear();
        SearchSpotFlags.Clear();
        SearchIdx = 0;
        SpotPauseTics = 0;
        InSearch = true;

        int minT = (Archetype == NR_ARCH_VISITOR) ? NRAIConst.SEARCH_VIS_MIN_TICS : NRAIConst.SEARCH_ARM_MIN_TICS;
        int maxT = (Archetype == NR_ARCH_VISITOR) ? NRAIConst.SEARCH_VIS_MAX_TICS : NRAIConst.SEARCH_ARM_MAX_TICS;
        SearchEndTic = level.time + Random[NRAISearch](minT, maxT);

        Array<NRPoint> visPts;
        Array<int> visSpot;
        Array<NRPoint> occPts;

        double pad = Owner ? (Owner.Radius + 6.0) : 22.0;
        for (int ring = 1; ring <= 3; ring++)
        {
            double r = ring * 64.0;
            for (int a = 0; a < 8; a++)
            {
                double ang = a * 45.0;
                Vector2 cand = LKP.XY + NRAIConst.Dir(ang, r);
                if (!Owner.CheckMove(cand)) continue;

                // Keep points spaced >= 56 u apart
                bool tooClose = false;
                for (int k = 0; k < visPts.Size(); k++)
                    if ((visPts[k].V.XY - cand).Length() < 56.0) { tooClose = true; break; }
                for (int k = 0; k < occPts.Size(); k++)
                    if ((occPts[k].V.XY - cand).Length() < 56.0) { tooClose = true; break; }
                if (tooClose) continue;

                Vector3 pt3 = (cand.X, cand.Y, LKP.Z);
                FLineTraceData tr;
                double yawToPt = atan2(cand.Y - Owner.Pos.Y, cand.X - Owner.Pos.X);
                double distToPt = (cand - Owner.Pos.XY).Length();
                bool blocked = Owner.LineTrace(yawToPt, distToPt, 0, TRF_THRUACTORS, 32.0, 0, 0, tr);
                if (!blocked)
                {
                    visPts.Push(NRAIConst.Point(pt3));
                    visSpot.Push((distToPt <= 160.0 && (visPts.Size() % 2 == 0)) ? 1 : 0);
                }
                else
                {
                    occPts.Push(NRAIConst.Point(pt3));
                }
                if (visPts.Size() + occPts.Size() >= 8) break;
            }
            if (visPts.Size() + occPts.Size() >= 8) break;
        }

        // Always include LKP itself first
        SearchPts.Push(NRAIConst.Point(LKP));
        SearchSpotFlags.Push(0);

        for (int i = 0; i < visPts.Size() && SearchPts.Size() < 8; i++)
        {
            SearchPts.Push(NRAIConst.Point(visPts[i].V));
            SearchSpotFlags.Push(visSpot[i]);
        }

        // Sub-optimal alternating order on occluded perimeter points (leaves a predictable gap)
        int lo = 0, hi = occPts.Size() - 1;
        bool takeLo = true;
        while (lo <= hi && SearchPts.Size() < 8)
        {
            int idx = takeLo ? lo++ : hi--;
            SearchPts.Push(NRAIConst.Point(occPts[idx].V));
            SearchSpotFlags.Push(0);
            takeLo = !takeLo;
        }
    }

    // Returns current navigation goal during search, or false when search finishes.
    bool NextSearchGoal()
    {
        SearchGoal = SpawnPost;
        SearchPause = false;
        if (!InSearch || level.time >= SearchEndTic || SearchPts.Size()==0)
        {
            InSearch = false;
            HasLKP = false;
            return false;
        }

        if (SpotPauseTics > 0)
        {
            SpotPauseTics--;
            SearchGoal = SearchPts[SearchIdx].V;
            SearchPause = true;
            if (SpotPauseTics == 0) SearchIdx=(SearchIdx+1)%SearchPts.Size();
            return true;
        }

        Vector3 target = SearchPts[SearchIdx].V;
        bool isSpot = (SearchSpotFlags[SearchIdx] != 0);
        double dist = (Owner.Pos.XY - target.XY).Length();

        if (isSpot && dist <= 160.0)
        {
            SpotPauseTics = 28; // 0.8 s stop-and-look scan
            SearchGoal = target;
            SearchPause = true;
            return true;
        }

        if (dist <= 24.0)
        {
            SearchIdx=(SearchIdx+1)%SearchPts.Size();
            target = SearchPts[SearchIdx].V;
        }

        SearchGoal = target;
        return true;
    }
}
