#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "InputCoreTypes.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ProphecyPee.generated.h"

class AProphecyAgent;
class AController;
class APawn;
class APlayerController;
class UAnimSequenceBase;
class UInputComponent;
class UMaterialInterface;
class UProceduralMeshComponent;
struct FProphecyPeeState;
struct FProphecyPeeStateDeleter { void operator()(FProphecyPeeState*) const; };

/** Auto: male unless a skeletal mesh path names a female body (girl / female / woman / Quinn). */
UENUM(BlueprintType)
enum class EProphecyPeeBody : uint8 { Auto, Male, Female };

UENUM(BlueprintType)
enum class EProphecyPeePhase : uint8 { Idle, Reaching, Flowing, Finishing, Shaking };

/** Holds the liquid render mesh in world space (never collides, never ticks). */
UCLASS(NotPlaceable, Transient)
class GAMEANIMATIONSAMPLE3_API AProphecyPeeFX : public AActor
{
	GENERATED_BODY()
public:
	AProphecyPeeFX();
	UPROPERTY(VisibleAnywhere, Category = "Pee") TObjectPtr<UProceduralMeshComponent> Liquid;
};

/**
 * Man's pee: an authored NN animation layer brings the hands to the fly, a ballistic stream (Jolt rays, same
 * principle as the oil bottle droplets) arcs from the right spot, breaks into drops, splashes, and leaves a
 * temporary wet stain (damp soak + puddle + foam) that dries from its edges. See Docs/Pee.md.
 * Added automatically to every Prophecy agent at runtime (Prophecy.Pee.AutoAttach); add it to a Blueprint to tune it.
 * The possessed player toggles it with Key (default P). Authored seconds = 60 unpaused game ticks.
 */
