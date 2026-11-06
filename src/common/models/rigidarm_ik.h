// SPDX-License-Identifier: GPL-3.0-or-later
// Socket constraints for explicitly tagged fixed-length HUD rigs, after interpolation.
#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
namespace nr_rigid {
struct V { double x=0,y=0,z=0; V operator+(V b)const{return{x+b.x,y+b.y,z+b.z};} V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};} V operator-()const{return{-x,-y,-z};} V operator*(double a)const{return{x*a,y*a,z*a};} V operator/(double a)const{return *this*(1/a);} };
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} inline V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};} inline double len(V a){return std::sqrt(dot(a,a));} inline V unit(V a){double l=len(a);return l>1e-12?a/l:V{1,0,0};} inline V mul(V a,V b){return{a.x*b.x,a.y*b.y,a.z*b.z};}
struct Q {double x=0,y=0,z=0,w=1; Q operator*(Q b)const{return{w*b.x+x*b.w+y*b.z-z*b.y,w*b.y-x*b.z+y*b.w+z*b.x,w*b.z+x*b.y-y*b.x+z*b.w,w*b.w-x*b.x-y*b.y-z*b.z};} Q inv()const{return{-x,-y,-z,w};} V rotate(V v)const{V t=cross({x,y,z},v)*2;return v+t*w+cross({x,y,z},t);} };
inline Q norm(Q a){double l=std::sqrt(a.x*a.x+a.y*a.y+a.z*a.z+a.w*a.w);return l>1e-12?Q{a.x/l,a.y/l,a.z/l,a.w/l}:Q{};}
inline Q aim(V a,V b){a=unit(a);b=unit(b);double d=dot(a,b);if(d<-.999999){V axis=unit(cross(a,std::abs(a.x)<.8?V{1,0,0}:V{0,0,1}));return{axis.x,axis.y,axis.z,0};}V c=cross(a,b);return norm({c.x,c.y,c.z,1+d});}
struct T {V p; Q q; V s{1,1,1};};
struct Arm {int upper=-1,elbow=-1,wrist=-1,palm=-1,centre=-1,socket=-1,axis=-1,free=-1;};
struct Profile {bool enabled=false;int driver=-1;Arm arms[2];std::vector<int> parents;};
inline void globals(const std::vector<T>&local,const std::vector<int>&parents,std::vector<T>&g){g.resize(local.size());for(size_t i=0;i<local.size();++i){int p=parents[i];if(p<0)g[i]=local[i];else{g[i].p=g[p].p+g[p].q.rotate(mul(g[p].s,local[i].p));g[i].q=norm(g[p].q*local[i].q);g[i].s=mul(g[p].s,local[i].s);}}}
inline void globalRotation(std::vector<T>&local,const Profile&p,int i,Q q,const std::vector<T>&g){int par=p.parents[i];local[i].q=norm(par<0?q:g[par].q.inv()*q);}
struct Target {bool active=false;double weight=1,U=0,F=0;V shoulder,wrist;Q palm,wristRot;};
inline double cosine(double v){return std::clamp(v,-1.,1.);}
// Best attainable wrist direction on the two-link elbow circle.
inline double wristCos(V v, V py, double U, double F){
 double d=std::clamp(len(v),std::abs(U-F)+1e-7,U+F-1e-7);V n=unit(v);
 double a=(U*U-F*F+d*d)/(2*d),r=std::sqrt(std::max(0.,U*U-a*a)),pn=cosine(dot(n,py));
 return ((d-a)*pn+r*std::sqrt(std::max(0.,1-pn*pn)))/F;
}
inline void solve(std::vector<T>&local,const Profile&p){
 if(!p.enabled)return;
 std::vector<T>g;globals(local,p.parents,g);Target targets[2];
 for(int side=0;side<2;++side){const auto&a=p.arms[side];auto&t=targets[side];V axis=g[a.axis].p-g[a.socket].p;
  t.weight=a.free<0?1:1-std::clamp(local[a.free].s.x,0.,1.);
  if(len(axis)<1e-8||t.weight<1e-6)continue;
  t.active=true;t.shoulder=g[a.upper].p;t.U=len(mul(g[a.upper].s,local[a.elbow].p));t.F=len(mul(g[a.elbow].s,local[a.wrist].p));
  if(t.U<1e-6||t.F<1e-6){t.active=false;continue;}
  // Align the grip hole with the actual shaft, retaining the animated roll around it.
  Q aligned=aim(g[a.palm].q.rotate({1,0,0}),axis)*g[a.palm].q;
  if(t.weight<.999999){Q delta=norm(aligned*g[a.palm].q.inv());double angle=2*std::acos(cosine(delta.w));V av=unit({delta.x,delta.y,delta.z});double h=angle*t.weight*.5;aligned=norm(Q{av.x*std::sin(h),av.y*std::sin(h),av.z*std::sin(h),std::cos(h)}*g[a.palm].q);}
  t.palm=norm(aligned);t.wristRot=norm(t.palm*local[a.palm].q.inv());
  V palm=g[a.socket].p-t.palm.rotate(mul(g[a.palm].s,local[a.centre].p));palm=palm*t.weight+g[a.palm].p*(1-t.weight);
  t.wrist=palm-t.wristRot.rotate(mul(g[a.wrist].s,local[a.palm].p));
 }
 // Small crossfade reach corrections move the weapon driver, never stretch a limb.
 V shift{};
 for(int iter=0;iter<240;++iter){double worst=0;
  for(int side=0;side<2;++side){auto&t=targets[side];if(!t.active)continue;V w=t.wrist+shift*t.weight;V v=w-t.shoulder;double d=len(v),lo=std::abs(t.U-t.F)+1e-6,hi=t.U+t.F-1e-6;double change=std::clamp(d,lo,hi)-d;
   if(std::abs(change)>1e-7){shift=shift+unit(v)*(change/std::max(.1,t.weight));worst=std::max(worst,std::abs(change));}
   // A reachable point can still demand an inside-out wrist. Project the common
   // driver into the wrist cone too; segment offsets and mesh shape stay fixed.
   v=t.wrist+shift*t.weight-t.shoulder;V py=t.palm.rotate({0,1,0});
   double error=std::cos(54.*3.141592653589793/180)-wristCos(v,py,t.U,t.F);
   if(error>1e-7){double eps=t.F*1e-4;V gradient;
    gradient.x=(wristCos(v+V{eps,0,0},py,t.U,t.F)-wristCos(v-V{eps,0,0},py,t.U,t.F))/(2*eps);
    gradient.y=(wristCos(v+V{0,eps,0},py,t.U,t.F)-wristCos(v-V{0,eps,0},py,t.U,t.F))/(2*eps);
    gradient.z=(wristCos(v+V{0,0,eps},py,t.U,t.F)-wristCos(v-V{0,0,eps},py,t.U,t.F))/(2*eps);
    V step=gradient*(error*.85/std::max(1e-10,dot(gradient,gradient)));
    if(len(step)>t.F*.5)step=unit(step)*(t.F*.5);
    shift=shift+step/std::max(.1,t.weight);worst=std::max(worst,error*t.F);
   }
  }if(worst<1e-7)break;
 }
 if(len(shift)>1e-9){int parent=p.parents[p.driver];V v=parent<0?shift:g[parent].q.inv().rotate(shift);V s=parent<0?V{1,1,1}:g[parent].s;local[p.driver].p=local[p.driver].p+V{v.x/s.x,v.y/s.y,v.z/s.z};globals(local,p.parents,g);}
 for(int side=0;side<2;++side){const auto&a=p.arms[side];auto&t=targets[side];if(!t.active)continue;V w=t.wrist+shift*t.weight;V n=unit(w-t.shoulder);double d=std::clamp(len(w-t.shoulder),std::abs(t.U-t.F)+1e-7,t.U+t.F-1e-7);double aa=(t.U*t.U-t.F*t.F+d*d)/(2*d),rr=std::sqrt(std::max(0.,t.U*t.U-aa*aa));V c=t.shoulder+n*aa;
  // Stable outward/downward elbow pole in the anchored torso frame. The old
  // ready-pose pole can bring the elbow toward the eye during a weapon swap.
  int torso=p.parents[a.upper];Q torsoQ=torso<0?Q{}:g[torso].q;
  V pole=t.shoulder+torsoQ.rotate({(side==0?-1.:1.)*t.U,0,-t.U*.35});
  V pref=pole-c;pref=unit(pref-n*dot(pref,n));V py=t.palm.rotate({0,1,0});V yp=py-n*dot(py,n);double plen=len(yp);V opt=plen>1e-7?-yp/plen:pref;
  double A=(d-aa)*dot(n,py)/t.F,B=rr*plen/t.F;
  if(B>1e-8){double limit=(std::cos(55.*3.141592653589793/180)-A)/B;
   if(dot(pref,opt)<limit){if(limit>=1)pref=opt;else{double cc=std::clamp(limit,-1.,1.);V tangent=pref-opt*dot(pref,opt);if(len(tangent)<1e-7)tangent=unit(cross(n,opt));else tangent=unit(tangent);pref=opt*cc+tangent*std::sqrt(1-cc*cc);}}
  }
  V e=c+pref*rr;
  Q upper=aim(g[a.upper].q.rotate(mul(g[a.upper].s,local[a.elbow].p)),e-t.shoulder)*g[a.upper].q;globalRotation(local,p,a.upper,upper,g);globals(local,p.parents,g);
  Q forearm=aim(g[a.elbow].q.rotate(mul(g[a.elbow].s,local[a.wrist].p)),w-g[a.elbow].p)*g[a.elbow].q;globalRotation(local,p,a.elbow,forearm,g);globals(local,p.parents,g);
  globalRotation(local,p,a.wrist,t.wristRot,g);globals(local,p.parents,g);
 }
}
} // namespace nr_rigid
