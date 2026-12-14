#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Core/JobSystemSingleThreaded.h>
#include <Jolt/Core/JobSystemThreadPool.h>
#include <Jolt/Physics/PhysicsSystem.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/GroupFilterTable.h>
#include <Jolt/Physics/Constraints/FixedConstraint.h>
#include <Jolt/Physics/Constraints/SwingTwistConstraint.h>
#include <Jolt/Physics/PhysicsStepListener.h>
#ifndef PAIRLAB_STOCK
#include "PairPromotion.h"
#endif
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <stdexcept>
#include <vector>
#include <bit>
#ifdef _WIN32
#define NOMINMAX
#include <Windows.h>
#endif

using namespace JPH;
constexpr uint64 Fast = uint64(1) << 63;
constexpr float Frame = 1.f / 60;
struct Layers final : BroadPhaseLayerInterface, ObjectVsBroadPhaseLayerFilter, ObjectLayerPairFilter {
    uint GetNumBroadPhaseLayers() const override { return 2; }
    BroadPhaseLayer GetBroadPhaseLayer(ObjectLayer l) const override { return BroadPhaseLayer(l); }
    bool ShouldCollide(ObjectLayer a, BroadPhaseLayer b) const override { return a || b.GetValue(); }
    bool ShouldCollide(ObjectLayer a, ObjectLayer b) const override { return a || b; }
};
struct World {
    Layers layers;
    TempAllocatorImpl temp{32 * 1024 * 1024};
    std::unique_ptr<JobSystem> jobs;
    PhysicsSystem physics;
    std::vector<Ref<TwoBodyConstraint>> joints;
    int mode;
    World(int m, int workers = 0): mode(m) {
        if (workers) jobs = std::make_unique<JobSystemThreadPool>(cMaxPhysicsJobs, cMaxPhysicsBarriers, workers);
        else jobs = std::make_unique<JobSystemSingleThreaded>(cMaxPhysicsJobs);
        physics.Init(4096, 0, 32768, 16384, layers, layers, layers);
        auto s = physics.GetPhysicsSettings();
#ifndef PAIRLAB_STOCK
        s.mSelectiveSubstepMask = mode == 2? Fast : 0;
#endif
        s.mAllowSleeping = false;
        physics.SetPhysicsSettings(s);
    }
    ~World() {
        for (auto &c: joints) physics.RemoveConstraint(c);
        joints.clear();
        BodyIDVector ids; physics.GetBodies(ids);
        auto &bi = physics.GetBodyInterface();
        bi.RemoveBodies(ids.data(), int(ids.size())); bi.DestroyBodies(ids.data(), int(ids.size()));
    }
    BodyID add(const Shape *shape, RVec3 p, float mass, bool fast = false, CollisionGroup group = {}) {
        BodyCreationSettings s(shape, p, Quat::sIdentity(), mass? EMotionType::Dynamic : EMotionType::Static, mass? 1 : 0);
        s.mAllowSleeping = false;
        s.mLinearDamping = s.mAngularDamping = 0;
        s.mUserData = fast? Fast : 0;
        s.mFriction = .5f;
        s.mCollisionGroup = group;
        if (mass) { s.mOverrideMassProperties = EOverrideMassProperties::CalculateInertia; s.mMassPropertiesOverride.mMass = mass; }
        return physics.GetBodyInterface().CreateAndAddBody(s, EActivation::Activate);
    }
    void step() {
        auto err = physics.Update(Frame, mode == 0? 1 : 4, &temp, jobs.get());
        if (err != EPhysicsUpdateError::None) throw std::runtime_error("Jolt update error");
    }
    double jointError() const {
        double e = 0;
        for (auto &j: joints) {
            auto a = j->GetBody1()->GetCenterOfMassTransform() * j->GetConstraintToBody1Matrix().GetTranslation();
            auto b = j->GetBody2()->GetCenterOfMassTransform() * j->GetConstraintToBody2Matrix().GetTranslation();
            e = std::max(e, (a-b).Length());
        }
        return e;
    }
};

