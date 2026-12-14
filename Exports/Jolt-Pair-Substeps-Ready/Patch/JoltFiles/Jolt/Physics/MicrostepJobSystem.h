// Jolt Physics Library (https://github.com/jrouwe/JoltPhysics)
// SPDX-FileCopyrightText: 2021 Jorrit Rouwe
// SPDX-License-Identifier: MIT
//
// Selective substeps (experimental lab patch): the job system of the microsteps.

#pragma once

#include <Jolt/Core/JobSystem.h>
#include <Jolt/Core/FixedSizeFreeList.h>
#include <Jolt/Core/Mutex.h>
#include <Jolt/Core/Array.h>

JPH_SUPPRESS_WARNINGS_STD_BEGIN
#include <mutex>
JPH_SUPPRESS_WARNINGS_STD_END

JPH_NAMESPACE_BEGIN

/// Runs every job in the thread that makes it ready, one at a time: the first thread to queue a job drains the queue,
/// a job queued while it drains (by the running job, or by another thread) waits in the queue and runs after the
/// current job has returned. A microstep (two fighters) is a chain of ~20 tiny jobs; this runs it as one serial chain
/// without waking pool threads, and never inside the scope of the job that readied the next one. The microsteps are
/// not in the update's barrier: they run within the previous step's StartNextStep job (or a job that readies them),
/// which is.
class MicrostepJobSystem final : public JobSystem
{
public:
	JPH_OVERRIDE_NEW_DELETE

	explicit				MicrostepJobSystem(uint inMaxJobs)				{ mJobs.Init(inMaxJobs, inMaxJobs); mQueue.reserve(inMaxJobs); }

	// See JobSystem
	virtual int				GetMaxConcurrency() const override				{ return 1; }
	virtual JobHandle		CreateJob(const char *inName, ColorArg inColor, const JobFunction &inJobFunction, uint32 inNumDependencies = 0) override
	{
		uint32 index = mJobs.ConstructObject(inName, inColor, this, inJobFunction, inNumDependencies);
		JPH_ASSERT(index != AvailableJobs::cInvalidObjectIndex);
		Job *job = &mJobs.Get(index);
		JobHandle handle(job);
		if (inNumDependencies == 0)
			QueueJob(job);
		return handle;
	}
	virtual Barrier *		CreateBarrier() override						{ JPH_ASSERT(false, "Not used"); return nullptr; }
	virtual void			DestroyBarrier(Barrier *) override				{ }
	virtual void			WaitForJobs(Barrier *) override					{ }

protected:
	// See JobSystem
	virtual void			QueueJob(Job *inJob) override
	{
		inJob->AddRef();
		{
			std::lock_guard lock(mMutex);
			mQueue.push_back(inJob);
			if (mDraining)
				return; // The draining thread runs it after its current job
			mDraining = true;
		}
		for (size_t next = 0;;)
		{
			Job *job;
			{
				std::lock_guard lock(mMutex);
				if (next == mQueue.size())
				{
					mQueue.clear();
					mDraining = false;
					return;
				}
				job = mQueue[next++];
			}
			job->Execute();
			job->Release();
		}
	}
	virtual void			QueueJobs(Job **inJobs, uint inNumJobs) override
	{
		for (uint i = 0; i < inNumJobs; ++i)
			QueueJob(inJobs[i]);
	}
	virtual void			FreeJob(Job *inJob) override					{ mJobs.DestructObject(inJob); }

private:
	using AvailableJobs = FixedSizeFreeList<Job>;
	AvailableJobs			mJobs;
	Mutex					mMutex;
	Array<Job *>			mQueue;											///< Jobs to run, in order (the drainer's read position is local)
	bool					mDraining = false;
};

JPH_NAMESPACE_END
