#ifdef _WIN32
#define _CRT_SECURE_NO_WARNINGS  // std::getenv for the PAIRLAB_* options
#endif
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
#include <mutex>
#include <atomic>
#include <tuple>
#include <Jolt/Physics/Collision/ContactListener.h>
#ifdef _WIN32
#define NOMINMAX
#include <Windows.h>
#endif

using namespace JPH;
constexpr uint64 Fast = uint64(1) << 63;
constexpr float Frame = 1.f / 60;
// collision steps per frame of modes 1 (global) and 2 (selected pair); PAIRLAB_STEPS (2..8), default 4
static int gSteps() { static int n = std::getenv("PAIRLAB_STEPS")? std::max(2, std::min(8, std::atoi(std::getenv("PAIRLAB_STEPS")))) : 4; return n; }
struct Layers final : BroadPhaseLayerInterface, ObjectVsBroadPhaseLayerFilter, ObjectLayerPairFilter {
    uint GetNumBroadPhaseLayers() const override { return 2; }
    BroadPhaseLayer GetBroadPhaseLayer(ObjectLayer l) const override { return BroadPhaseLayer(l); }
    bool ShouldCollide(ObjectLayer a, BroadPhaseLayer b) const override { return a || b.GetValue(); }
    bool ShouldCollide(ObjectLayer a, ObjectLayer b) const override { return a || b; }
#if defined(JPH_EXTERNAL_PROFILE) || defined(JPH_PROFILE_ENABLED)
    const char *GetBroadPhaseLayerName(BroadPhaseLayer l) const override { return l.GetValue() ? "moving" : "static"; }
#endif
};
bool gSleep = false;  // `sleep` tests: world and bodies may sleep (MiniLab option B)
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
        s.mAllowSleeping = gSleep;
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
        s.mAllowSleeping = gSleep;
        s.mLinearDamping = s.mAngularDamping = 0;
        s.mUserData = fast? Fast : 0;
        s.mFriction = .5f;
        s.mCollisionGroup = group;
        if (mass) { s.mOverrideMassProperties = EOverrideMassProperties::CalculateInertia; s.mMassPropertiesOverride.mMass = mass; }
        return physics.GetBodyInterface().CreateAndAddBody(s, EActivation::Activate);
    }
    void step() {
        auto err = physics.Update(Frame, mode == 0? 1 : gSteps(), &temp, jobs.get());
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

#ifndef _WIN32
#include <time.h>
static double gCpuMs() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec * 1e3 + t.tv_nsec * 1e-6; }
#else
static double gCpuMs() { return 0; }  // Windows: timings use the wall clock
#endif
bool gUseCpu = false;  // single-threaded: time steps with this thread's CPU clock
struct StepClock : PhysicsStepListener {
    std::vector<std::chrono::steady_clock::time_point> marks;
    std::vector<double> cpu;
    void OnStep(const PhysicsStepListenerContext &) override { marks.push_back(std::chrono::steady_clock::now()); cpu.push_back(gCpuMs()); }
};
bool gProfileSteps = false;
#ifdef JPH_PROFILE_ENABLED
#include <map>
#include <string>
// Exclusive CPU time per job name per collision step, from the profiler's samples on this (only) thread.
struct JobProfile {
    std::map<std::string, std::vector<double>> ms;  // name -> per step index (0..3, 4 = outside the steps)
    int frames = 0;
    void collect() {
        ProfileThread *t = ProfileThread::sGetInstance(); if (!t) return;
        uint n = t->mCurrentSample; ProfileSample *s = t->mSamples;
        std::vector<int> order(n); for (uint i = 0; i < n; ++i) order[i] = int(i);
        std::sort(order.begin(), order.end(), [&](int x, int y) { return s[x].mStartCycle < s[y].mStartCycle || (s[x].mStartCycle == s[y].mStartCycle && s[x].mEndCycle > s[y].mEndCycle); });
        // step index from the StepListeners jobs (one per step)
        std::vector<uint64> stepStart; for (int i : order) if (std::string(s[i].mName) == "StepListeners") stepStart.push_back(s[i].mStartCycle);
        auto stepOf = [&](uint64 c) { int k = -1; for (size_t j = 0; j < stepStart.size(); ++j) if (c >= stepStart[j]) k = int(j); return k < 0 ? 0 : std::min(k, 3); };
        double perMs = 1000.0 / double(Profiler::sInstance->GetProcessorTicksPerSecond());
        std::vector<int> stack;
        std::vector<double> child(n, 0);
        for (int i : order) {
            while (!stack.empty() && s[stack.back()].mEndCycle <= s[i].mStartCycle) stack.pop_back();
            if (!stack.empty()) child[stack.back()] += double(s[i].mEndCycle - s[i].mStartCycle);
            stack.push_back(i);
        }
        for (int i : order) {
            auto &v = ms[s[i].mName]; if (v.empty()) v.assign(5, 0);
            v[stepOf(s[i].mStartCycle)] += (double(s[i].mEndCycle - s[i].mStartCycle) - child[i]) * perMs;
        }
        ++frames;
    }
};
#endif
struct CountingListener final : ContactListener {  // PAIRLAB_LISTENER=1: a minimal contact listener, as a game has one
    std::atomic<uint64> n{0};
    void OnContactAdded(const Body&,const Body&,const ContactManifold&,ContactSettings&) override {++n;}
    void OnContactPersisted(const Body&,const Body&,const ContactManifold&,ContactSettings&) override {++n;}
    void OnContactRemoved(const SubShapeIDPair&) override {++n;}
};
void crowd(int mode, int workers, int run) {
    World w(mode,workers);
    const int rigs_n = std::getenv("PAIRLAB_RIGS")? std::max(2, std::min(170, std::atoi(std::getenv("PAIRLAB_RIGS")))) : 100;  // crowd size (two selected)
    CountingListener listener; const bool use_listener = std::getenv("PAIRLAB_LISTENER") && std::atoi(std::getenv("PAIRLAB_LISTENER"));
    if (use_listener) w.physics.SetContactListener(&listener);
    StepClock clock; if (gProfileSteps) w.physics.AddStepListener(&clock);
#ifdef JPH_PROFILE_ENABLED
    JobProfile prof;
#endif
    std::vector<double> stepTotals(4, 0); int profiled = 0;
    w.add(new BoxShape(Vec3(30,.5f,30)), RVec3(0,-.5,0),0);
    std::vector<Skeleton> rigs;
    for(int i=0;i<rigs_n;++i) rigs.push_back(rig(w,i,RVec3((i%10)*3.-14,0,(i/10)*3.-14),i<2));
    w.physics.OptimizeBroadPhase();
    std::vector<double> times;
    double maxError=0;
    for(int frame=0;frame<360;++frame) {
        // Keep all 2300 dynamic bodies active; repeatedly disturb the articulated rigs.
        if(frame%60==0) for(int i=0;i<rigs_n;++i) w.physics.GetBodyInterface().AddImpulse(rigs[i].bodies[8],Vec3(1,4,1));
        clock.marks.clear(); clock.cpu.clear();
        double cpu0=gCpuMs();
        auto start=std::chrono::steady_clock::now(); w.step();
        auto end=std::chrono::steady_clock::now();
        double cpu1=gCpuMs();
        double ms=gUseCpu? cpu1-cpu0 : std::chrono::duration<double,std::milli>(end-start).count();
        if (gProfileSteps && frame>=60) {  // per collision step: from its listener call to the next one (the first from Update's start, the last to its end)
            clock.marks.insert(clock.marks.begin(), start); clock.marks.push_back(end);
            clock.cpu.insert(clock.cpu.begin(), cpu0); clock.cpu.push_back(cpu1);
            // marks: start, L0, L1.., end; step k spans L_k..L_{k+1} (step 0 includes start..L0)
            size_t n = clock.marks.size() - 2;
            for (size_t k = 0; k < n && k < 4; ++k) stepTotals[k] += gUseCpu? clock.cpu[k + 2] - clock.cpu[k == 0 ? 0 : k + 1] : std::chrono::duration<double,std::milli>(clock.marks[k + 2] - clock.marks[k == 0 ? 0 : k + 1]).count();
            ++profiled;
        }
        if(frame>=60) times.push_back(ms);
#ifdef JPH_PROFILE_ENABLED
        if (gProfileSteps && frame >= 60) prof.collect();
        JPH_PROFILE_NEXTFRAME();
#endif
        maxError=std::max(maxError,w.jointError());
    }
    double sum=0;for(auto t:times) sum+=t;std::sort(times.begin(),times.end());
    auto p=w.physics.GetBodyInterface().GetPosition(rigs.back().bodies[8]);
#ifdef JPH_PROFILE_ENABLED
    if (gProfileSteps && prof.frames) {
        std::vector<std::pair<double, std::string>> rows;
        for (auto &[name, v] : prof.ms) { double tot = 0; for (double x : v) tot += x; rows.push_back({tot, name}); }
        std::sort(rows.rbegin(), rows.rend());
        printf("{\"kind\":\"jobs\",\"mode\":%d,\"rows\":[", mode);
        bool first = true;
        for (auto &[tot, name] : rows) { auto &v = prof.ms[name]; if (tot / prof.frames < 0.002) continue;
            printf("%s[\"%s\",%.4f,%.4f,%.4f,%.4f]", first ? "" : ",", name.c_str(), v[0] / prof.frames, v[1] / prof.frames, v[2] / prof.frames, v[3] / prof.frames); first = false; }
        printf("]}\n");
    }
#endif
    if (gProfileSteps && profiled) printf("{\"kind\":\"steps\",\"mode\":%d,\"step_ms\":[%.4f,%.4f,%.4f,%.4f]}\n", mode, stepTotals[0]/profiled, stepTotals[1]/profiled, stepTotals[2]/profiled, stepTotals[3]/profiled);
    if (use_listener) w.physics.SetContactListener(nullptr);
    printf("{\"kind\":\"crowd\",\"mode\":%d,\"workers\":%d,\"run\":%d,\"bodies\":%d,\"joints\":%d,\"listener\":%s,\"mean_ms\":%.9g,\"p95_ms\":%.9g,\"max_joint_error_cm\":%.9g,\"coarse_probe\":[%.9g,%.9g,%.9g]}\n",mode,workers,run,rigs_n*23,rigs_n*22,use_listener?"true":"false",sum/times.size(),times[size_t(times.size()*.95)],maxError*100,p.GetX(),p.GetY(),p.GetZ());
}

