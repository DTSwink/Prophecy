"""Keep contact warm-start scaling correct when promotion starts or ends."""
from pathlib import Path

def patch_history(root):
    def edit(name,a,b,count=1):
        p=root/name;s=p.read_text(encoding='utf-8')
        if s.count(a)!=count:raise RuntimeError(f'{name}: history patch mismatch {a[:70]}')
        p.write_text(s.replace(a,b),encoding='utf-8',newline='\n')
    h='Jolt/Physics/Constraints/ContactConstraintManager.h'
    c='Jolt/Physics/Constraints/ContactConstraintManager.cpp'
    edit(h,'mutable atomic<uint16>\tmFlags { 0 };','float mSelectiveLastSolvedDeltaTime = 0;\n\t\tmutable atomic<uint16>\tmFlags { 0 };')
    edit(h,'sizeof(CachedManifold) == 60','sizeof(CachedManifold) == 64')
    edit(c,'inStream.Write(mFrictionLambda);','inStream.Write(mSelectiveLastSolvedDeltaTime);\n\tinStream.Write(mFrictionLambda);')
    edit(c,'inStream.Read(mFrictionLambda);','inStream.Read(mSelectiveLastSolvedDeltaTime);\n\tinStream.Read(mFrictionLambda);')
    edit(c,'\n\tconst MKeyValue *old_manifold_kv = mReadCache->Find(key, key_hash);','\n\tconst MKeyValue *old_manifold_kv = mReadCache->Find(key, key_hash);\n    new_manifold->mSelectiveLastSolvedDeltaTime = old_manifold_kv? old_manifold_kv->GetValue().mSelectiveLastSolvedDeltaTime : 0;')
    edit(c,'table[(int)body1.GetMotionType()][(int)body2.GetMotionType()](constraint, motion_properties1, motion_properties2, inWarmStartImpulseRatio);', '''auto &cached = mWriteCache->FromHandle(constraint.mCachedManifoldHandle)->GetValue();
        float dt = mUpdateContext->mStepDeltaTime;
        uint64 mask = mPhysicsSettings.mSelectiveSubstepMask;
        if (mask != 0 && ((body1.IsDynamic() && (body1.GetUserData() & mask) == 0) || (body2.IsDynamic() && (body2.GetUserData() & mask) == 0))) dt = mUpdateContext->mSelectiveFrameDeltaTime;
        float ratio = inWarmStartImpulseRatio == 0 || cached.mSelectiveLastSolvedDeltaTime == 0? 0 : dt / cached.mSelectiveLastSolvedDeltaTime;
        table[(int)body1.GetMotionType()][(int)body2.GetMotionType()](constraint, motion_properties1, motion_properties2, ratio);
        cached.mSelectiveLastSolvedDeltaTime = dt;''')

if __name__=='__main__':patch_history(Path(__file__).resolve().parents[3]/'Intermediate/PairSubstepLab/source')
