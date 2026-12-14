// Reference driver for mover_parity.mjs: g++ -O2 -std=c++20 -I../../../StandaloneSim/sim_core/include mover_parity_driver.cpp ../../../StandaloneSim/sim_core/src/locomotion.cpp -o /tmp/mv && /tmp/mv > /tmp/mv.txt && node mover_parity.mjs /tmp/mv.txt
#include "prophecy/sim/locomotion.h"
#include <cstdio>
#include <cmath>
#include <cstdint>
using namespace prophecy::sim;
int main(){
  LocomotionState s{}; LocomotionIntent in{}; uint64_t r=12345;
  auto rnd=[&](){ r=r*6364136223846793005ULL+1442695040888963407ULL; return double(r>>11)/9007199254740992.0; };
  for(int k=0;k<3000;++k){
    if(k%25==0){ in.mode=rnd()<0.6?LocomotionMode::Run:LocomotionMode::Walk; double a=rnd()*6.283-3.1416; in.speed_amplitude=rnd()<0.15?0:1;
      in.speed_direction_radians=SignedAngleDelta(s.yaw_radians,a); in.orientation_yaw_radians=rnd()<0.7?a:s.yaw_radians+rnd()*2-1; }
    else { /* stick held in world: re-express each step like the game */ }
    auto f=PredictFutureRoots(s,in,1.0/30);
    printf("%d %.17g %.17g %.17g %.17g %.17g %d %.17g %.17g %.17g %.17g\n",int(in.mode),in.speed_direction_radians,in.speed_amplitude,in.orientation_yaw_radians,s.position.x,s.position.z,0,f[7].position.x,f[7].position.z,f[7].yaw_radians,s.yaw_radians);
    double world=s.yaw_radians+in.speed_direction_radians;
    StepLocomotion(s,in,1.0/30);
    in.speed_direction_radians=SignedAngleDelta(s.yaw_radians,world);
    printf("S %.17g %.17g %.17g %.17g %.17g %.17g %d\n",s.position.x,s.position.z,s.velocity.x,s.velocity.z,s.yaw_radians,s.previous_yaw_radians,int(s.response));
  }
}