// Paired timing: a one-step crowd and a selected-pair crowd in the same process, stepped alternately frame by frame,
// so host noise hits both alike. Reports the per-frame difference (pair - one step) and the pair's per-step times.
//   paired <workers> [frames]   (PAIRLAB_RIGS = crowd size, PAIRLAB_LISTENER=1 adds a contact listener)
void paired(int workers, int frames) {
    const int rigs_n = std::getenv("PAIRLAB_RIGS")? std::max(2, std::min(170, std::atoi(std::getenv("PAIRLAB_RIGS")))) : 100;
    const bool use_listener = std::getenv("PAIRLAB_LISTENER") && std::atoi(std::getenv("PAIRLAB_LISTENER"));
    struct Crowd {
        World w; std::vector<Skeleton> rigs; StepClock clock; CountingListener listener;
        Crowd(int mode, int workers, int n, bool listen): w(mode, workers) {
            if (listen) w.physics.SetContactListener(&listener);
            w.physics.AddStepListener(&clock);
            w.add(new BoxShape(Vec3(30,.5f,30)), RVec3(0,-.5,0), 0);
            for (int i = 0; i < n; ++i) rigs.push_back(rig(w, i, RVec3((i%10)*3.-14, 0, (i/10)*3.-14), i < 2));
            w.physics.OptimizeBroadPhase();
        }
        ~Crowd() { w.physics.RemoveStepListener(&clock); w.physics.SetContactListener(nullptr); }
        double step(int frame, std::vector<double> &steps) {
            if (frame % 60 == 0) for (auto &r : rigs) w.physics.GetBodyInterface().AddImpulse(r.bodies[8], Vec3(1,4,1));
            clock.marks.clear();
            auto start = std::chrono::steady_clock::now(); w.step(); auto end = std::chrono::steady_clock::now();
            clock.marks.insert(clock.marks.begin(), start); clock.marks.push_back(end);
            steps.assign(4, 0);
            for (size_t k = 0; k + 2 < clock.marks.size() + 0 && k < 4; ++k) steps[k] = std::chrono::duration<double,std::milli>(clock.marks[k + 2] - clock.marks[k == 0 ? 0 : k + 1]).count();
            return std::chrono::duration<double,std::milli>(end - start).count();
        }
    };
    Crowd one(0, workers, rigs_n, use_listener), pair(2, workers, rigs_n, use_listener);
    std::vector<double> t1, t2, diff, s; std::vector<std::vector<double>> ps(4);
    for (int f = 0; f < frames; ++f) {
        // alternate which crowd goes first, so neither always runs right after the other
        double a, b;
        if (f % 2 == 0) { a = one.step(f, s); b = pair.step(f, s); } else { b = pair.step(f, s); std::vector<double> keep = s; a = one.step(f, s); s = keep; }
        if (f < 60) continue;
        t1.push_back(a); t2.push_back(b); diff.push_back(b - a); for (int k = 0; k < 4; ++k) ps[k].push_back(s[k]);
    }
    auto med = [](std::vector<double> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; };
    auto mean = [](const std::vector<double> &v) { double x = 0; for (double y : v) x += y; return x / v.size(); };
    auto p1 = one.w.physics.GetBodyInterface().GetPosition(one.rigs.back().bodies[8]), p2 = pair.w.physics.GetBodyInterface().GetPosition(pair.rigs.back().bodies[8]);
    printf("{\"kind\":\"paired\",\"workers\":%d,\"rigs\":%d,\"listener\":%s,\"frames\":%zu,\"one_step_mean_ms\":%.4f,\"pair_mean_ms\":%.4f,\"one_step_median_ms\":%.4f,\"pair_median_ms\":%.4f,\"extra_median_ms\":%.4f,\"extra_mean_ms\":%.4f,\"pair_step_median_ms\":[%.4f,%.4f,%.4f,%.4f],\"probe_equal\":%s}\n",
        workers, rigs_n, use_listener?"true":"false", t1.size(), mean(t1), mean(t2), med(t1), med(t2), med(diff), mean(diff), med(ps[0]), med(ps[1]), med(ps[2]), med(ps[3]), p1 == p2 ? "true" : "false");
}

