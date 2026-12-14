"""Create an isolated copy of the installed project's Jolt source, then patch it.

Never modifies the game's source checkout, installed library or binaries.
This is a research candidate, not a production dependency recipe.
"""
from pathlib import Path
import hashlib, json, shutil, sys

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'Intermediate/JoltMigration/Upstream'
DST = ROOT / 'Intermediate/PairSubstepLab/source'
if '--verify-recipe' in sys.argv:
    DST = ROOT / 'Intermediate/PairSubstepLab/reproduced-source'
FILES = [
    'Jolt/Physics/PhysicsSettings.h', 'Jolt/Physics/PhysicsUpdateContext.h',
    'Jolt/Physics/PhysicsSystem.cpp', 'Jolt/Physics/Constraints/Constraint.h',
    'Jolt/Physics/Constraints/ConstraintManager.cpp',
    'Jolt/Physics/Constraints/ContactConstraintManager.cpp',
]
if DST.exists():
    raise SystemExit(f'Refusing to overwrite existing prototype source: {DST}')
DST.mkdir(parents=True)
for name in ['Jolt', 'Build']:
    shutil.copytree(SRC / name, DST / name)
shutil.copy2(SRC / 'LICENSE', DST / 'LICENSE')
before = {}
def edit(name, transforms):
    p = DST / name
    data = p.read_text(encoding='utf-8')
    before[name] = hashlib.sha256((SRC/name).read_bytes()).hexdigest()
    for old, new, count in transforms:
        actual = data.count(old)
        if actual != count:
            raise RuntimeError(f'{name}: expected {count} matches, got {actual}: {old[:100]}')
        data = data.replace(old, new)
    p.write_text(data, encoding='utf-8', newline='\n')

edit(FILES[0], [('struct PhysicsSettings\n{', '''struct PhysicsSettings
{
    // LAB ONLY: nonzero mask selects bodies by UserData. No mass/inertia changes.
    uint64 mSelectiveSubstepMask = 0;
''', 1)])
edit(FILES[1], [('static constexpr int\tcMaxConcurrency', '''// Written before the first jobs, then at the existing StartNextStep barrier.
    bool mSelectiveFirstStep = true;
    float mSelectiveFrameDeltaTime = 0;
    static constexpr int\tcMaxConcurrency''', 1)])
