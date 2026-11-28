from pathlib import Path
P=Path(__file__).parent/'src'
p=P/'ai-sound.zs';s=p.read_text().replace('    const MAX_SOUND_EVENTS = 64;','    Vector3 HeardPos;int HeardRoom,HeardKind;Actor HeardSource;\n    const MAX_SOUND_EVENTS = 64;')
s=s.replace('bool HearBest(Actor listener, int listenerRoom, double sensitivity,\n                  out Vector3 outPos, out int outRoom, out int outKind, out Actor outSource) const','bool HearBest(Actor listener, int listenerRoom, double sensitivity)')
a=s.index('    bool HearBest(');b=s.index('\n}\n',a);part=s[a:b]
for old,new in [('outPos','HeardPos'),('outRoom','HeardRoom'),('outKind','HeardKind'),('outSource','HeardSource')]:part=part.replace(old,new)
s=s[:a]+part+s[b:]
s=s.replace('pool.HearBest(Owner, CurrentRoom, GetSensitivity(), heardPos, heardRoom, heardKind, heardSrc)','pool.HearBest(Owner, CurrentRoom, GetSensitivity())').replace('PendingSoundPos = heardPos;', 'PendingSoundPos = pool.HeardPos;').replace('PendingSoundRoom = heardRoom;', 'PendingSoundRoom = pool.HeardRoom;')
s=s.replace('    Actor Owner;','    Vector3 SearchGoal;bool SearchPause;\n    Actor Owner;').replace('bool NextSearchGoal(out Vector3 outGoal, out bool outPauseAndLook)','bool NextSearchGoal()')
a=s.index('    bool NextSearchGoal(');s=s[:a]+s[a:].replace('outGoal','SearchGoal').replace('outPauseAndLook','SearchPause');p.write_text(s)
p=P/'ai-director.zs';s=p.read_text().replace('    Actor Visitor;', '    Vector3 MoveGoal;\n    Actor Visitor;').replace('NRSoundPool pool, out Vector3 outMoveGoal)', 'NRSoundPool pool)')
a=s.index('    void TickDirectorGuidance(');b=s.index('    bool AreRoomsAdjacent',a);s=s[:a]+s[a:b].replace('outMoveGoal','MoveGoal').replace('if (Memory.NextSearchGoal(MoveGoal, pauseLook))\n                return;', 'if (Memory.NextSearchGoal()){MoveGoal=Memory.SearchGoal;return;}')+s[b:];p.write_text(s)
p=P/'ai-integration.zs';s=p.read_text().replace('mem.NextSearchGoal(g,pause)', 'mem.NextSearchGoal()').replace('a.AIGoal=g;if(!pause)', 'g=mem.SearchGoal;pause=mem.SearchPause;a.AIGoal=g;if(!pause)').replace('TickDirectorGuidance(p,d.Menace.Value,d.SoundPool,g);','TickDirectorGuidance(p,d.Menace.Value,d.SoundPool);g=d.VisitorBrain.MoveGoal;');p.write_text(s)
