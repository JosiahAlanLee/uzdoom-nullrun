from pathlib import Path
import os,json,sys,importlib.util
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');p=O/'live/compat.zs';s=p.read_text()
if 'NR_AI_LIVE' not in s:
 s=s.replace('   if(hp<=40)', '''   let ai=NRAIDirector.Get();if(NRAIDirector.Flag('nr_ai_menace')&&ai&&ai.Menace){int state=ai.Menace.ScoreMood;mood=state==0?0:state==1?3:state==2?5:7;if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_AI_LIVE tic=%d mood=%d threat=%d menace=%.3f",level.time,state,mood,ai.Menace.Value);}
   if(hp<=40)''')
 q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
spec=importlib.util.spec_from_file_location('room_runtime',O/'live/room_runtime.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.compile_compat(json.loads((O/'trial/room-table.json').read_text()),O/'live/vcv-compat.pk3')
print('Live menace uses existing threat transport; health/fall priorities retained')