// Analytic finite-mass impulse check; no joints, gravity, friction or damping.
void impact(int mode, float mass, bool welded, float restitution) {
    World w(mode);
    w.physics.SetGravity(Vec3::sZero());
    auto &bi = w.physics.GetBodyInterface();
    auto a = w.add(new SphereShape(.2f), RVec3(-.45, 0, 0), 2, true);
    auto b = w.add(new SphereShape(.2f), RVec3(0, 0, 0), mass);
    BodyID c;
    if (welded) {
        c = w.add(new SphereShape(.2f), RVec3(.5, 0, 0), mass);
        FixedConstraintSettings s; s.mAutoDetectPoint = true;
        w.joints.push_back(bi.CreateConstraint(&s, b, c)); w.physics.AddConstraint(w.joints.back());
    }
    bi.SetFriction(a, 0); bi.SetFriction(b, 0);
    bi.SetRestitution(a, restitution); bi.SetRestitution(b, restitution);
    bi.SetLinearVelocity(a, Vec3(4, 0, 0));
    double peakError = 0, peakEnergy = 0;
    for (int i = 0; i < 90; ++i) {
        w.step(); peakError = std::max(peakError, w.jointError());
        double e = bi.GetLinearVelocity(a).LengthSq() + .5 * mass * bi.GetLinearVelocity(b).LengthSq();
        if (welded) e += .5 * mass * bi.GetLinearVelocity(c).LengthSq();
        peakEnergy = std::max(peakEnergy, e);
    }
    auto va = bi.GetLinearVelocity(a).GetX(), vb = bi.GetLinearVelocity(b).GetX();
    double momentum = 2 * va + mass * vb + (welded? mass * bi.GetLinearVelocity(c).GetX() : 0);
    printf("{\"kind\":\"impact\",\"mode\":%d,\"mass\":%.3f,\"welded\":%s,\"restitution\":%.2f,\"va\":%.9g,\"vb\":%.9g,\"momentum_error\":%.9g,\"peak_energy_ratio\":%.9g,\"joint_error_cm\":%.9g}\n",
        mode, mass, welded?"true":"false", restitution, va, vb, abs(momentum - 8), peakEnergy / 16, peakError * 100);
}

struct Skeleton {
    std::vector<BodyID> bodies;
};
Skeleton rig(World &w, int index, RVec3 root, bool fast) {
    // Synthetic articulated stress fixture, NOT the authored UE PHAT or NN workload.
    std::vector<Vec3> pos {Vec3(0,1,0)};
    std::vector<int> parent {-1};
    for (int i=1;i<=8;++i) {pos.push_back(Vec3(0,1+.1f*i,0)); parent.push_back(i-1);}
    for (int side: {-1,1}) {
        int p=6;
        for(int i=0;i<4;++i) {pos.push_back(Vec3(side*(.16f+.18f*i),1.6f-.05f*i,0)); parent.push_back(p);p=int(pos.size())-1;}
    }
    for (int side: {-1,1}) {
        int p=0;
        for(int i=0;i<3;++i) {pos.push_back(Vec3(side*.13f,.75f-.29f*i,i==2?.10f:0)); parent.push_back(p);p=int(pos.size())-1;}
    }
    Ref<GroupFilterTable> filter = new GroupFilterTable(1); // Same subgroup never collides with itself.
    Skeleton result;
    for (int i=0;i<int(pos.size());++i) {
        result.bodies.push_back(w.add(new BoxShape(Vec3(.065f,.065f,.065f),.005f), root+RVec3(pos[i]), 3, fast, CollisionGroup(filter,index,0)));
        if(i) {
            SwingTwistConstraintSettings s;
            s.mPosition1 = s.mPosition2 = root + RVec3((pos[i]+pos[parent[i]])*.5f);
            s.mNormalHalfConeAngle = s.mPlaneHalfConeAngle = .6f;
            s.mTwistMinAngle=-.4f;s.mTwistMaxAngle=.4f;
            auto j = w.physics.GetBodyInterface().CreateConstraint(&s,result.bodies[parent[i]],result.bodies[i]);
            w.physics.AddConstraint(j);w.joints.push_back(j);
        }
    }
    return result;
}

