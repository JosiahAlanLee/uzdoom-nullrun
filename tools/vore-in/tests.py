from pathlib import Path
import os,sys,json,zipfile,struct,time,signal,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';P=Path(__file__).parent
sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
sys.path.insert(0,str(P));from guard import install
install(Session)
mode=sys.argv[1] if len(sys.argv)>1 else 'review';mp=sys.argv[2] if len(sys.argv)>2 else '61'
if mode=='projectile':
 # L-shaped real collision fixture, with an occluding inner corner and a long escape lane.
 verts=list(reversed([(0,0),(1024,0),(1024,128),(640,128),(640,384),(512,384),(512,128),(0,128)]))
 text='namespace="zdoom";\n'+''.join(f'vertex{{x={x};y={y};}}\n' for x,y in verts)
 for i in range(len(verts)):text+=f'linedef{{v1={i};v2={(i+1)%len(verts)};sidefront={i};blocking=true;}}\nsidedef{{sector=0;texturemiddle="STARTAN3";}}\n'
 text+='sector{heightfloor=0;heightceiling=128;texturefloor="FLOOR0_1";textureceiling="CEIL1_1";lightlevel=192;}\nthing{x=96;y=64;type=1;angle=0;skill1=true;skill2=true;skill3=true;skill4=true;skill5=true;single=true;}';lumps=[('MAP70',b''),('TEXTMAP',text.encode()),('ENDMAP',b'')];data=bytearray(b'PWAD'+struct.pack('<ii',len(lumps),0));entries=[]
 for n,d in lumps:entries.append((len(data),len(d),n));data+=d
 off=len(data)
 for at,size,n in entries:data+=struct.pack('<ii8s',at,size,n.encode())
 struct.pack_into('<i',data,8,off)
 zs='''version "4.15.1"
 class VoreTestTarget:Actor{Default{Radius 12;Height 56;Health 100;+SHOOTABLE +SOLID +NOGRAVITY}States{Spawn:TNT1 A -1;Stop;}}
 class VoreTests:EventHandler {NRVoreSpore S;VoreTestTarget T;Actor Escape;double MinGap,PeakSpeed;bool Began;
 override void WorldTick(){let p=players[0].mo;if(!p)return;p.bINVULNERABLE=false;
 if(level.time==35){Escape=p;p.SetOrigin((160,64,0),false);p.Angle=0;p.Health=100;p.bINVULNERABLE=false;S=NRVoreSpore(Actor.Spawn('NRVoreSpore',(96,64,28)));S.Angle=0;S.LaunchYaw=0;S.tracer=p;S.target=Actor.Spawn('VoreTestTarget',(32,64,0));MinGap=1e9;}
 if(level.time>=35&&level.time<145&&Escape){PeakSpeed=max(PeakSpeed,Escape.Vel.XY.Length());if(S)MinGap=min(MinGap,(Escape.Pos-S.Pos).Length());}
 if(level.time==145){Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_OUTRUN pass=%d health=%d gap=%.3f player_x=%.3f peak_speed=%.3f",Escape&&Escape.Health==100&&!S&&Escape.Pos.X>400,Escape?Escape.Health:0,MinGap,Escape?Escape.Pos.X:0,PeakSpeed);if(S)S.Destroy();}
 if(level.time==160){T=VoreTestTarget(Actor.Spawn('VoreTestTarget',(576,64,0)));p.SetOrigin((96,64,0),false);p.Vel=(0,0,0);S=NRVoreSpore(Actor.Spawn('NRVoreSpore',(448,64,28)));S.Angle=0;S.LaunchYaw=0;S.tracer=T;S.target=p;Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_CORNER_BEGIN sight=%d",S.CheckSight(T));}
 if(level.time>=160&&level.time<275&&T)T.Vel=(0,4,0);
 if(level.time==275)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_CORNER pass=%d health=%d alive=%d",T&&T.Health==100&&!S,T?T.Health:0,S!=null);
 }
 }'''
 q=O/'projectile-tests.pk3'
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('maps/MAP70.wad',data);z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="VoreTests"}\nmap MAP70 "Spore collision proof"{levelnum=70 pixelratio=1.0}')
 mp='70'
else:
 poses=json.loads((T/'vore-placement.json').read_text());r=poses[mp][0];x,y,z=r['position'];# Camera across the room, at player eye, showing all supports.
 cx=x-120 if mp=='46' else x+140;cy=y+80 if mp=='46' else y+60
 zs=f'''version "4.15.1"
 class VoreReview:EventHandler{{bool Init;override void WorldTick(){{if(level.time<35)return;let p=players[0].mo;if(!p)return;p.bINVULNERABLE=true;p.Vel=(0,0,0);p.SetOrigin(({cx},{cy},{z}),false);p.Angle={__import__('math').degrees(__import__('math').atan2(y-cy,x-cx))};p.Pitch=4;if(!Init){{Init=true;Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"VORE_PLAYER_REF height=%.2f viewheight=%.2f",p.Height,players[0].viewheight);}}}}
 }}'''
 q=O/('review-'+mp+'.pk3')
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as f:f.writestr('ZSCRIPT',zs);f.writestr('MAPINFO','GameInfo{AddEventHandlers="VoreReview"}')
os.environ.update(V41_CANDIDATE=str(T),NR9_FORK='1',NR9_MAP=mp,NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 120;cl_capfps false')
s=Session(mode+'-'+mp+'-'+str(time.time_ns()),20,extra=q)
(s.root/'actual-loaded-overlay.json').write_text(json.dumps(dict(sha256=__import__('hashlib').file_digest((T/'vore-spindle.pk3').open('rb'),'sha256').hexdigest(),mtime_ns=(T/'vore-spindle.pk3').stat().st_mtime_ns,note='Overlay finalized while the native session was still queued on GPU flock; engine opens packages after acquiring lock.'),indent=2))
try:
 if mode=='projectile':
  s.command('down w');s.command('down shift');s.sleep(4.3);s.command('up w');s.command('up shift');s.sleep(6.7);s.command('snap corner-fixture')
 else:
  s.sleep(.2);s.command('snap idle');deadline=time.monotonic()+18;seen=False
  while time.monotonic()<deadline:
   log=(s.root/'log-proof.txt').read_text(errors='replace')
   if 'VORE_TELL' in log:seen=True;break
   s.sleep(.05)
  if seen:
   s.sleep(.65);s.command('snap telegraph');s.sleep(.85);s.command('snap launch');s.sleep(1.5);s.command('snap recovery')
  else:s.command('snap no-tell')
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/(mode+'-'+mp+'.json')).write_text(json.dumps(dict(root=str(s.root)),indent=2));R=O/'review';R.mkdir(exist_ok=True)
for f in s.root.glob('*.png'):shutil.copyfile(f,R/(mp+'-'+f.name))
print(s.root)
