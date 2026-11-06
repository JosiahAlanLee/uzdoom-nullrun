from pathlib import Path
import sys,json,zipfile,io
from PIL import Image
O=Path(sys.argv[1]);views=json.loads((O.parent/'shells-r5/views.json').read_text())[12:18];code=[]
for i,v in enumerate(views):
 x,y,z=v['position'];code.append(f'if(Stage=={i}){{p.SetOrigin(({x},{y},{z}),false);p.Angle={v["angle"]};p.Pitch={v["pitch"]};}}')
zs='''version "4.15.1"
class ZFightReview:EventHandler {int Stage,LastStage;bool Initialized,Masked,Freeze;double FX,FY,FZ,FEye;
 override void WorldTick(){if(level.levelnum!=61)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;
  for(int k=0;k<2;k++){let it=ThinkerIterator.Create(k==0?'LoopMob':'LDLiving');Actor a;while(a=Actor(it.Next()))a.Destroy();}
  if(!Initialized||Stage!=LastStage){Initialized=true;LastStage=Stage;p.Vel=(0,0,0);'''+''.join(code)+'''p.ClearInterpolation();}
  if(Freeze){p.SetOrigin((FX,FY,FZ),false);p.Vel=(0,0,0);p.player.viewz=FEye;p.ClearInterpolation();}
  Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"ZF_FRAME tic=%d stage=%d x=%.9f y=%.9f z=%.9f eye=%.9f angle=%.6f pitch=%.6f",level.time,Stage,p.Pos.X,p.Pos.Y,p.Pos.Z,p.player.viewz,p.Angle,p.Pitch);
 }
 override void NetworkProcess(ConsoleEvent e){
  if(e.Name=='zf_stage'){Stage=e.Args[0];Initialized=false;Freeze=false;}
  if(e.Name=='zf_xy'){FX=e.Args[0]/1000.;FY=e.Args[1]/1000.;Stage=e.Args[2];}
  if(e.Name=='zf_eye'){FZ=e.Args[0]/1000.;FEye=e.Args[1]/1000.;Freeze=true;}
  if(e.Name=='zf_mask'){Masked=true;int count=0;let it=ThinkerIterator.Create('NRRoomArchitecture',6);Actor a;while(a=Actor(it.Next())){count++;for(int m=0;m<3;m++)for(int s=0;s<2;s++)a.A_ChangeModel('',modelindex:m,skinindex:s,skinpath:"models/zfight-mask",skin:'id.png',flags:CMDL_USESURFACESKIN);}Console.Printf("ZF_MASK actors=%d",count);}
 }
 override void RenderOverlay(RenderEvent e){Screen.DrawText(smallfont,Font.CR_GOLD,12,58,String.Format("SHELL Z-FIGHT DIAGNOSTIC / ROOM %d / TIC %d / NPCs cleared",Stage,level.time));}
}'''
entries={'ZSCRIPT':zs.encode(),'MAPINFO':b'GameInfo{AddEventHandlers="ZFightReview"}'}
for n,c in [('id',(255,0,255)),('white',(255,255,255))]:
 b=io.BytesIO();Image.new('RGB',(8,8),c).save(b,format='PNG');entries['models/zfight-mask/'+n+'.png']=b.getvalue()
entries['GLDEFS']=b'brightmap texture "models/zfight-mask/id.png" {map "models/zfight-mask/white.png"}'
p=O/'review-fixture.pk3';old_links=p.stat().st_nlink if p.exists() else 0;print('FIXTURE_PACKAGE_LINKS',old_links);q=p.with_suffix('.stage')
import os
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in entries.items():z.writestr(n,b)
os.replace(q,p);(O/'views.json').write_text(json.dumps(views,indent=2));print('Private diagnostic fixture',len(views),'rooms; no shipped script changes')
