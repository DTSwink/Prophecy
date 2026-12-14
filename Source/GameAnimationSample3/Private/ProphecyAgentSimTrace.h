#pragma once
#include "CoreMinimal.h"
#include "Engine/EngineBaseTypes.h"
#include "InputCoreTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "ProphecyAgentSimTrace.generated.h"

/**
 * Development parity recorder for the AgentSim standalone lab. Exists only in game worlds launched with
 * -AgentSimTrace=<file.jsonl> (absent otherwise, never in the editor world). Per frame, at the end of the world
 * tick (OnWorldPostActorTick, after every tick group):
 * every ProphecyAgent's actor transform, skeletal-mesh bones, static-mesh components and debug state, plus
 * every sword actor. Optional scripted input -AgentSimHold=Key:From:To[,Key:From:To...] (frame indices, the
 * press is visible during frame From and released before frame To, like agentsim_headless --hold).
 * -AgentSimFrames=N (default 600). Writes <file>.done and requests exit when finished.
 */
USTRUCT()
struct FProphecyAgentSimProbeTick : public FTickFunction
{
	GENERATED_BODY()
	class UProphecyAgentSimTraceSubsystem* Owner = nullptr;
	int32 Count = 0;
	FString Name;
	virtual void ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent) override;
	virtual FString DiagnosticMessage() override { return TEXT("AgentSimProbe"); }
};
template<>
struct TStructOpsTypeTraits<FProphecyAgentSimProbeTick> : public TStructOpsTypeTraitsBase2<FProphecyAgentSimProbeTick>
{
	enum { WithCopy = false };
};

UCLASS()
class UProphecyAgentSimTraceSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	struct FHold { FKey Key; int32 From = 0; int32 To = 0; };
	void Finish(const FString& Message);
	void ApplyHolds(UWorld& World);
	void OnPreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);
	void OnPostActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);
	FDelegateHandle PreTickHandle;
	FDelegateHandle PostTickHandle;
	FProphecyAgentSimProbeTick Probe;
	FProphecyAgentSimProbeTick ProbeLate;
	int32 PreTicks = 0;
	TArray<FHold> Holds;
	FString OutPath;
	FArchive* Out = nullptr;
	int32 Frame = 0;
	int32 Frames = 600;
	double LastTime = -1.0;
	bool bDone = false;
	bool bVars = false;  // -AgentSimVars: also record every Blueprint variable of each agent
};