void crowd(int mode, int workers, int run) {
    World w(mode,workers);
    w.add(new BoxShape(Vec3(30,.5f,30)), RVec3(0,-.5,0),0);
    std::vector<Skeleton> rigs;
    for(int i=0;i<100;++i) rigs.push_back(rig(w,i,RVec3((i%10)*3.-14,0,(i/10)*3.-14),i<2));
    w.physics.OptimizeBroadPhase();
    std::vector<double> times;
    double maxError=0;
    for(int frame=0;frame<360;++frame) {
        // Keep all 2300 dynamic bodies active; repeatedly disturb the articulated rigs.
        if(frame%60==0) for(int i=0;i<100;++i) w.physics.GetBodyInterface().AddImpulse(rigs[i].bodies[8],Vec3(1,4,1));
        auto start=std::chrono::steady_clock::now(); w.step();
        double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
        if(frame>=60) times.push_back(ms);
        maxError=std::max(maxError,w.jointError());
    }
    double sum=0;for(auto t:times) sum+=t;std::sort(times.begin(),times.end());
    auto p=w.physics.GetBodyInterface().GetPosition(rigs[99].bodies[8]);
    printf("{\"kind\":\"crowd\",\"mode\":%d,\"workers\":%d,\"run\":%d,\"bodies\":2300,\"joints\":2200,\"mean_ms\":%.9g,\"p95_ms\":%.9g,\"max_joint_error_cm\":%.9g,\"coarse_probe\":[%.9g,%.9g,%.9g]}\n",mode,workers,run,sum/times.size(),times[size_t(times.size()*.95)],maxError*100,p.GetX(),p.GetY(),p.GetZ());
}

struct Sample { RVec3 p; Quat q; Vec3 v,w; };
std::vector<Sample> interaction(int mode, bool boundary, bool toggle) {
    World world(mode);
    world.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto a=rig(world,0,RVec3(-.45,0,0),true);
    auto b=rig(world,1,RVec3(.45,0,0),!boundary);
    std::vector<Sample> result;
    double err=0, maxSpeed=0, minY=100;
    auto &bi=world.physics.GetBodyInterface();
    for(int f=0;f<180;++f) {
        if(toggle && f%30==0) {
#ifndef PAIRLAB_STOCK
            world.mode=world.mode==2?0:2;
            auto s=world.physics.GetPhysicsSettings();s.mSelectiveSubstepMask=world.mode==2?Fast:0;world.physics.SetPhysicsSettings(s);
#endif
        }
        if(f%45==0) {
            bi.AddImpulse(a.bodies[12],Vec3(8,1,0));
            bi.AddImpulse(b.bodies[16],Vec3(-8,1,0));
        }
        world.step();err=std::max(err,world.jointError());
        for(auto *r:{&a,&b}) for(auto id:r->bodies) {
            auto p=bi.GetPosition(id);auto v=bi.GetLinearVelocity(id);auto w=bi.GetAngularVelocity(id);auto q=bi.GetRotation(id);
            if(!std::isfinite(p.LengthSq())||!std::isfinite(v.LengthSq())||!std::isfinite(w.LengthSq()))throw std::runtime_error("nonfinite interaction");
            result.push_back({p,q,v,w});maxSpeed=std::max(maxSpeed,double(v.Length()));minY=std::min(minY,p.GetY());
        }
    }
    printf("{\"kind\":\"interaction\",\"mode\":%d,\"boundary\":%s,\"toggle\":%s,\"peak_joint_cm\":%.9g,\"peak_speed\":%.9g,\"min_center_y\":%.9g}\n",mode,boundary?"true":"false",toggle?"true":"false",err*100,maxSpeed,minY);
    uint64 digest=14695981039346656037ULL;
    for(const auto &s:result) {
        double values[]={s.p.GetX(),s.p.GetY(),s.p.GetZ(),s.q.GetX(),s.q.GetY(),s.q.GetZ(),s.q.GetW(),s.v.GetX(),s.v.GetY(),s.v.GetZ(),s.w.GetX(),s.w.GetY(),s.w.GetZ()};
        for(double value:values) {uint64 bits=std::bit_cast<uint64>(value);for(int i=0;i<8;++i) {digest^=(bits>>(8*i))&255;digest*=1099511628211ULL;}}
    }
    printf("{\"kind\":\"trace_digest\",\"mode\":%d,\"boundary\":%s,\"toggle\":%s,\"fnv64\":\"%016llx\"}\n",mode,boundary?"true":"false",toggle?"true":"false",(unsigned long long)digest);
    return result;
}
void compare(const char*label,const std::vector<Sample>&a,const std::vector<Sample>&b) {
    double p=0,v=0,w=0,angle=0;
    for(size_t i=0;i<a.size();++i) {p=std::max(p,(a[i].p-b[i].p).Length());v=std::max(v,double((a[i].v-b[i].v).Length()));w=std::max(w,double((a[i].w-b[i].w).Length()));if(a[i].q!=b[i].q)angle=std::max(angle,double(2*ACos(std::min(1.f,abs(a[i].q.Normalized().Dot(b[i].q.Normalized()))))));}
    printf("{\"kind\":\"comparison\",\"label\":\"%s\",\"max_position_cm\":%.9g,\"max_velocity\":%.9g,\"max_angvel\":%.9g,\"max_angle_deg\":%.9g}\n",label,p*100,v,w,angle*180/JPH_PI);
}

