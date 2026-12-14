"""Preserve deferred contact caches without repeating their collision queries."""
from pathlib import Path
import re

def optimize(root):
    def change(name, old, new, count=1):
        p=root/name;s=p.read_text(encoding='utf-8')
        if s.count(old)!=count: raise RuntimeError(f'{name}: patch context mismatch: {old[:80]}')
        p.write_text(s.replace(old,new),encoding='utf-8',newline='\n')
    change('Jolt/Physics/Constraints/ContactConstraintManager.h',
           'void\t\t\t\t\t\tRecycleConstraintBuffer();',
           'void\t\t\t\t\t\tRecycleConstraintBuffer();\n    void CarryDeferredContacts(uint32 &outPairs, uint32 &outManifolds, EPhysicsUpdateError &outError);')
    change('Jolt/Physics/Constraints/ContactConstraintManager.cpp',
           'void ContactConstraintManager::RecycleConstraintBuffer()', '''void ContactConstraintManager::CarryDeferredContacts(uint32 &outPairs, uint32 &outManifolds, EPhysicsUpdateError &outError)
{
    // All preceding jobs have joined; body IDs and the read cache are stable.
    ContactAllocator allocator(GetContactAllocator());
    Array<const BPKeyValue *> pairs;
    mReadCache->GetAllBodyPairsSorted(pairs);
    for (const BPKeyValue *entry : pairs)
    {
        const BodyPair &key = entry->GetKey();
        const Body &a = mUpdateContext->mBodyManager->GetBody(key.mBodyA);
        const Body &b = mUpdateContext->mBodyManager->GetBody(key.mBodyB);
        uint64 mask = mPhysicsSettings.mSelectiveSubstepMask;
        bool deferred = (a.IsDynamic() && (a.GetUserData() & mask) == 0) || (b.IsDynamic() && (b.GetUserData() & mask) == 0);
        if (!deferred) continue;
        BPKeyValue *dest = mWriteCache->Create(allocator, key, key.GetHash());
        if (!dest) break;
        auto &out = dest->GetValue();
        const auto &in = entry->GetValue();
        memcpy(&out, &in, sizeof(CachedBodyPair));
        uint32 head = ManifoldMap::cInvalidHandle;
        for (uint32 h = in.mFirstCachedManifold; h != ManifoldMap::cInvalidHandle;)
        {
            const auto *old = mReadCache->FromHandle(h);
            const auto &value = old->GetValue();
            auto *next = mWriteCache->Create(allocator, old->GetKey(), old->GetKey().GetHash(), value.mNumContactPoints);
            if (!next) break;
            auto &copy = next->GetValue();
            memcpy(&copy, &value, CachedManifold::sGetRequiredTotalSize(value.mNumContactPoints));
            copy.mFlags.store(0, memory_order_relaxed);
            copy.mNextWithSameBodyPair = head;
            head = mWriteCache->ToHandle(next);
            value.mFlags |= (uint16)CachedManifold::EFlags::ContactPersisted;
            h = value.mNextWithSameBodyPair;
        }
        out.mFirstCachedManifold = head;
    }
    outPairs = allocator.mNumBodyPairs;
    outManifolds = allocator.mNumManifolds;
    outError = allocator.mErrors;
}

void ContactConstraintManager::RecycleConstraintBuffer()''')
    change('Jolt/Physics/PhysicsSystem.cpp',
           'mContactManager.RecycleConstraintBuffer();', '''mContactManager.RecycleConstraintBuffer();
                        if (mPhysicsSettings.mSelectiveSubstepMask != 0)
                        {
                            uint32 pairs = 0, manifolds = 0;
                            EPhysicsUpdateError error;
                            mContactManager.CarryDeferredContacts(pairs, manifolds, error);
                            next_step->mNumBodyPairs = pairs;
                            next_step->mNumManifolds = manifolds;
                            next_step->mContext->mErrors.fetch_or(uint32(error), memory_order_relaxed);
                        }''')
    change('Jolt/Physics/PhysicsSystem.cpp',
           '// Find pairs in the broadphase\n', '''// Only the selected bodies need new collision queries on microsteps.
                if (mPhysicsSettings.mSelectiveSubstepMask != 0 && !ioStep->mIsFirst)
                {
                    uint32 kept = 0;
                    for (uint32 i = 0; i < batch_size; ++i)
                        if ((mBodyManager.GetBody(active_bodies[i]).GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) != 0)
                            active_bodies[kept++] = active_bodies[i];
                    batch_size = kept;
                }
                // Find pairs in the broadphase
''')
    # Rejected here before cache lookup: existing deferred entries were already
    # carried at the barrier; newly encountered outside contacts wait one frame.
    change('Jolt/Physics/PhysicsSystem.cpp',
           'void PhysicsSystem::ProcessBodyPair(ContactAllocator &ioContactAllocator, const BodyPair &inBodyPair)\n{', '''void PhysicsSystem::ProcessBodyPair(ContactAllocator &ioContactAllocator, const BodyPair &inBodyPair)
{
    if (mPhysicsSettings.mSelectiveSubstepMask != 0 && !mContactManager.IsSelectiveFirstStep())
    {
        const Body &a = mBodyManager.GetBody(inBodyPair.mBodyA);
        const Body &b = mBodyManager.GetBody(inBodyPair.mBodyB);
        uint64 mask = mPhysicsSettings.mSelectiveSubstepMask;
        if ((a.IsDynamic() && (a.GetUserData() & mask) == 0) || (b.IsDynamic() && (b.GetUserData() & mask) == 0)) return;
    }''')
    change('Jolt/Physics/Constraints/ContactConstraintManager.h',
           'void CarryDeferredContacts(uint32 &outPairs, uint32 &outManifolds, EPhysicsUpdateError &outError);',
           'void CarryDeferredContacts(uint32 &outPairs, uint32 &outManifolds, EPhysicsUpdateError &outError);\n    bool IsSelectiveFirstStep() const;')
    change('Jolt/Physics/Constraints/ContactConstraintManager.cpp',
           'void ContactConstraintManager::CarryDeferredContacts(',
           'bool ContactConstraintManager::IsSelectiveFirstStep() const { return mUpdateContext->mSelectiveFirstStep; }\n\nvoid ContactConstraintManager::CarryDeferredContacts(')
    change('Jolt/Physics/PhysicsSystem.cpp',
           '// Only check sleeping in the last step\n', '''// No transform writes occurred on wholly deferred islands. Force buffers
    // still belong to the outer frame and must be cleared at its final step.
    if (mPhysicsSettings.mSelectiveSubstepMask != 0 && !ioStep->mIsFirst && !mPhysicsSettings.mAllowSleeping)
    {
        bool any_fast = false;
        for (const BodyID *id = bodies_begin; id < bodies_end; ++id)
            any_fast |= (mBodyManager.GetBody(*id).GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) != 0;
        if (!any_fast)
        {
            if (ioStep->mIsLast)
                for (const BodyID *id = bodies_begin; id < bodies_end; ++id)
                {
                    auto *mp = mBodyManager.GetBody(*id).GetMotionProperties();
                    mp->ResetForce(); mp->ResetTorque();
                }
            return;
        }
    }
    // Only check sleeping in the last step
''')
    p=root/'Jolt/Physics/PhysicsSystem.cpp';s=p.read_text(encoding='utf-8')
    start=s.index('// Get max number of concurrent jobs')
    end=s.index('\n\t{\n\t\tJPH_PROFILE("Build Jobs");',start)
    names=['max_concurrency','num_step_listener_jobs','num_apply_gravity_jobs',
           'num_determine_active_constraints_jobs','num_setup_velocity_constraints_jobs',
           'num_find_collisions_jobs','num_integrate_velocity_jobs']
    prefix=s[start:end]
    for name in names: prefix=re.sub(r'\b'+name+r'\b','default_'+name,prefix)
    s=s[:start]+prefix+s[end:]
    marker='bool is_last_step = step_idx == inCollisionSteps - 1;'
    locals='\n            bool small_microstep = mPhysicsSettings.mSelectiveSubstepMask != 0 && !is_first_step;\n'
    for name in names:
        val='(default_num_step_listener_jobs == 0? 0 : 1)' if name=='num_step_listener_jobs' else '1'
        locals+=f'            int {name} = small_microstep? {val} : default_{name};\n'
    assert s.count(marker)==1
    p.write_text(s.replace(marker,marker+locals),encoding='utf-8',newline='\n')

if __name__=='__main__':
    optimize(Path(__file__).resolve().parents[3]/'Intermediate/PairSubstepLab/source')
