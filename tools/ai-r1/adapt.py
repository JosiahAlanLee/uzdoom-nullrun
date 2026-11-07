from pathlib import Path
import re
P=Path(__file__).parent/'src'
for p in P.glob('ai-*.zs'):
 s=p.read_text().replace('Console.Printf(', 'Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,').replace('Actor.AbsAngle(', 'NRAIConst.AbsAng(').replace('Actor.DeltaAngle(', 'deltaangle(').replace('Actor.AngleToVector(', 'NRAIConst.Dir(')
 # Object helper classes have no Actor RNG methods; use the documented global random stream syntax.
 s=s.replace('class NRAIConst play\n{','class NRAIConst play\n{\n static double AbsAng(double a,double b){return abs(deltaangle(a,b));}\n static Vector2 Dir(double a,double len=1){return (cos(a)*len,sin(a)*len);}')
 s=s.replace('class NRAIDirector : EventHandler\n{','class NRAIDirector : EventHandler\n{\n static bool Enabled(){return CVar.GetCVar(\'nr_ai_director\').GetBool();}\n static bool Flag(Name n){return Enabled()&&CVar.GetCVar(n).GetBool();}')
 s=s.replace('if (!SoundPool || !Menace) return;', 'if (!Enabled() || !SoundPool || !Menace) return;')
 s=s.replace('if (!e.Thing || !e.Thing.bIsMonster) return;', 'if (!Enabled() || !e.Thing || !e.Thing.bIsMonster) return;')
 s=s.replace('if (!e.Thing || !SoundPool) return;', 'if (!Enabled() || !e.Thing || !SoundPool) return;')
 s=s.replace('if (!SoundPool || !e.ActivatedLine) return;', 'if (!Flag(\'nr_ai_sound\') || !SoundPool || !e.ActivatedLine) return;')
 s=s.replace('if (!dir || !dir.SoundPool || !shooter) return;', 'if (!Flag(\'nr_ai_sound\') || !dir || !dir.SoundPool || !shooter) return;').replace('if (!dir || !dir.SoundPool || !user) return;', 'if (!Flag(\'nr_ai_sound\') || !dir || !dir.SoundPool || !user) return;')
 s=s.replace('SoundPool.SamplePlayerNoise(p, brisk, landed);','if(Flag(\'nr_ai_sound\'))SoundPool.SamplePlayerNoise(p, brisk, landed);')
 s=s.replace('Squads[i].TrySetupDoorwayAmbush(p, SoundPool);','if(Flag(\'nr_ai_ambush\')&&level.time%35==0)Squads[i].TrySetupDoorwayAmbush(p, SoundPool);')
 s=s.replace('Squads[i].TickSquad(p, SoundPool);','if(Flag(\'nr_ai_squad\'))Squads[i].TickSquad(p, SoundPool);')
 s=s.replace('Menace.TickGauge(p, SoundPool, Memories, VisitorBrain);','if(Flag(\'nr_ai_menace\'))Menace.TickGauge(p, SoundPool, Memories, VisitorBrain);')
 # Visitor guidance is consumed exactly once by its actor (not also here).
 a=s.find('        if (VisitorBrain && VisitorBrain.Visitor && VisitorBrain.Visitor.Health > 0)')
 if a>=0:
  b=s.index('\n    }',a);s=s[:a]+s[b:]
 s=s.replace('if (!a || !SoundPool) return null;','if (!a || !SoundPool) return null;\n        if(!(a is \'LoopMob\'))return null;')
 # Monsters can exist before WorldLoaded. Register after graph setup, with lazy hooks for runtime spawns.
 s=s.replace('PrevPlayerVelZ = 0.0;','PrevPlayerVelZ = 0.0;\n        let it=ThinkerIterator.Create(\'LoopMob\');Actor a;while(a=Actor(it.Next()))RegisterMonster(a);')
 # Avoid non-player sound events revealing the player's position / endlessly refreshing memory.
 s=s.replace('if (ev.Source == listener) continue;','if (ev.Source == listener || !ev.FromPlayer) continue;')
 s=s.replace('outHops = 3;\n            return (dst.XY - src.XY).Length() * 1.45;', 'outHops = 99;\n            return 1e12;')
 s=s.replace('BuildSectorRoomGraph();','if(!NRAIGraph.Load(self))BuildSectorRoomGraph();')
 # Optional original crouch value remains selectable.
 s=s.replace('UseSpecCrouch48 = false;', "UseSpecCrouch48 = CVar.GetCVar('nr_ai_crouch48').GetBool();")
 # Timer-based search must not instantly expire memory after visiting its point list once.
 s=s.replace('SearchIdx >= SearchPts.Size())','SearchPts.Size()==0)')
 s=s.replace('InSearch = false;\n                HasLKP = false;\n                return false;\n            }\n            target = SearchPts[SearchIdx];','SearchIdx=0;\n            }\n            target = SearchPts[SearchIdx];')
 s=s.replace('if (SpotPauseTics == 0) SearchIdx++;','if (SpotPauseTics == 0) SearchIdx=(SearchIdx+1)%SearchPts.Size();')
 # Preserve a 30..90s search independently from the initial memory expiry.
 s=s.replace('if (level.time <= LKPUntilTic)','if (level.time <= LKPUntilTic || (InSearch&&level.time<SearchEndTic))')
 # Do not continually rebuild the search on coalesced/stale samples.
 s=s.replace('BeginSearchAroundLKP(pool);\n            return true;', 'if(!InSearch)BeginSearchAroundLKP(pool);\n            return true;')
 # Stop squad omniscience after all honest memories expire.
 s=s.replace('if (!SquadAwake && !anyHasLKP) return;', 'if(!anyHasLKP){SquadAwake=false;for(int k=0;k<Members.Size();k++){Members[k].HasEngageToken=false;Members[k].Role=NR_ROLE_IDLE;}return;}')
 s=s.replace('m.GoalPos = p.Pos;', 'm.GoalPos = m.Memory.LKP;').replace('chosen.GoalPos = p.Pos;', 'chosen.GoalPos = chosen.Memory.LKP;')
 # Physical SNDINFO names in this trial; no rocket sound for creature barks.
 s=s.replace('"c5/arm/tick"','"loop/tick"').replace('"weapons/rocklx"','"loop/coil"').replace('"c5/arm/collapse"','"loop/creak"')
 # Require an actual hidden shoulder post, not merely a valid remote CheckMove destination.
 s=s.replace('if (Members[0].Mob && Members[0].Mob.CheckMove(cand))','if (Members[0].Mob && Members[0].Mob.CheckMove(cand) && HiddenPost(portal.Pos.XY-n*160,cand,portal.Pos.Z))')
 if 'class NRArmatureSquad play' in s:
  s=s.replace('    // Main per-tic squad coordination step','    bool HiddenPost(Vector2 eye,Vector2 post,double z){let a=Members[0].Mob;FLineTraceData tr;Vector2 d=post-eye;return a.LineTrace(atan2(d.Y,d.X),d.Length(),0,TRF_ABSPOSITION|TRF_THRUACTORS,z+40,eye.X,eye.Y,tr)&&tr.Distance<d.Length()-1;}\n\n    // Main per-tic squad coordination step')
 p.write_text(s)