void cadence() {
    World world(2);world.physics.SetGravity(Vec3::sZero());
    auto &bi=world.physics.GetBodyInterface();
    auto a=world.add(new SphereShape(.1f),RVec3(0,0,0),2,true);
    auto b=world.add(new SphereShape(.1f),RVec3(10,0,0),2,false);
    bi.SetLinearVelocity(a,Vec3(1,0,0));bi.SetLinearVelocity(b,Vec3(1,0,0));
    bi.AddForce(a,Vec3(12,0,0));bi.AddForce(b,Vec3(12,0,0));
    struct Observer:PhysicsStepListener {
        BodyID a,b;std::vector<double> pa,pb;
        void OnStep(const PhysicsStepListenerContext&c) override {
            const auto &i=c.mPhysicsSystem->GetBodyInterfaceNoLock();
            pa.push_back(i.GetPosition(a).GetX());pb.push_back(i.GetPosition(b).GetX());
        }
    } observe;
    observe.a=a;observe.b=b;world.physics.AddStepListener(&observe);world.step();world.physics.RemoveStepListener(&observe);
    if(observe.pa.size()!=4 || observe.pb[1]!=observe.pb[2] || observe.pb[2]!=observe.pb[3] || !(observe.pa[1]<observe.pa[2]&&observe.pa[2]<observe.pa[3]))throw std::runtime_error("wrong integration cadence");
    float va=bi.GetLinearVelocity(a).GetX(),vb=bi.GetLinearVelocity(b).GetX();
    if(abs(va-1.1f)>1e-6f||abs(vb-1.1f)>1e-6f)throw std::runtime_error("force timestep mismatch");
    world.step();
    if(abs(bi.GetLinearVelocity(a).GetX()-va)>1e-6f||abs(bi.GetLinearVelocity(b).GetX()-vb)>1e-6f)throw std::runtime_error("force not cleared");
    printf("{\"kind\":\"cadence\",\"pass\":true,\"fast_updates\":4,\"coarse_updates\":1,\"fast_velocity\":%.9g,\"coarse_velocity\":%.9g,\"force_cleared\":true}\n",va,vb);
}

void selection() {
#ifndef PAIRLAB_STOCK
    World world(0);world.physics.SetGravity(Vec3::sZero());
    auto a=world.add(new SphereShape(.1f),RVec3(0,0,0),2);
    auto b=world.add(new SphereShape(.1f),RVec3(1,0,0),2);
    auto c=world.add(new SphereShape(.1f),RVec3(2,0,0),2);
    auto &bi=world.physics.GetBodyInterface();bi.SetUserData(a,123);bi.SetUserData(b,456);bi.SetUserData(c,789);
    PairPromotion promotion;std::string reason;
    if(!promotion.Begin(world.physics,{a},{b},reason))throw std::runtime_error(reason);
    world.mode=2;world.step();promotion.End();world.mode=0;world.step();
    if(bi.GetUserData(a)!=123||bi.GetUserData(b)!=456||bi.GetUserData(c)!=789)throw std::runtime_error("selection changed user data");
    FixedConstraintSettings joint;joint.mAutoDetectPoint=true;
    world.joints.push_back(bi.CreateConstraint(&joint,b,c));world.physics.AddConstraint(world.joints.back());
    if(promotion.Begin(world.physics,{a},{b},reason))throw std::runtime_error("accepted crossing joint");
    if(promotion.Active()||bi.GetUserData(a)!=123||bi.GetUserData(b)!=456)throw std::runtime_error("rejected selection mutated world");
    printf("{\"kind\":\"selection\",\"pass\":true,\"restored_user_data\":true,\"crossing_joint_declined_without_mutation\":true}\n");
#endif
}