edit(FILES[3], [('class JPH_EXPORT Constraint : public RefTarget<Constraint>, public NonCopyable\n{\npublic:', '''class JPH_EXPORT Constraint : public RefTarget<Constraint>, public NonCopyable
{
public:
    // Per-constraint timestep history; retained only in this isolated lab build.
    float mSelectiveDeltaTime = 0;
    float mSelectivePreviousDeltaTime = 0;
    float mSelectiveWarmStartRatio = 0;
''', 1)])
edit(FILES[2], [
 ('#include <Jolt/Jolt.h>', '#include <Jolt/Jolt.h>\n#include <Jolt/Physics/Constraints/TwoBodyConstraint.h>', 1),
 ('context.mStepDeltaTime = step_delta_time;', 'context.mStepDeltaTime = step_delta_time;\n\tcontext.mSelectiveFrameDeltaTime = inDeltaTime;', 1),
 ('// Store the number of active bodies at the start of the step\n\t\t\t\t\t\tnext_step->mNumActiveBodiesAtStepStart', '// Store the number of active bodies at the start of the step\n\t\t\t\t\t\tnext_step->mContext->mSelectiveFirstStep = false;\n\t\t\t\t\t\tnext_step->mNumActiveBodiesAtStepStart', 1),
 ('// No body access\n\tBodyAccess::Grant grant(BodyAccess::EAccess::None, BodyAccess::EAccess::None);', '// Read body selection while all bodies are locked.\n\tBodyAccess::Grant grant(BodyAccess::EAccess::Read, BodyAccess::EAccess::Read);', 1),
 ('// Copy the block of active constraints to the global list of active constraints', '''// Keep nonselected joints at the coarse rate, even in a shared contact island.
        uint32 kept = 0;
        for (uint32 i = 0; i < num_active_constraints; ++i)
        {
            Constraint *c = active_constraints[i];
            bool fast = mPhysicsSettings.mSelectiveSubstepMask == 0;
            if (c->GetType() == EConstraintType::TwoBodyConstraint)
            {
                auto *two = static_cast<TwoBodyConstraint *>(c);
                fast |= ((two->GetBody1()->GetUserData() | two->GetBody2()->GetUserData()) & mPhysicsSettings.mSelectiveSubstepMask) != 0;
            }
            if (!fast && !ioStep->mIsFirst) continue;
            c->mSelectiveDeltaTime = fast? ioStep->mContext->mStepDeltaTime : ioStep->mContext->mSelectiveFrameDeltaTime;
            active_constraints[kept++] = c;
        }
        num_active_constraints = kept;
        // Copy the block of active constraints to the global list of active constraints''', 1),
 ('Body &body = mBodyManager.GetBody(active_bodies[active_body_idx]);\n\t\t\tif (body.IsDynamic())', '''Body &body = mBodyManager.GetBody(active_bodies[active_body_idx]);
            bool coarse = mPhysicsSettings.mSelectiveSubstepMask != 0 && (body.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0;
            if (coarse && !ioStep->mIsFirst) { ++active_body_idx; continue; }
            float body_dt = coarse? ioContext->mSelectiveFrameDeltaTime : delta_time;
\t\t\tif (body.IsDynamic())''', 1),
 ('mp->ApplyGyroscopicForceInternal(rotation, delta_time);', 'mp->ApplyGyroscopicForceInternal(rotation, body_dt);', 1),
 ('mp->ApplyForceTorqueAndDragInternal(rotation, mGravity, delta_time);', 'mp->ApplyForceTorqueAndDragInternal(rotation, mGravity, body_dt);', 1),
 ('MotionProperties *mp = body.GetMotionProperties();\n\n\t\t\tJPH_DET_LOG("JobIntegrateVelocity:', '''MotionProperties *mp = body.GetMotionProperties();
            bool coarse = mPhysicsSettings.mSelectiveSubstepMask != 0 && (body.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0;
            if (coarse && !ioStep->mIsFirst)
            {
                if (active_body_idx < ioStep->mNumActiveBodyToCCDBody) ioStep->mActiveBodyToCCDBody[active_body_idx] = -1;
                ++active_body_idx;
                continue;
            }
            float body_dt = coarse? ioContext->mSelectiveFrameDeltaTime : delta_time;
\n\t\t\tJPH_DET_LOG("JobIntegrateVelocity:''', 1),
 ('body.AddRotationStep(body.GetAngularVelocity() * delta_time);', 'body.AddRotationStep(body.GetAngularVelocity() * body_dt);', 1),
 ('Vec3 delta_pos = body.GetLinearVelocity() * delta_time;', 'Vec3 delta_pos = body.GetLinearVelocity() * body_dt;', 1),
])
edit(FILES[4], [
 ('(*c)->SetupVelocityConstraint(inDeltaTime);', '''{
            Constraint *constraint = *c;
            float dt = constraint->mSelectiveDeltaTime > 0? constraint->mSelectiveDeltaTime : inDeltaTime;
            constraint->mSelectiveWarmStartRatio = constraint->mSelectivePreviousDeltaTime > 0? dt / constraint->mSelectivePreviousDeltaTime : 0;
            constraint->mSelectivePreviousDeltaTime = dt;
            constraint->SetupVelocityConstraint(dt);
        }''', 1),
 ('c->WarmStartVelocityConstraint(inWarmStartImpulseRatio);', 'c->WarmStartVelocityConstraint(inWarmStartImpulseRatio == 0? 0 : c->mSelectiveWarmStartRatio);', 1),
 ('c->SolveVelocityConstraint(inDeltaTime);', 'c->SolveVelocityConstraint(c->mSelectiveDeltaTime > 0? c->mSelectiveDeltaTime : inDeltaTime);', 1),
 ('c->SolvePositionConstraint(inDeltaTime, inBaumgarte);', 'c->SolvePositionConstraint(c->mSelectiveDeltaTime > 0? c->mSelectiveDeltaTime : inDeltaTime, inBaumgarte);', 1),
])
edit(FILES[5], [
 ('// Calculate default contact settings\n\t\tContactSettings settings;', '''// Carry the coarse cache through the intervening microsteps without
        // allocating/solving its constraints or emitting extra callbacks.
        if (mPhysicsSettings.mSelectiveSubstepMask != 0 && !mUpdateContext->mSelectiveFirstStep && ((inBody1.IsDynamic() && (inBody1.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0) || (inBody2.IsDynamic() && (inBody2.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0)))
        {
            input_cm.mFlags |= (uint16)CachedManifold::EFlags::ContactPersisted;
            input_handle = input_cm.mNextWithSameBodyPair;
            continue;
        }
        // Calculate default contact settings
\t\tContactSettings settings;''', 1),
 ('float delta_time = mUpdateContext->mStepDeltaTime;', '''float delta_time = mUpdateContext->mStepDeltaTime;
        if (mPhysicsSettings.mSelectiveSubstepMask != 0 && ((inBody1.IsDynamic() && (inBody1.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0) || (inBody2.IsDynamic() && (inBody2.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0)))
            delta_time = mUpdateContext->mSelectiveFrameDeltaTime;''', 2),
 ('Body &body2 = *constraint.mBody2;', '''Body &body2 = *constraint.mBody2;
        if (mPhysicsSettings.mSelectiveSubstepMask != 0 && !mUpdateContext->mSelectiveFirstStep && ((body1.IsDynamic() && (body1.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0) || (body2.IsDynamic() && (body2.GetUserData() & mPhysicsSettings.mSelectiveSubstepMask) == 0)))
            continue;''', 3),
])
from optimize import optimize
optimize(DST)
from history import patch_history
patch_history(DST)
FILES.append('Jolt/Physics/Constraints/ContactConstraintManager.h')
before[FILES[-1]] = hashlib.sha256((SRC/FILES[-1]).read_bytes()).hexdigest()
receipt = {'source': str(SRC), 'candidate': str(DST), 'input_sha256': before,
           'output_sha256': {f: hashlib.sha256((DST/f).read_bytes()).hexdigest() for f in FILES}}
(DST.parent/('reproduced-receipt.json' if '--verify-recipe' in sys.argv else 'source-receipt.json')).write_text(json.dumps(receipt, indent=2), encoding='utf-8')
print(DST)
