// SPDX-License-Identifier: GPL-3.0-or-later
#include "rigidarm_ik.h"
#include <fstream>
#include <cstdint>
using namespace nr_rigid;
int main(int argc,char**argv){if(argc!=3)return 2;std::ifstream in(argv[1],std::ios::binary);std::ofstream out(argv[2],std::ios::binary);auto i32=[&](){int32_t v;in.read((char*)&v,4);return v;};int n=i32(),frames=i32();Profile p;p.enabled=true;p.driver=i32();for(auto&a:p.arms){a.upper=i32();a.elbow=i32();a.wrist=i32();a.palm=i32();a.centre=i32();a.socket=i32();a.axis=i32();a.free=i32();}for(int i=0;i<n;i++)p.parents.push_back(i32());for(int f=0;f<frames;f++){std::vector<T>l(n);for(auto&t:l){double d[10];in.read((char*)d,sizeof d);t={{d[0],d[1],d[2]},{d[3],d[4],d[5],d[6]},{d[7],d[8],d[9]}};}if(!in)return 3;solve(l,p);for(auto&t:l){double d[]={t.p.x,t.p.y,t.p.z,t.q.x,t.q.y,t.q.z,t.q.w,t.s.x,t.s.y,t.s.z};out.write((char*)d,sizeof d);}}}
