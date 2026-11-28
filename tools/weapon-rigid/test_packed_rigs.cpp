// SPDX-License-Identifier: GPL-3.0-or-later
#include "rigidarm_ik.h"
#include <fstream>
#include <cstdio>
#include <cstdint>
using namespace nr_rigid;
int main(int argc,char**argv){
 if(argc!=2)return 2;std::ifstream in(argv[1],std::ios::binary);
 auto i32=[&](){int32_t v;in.read(reinterpret_cast<char*>(&v),4);return v;};
 int n=i32(),frames=i32();Profile p;p.enabled=true;p.driver=i32();
 for(auto &a:p.arms){a.upper=i32();a.elbow=i32();a.wrist=i32();a.palm=i32();a.centre=i32();a.socket=i32();a.axis=i32();a.free=i32();}
 for(int i=0;i<n;i++)p.parents.push_back(i32());
 double worstLength[4]{},worstGrip[2]{},worstAxis[2]{},maxFlex[2]{};
 for(int frame=0;frame<frames;frame++){
  std::vector<T> local(n);for(auto &t:local){double d[10];in.read(reinterpret_cast<char*>(d),sizeof d);t={{d[0],d[1],d[2]},{d[3],d[4],d[5],d[6]},{d[7],d[8],d[9]}};}
  if(!in)return 3;solve(local,p);std::vector<T> g;globals(local,p.parents,g);
  for(int side=0;side<2;side++){
   auto&a=p.arms[side];double U=len(local[a.elbow].p),F=len(local[a.wrist].p);
   worstLength[side*2]=std::max(worstLength[side*2],std::abs(len(g[a.elbow].p-g[a.upper].p)-U)/U);
   worstLength[side*2+1]=std::max(worstLength[side*2+1],std::abs(len(g[a.wrist].p-g[a.elbow].p)-F)/F);
   V axis=g[a.axis].p-g[a.socket].p;
   if(local[a.free].s.x<1e-6&&len(axis)>1e-6){worstGrip[side]=std::max(worstGrip[side],len(g[a.centre].p-g[a.socket].p));worstAxis[side]=std::max(worstAxis[side],len(cross(unit(axis),g[a.palm].q.rotate({1,0,0}))));}
   double flex=std::acos(cosine(dot(unit(g[a.wrist].p-g[a.elbow].p),g[a.palm].q.rotate({0,1,0}))))*180/3.141592653589793;maxFlex[side]=std::max(maxFlex[side],flex);
  }
 }
 std::printf("{\"frames\":%d,\"length_fraction\":[%.12g,%.12g,%.12g,%.12g],\"grip_error_model\":[%.12g,%.12g],\"axis_error\":[%.12g,%.12g],\"wrist_flex_deg\":[%.8g,%.8g]}\n",frames,worstLength[0],worstLength[1],worstLength[2],worstLength[3],worstGrip[0],worstGrip[1],worstAxis[0],worstAxis[1],maxFlex[0],maxFlex[1]);
 return 0;
}