void glancing(int mode) {
    World world(mode);world.physics.SetGravity(Vec3::sZero());auto &bi=world.physics.GetBodyInterface();
    auto a=world.add(new SphereShape(.12f),RVec3(-.34,.18,.07),2,true);
    auto b=world.add(new BoxShape(Vec3(.2f,.3f,.25f),.01f),RVec3(0,0,0),8);
    bi.SetFriction(a,.6f);bi.SetFriction(b,.6f);bi.SetLinearVelocity(a,Vec3(3,1,.5f));
    double pError=0,maxAngular=0;
    for(int i=0;i<90;++i) {
        world.step();Vec3 p=2*bi.GetLinearVelocity(a)+8*bi.GetLinearVelocity(b)-Vec3(6,2,1);
        pError=std::max(pError,double(p.Length()));maxAngular=std::max(maxAngular,double(bi.GetAngularVelocity(b).Length()));
    }
    auto v=bi.GetLinearVelocity(b),omega=bi.GetAngularVelocity(b);
    printf("{\"kind\":\"glancing\",\"mode\":%d,\"momentum_error\":%.9g,\"outside_peak_angvel\":%.9g,\"outside_velocity\":[%.9g,%.9g,%.9g],\"outside_angvel\":[%.9g,%.9g,%.9g]}\n",mode,pError,maxAngular,v.GetX(),v.GetY(),v.GetZ(),omega.GetX(),omega.GetY(),omega.GetZ());
}

int main(int argc,char**argv) {
#ifdef _WIN32
    // Restrict only this disposable harness main thread to the host's high class
    // processors, queried from Windows; workers retain normal scheduler affinity.
    ULONG bytes=0;GetSystemCpuSetInformation(nullptr,0,&bytes,GetCurrentProcess(),0);
    std::vector<unsigned char> cpu(bytes);
    if(bytes && GetSystemCpuSetInformation(reinterpret_cast<PSYSTEM_CPU_SET_INFORMATION>(cpu.data()),bytes,&bytes,GetCurrentProcess(),0)) {
        BYTE highest=0;for(ULONG i=0;i<bytes;) {auto*c=reinterpret_cast<PSYSTEM_CPU_SET_INFORMATION>(cpu.data()+i);if(c->Type==CpuSetInformation)highest=std::max(highest,c->CpuSet.EfficiencyClass);i+=c->Size;}
        DWORD_PTR mask=0;for(ULONG i=0;i<bytes;) {auto*c=reinterpret_cast<PSYSTEM_CPU_SET_INFORMATION>(cpu.data()+i);if(c->Type==CpuSetInformation && c->CpuSet.Group==0 && c->CpuSet.EfficiencyClass==highest) mask|=DWORD_PTR(1)<<c->CpuSet.LogicalProcessorIndex;i+=c->Size;}
        auto old=mask?SetThreadAffinityMask(GetCurrentThread(),mask):0;
        fprintf(stderr,"Harness main thread affinity mask=%llu previous=%llu; process ends after test.\n",(unsigned long long)mask,(unsigned long long)old);
    }
#endif
    RegisterDefaultAllocator(); Factory::sInstance=new Factory; RegisterTypes();
    AssertFailed=[](const char*e,const char*m,const char*f,uint l){fprintf(stderr,"ASSERT %s:%u %s %s\n",f,l,e,m?m:"");std::exit(2);return false;};
    try {
        if(argc>1 && std::string(argv[1])=="crowd") {
            int workers=argc>2?std::atoi(argv[2]):7;
            for(int run=0;run<2;++run) for(int mode: (run==0?std::vector<int>{0,2,1}:std::vector<int>{1,2,0})) crowd(mode,workers,run);
        } else if(argc>1 && std::string(argv[1])=="interaction") {
#ifdef PAIRLAB_STOCK
            interaction(1,false,false);interaction(0,true,false);
#else
            cadence();
            selection();
            for(int mode=0;mode<3;++mode)glancing(mode);
            auto full=interaction(1,false,false), selective=interaction(2,false,false);
            compare("selected_pair_vs_global4",full,selective);
            auto normal=interaction(0,true,false), boundary=interaction(2,true,false);
            compare("dynamic_boundary_vs_global1",normal,boundary);
            interaction(2,false,true);
#endif
        } else for(float mass:{.2f,2.f,20.f}) for(bool welded:{false,true}) for(float restitution:{0.f,.5f}) for(int mode=0;mode<3;++mode) impact(mode,mass,welded,restitution);
    } catch(const std::exception&e) {fprintf(stderr,"FAIL %s\n",e.what());return 3;}
    UnregisterTypes();delete Factory::sInstance;Factory::sInstance=nullptr;
}