UCLASS(ClassGroup = (Prophecy), meta = (BlueprintSpawnableComponent, DisplayName = "Prophecy Pee"))
class GAMEANIMATIONSAMPLE3_API UProphecyPeeComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UProphecyPeeComponent();
	~UProphecyPeeComponent();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee") EProphecyPeeBody Body = EProphecyPeeBody::Auto;
	/** Seconds of full flow before it tails off by itself (randomised +-20%). Stop Peeing ends it earlier. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee", meta = (ClampMin = "1", ClampMax = "60", Units = "s")) float Duration = 7.f;
	/** The possessed player toggles peeing with this key. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Input") bool bBindKey = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Input") FKey Key = EKeys::P;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "50", ClampMax = "600", Units = "cm/s")) float ExitSpeed = 245.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "1", ClampMax = "60")) float FlowMlPerSecond = 22.f;
	/** Added to the authored aim (about 14 degrees below horizontal). Positive aims higher. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "-45", ClampMax = "45", Units = "deg")) float AimPitch = 0.f;
	/** Slow natural wander of the aim. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "0", ClampMax = "20", Units = "deg")) float AimWander = 3.5f;
	/** Rendered radius of the coherent stream at the exit. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "0.05", ClampMax = "2", Units = "cm")) float StreamRadius = 0.34f;
	/** How long the rope stays continuous at full flow before it breaks into drops (shorter when the flow is weak). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream", meta = (ClampMin = "0.02", ClampMax = "2", Units = "s")) float CoherentSeconds = 0.46f;
	/** Stream exit in the pelvis bone frame (cm) and its direction; fitted to the authored hold pose on the UEFN skeleton. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream") FVector OriginOffset = FVector(-9.6, 12.1, -2.87);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stream") FVector Direction = FVector(-0.248, 0.933, -0.26);

	/** Authored seconds the stain stays fully wet after the last drop landed in it, then the time it takes to dry. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stain", meta = (ClampMin = "0", Units = "s")) float StainHoldSeconds = 20.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stain", meta = (ClampMin = "0.1", Units = "s")) float StainDrySeconds = 40.f;
	/** Scales how far the wet patch spreads for a given volume (1 = soil-like soak, 2 = hard floor). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Stain", meta = (ClampMin = "0.2", ClampMax = "3")) float StainSpread = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UMaterialInterface> StreamMaterial;
	/** Wet stain: a Modulate decal (multiplies the ground colour: darker soak, amber puddle) and a gloss decal (wet roughness). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UMaterialInterface> StainTintMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UMaterialInterface> StainGlossMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> StartAnimation;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> HoldAnimation;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> EndAnimation;
	/** The layer blends this bone and its descendants (upper spine, head, both arms); legs stay with the NN. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") FName FirstLayerBone = TEXT("spine_03");
	/** Used while the right hand holds a sword: only the left arm is layered and holds; the sword arm stays on guard. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> StartAnimationLeft;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> HoldAnimationLeft;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") TObjectPtr<UAnimSequenceBase> EndAnimationLeft;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pee|Assets") FName FirstLayerBoneLeft = TEXT("clavicle_l");

	UFUNCTION(BlueprintCallable, Category = "Prophecy|Pee") bool StartPeeing();
	/** Ends the stream early (it still tails off with a few spurts and a shake). */
	UFUNCTION(BlueprintCallable, Category = "Prophecy|Pee") void StopPeeing();
	UFUNCTION(BlueprintCallable, Category = "Prophecy|Pee") void TogglePeeing();
	UFUNCTION(BlueprintPure, Category = "Prophecy|Pee") bool IsPeeing() const { return Phase != EProphecyPeePhase::Idle; }
	UFUNCTION(BlueprintPure, Category = "Prophecy|Pee") bool IsMale() const;
	UFUNCTION(BlueprintPure, Category = "Prophecy|Pee") bool CanPee() const;
	UFUNCTION(BlueprintPure, Category = "Prophecy|Pee") EProphecyPeePhase GetPeePhase() const { return Phase; }
	/** 0..1 current flow. */
	UFUNCTION(BlueprintPure, Category = "Prophecy|Pee") float GetFlow() const;

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Debug counters (last tick), read by the -PeeTest director. */
	struct FDebugStats { int32 Rays = 0, Particles = 0, Drops = 0, Rings = 0, Landings = 0, Splash = 0; double TickMs = 0; bool bJolt = false; };
	FDebugStats DebugStats;
	FVector DebugLastLanding = FVector::ZeroVector;
	bool DebugStream(FVector& Origin, FVector& Dir) const;

private:
	UFUNCTION() void OnControllerChanged(APawn* Pawn, AController* OldController, AController* NewController);
	UFUNCTION() void OnLayerInterrupted(UAnimSequenceBase* Animation);
	void BindInput(AController* Controller);
	void UnbindInput();
	bool PlayLayer(UAnimSequenceBase* Animation, float BlendIn, float BlendOut, bool bLoop);
	void LoadDefaults();
	void Step();
	void Render();
	void SetSelfTag(bool bOn);
	bool PelvisFrame(FTransform& Out) const;
	AProphecyAgent* GetAgent() const;

	EProphecyPeePhase Phase = EProphecyPeePhase::Idle;
	TUniquePtr<FProphecyPeeState, FProphecyPeeStateDeleter> State;
	UPROPERTY(Transient) TObjectPtr<UInputComponent> KeyInput;
	TWeakObjectPtr<APlayerController> KeyController;
	UPROPERTY(Transient) TObjectPtr<AProphecyPeeFX> FX;
	bool bReplacingLayer = false;
	bool bOurLayer = false;
	bool bLeftHand = false;
	TWeakObjectPtr<AActor> TaggedSword;
	UAnimSequenceBase* Anim(int32 Which) const;
};

UCLASS()
class GAMEANIMATIONSAMPLE3_API UProphecyPeeLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** The actor's pee component; optionally adds one. */
	UFUNCTION(BlueprintCallable, Category = "Prophecy|Pee", meta = (DefaultToSelf = "Actor"))
	static UProphecyPeeComponent* GetPeeComponent(AActor* Actor, bool bCreate = true);
};
