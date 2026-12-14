#pragma once
#include <Jolt/Jolt.h>
#include <Jolt/Physics/PhysicsSystem.h>
#include <Jolt/Physics/Constraints/TwoBodyConstraint.h>
#include <algorithm>
#include <string>
#include <vector>

// Experimental host-side selection helper for THIS isolated Jolt build.
// Begin/End only at an outer-frame boundary, with no Update or mutations running.
// Does not call Update, change the world's baseline rate, or select third actors.
class PairPromotion {
public:
    static constexpr JPH::uint64 Tag = JPH::uint64(1) << 63;
    PairPromotion() = default;
    PairPromotion(const PairPromotion&) = delete;
    PairPromotion& operator=(const PairPromotion&) = delete;
    ~PairPromotion() { End(); } // PhysicsSystem must outlive this object.

    bool Begin(JPH::PhysicsSystem &world, const JPH::BodyIDVector &first,
               const JPH::BodyIDVector &second, std::string &reason) {
        reason.clear();
        if (World) { reason="A pair is already selected by this helper."; return false; }
        if (first.empty() || second.empty()) { reason="Supply both complete fighter body lists."; return false; }
        // Sleeping may be on (MiniLab option B: the patch sleeps outsiders, fighters and their contact groups correctly)
        if (world.GetPhysicsSettings().mSelectiveSubstepMask) {
            reason="A selection is already set."; return false;
        }
        JPH::BodyIDVector selected=first;selected.insert(selected.end(),second.begin(),second.end());
        std::sort(selected.begin(),selected.end());
        if (std::adjacent_find(selected.begin(),selected.end())!=selected.end()) {reason="Duplicate body or overlapping fighter lists.";return false;}
        auto has=[&](JPH::BodyID id){return std::binary_search(selected.begin(),selected.end(),id);};
        JPH::BodyIDVector all;world.GetBodies(all);size_t found=0;
        for(auto id:all) {
            JPH::BodyLockRead lock(world.GetBodyLockInterface(),id);
            if(!lock.Succeeded()) {reason="Body changed while preparing selection.";return false;}
            const auto &body=lock.GetBody();
            if(body.GetUserData() & Tag) {reason="Reserved lab selection bit is already used; refusing to overwrite user data.";return false;}
            if(body.IsSoftBody() || body.IsKinematic() || (body.IsDynamic() && body.GetMotionProperties()->GetMotionQuality()!=JPH::EMotionQuality::Discrete)) {
                reason="This prototype is validated only for discrete rigid bodies and static scenery.";return false;
            }
            if(has(id)) {if(!body.IsDynamic()){reason="Selected body is not dynamic.";return false;}++found;}
        }
        if(found!=selected.size()){reason="A selected body ID is stale or belongs to another world.";return false;}
        for(const auto &c:world.GetConstraints()) {
            if(c->GetType()!=JPH::EConstraintType::TwoBodyConstraint) {reason="Non-two-body constraint is outside prototype coverage.";return false;}
            const auto *two=static_cast<const JPH::TwoBodyConstraint*>(c.GetPtr());
            const auto *a=two->GetBody1(),*b=two->GetBody2();
            if(a->IsDynamic() && b->IsDynamic() && has(a->GetID())!=has(b->GetID())) {
                reason="A joint crosses the selected pair boundary (for example a grab or attached prop). Include owned equipment or decline promotion.";return false;
            }
        }
        World=&world;Selected=std::move(selected);
        for(auto id:Selected) {auto &bi=World->GetBodyInterface();bi.SetUserData(id,bi.GetUserData(id)|Tag);}
        auto settings=World->GetPhysicsSettings();settings.mSelectiveSubstepMask=Tag;World->SetPhysicsSettings(settings);
        return true;
    }
    void End() {
        if(!World)return;
        auto settings=World->GetPhysicsSettings();settings.mSelectiveSubstepMask=0;World->SetPhysicsSettings(settings);
        for(auto id:Selected) {
            JPH::BodyLockWrite lock(World->GetBodyLockInterface(),id);
            if(lock.Succeeded())lock.GetBody().SetUserData(lock.GetBody().GetUserData() & ~Tag);
        }
        Selected.clear();World=nullptr;
    }
    bool Active() const {return World!=nullptr;}
private:
    JPH::PhysicsSystem *World=nullptr;
    JPH::BodyIDVector Selected;
};
