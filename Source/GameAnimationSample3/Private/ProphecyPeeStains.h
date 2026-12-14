#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ProphecyJoltWorldSubsystem.h"
#include "ProphecyPeeStains.generated.h"

class UMaterialInterface;
class USceneComponent;
struct FPeeStainGroup;

/** A surface that received liquid: a Jolt body (preferred, like the oil) or, without Jolt, the traced component. */
struct FProphecyPeeReceiver
{
	FProphecyJoltBodyHandle Body;
	TWeakObjectPtr<USceneComponent> Component;
	bool bMoving = false;
	bool IsSet() const { return Body.IsSet() || Component.IsValid(); }
	bool Same(const FProphecyPeeReceiver& Other) const;
	bool Transform(UWorld* World, FTransform& Out) const;
};

struct FProphecyPeeStainSettings
{
	UMaterialInterface* TintMaterial = nullptr;		// Modulate decal: multiplies the ground colour
	UMaterialInterface* GlossMaterial = nullptr;	// translucent decal: roughness / specular only
	float HoldSeconds = 20.f;
	float DrySeconds = 40.f;
	float Spread = 1.f;
};

/**
 * Temporary pee stains, same principle as the oil coverage: body-local groups, one mask per group shared by a
 * tint decal (Modulate: the ground is multiplied, so the stain reads right on any surface) and a gloss decal,
 * hold then dry. The mask is soft (R damp soak with a radial ramp so drying recedes from the edge, G standing
 * puddle, B foam that pops within ~2 s) and only the changed rectangle is uploaded. Ticks only while stains exist.
 * Also attaches a pee component to every Prophecy agent at runtime (Prophecy.Pee.AutoAttach).
 */
UCLASS()
class UProphecyPeeStainSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game || Type == EWorldType::PIE; }
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override;
	virtual TStatId GetStatId() const override;

	/** A drop of the stream landed: VolumeMl of liquid at Point. Grows the local wet spot / puddle, adds foam. */
	void AddLanding(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, float VolumeMl, float FoamAmount, const FProphecyPeeStainSettings& Settings);
	/** A splash droplet landed: a small damp speckle, only next to an existing stain. */
	void AddSpeckle(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, float RadiusCm, const FProphecyPeeStainSettings& Settings);

	int32 NumGroups() const { return Groups.Num(); }
#if !UE_BUILD_SHIPPING
	struct FStats { int32 Groups = 0, Spots = 0, Stamps = 0, Uploads = 0; double RasterMs = 0, UploadKB = 0; };
	FStats Stats;
#endif
private:
	FPeeStainGroup* FindGroup(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, bool bCreate, const FProphecyPeeStainSettings& Settings, FVector2f& OutUV);
	void RemoveGroup(int32 Index);
	void Attach(AActor* Actor);
	TArray<TSharedPtr<FPeeStainGroup>> Groups;
	uint64 Clock = 0;
	FDelegateHandle SpawnHandle;
};
