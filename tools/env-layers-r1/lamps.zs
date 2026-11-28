class NREnvBinding:Thinker {
 DynamicLight Lamp;int Original[4];Vector3 Pos;int Type,State;Vector3 RGB;double Radius;int Began;double WarmSeconds;double Blend;double HumGain;bool Owned;
 void Init(DynamicLight l,int kind,int state,Vector3 rgb,double radius,double warm,double hum){Lamp=l;Type=kind;self.State=state;self.RGB=rgb;self.Radius=radius;WarmSeconds=warm;HumGain=hum;Pos=l.Pos;Began=level.time;for(int i=0;i<4;i++)Original[i]=l.args[i];}
 override void Tick(){Super.Tick();if(!Lamp){Destroy();return;}bool on=CVar.GetCVar('nr_env_lamps').GetBool();if(Type<0&&!on&&Blend<=0&&!Owned)return;if(Type<0&&on&&!Owned){for(int i=0;i<4;i++)Original[i]=Lamp.args[i];Owned=true;}Blend+=clamp((on?1.:0.)-Blend,-1./42,1./42);Vector3 desiredRGB=self.RGB;double desiredRadius=self.Radius;
 if(State==3){double t=clamp((level.time-Began)/(35.*max(30.,WarmSeconds)),0.,1.);double k=t*t*(3-2*t);desiredRGB=self.RGB*(.08+.92*k);desiredRGB.X*=1.;desiredRGB.Y*=.16+.84*k;desiredRGB.Z*=.05+.95*k;desiredRadius=self.Radius*sqrt(.08+.92*k);}
 if(State==2){desiredRGB=(0,0,0);desiredRadius=0;}
 Lamp.args[0]=int(Original[0]*(1-Blend)+desiredRGB.X*Blend);Lamp.args[1]=int(Original[1]*(1-Blend)+desiredRGB.Y*Blend);Lamp.args[2]=int(Original[2]*(1-Blend)+desiredRGB.Z*Blend);Lamp.args[3]=int(Original[3]*(1-Blend)+desiredRadius*Blend);
 if(Type<0&&!on&&Blend<=0)Owned=false;
 // Only the existing bank's ballast cue is used; no synthetic replacement audio.
 NR_BALLAST_HUM 
 }
}
class NREnvironment:EventHandler {
 Array<NREnvBinding> Lights;bool Created;int FactoryAt;
 override void WorldLoaded(WorldEvent e){if(e.IsSaveGame)return;Lights.Clear();Created=false;}
 void Fitting(Vector3 pos,int tid,int kind,int state,Vector3 rgb,double radius,double warm,double hum){let l=DynamicLight(Actor.Spawn('PointLight',pos));if(!l)return;l.ChangeTid(tid);for(int i=0;i<4;i++)l.args[i]=0;let b=new('NREnvBinding');b.Init(l,kind,state,rgb,radius,warm,hum);Lights.Push(b);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"ENV_LAMP map=%d tid=%d type=%d state=%d x=%.1f y=%.1f z=%.1f",level.levelnum,tid,kind,state,pos.X,pos.Y,pos.Z);}
 void OriginalLight(DynamicLight l){for(int i=0;i<Lights.Size();i++)if(Lights[i]&&Lights[i].Lamp==l)return;if(NRGenerated.RoomAt(l.CurSector.Index())<0)return;let b=new('NREnvBinding');b.Init(l,-1,2,(0,0,0),0,60,0);if(level.time>FactoryAt+2&&CVar.GetCVar('nr_env_lamps').GetBool()){b.Blend=1;b.Owned=true;for(int i=0;i<4;i++)l.args[i]=0;}Lights.Push(b);}
 override void WorldTick(){if(level.levelnum<61||level.levelnum>63)return;if(level.time<2)return;
 if(!Created){Created=true;FactoryAt=level.time;
 NR_FITTINGS
 }
 let it=ThinkerIterator.Create('DynamicLight');DynamicLight l;while(l=DynamicLight(it.Next()))if(l.GetClassName()=='PointLight'&&!l.Target&&(l.TID<730000||l.TID>=740000))OriginalLight(l);
 }
}
