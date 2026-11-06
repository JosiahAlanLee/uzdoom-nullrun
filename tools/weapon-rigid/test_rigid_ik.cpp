#include "rigidarm_ik.h"
#include <cassert>
#include <cstdio>
#include <cstring>
using namespace nr_rigid;
int main(){
 Profile p;p.enabled=true;p.driver=1;std::vector<T>a(20);p.parents={-1,0,0,2,3,4,5,6,7,1,9,0,3,12,13,14,15,1,17,0};a[2].p={0,0,-10};a[3].p={0,0,8};
 p.arms[0]={4,5,6,7,8,9,10,11};p.arms[1]={12,13,14,15,16,17,18,19};
 for(int side=0;side<2;++side){auto&t=p.arms[side];double x=side==0?-2:2;a[t.upper].p={x,0,0};a[t.elbow].p={0,5,0};a[t.wrist].p={0,4,0};a[t.palm].p={0,1,0};a[t.centre].p={0,1,-.3};a[t.socket].p={x,10,-2.3};a[t.axis].p={1,0,0};a[t.free].s={0,0,0};}
 auto original=a;Profile off=p;off.enabled=false;solve(a,off);assert(std::memcmp(a.data(),original.data(),a.size()*sizeof(T))==0);
 double worst=0;
 for(int frame=0;frame<500;++frame){a=original;double t=frame*.017;a[1].p={std::sin(t)*7,std::cos(t*.7)*10,std::sin(t*1.2)*4};a[1].q=norm({std::sin(t)*.4,std::cos(t)*.2,0,1});
  if(frame%7==0)a[p.arms[0].free].s={1,1,1};solve(a,p);std::vector<T>g;globals(a,p.parents,g);
  for(int side=0;side<2;++side){auto&t=p.arms[side];assert(std::abs(len(g[t.elbow].p-g[t.upper].p)-5)<1e-7);assert(std::abs(len(g[t.wrist].p-g[t.elbow].p)-4)<1e-7);if(a[t.free].s.x<.5){double e=len(g[t.centre].p-g[t.socket].p);worst=std::max(worst,e);assert(e<1e-5);}}
 }
 V flip=aim({0,1,0},{0,-1,0}).rotate({0,1,0});assert(len(flip-V{0,-1,0})<1e-8);std::printf("PASS500 poses: fixed lengths; grip max error %.10g; disabled path byte-exact; opposite-axis and free-hand cases\n",worst);
}