struct Sample { RVec3 p; Quat q; Vec3 v,w; };
int gInteractionWorkers = 0;  // PAIRLAB_WORKERS: run the interaction traces on a thread pool (the digests must not change)
std::vector<Sample> interaction(int mode, bool boundary, bool toggle) {
    World world(mode, gInteractionWorkers);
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
    const size_t n=size_t(gSteps());bool cadence_ok=observe.pa.size()==n;
    for(size_t k=2;cadence_ok&&k<n;++k) cadence_ok=observe.pb[k]==observe.pb[1]&&observe.pa[k-1]<observe.pa[k];
    if(!cadence_ok)throw std::runtime_error("wrong integration cadence");
    float va=bi.GetLinearVelocity(a).GetX(),vb=bi.GetLinearVelocity(b).GetX();
    if(abs(va-1.1f)>1e-6f||abs(vb-1.1f)>1e-6f)throw std::runtime_error("force timestep mismatch");
    world.step();
    if(abs(bi.GetLinearVelocity(a).GetX()-va)>1e-6f||abs(bi.GetLinearVelocity(b).GetX()-vb)>1e-6f)throw std::runtime_error("force not cleared");
    printf("{\"kind\":\"cadence\",\"pass\":true,\"fast_updates\":%d,\"coarse_updates\":1,\"fast_velocity\":%.9g,\"coarse_velocity\":%.9g,\"force_cleared\":true}\n",gSteps(),va,vb);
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

// Bodies that activate during the microsteps (a selected body asleep under a falling selected body, and an
// unselected one): all selected must match global four-step exactly; the unselected case must just run clean.
uint64 lateActivation(int mode, bool withOutsider, double drop) {
    World w(mode, gInteractionWorkers);
    auto &bi = w.physics.GetBodyInterface();
    w.add(new BoxShape(Vec3(5,.5f,5)), RVec3(0,-.5,0), 0);
    auto make = [&](RVec3 p, bool fast, EActivation act) {
        BodyCreationSettings s(new BoxShape(Vec3(.2f,.2f,.2f)), p, Quat::sIdentity(), EMotionType::Dynamic, 1);
        s.mAllowSleeping = gSleep; s.mUserData = fast? Fast : 0; s.mFriction = .5f;
        return bi.CreateAndAddBody(s, act);
    };
    std::vector<BodyID> ids { make(RVec3(0,drop,0),true,EActivation::Activate), make(RVec3(.05,.2,0),true,EActivation::DontActivate) };
    if (withOutsider) ids.push_back(make(RVec3(.4,.6,0),false,EActivation::DontActivate));
    uint64 digest = 14695981039346656037ULL;
    for (int f = 0; f < 120; ++f) {
        w.step();
        for (auto id : ids) {
            auto p = bi.GetPosition(id); auto v = bi.GetLinearVelocity(id);
            if (!std::isfinite(p.LengthSq()) || !std::isfinite(v.LengthSq())) throw std::runtime_error("nonfinite late activation");
            double vals[] = {p.GetX(), p.GetY(), p.GetZ(), v.GetX(), v.GetY(), v.GetZ()};
            for (double x : vals) { uint64 b = std::bit_cast<uint64>(x); for (int i = 0; i < 8; ++i) { digest ^= (b >> (8*i)) & 255; digest *= 1099511628211ULL; } }
        }
    }
    int active = 0; for (auto id : ids) active += bi.IsActive(id);
    printf("{\"kind\":\"late_activation\",\"mode\":%d,\"outsider\":%s,\"drop\":%.3f,\"active_after\":%d,\"fnv64\":\"%016llx\"}\n", mode, withOutsider?"true":"false", drop, active, (unsigned long long)digest);
    return digest;
}

// Contact callbacks (added / persisted / removed, per sub shape pair), as a per frame sorted multiset digest:
// the selective cache handling must give the same events as the reference build, and with every dynamic body
// selected the same events as global four-step.
struct EventLog final : ContactListener {
    std::mutex m; std::vector<std::tuple<int,uint32,uint32,uint32,uint32>> frame; uint64 digest=14695981039346656037ULL; uint64 counts[3]={0,0,0};
    void add(int k,const SubShapeIDPair &p){std::lock_guard l(m);frame.emplace_back(k,p.GetBody1ID().GetIndexAndSequenceNumber(),p.GetBody2ID().GetIndexAndSequenceNumber(),p.GetSubShapeID1().GetValue(),p.GetSubShapeID2().GetValue());++counts[k];}
    void OnContactAdded(const Body&a,const Body&b,const ContactManifold&mf,ContactSettings&) override {add(0,SubShapeIDPair(a.GetID(),mf.mSubShapeID1,b.GetID(),mf.mSubShapeID2));}
    void OnContactPersisted(const Body&a,const Body&b,const ContactManifold&mf,ContactSettings&) override {add(1,SubShapeIDPair(a.GetID(),mf.mSubShapeID1,b.GetID(),mf.mSubShapeID2));}
    void OnContactRemoved(const SubShapeIDPair&p) override {add(2,p);}
    void endFrame(){std::sort(frame.begin(),frame.end());for(auto &e:frame){uint32 v[]={uint32(std::get<0>(e)),std::get<1>(e),std::get<2>(e),std::get<3>(e),std::get<4>(e)};for(uint32 x:v)for(int i=0;i<4;++i){digest^=(x>>(8*i))&255;digest*=1099511628211ULL;}}digest^=0xff;digest*=1099511628211ULL;frame.clear();}
};
void listenerTrace(int mode, bool outsiders) {
    World w(mode, gInteractionWorkers); EventLog log; w.physics.SetContactListener(&log);
    w.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto a=rig(w,0,RVec3(-.45,0,0),true), b=rig(w,1,RVec3(.45,0,0),true);
    std::vector<Skeleton> others; if(outsiders) for(int i=0;i<4;++i) others.push_back(rig(w,2+i,RVec3(-1.5+i,0,1.2),false));
    auto &bi=w.physics.GetBodyInterface();
    for(int f=0;f<150;++f) {
        if(f%45==0) {bi.AddImpulse(a.bodies[12],Vec3(8,1,0));bi.AddImpulse(b.bodies[16],Vec3(-8,1,0));for(auto &o:others) bi.AddImpulse(o.bodies[8],Vec3(0,2,-6));}
        w.step(); log.endFrame();
    }
    printf("{\"kind\":\"contact_events\",\"mode\":%d,\"outsiders\":%s,\"added\":%llu,\"persisted\":%llu,\"removed\":%llu,\"fnv64\":\"%016llx\"}\n",mode,outsiders?"true":"false",(unsigned long long)log.counts[0],(unsigned long long)log.counts[1],(unsigned long long)log.counts[2],(unsigned long long)log.digest);
    w.physics.SetContactListener(nullptr);
}


// ---- MiniLab option B: pair substeps with world sleeping on
struct SleepTrace { std::vector<Sample> samples; std::vector<int> asleep; uint64 digest = 14695981039346656037ULL; };
static void hashSample(uint64 &d, const Sample &s, bool active) {
    double values[]={s.p.GetX(),s.p.GetY(),s.p.GetZ(),s.q.GetX(),s.q.GetY(),s.q.GetZ(),s.q.GetW(),s.v.GetX(),s.v.GetY(),s.v.GetZ(),s.w.GetX(),s.w.GetY(),s.w.GetZ(),active?1.0:0.0};
    for(double value:values) {uint64 bits=std::bit_cast<uint64>(value);for(int i=0;i<8;++i) {d^=(bits>>(8*i))&255;d*=1099511628211ULL;}}
}
// record a set of bodies each frame: samples, activity and the first frame each one is asleep
static void record(World &w, const std::vector<BodyID> &ids, int frame, SleepTrace &t) {
    auto &bi=w.physics.GetBodyInterface();
    if(t.asleep.empty()) t.asleep.assign(ids.size(),-1);
    for(size_t i=0;i<ids.size();++i) {
        Sample s{bi.GetPosition(ids[i]),bi.GetRotation(ids[i]),bi.GetLinearVelocity(ids[i]),bi.GetAngularVelocity(ids[i])};
        if(!std::isfinite(s.p.LengthSq())||!std::isfinite(s.v.LengthSq()))throw std::runtime_error("nonfinite sleep trace");
        bool active=bi.IsActive(ids[i]);
        if(!active && t.asleep[i]<0) t.asleep[i]=frame;
        if(active) t.asleep[i]=-1;
        t.samples.push_back(s); hashSample(t.digest,s,active);
    }
}
static int countAsleep(const SleepTrace &t){int n=0;for(int f:t.asleep)n+=f>=0;return n;}
static void sameTrace(const char *label, const SleepTrace &a, const SleepTrace &b) {
    compare(label,a.samples,b.samples);
    if(a.digest!=b.digest||a.asleep!=b.asleep) { fprintf(stderr,"%s: traces or sleep frames differ\n",label); throw std::runtime_error(label); }
}
static std::vector<BodyID> bodiesOf(std::initializer_list<const Skeleton*> rigs){std::vector<BodyID> v;for(auto*r:rigs)v.insert(v.end(),r->bodies.begin(),r->bodies.end());return v;}

// two fighters settle on the floor, nobody else: selected pair = global N, sleep frames included
SleepTrace sleepFighters(int mode) {
    World w(mode, gInteractionWorkers);
    w.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto a=rig(w,0,RVec3(-.45,.02,0),true), b=rig(w,1,RVec3(.45,.02,0),true);
    auto &bi=w.physics.GetBodyInterface(); SleepTrace t; auto ids=bodiesOf({&a,&b});
    for(int f=0;f<1800;++f) {
        if(f==20){bi.AddImpulse(a.bodies[12],Vec3(4,1,0));bi.AddImpulse(b.bodies[16],Vec3(-4,1,0));}
        w.step(); record(w,ids,f,t);
    }
    printf("{\"kind\":\"sleep_fighters\",\"mode\":%d,\"asleep\":%d,\"of\":%zu,\"fnv64\":\"%016llx\"}\n",mode,countAsleep(t),ids.size(),(unsigned long long)t.digest);
    return t;
}
// fighters and outsiders far apart: outsiders = global 1, fighters = global N
std::pair<SleepTrace,SleepTrace> sleepApart(int mode) {
    World w(mode, gInteractionWorkers);
    w.add(new BoxShape(Vec3(20,.5f,20)),RVec3(0,-.5,0),0);
    auto a=rig(w,0,RVec3(-.45,.02,0),true), b=rig(w,1,RVec3(.45,.02,0),true);
    std::vector<Skeleton> others; for(int i=0;i<3;++i) others.push_back(rig(w,2+i,RVec3(6+2.0*i,.02,4),false));
    auto &bi=w.physics.GetBodyInterface(); SleepTrace tf,to; auto fid=bodiesOf({&a,&b}); std::vector<BodyID> oid; for(auto&o:others)oid.insert(oid.end(),o.bodies.begin(),o.bodies.end());
    for(int f=0;f<1800;++f) {
        if(f==20){bi.AddImpulse(a.bodies[12],Vec3(4,1,0));bi.AddImpulse(b.bodies[16],Vec3(-4,1,0));for(auto&o:others)bi.AddImpulse(o.bodies[8],Vec3(0,1,-3));}
        w.step(); record(w,fid,f,tf); record(w,oid,f,to);
    }
    printf("{\"kind\":\"sleep_apart\",\"mode\":%d,\"fighters_asleep\":%d,\"outsiders_asleep\":%d,\"of\":%zu,\"fighters\":\"%016llx\",\"outsiders\":\"%016llx\"}\n",mode,countAsleep(tf),countAsleep(to),oid.size(),(unsigned long long)tf.digest,(unsigned long long)to.digest);
    return {tf,to};
}
// a fighter leaning on an outsider crate (a group), the other fighter alone. The group's bodies must change
// between awake and asleep all in the same frame; knocked awake, it settles and sleeps again; promotion toggles.
#ifndef PAIRLAB_STOCK
// A fighter lying on a dynamic slab (an outsider): a group. It must never sleep in parts; once asleep, a knock on the
// slab wakes it, and it settles and sleeps again, whole. The other fighter, alone, sleeps on its own. With toggle the
// promotion switches on and off every 37 frames.
void sleepGroup(bool toggle, int startMode = 2) {
    World w(startMode, gInteractionWorkers);
    w.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto crate=w.add(new BoxShape(Vec3(.7f,.1f,.5f),.01f),RVec3(0,.1,0),25);
    auto a=rig(w,0,RVec3(0,.22,0),true), b=rig(w,1,RVec3(3,.02,0),true);
    auto &bi=w.physics.GetBodyInterface();
    std::vector<BodyID> group=a.bodies; group.push_back(crate);
    auto bounds=[&](BodyID id){BodyLockRead l(w.physics.GetBodyLockInterface(),id);AABox box=l.GetBody().GetWorldSpaceBounds();box.ExpandBy(Vec3::sReplicate(.01f));return box;};
    int split=0, sleeps=0, b_sleeps=0, knock=-1, woke=-1, slept_after=-1; bool was_asleep=false, b_was=false;
    std::vector<int> prev_active(group.size(),1);
    uint64 digest=14695981039346656037ULL;
    for(int f=0;f<8000 && slept_after<0;++f) {
        if(toggle && f%37==0) { w.mode=w.mode==2?0:2; auto s=w.physics.GetPhysicsSettings(); s.mSelectiveSubstepMask=w.mode==2?Fast:0; w.physics.SetPhysicsSettings(s); }
        if(knock<0 && was_asleep && sleeps==1) { knock=f; bi.AddImpulse(crate,Vec3(0,40,0)); }   // knock the sleeping slab up
        w.step();
        AABox cb=bounds(crate); bool touching=false; for(auto id:a.bodies) touching|=bounds(id).Overlaps(cb);
        // sleeping in parts: a body of the group fell asleep this frame while another, touching, stays awake
        int active=0, fell=0; for(size_t i=0;i<group.size();++i){int act=bi.IsActive(group[i]);active+=act;fell+=prev_active[i]&&!act;prev_active[i]=act;}
        if(fell && active && touching) ++split;
        bool asleep=active==0;
        if(asleep&&!was_asleep) { ++sleeps; if(knock>=0) slept_after=f; }
        if(knock>=0 && woke<0 && active==int(group.size())) woke=f;
        was_asleep=asleep;
        bool bs=true; for(auto id:b.bodies) bs&=!bi.IsActive(id); if(bs&&!b_was)++b_sleeps; b_was=bs;
        for(auto id:group) hashSample(digest,{bi.GetPosition(id),bi.GetRotation(id),bi.GetLinearVelocity(id),bi.GetAngularVelocity(id)},bi.IsActive(id));
    }
    printf("{\"kind\":\"sleep_group\",\"mode\":%d,\"toggle\":%s,\"split_frames\":%d,\"first_sleep\":%s,\"knock\":%d,\"woke\":%d,\"slept_again\":%d,\"lone_fighter_slept\":%d,\"fnv64\":\"%016llx\"}\n",
        startMode,toggle?"true":"false",split,knock>=0?"true":"false",knock,woke,slept_after,b_sleeps,(unsigned long long)digest);
    if(split) throw std::runtime_error("a group slept in parts");
    if(knock<0) throw std::runtime_error("the group never slept");
    if(woke<0) throw std::runtime_error("the knock did not wake the whole group");
    if(slept_after<0) throw std::runtime_error("the group did not sleep again");
    if(b_sleeps<1) throw std::runtime_error("the lone fighter did not sleep");
}
#endif

void sleepProbe(int mode) {
    World w(mode); w.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto a=rig(w,0,RVec3(-.45,.02,0),true); auto &bi=w.physics.GetBodyInterface();
    for(int f=0;f<1200;++f){ w.step(); if(f%120==119){double v=0;int act=0;for(auto id:a.bodies){v=std::max(v,double(bi.GetLinearVelocity(id).Length()));act+=bi.IsActive(id);} printf("mode %d frame %d max_v %.4f active %d\n",mode,f,v,act);} }
}

void sleepProbe2(int mode, double x, float imp) {
    World w(mode); w.add(new BoxShape(Vec3(10,.5f,10)),RVec3(0,-.5,0),0);
    auto a=rig(w,0,RVec3(-x,.02,0),true), b=rig(w,1,RVec3(x,.02,0),true); auto &bi=w.physics.GetBodyInterface();
    int first=-1;
    for(int f=0;f<2400;++f){ if(f==20&&imp>0){bi.AddImpulse(a.bodies[12],Vec3(imp,1,0));bi.AddImpulse(b.bodies[16],Vec3(-imp,1,0));} w.step(); int act=0; for(auto *r:{&a,&b})for(auto id:r->bodies)act+=bi.IsActive(id); if(act<46&&first<0)first=f; if(f%400==399){double v=0;for(auto *r:{&a,&b})for(auto id:r->bodies)v=std::max(v,double(bi.GetLinearVelocity(id).Length())); printf("mode %d x %.2f imp %.0f frame %d max_v %.5f active %d\n",mode,x,imp,f,v,act);} }
    printf("  first sleep frame %d\n",first);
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
    JPH_PROFILE_START("Main");
    AssertFailed=[](const char*e,const char*m,const char*f,uint l){fprintf(stderr,"ASSERT %s:%u %s %s\n",f,l,e,m?m:"");std::exit(2);return false;};
    try {
        if(argc>1 && std::string(argv[1])=="steps") {  // per-step timing of the selective mode (and the references)
            gProfileSteps = true; int workers=argc>2?std::atoi(argv[2]):1;
            for(int mode: {0,2,1}) crowd(mode,workers,0);
        } else if(argc>1 && std::string(argv[1])=="bench") {  // modes 0 and 2 alternating, per-step timing: bench <workers> <reps>
            gProfileSteps = true; int workers=argc>2?std::atoi(argv[2]):1, reps=argc>3?std::atoi(argv[3]):3;
#ifndef _WIN32
            gUseCpu = workers == 0;  // single threaded: this thread's CPU time (excludes time stolen from a VM)
#endif
            for(int r=0;r<reps;++r) for(int mode: (r%2==0?std::vector<int>{0,2}:std::vector<int>{2,0})) crowd(mode,workers,r);
        } else if(argc>1 && std::string(argv[1])=="late") {
#ifndef PAIRLAB_STOCK
            int mode = argc>2? std::atoi(argv[2]) : 2; lateActivation(mode, argc>3, 1.205);
#endif
        } else if(argc>1 && std::string(argv[1])=="paired") {
            paired(argc>2?std::atoi(argv[2]):7, argc>3?std::atoi(argv[3]):960);
        } else if(argc>1 && std::string(argv[1])=="crowd") {
            int workers=argc>2?std::atoi(argv[2]):7;
            for(int run=0;run<2;++run) for(int mode: (run==0?std::vector<int>{0,2,1}:std::vector<int>{1,2,0})) crowd(mode,workers,run);
#ifndef PAIRLAB_STOCK
        } else if(argc>1 && std::string(argv[1])=="sleepprobe") { gSleep=true; for(int m:{0,1,2}) try{sleepGroup(false,m);}catch(const std::exception&e){fprintf(stderr,"mode %d: %s\n",m,e.what());}
#endif
        } else if(argc>1 && std::string(argv[1])=="sleep") {
            gSleep = true;
            if (const char *w = std::getenv("PAIRLAB_WORKERS")) gInteractionWorkers = std::atoi(w);
#ifdef PAIRLAB_STOCK
            sleepFighters(1); sleepApart(0); sleepApart(1);
            for (double drop : {1.205, 1.215}) lateActivation(1,false,drop);
#else
            auto f1=sleepFighters(1), f2=sleepFighters(2); sameTrace("sleep_fighters_selected_vs_globalN",f1,f2);
            if(countAsleep(f2)==0) throw std::runtime_error("nothing slept");
            auto p0=sleepApart(0), p1=sleepApart(1), p2=sleepApart(2);
            sameTrace("sleep_outsiders_vs_global1",p0.second,p2.second);
            sameTrace("sleep_fighters_vs_globalN",p1.first,p2.first);
            if(countAsleep(p2.second)==0||countAsleep(p2.first)==0) throw std::runtime_error("nothing slept (apart)");
            sleepGroup(false); sleepGroup(true);
            for (double drop : {1.205, 1.215}) {
                if (lateActivation(1,false,drop) != lateActivation(2,false,drop)) throw std::runtime_error("late activation (sleeping) differs from global N");
                lateActivation(2,true,drop);
            }
            printf("{\"kind\":\"sleep\",\"pass\":true}\n");
#endif
        } else if(argc>1 && std::string(argv[1])=="interaction") {
            if (const char *w = std::getenv("PAIRLAB_WORKERS")) gInteractionWorkers = std::atoi(w);
#ifdef PAIRLAB_STOCK
            interaction(1,false,false);interaction(0,true,false);
            // global modes only: what the patched build must reproduce with the selection off
            listenerTrace(1,false); listenerTrace(0,true);
            for (double drop : {1.205, 1.215}) lateActivation(1,false,drop);
#else
            cadence();
            selection();
            for(int mode=0;mode<3;++mode)glancing(mode);
            auto full=interaction(1,false,false), selective=interaction(2,false,false);
            compare("selected_pair_vs_global4",full,selective);
            auto normal=interaction(0,true,false), boundary=interaction(2,true,false);
            compare("dynamic_boundary_vs_global1",normal,boundary);
            interaction(2,false,true);
            listenerTrace(1,false); listenerTrace(2,false); listenerTrace(0,true); listenerTrace(2,true);
            // drop 1.205 m: the sleeping selected box is reached in a microstep (it joins the selected block), 1.215 m: in a first step
            for (double drop : {1.205, 1.215}) {
                if (lateActivation(1,false,drop) != lateActivation(2,false,drop)) throw std::runtime_error("late activation differs from global four-step");
                lateActivation(2,true,drop);
            }
#endif
        } else for(float mass:{.2f,2.f,20.f}) for(bool welded:{false,true}) for(float restitution:{0.f,.5f}) for(int mode=0;mode<3;++mode) impact(mode,mass,welded,restitution);
    } catch(const std::exception&e) {fprintf(stderr,"FAIL %s\n",e.what());return 3;}
    UnregisterTypes();delete Factory::sInstance;Factory::sInstance=nullptr;
}
