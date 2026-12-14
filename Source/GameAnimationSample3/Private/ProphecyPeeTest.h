#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProphecyPeeTest.generated.h"

class ACameraActor;
class AProphecyAgent;
class UProphecyPeeComponent;

/** Headless check of the pee feature (-PeeTest=main on testNN): camera cuts, video frames, stills, PEEPERF lines. */
UCLASS(NotPlaceable, Transient)
class AProphecyPeeTestDirector : public AActor
{
	GENERATED_BODY()
public:
	AProphecyPeeTestDirector();
	FString Scene;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
	void Log(const FString& Line);
	void SetCam(const FVector& Loc, const FVector& Target, float Fov);
	void OnShot(int32 W, int32 H, const TArray<FColor>& Colors);
	bool Frame(FVector& O, FVector& Fwd, FVector& Right) const;
	FString OutDir, Report, PendingName;
	UPROPERTY() TObjectPtr<ACameraActor> Cam;
	UPROPERTY() TObjectPtr<AProphecyAgent> Agent;
	UPROPERTY() TObjectPtr<UProphecyPeeComponent> Pee;
	FDelegateHandle ShotHandle;
	int64 Tick60 = 0, StartTick = -1, StopTick = -1, LastShotTick = -1;
	int32 FrameIndex = 0, Stage = 0;
	bool bRecording = false;
	FVector O0, Fwd0, Right0, Land0, Base0;
	TArray<TPair<TWeakObjectPtr<AProphecyAgent>, FVector>> Snapshot;
	void LogPose(const TCHAR* Label);
	double AccMs = 0, AccRaster = 0; int32 AccN = 0, AccRays = 0, AccDrops = 0, AccRings = 0, AccLand = 0;
};
