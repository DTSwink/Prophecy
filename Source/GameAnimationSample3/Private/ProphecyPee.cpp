#include "ProphecyPee.h"
#include "ProphecyPeeStains.h"
#include "ProphecyAgent.h"
#include "ProphecyJoltWorldSubsystem.h"
#include "Animation/AnimSequenceBase.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

// ------------------------------------------------------------------------------------------------ state
namespace PeeSim
{
	constexpr float Dt = 1.f / 60.f;						// one authored tick
	constexpr float Gravity = 980.f;
	constexpr int32 Sides = 6;								// tube cross-section
	constexpr int32 Sub = 3;								// rings per particle gap (Catmull-Rom)
	constexpr int32 MaxRings = 150;
	constexpr int32 MaxDrops = 360;
	const FName SelfTag(TEXT("ProphecyPeeSelf"));
	inline float Smooth(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }
}

struct FPeeParticle
{
	FVector P, V;
	float Age = 0, Flow = 1, Radius = .25f, BreakAge = .2f;
	uint32 Index = 0;
	bool bBroken = false;
};
struct FPeeSplash
{
	FVector P, V, PlanePoint, PlaneNormal;
	FProphecyPeeReceiver Receiver;
	float Size = .1f, Age = 0;
};
struct FProphecyPeeState
{
	TArray<FPeeParticle> Stream;							// oldest first
	TArray<FPeeSplash> Splash;
	uint32 NextIndex = 0;
	int32 PhaseTick = 0;
	float FlowTime = 0, EndTime = 0, TargetDuration = 7, Flow = 0, Time = 0;
	float Wander[3] = { 0, 0, 0 };
	bool bStop = false, bHoldPlaying = false, bNoShake = false, bAnyVisible = false, bSectionsMade = false;
	FVector LastOrigin = FVector::ZeroVector;
	bool bHasLastOrigin = false;
	FRandomStream Rand;
	// render buffers (fixed topology; unused vertices collapse onto the stream exit)
	TArray<FVector> TV, TN, DV, DN;
	TArray<FVector2D> TUV, DUV;
	TArray<FLinearColor> TC, DC;
	TArray<FProcMeshTangent> TT, DT;
	TArray<int32> TTri, DTri;
};
void FProphecyPeeStateDeleter::operator()(FProphecyPeeState* P) const { delete P; }

// ------------------------------------------------------------------------------------------------ FX actor
AProphecyPeeFX::AProphecyPeeFX()
{
	PrimaryActorTick.bCanEverTick = false;
	Liquid = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Liquid"));
	RootComponent = Liquid;
	Liquid->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Liquid->SetCanEverAffectNavigation(false);
	Liquid->SetCastShadow(false);
	Liquid->bReceivesDecals = false;
	Liquid->bUseAsyncCooking = false;
	SetActorEnableCollision(false);
}

// ------------------------------------------------------------------------------------------------ component
UProphecyPeeComponent::UProphecyPeeComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;		// final pelvis pose; Jolt is idle for the queries
	static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> StreamM(TEXT("/Game/Prophecy/Pee/MI_PeeLiquid.MI_PeeLiquid"));
	static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> TintM(TEXT("/Game/Prophecy/Pee/MI_PeeWetTint2.MI_PeeWetTint2"));
	static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> GlossM(TEXT("/Game/Prophecy/Pee/MI_PeeWetGloss.MI_PeeWetGloss"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> StartA(TEXT("/Game/Prophecy/Pee/A_Pee_Start.A_Pee_Start"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> HoldA(TEXT("/Game/Prophecy/Pee/A_Pee_Hold.A_Pee_Hold"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> EndA(TEXT("/Game/Prophecy/Pee/A_Pee_End.A_Pee_End"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> StartL(TEXT("/Game/Prophecy/Pee/A_Pee_Start_L.A_Pee_Start_L"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> HoldL(TEXT("/Game/Prophecy/Pee/A_Pee_Hold_L.A_Pee_Hold_L"));
	static ConstructorHelpers::FObjectFinderOptional<UAnimSequenceBase> EndL(TEXT("/Game/Prophecy/Pee/A_Pee_End_L.A_Pee_End_L"));
	StreamMaterial = StreamM.Get(); StainTintMaterial = TintM.Get(); StainGlossMaterial = GlossM.Get();
	StartAnimation = StartA.Get(); HoldAnimation = HoldA.Get(); EndAnimation = EndA.Get();
	StartAnimationLeft = StartL.Get(); HoldAnimationLeft = HoldL.Get(); EndAnimationLeft = EndL.Get();
}
UProphecyPeeComponent::~UProphecyPeeComponent() = default;

AProphecyAgent* UProphecyPeeComponent::GetAgent() const { return Cast<AProphecyAgent>(GetOwner()); }

void UProphecyPeeComponent::LoadDefaults()
{
	if (!StreamMaterial) StreamMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Prophecy/Pee/MI_PeeLiquid.MI_PeeLiquid"));
	if (!StainTintMaterial) StainTintMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Prophecy/Pee/MI_PeeWetTint2.MI_PeeWetTint2"));
	if (!StainGlossMaterial) StainGlossMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Prophecy/Pee/MI_PeeWetGloss.MI_PeeWetGloss"));
	if (!StartAnimation) StartAnimation = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_Start.A_Pee_Start"));
	if (!HoldAnimation) HoldAnimation = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_Hold.A_Pee_Hold"));
	if (!EndAnimation) EndAnimation = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_End.A_Pee_End"));
	if (!StartAnimationLeft) StartAnimationLeft = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_Start_L.A_Pee_Start_L"));
	if (!HoldAnimationLeft) HoldAnimationLeft = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_Hold_L.A_Pee_Hold_L"));
	if (!EndAnimationLeft) EndAnimationLeft = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Prophecy/Pee/A_Pee_End_L.A_Pee_End_L"));
}

UAnimSequenceBase* UProphecyPeeComponent::Anim(int32 Which) const
{
	// 0 start, 1 hold, 2 end; the left-hand set while the right hand holds a sword (falls back to the two-hand set).
	UAnimSequenceBase* const Both[3] = { StartAnimation, HoldAnimation, EndAnimation };
	UAnimSequenceBase* const Left[3] = { StartAnimationLeft, HoldAnimationLeft, EndAnimationLeft };
	return bLeftHand && Left[Which] ? Left[Which] : Both[Which];
}

bool UProphecyPeeComponent::IsMale() const
{
	if (Body != EProphecyPeeBody::Auto) return Body == EProphecyPeeBody::Male;
	TArray<USkeletalMeshComponent*> Meshes;
	if (const AActor* Owner = GetOwner()) Owner->GetComponents(Meshes);
	for (const USkeletalMeshComponent* M : Meshes)
	{
		const USkeletalMesh* Asset = M ? M->GetSkeletalMeshAsset() : nullptr;
		if (!Asset) continue;
		const FString Path = Asset->GetPathName().ToLower();
		for (const TCHAR* Word : { TEXT("girl"), TEXT("female"), TEXT("woman"), TEXT("women"), TEXT("quinn") })
			if (Path.Contains(Word)) return false;
	}
	return true;
}

bool UProphecyPeeComponent::CanPee() const
{
	const AProphecyAgent* Agent = GetAgent();
	return Agent && Agent->GetPoseReferenceMesh() && IsMale() && Phase == EProphecyPeePhase::Idle
		&& Anim(0) && Anim(1) && Anim(2) && (!Agent->IsNNAnimationLayerActive() || bOurLayer);
}

float UProphecyPeeComponent::GetFlow() const { return State ? State->Flow : 0.f; }

void UProphecyPeeComponent::BeginPlay()
{
	Super::BeginPlay();
	LoadDefaults();
	if (AProphecyAgent* Agent = GetAgent())
		Agent->OnNNAnimationLayerInterrupted.AddUniqueDynamic(this, &UProphecyPeeComponent::OnLayerInterrupted);
	if (bBindKey)
		if (APawn* Pawn = Cast<APawn>(GetOwner()))
		{
			Pawn->ReceiveControllerChangedDelegate.AddUniqueDynamic(this, &UProphecyPeeComponent::OnControllerChanged);
			BindInput(Pawn->GetController());
		}
}

void UProphecyPeeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	UnbindInput();
	if (AProphecyAgent* Agent = GetAgent()) Agent->OnNNAnimationLayerInterrupted.RemoveDynamic(this, &UProphecyPeeComponent::OnLayerInterrupted);
	if (APawn* Pawn = Cast<APawn>(GetOwner())) Pawn->ReceiveControllerChangedDelegate.RemoveDynamic(this, &UProphecyPeeComponent::OnControllerChanged);
	SetSelfTag(false);
	if (FX) { FX->Destroy(); FX = nullptr; }
	State.Reset();
	Phase = EProphecyPeePhase::Idle;
	Super::EndPlay(Reason);
}

void UProphecyPeeComponent::OnControllerChanged(APawn* Pawn, AController* OldController, AController* NewController)
{
	BindInput(NewController);
}

void UProphecyPeeComponent::BindInput(AController* Controller)
{
	UnbindInput();
	APlayerController* PC = Cast<APlayerController>(Controller);
	if (!bBindKey || !PC || !PC->IsLocalController() || !Key.IsValid()) return;
	KeyInput = NewObject<UInputComponent>(GetOwner(), MakeUniqueObjectName(GetOwner(), UInputComponent::StaticClass(), TEXT("ProphecyPeeInput")));
	KeyInput->Priority = 5;
	KeyInput->bBlockInput = false;
	KeyInput->RegisterComponent();
	KeyInput->BindKey(Key, IE_Pressed, this, &UProphecyPeeComponent::TogglePeeing);
	PC->PushInputComponent(KeyInput);
	KeyController = PC;
}

void UProphecyPeeComponent::UnbindInput()
{
	if (KeyInput)
	{
		if (APlayerController* PC = KeyController.Get()) PC->PopInputComponent(KeyInput);
		KeyInput->DestroyComponent();
		KeyInput = nullptr;
	}
	KeyController.Reset();
}

void UProphecyPeeComponent::SetSelfTag(bool bOn)
{
	// Our own body and the sword we hold never catch the stream.
	if (AActor* Owner = GetOwner())
	{
		if (bOn) Owner->Tags.AddUnique(PeeSim::SelfTag);
		else Owner->Tags.Remove(PeeSim::SelfTag);
	}
	if (AActor* Old = TaggedSword.Get()) Old->Tags.Remove(PeeSim::SelfTag);
	TaggedSword.Reset();
	if (bOn)
		if (const AProphecyAgent* Agent = GetAgent())
			if (AActor* Sword = Agent->GetHeldSword()) { Sword->Tags.AddUnique(PeeSim::SelfTag); TaggedSword = Sword; }
}

bool UProphecyPeeComponent::PlayLayer(UAnimSequenceBase* Animation, float BlendIn, float BlendOut, bool bLoop)
{
	AProphecyAgent* Agent = GetAgent();
	if (!Agent || !Animation) return false;
	bReplacingLayer = true;
	const bool bOk = Agent->PlayNNAnimationLayer(Animation, bLeftHand ? FirstLayerBoneLeft : FirstLayerBone, BlendIn, BlendOut, 1.f, bLoop);
	bReplacingLayer = false;
	bOurLayer = bOk;
	return bOk;
}

void UProphecyPeeComponent::OnLayerInterrupted(UAnimSequenceBase* Animation)
{
	if (bReplacingLayer || !Animation || (Animation != Anim(0) && Animation != Anim(1) && Animation != Anim(2))) return;
	// Someone else took the upper body (attack, defense, reset...): cut the stream short, no shake.
	bOurLayer = false;
	if (!State) return;
	if (Phase == EProphecyPeePhase::Reaching) { Phase = EProphecyPeePhase::Idle; SetSelfTag(false); return; }
	if (Phase == EProphecyPeePhase::Flowing) { Phase = EProphecyPeePhase::Finishing; State->EndTime = .55f; State->PhaseTick = 0; }
	State->bNoShake = true;
}

bool UProphecyPeeComponent::StartPeeing()
{
	LoadDefaults();
	const AProphecyAgent* Agent = GetAgent();
	bLeftHand = Agent && Agent->GetHeldSword() != nullptr;
	if (!CanPee()) return false;
	if (!PlayLayer(Anim(0), .25f, 0.f, false)) return false;
	if (!State) State.Reset(new FProphecyPeeState());
	State->Rand.Initialize(int32(GetTypeHash(GetOwner()->GetName()) ^ uint32(GFrameCounter)));
	State->PhaseTick = 0; State->FlowTime = 0; State->EndTime = 0; State->Flow = 0;
	State->bStop = false; State->bHoldPlaying = false; State->bNoShake = false; State->bHasLastOrigin = false;
	State->TargetDuration = Duration * State->Rand.FRandRange(.8f, 1.2f);
	for (float& W : State->Wander) W = State->Rand.FRandRange(0.f, 6.28f);
	Phase = EProphecyPeePhase::Reaching;
	SetSelfTag(true);
	if (!FX && GetWorld())
	{
		FActorSpawnParameters P;
		P.Owner = GetOwner();
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		P.ObjectFlags |= RF_Transient;
		FX = GetWorld()->SpawnActor<AProphecyPeeFX>(FVector::ZeroVector, FRotator::ZeroRotator, P);
		if (FX && StreamMaterial) { FX->Liquid->SetMaterial(0, StreamMaterial); FX->Liquid->SetMaterial(1, StreamMaterial); }
	}
	SetComponentTickEnabled(true);
	return true;
}

void UProphecyPeeComponent::StopPeeing()
{
	if (!State) return;
	if (Phase == EProphecyPeePhase::Reaching)
	{
		if (AProphecyAgent* Agent = GetAgent()) if (bOurLayer) { bReplacingLayer = true; Agent->StopNNAnimationLayer(.35f); bReplacingLayer = false; }
		bOurLayer = false;
		Phase = EProphecyPeePhase::Idle;
		SetSelfTag(false);
	}
	else if (Phase == EProphecyPeePhase::Flowing) State->bStop = true;
}

void UProphecyPeeComponent::TogglePeeing()
{
	if (Phase == EProphecyPeePhase::Idle) StartPeeing();
	else StopPeeing();
}

bool UProphecyPeeComponent::PelvisFrame(FTransform& Out) const
{
	const AProphecyAgent* Agent = GetAgent();
	const USkeletalMeshComponent* Mesh = Agent ? Agent->GetPoseReferenceMesh() : nullptr;
	if (!Mesh || Mesh->GetBoneIndex(TEXT("pelvis")) == INDEX_NONE) return false;
	Out = Mesh->GetSocketTransform(TEXT("pelvis"), RTS_World);
	return !Out.ContainsNaN();
}

bool UProphecyPeeComponent::DebugStream(FVector& Origin, FVector& Dir) const
{
	FTransform Pelvis;
	if (!PelvisFrame(Pelvis)) return false;
	Origin = Pelvis.TransformPosition(OriginOffset);
	Dir = Pelvis.TransformVectorNoScale(Direction.GetSafeNormal());
	return true;
}

void UProphecyPeeComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!State || !GetWorld() || GetWorld()->IsPaused()) return;
#if !UE_BUILD_SHIPPING
	const double Begin = FPlatformTime::Seconds();
#endif
	Step();
	Render();
#if !UE_BUILD_SHIPPING
	DebugStats.TickMs = (FPlatformTime::Seconds() - Begin) * 1000.0;
#endif
	if (Phase == EProphecyPeePhase::Idle && State->Stream.IsEmpty() && State->Splash.IsEmpty())
	{
		// Nothing in the air any more: stop all recurring work (the stain subsystem dries the ground).
		if (FX) FX->Liquid->SetVisibility(false);
		SetSelfTag(false);
		SetComponentTickEnabled(false);
	}
}

// Flow (0..1) and exit speed factor for the current phase.
static void FlowProfile(const FProphecyPeeState& S, EProphecyPeePhase Phase, float& Flow, float& Speed)
{
	using namespace PeeSim;
	Flow = 0; Speed = 0;
	if (Phase == EProphecyPeePhase::Flowing)
	{
		const float T = S.FlowTime;
		const float Ramp = Smooth(T / .4f);
		Flow = (.22f + .78f * Ramp) * (1.f + .045f * FMath::Sin(2.f * UE_PI * 1.7f * T) + .03f * FMath::Sin(2.f * UE_PI * 3.9f * T + 1.3f));
		Speed = .55f + .45f * Smooth(T / .45f);
		Speed *= 1.f + .025f * FMath::Sin(2.f * UE_PI * 1.3f * T + .4f);
	}
	else if (Phase == EProphecyPeePhase::Finishing)
	{
		const float T = S.EndTime;
		Flow = FMath::Exp(-T / .3f);
		const float At[3] = { .62f, .92f, 1.18f }, Amp[3] = { .42f, .27f, .15f };
		for (int32 I = 0; I < 3; ++I) Flow += Amp[I] * FMath::Exp(-FMath::Square((T - At[I]) / .055f));
		if (T > 1.4f) Flow = 0;
		Speed = .25f + .75f * FMath::Sqrt(FMath::Min(Flow, 1.f));
	}
}

void UProphecyPeeComponent::Step()
{
	using namespace PeeSim;
	FProphecyPeeState& S = *State;
	UWorld* World = GetWorld();
	S.Time += Dt;
	++S.PhaseTick;
	// ---- phase machine (authored ticks)
	switch (Phase)
	{
	case EProphecyPeePhase::Reaching:
		if (S.PhaseTick >= 54) { Phase = EProphecyPeePhase::Flowing; S.FlowTime = 0; }	// hands are at the fly at 0.9 s
		break;
	case EProphecyPeePhase::Flowing:
		if (!S.bHoldPlaying && S.PhaseTick >= 60 && bOurLayer) { S.bHoldPlaying = true; PlayLayer(Anim(1), 0.f, .3f, true); }
		S.FlowTime += Dt;
		if (S.bStop || S.FlowTime >= S.TargetDuration) { Phase = EProphecyPeePhase::Finishing; S.EndTime = 0; }
		break;
	case EProphecyPeePhase::Finishing:
		if (!S.bHoldPlaying && bOurLayer && S.PhaseTick >= 60) { S.bHoldPlaying = true; PlayLayer(Anim(1), 0.f, .3f, true); }
		S.EndTime += Dt;
		if (S.EndTime >= 1.62f)
		{
			if (!S.bNoShake && bOurLayer && PlayLayer(Anim(2), 0.f, .55f, false)) { Phase = EProphecyPeePhase::Shaking; S.PhaseTick = 0; }
			else { Phase = EProphecyPeePhase::Idle; bOurLayer = false; }
		}
		break;
	case EProphecyPeePhase::Shaking:
		if (S.PhaseTick >= FMath::CeilToInt((Anim(2) ? Anim(2)->GetPlayLength() : 1.7f) * 60.f) + 2) { Phase = EProphecyPeePhase::Idle; bOurLayer = false; }
		break;
	default: break;
	}
	float Flow, Speed;
	FlowProfile(S, Phase, Flow, Speed);
	S.Flow = Flow;

	// ---- surfaces: Jolt rays like the oil droplets (ignore our own body), else UE traces
	UProphecyJoltWorldSubsystem* Native = World->GetSubsystem<UProphecyJoltWorldSubsystem>();
	bool bJolt = Native != nullptr;
	auto Trace = [&](const FVector& A, const FVector& B, FVector& HitP, FVector& HitN, FProphecyPeeReceiver& Receiver) -> bool
	{
		if (bJolt)
		{
			FProphecyJoltRayHit Ray; bool bHit = false;
			if (Native->RayCast(A, B, Ray, bHit, SelfTag).IsSuccess())
			{
#if !UE_BUILD_SHIPPING
				++DebugStats.Rays;
#endif
				if (!bHit) return false;
				HitP = Ray.PositionCm; HitN = Ray.Normal; Receiver = FProphecyPeeReceiver(); Receiver.Body = Ray.Handle;
				FProphecyJoltBodyState BodyState; UObject* Assoc = nullptr;
				Native->ResolveAssociatedObject(Ray.Handle, Assoc);
				const USceneComponent* Comp = Cast<USceneComponent>(Assoc);
				Receiver.bMoving = (Native->ReadBody(Ray.Handle, BodyState).IsSuccess() && BodyState.bDynamic) || (Comp && Comp->Mobility != EComponentMobility::Static);
				return true;
			}
			bJolt = false;												// no Jolt world in this level: fall back for the rest of the tick
		}
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(ProphecyPee), false, GetOwner());
		if (FX) Q.AddIgnoredActor(FX);
#if !UE_BUILD_SHIPPING
		++DebugStats.Rays;
#endif
		if (!World->LineTraceSingleByChannel(Hit, A, B, ECC_Visibility, Q) || !Hit.GetComponent()) return false;
		HitP = Hit.ImpactPoint; HitN = Hit.ImpactNormal; Receiver = FProphecyPeeReceiver(); Receiver.Component = Hit.GetComponent();
		Receiver.bMoving = Hit.GetComponent()->Mobility != EComponentMobility::Static;
		return true;
	};
#if !UE_BUILD_SHIPPING
	DebugStats.Rays = 0; DebugStats.Landings = 0;
#endif
	UProphecyPeeStainSubsystem* Stains = World->GetSubsystem<UProphecyPeeStainSubsystem>();
	FProphecyPeeStainSettings StainSettings;
	StainSettings.TintMaterial = StainTintMaterial; StainSettings.GlossMaterial = StainGlossMaterial; StainSettings.HoldSeconds = StainHoldSeconds; StainSettings.DrySeconds = StainDrySeconds; StainSettings.Spread = StainSpread;
	const FVector G(0, 0, -Gravity);

	// ---- move the stream; every drop traces its own path (bounded: ~0.5 s of flight = ~30 rays)
	for (int32 I = 0; I < S.Stream.Num(); ++I)
	{
		FPeeParticle& P = S.Stream[I];
		const FVector Next = P.P + P.V * Dt + .5f * G * Dt * Dt;
		FVector HitP, HitN; FProphecyPeeReceiver Receiver;
		if (Trace(P.P, Next, HitP, HitN, Receiver))
		{
#if !UE_BUILD_SHIPPING
			++DebugStats.Landings; DebugLastLanding = HitP;
#endif
			const float Volume = FlowMlPerSecond * P.Flow * Dt;
			const float ImpactSpeed = float(P.V.Size());
			if (Stains) Stains->AddLanding(Receiver, HitP, HitN, Volume, P.Flow > .35f ? FMath::Min(1.f, ImpactSpeed / 380.f) : 0.f, StainSettings);
			// Splash: a few small drops bounce up and outward, mostly along the stream's direction.
			const int32 Count = S.Rand.FRand() < .7f * FMath::Min(P.Flow, 1.f) ? 1 + (S.Rand.FRand() < .55f) + (S.Rand.FRand() < .25f) : 0;
			const FVector Along = FVector::VectorPlaneProject(P.V, HitN).GetSafeNormal();
			for (int32 K = 0; K < Count && S.Splash.Num() < 220; ++K)
			{
				FPeeSplash& D = S.Splash.AddDefaulted_GetRef();
				const FVector Side = FVector::CrossProduct(HitN, Along).GetSafeNormal();
				const float Up = S.Rand.FRandRange(45.f, 125.f) * FMath::Clamp(ImpactSpeed / 400.f, .4f, 1.3f);
				D.V = HitN * Up + Along * S.Rand.FRandRange(-20.f, 75.f) + Side * S.Rand.FRandRange(-55.f, 55.f);
				D.P = HitP + HitN * .4f; D.PlanePoint = HitP; D.PlaneNormal = HitN; D.Receiver = Receiver;
				D.Size = S.Rand.FRandRange(.07f, .17f);
			}
			S.Stream.RemoveAt(I--, EAllowShrinking::No);
			continue;
		}
		P.P = Next; P.V += G * Dt; P.Age += Dt;
		if (!P.bBroken && P.Age >= P.BreakAge)
		{
			// Plateau-Rayleigh break-up: the rope pinches into drops that drift apart slightly.
			P.bBroken = true;
			P.V += S.Rand.VRand() * S.Rand.FRandRange(4.f, 11.f);
		}
		if (P.Age > 2.f || P.P.Z < -1.0e6) S.Stream.RemoveAt(I--, EAllowShrinking::No);
	}
	// ---- splash droplets: ballistic until they fall back through the surface they left
	for (int32 I = 0; I < S.Splash.Num(); ++I)
	{
		FPeeSplash& D = S.Splash[I];
		D.P += D.V * Dt + .5f * G * Dt * Dt; D.V += G * Dt; D.Age += Dt;
		if (FVector::DotProduct(D.P - D.PlanePoint, D.PlaneNormal) < 0.f || D.Age > .7f)
		{
			if (Stains && D.Age <= .7f && S.Rand.FRand() < .45f)
				Stains->AddSpeckle(D.Receiver, D.P - D.PlaneNormal * FVector::DotProduct(D.P - D.PlanePoint, D.PlaneNormal), D.PlaneNormal, S.Rand.FRandRange(.45f, 1.3f) * StainSpread, StainSettings);
			S.Splash.RemoveAtSwap(I--, EAllowShrinking::No);
		}
	}
	// ---- emit at the exit (one drop per authored tick; the tube interpolates between them)
	FTransform Pelvis;
	if (Flow > .03f && PelvisFrame(Pelvis))
	{
		const FVector O = Pelvis.TransformPosition(OriginOffset);
		FVector D = Pelvis.TransformVectorNoScale(Direction.GetSafeNormal());
		const FVector Up = FVector::UpVector;
		const float T = S.Time;
		const float Yaw = AimWander * (.6f * FMath::Sin(2.f * UE_PI * .23f * T + S.Wander[0]) + .4f * FMath::Sin(2.f * UE_PI * .51f * T + S.Wander[1]));
		const float Pitch = AimPitch + AimWander * .5f * FMath::Sin(2.f * UE_PI * .31f * T + S.Wander[2]);
		const FVector Lift = (Up - D * FVector::DotProduct(Up, D)).GetSafeNormal();
		D = (D * FMath::Cos(FMath::DegreesToRadians(Pitch)) + Lift * FMath::Sin(FMath::DegreesToRadians(Pitch))).GetSafeNormal();
		D = D.RotateAngleAxis(Yaw, Up);
		FVector Source = FVector::ZeroVector;
		if (S.bHasLastOrigin) Source = ((O - S.LastOrigin) / Dt).GetClampedToMaxSize(600.f);
		S.LastOrigin = O; S.bHasLastOrigin = true;
		FPeeParticle& P = S.Stream.AddDefaulted_GetRef();
		P.P = O; P.V = D * ExitSpeed * Speed + Source;
		P.Flow = Flow; P.Index = S.NextIndex++;
		P.Radius = StreamRadius * FMath::Pow(FMath::Min(Flow, 1.2f), .45f);
		P.BreakAge = CoherentSeconds * (.3f + .7f * FMath::Min(Flow, 1.f)) * S.Rand.FRandRange(.85f, 1.15f);
		P.bBroken = Flow < .2f;											// end-of-stream dribble: drops from the start
	}
	else S.bHasLastOrigin = false;
#if !UE_BUILD_SHIPPING
	DebugStats.Particles = S.Stream.Num(); DebugStats.Splash = S.Splash.Num(); DebugStats.bJolt = bJolt;
#endif
}

// ------------------------------------------------------------------------------------------------ render
// One procedural mesh, two sections with fixed topology (no reallocation): 0 = the coherent rope (6-sided tube,
// Catmull-Rom between drops, thinning as it accelerates and pinching where it breaks), 1 = drops (stretched
// octahedra) for the broken stream, the dribble and the splash. Vertex colour R = radius/2 cm (the material keeps
// thin parts >= 0.75 px wide and fades them instead of flickering), A = opacity.
void UProphecyPeeComponent::Render()
{
	using namespace PeeSim;
	if (!FX || !FX->Liquid) return;
	FProphecyPeeState& S = *State;
	UProceduralMeshComponent* Mesh = FX->Liquid;
	const int32 TubeVerts = MaxRings * Sides, DropVerts = MaxDrops * 6;
	if (!S.bSectionsMade)
	{
		S.TV.Init(FVector::ZeroVector, TubeVerts); S.TN.Init(FVector::UpVector, TubeVerts); S.TUV.Init(FVector2D::ZeroVector, TubeVerts);
		S.TC.Init(FLinearColor(0, 0, 0, 0), TubeVerts); S.TT.Init(FProcMeshTangent(), TubeVerts);
		for (int32 R = 0; R + 1 < MaxRings; ++R)
			for (int32 K = 0; K < Sides; ++K)
			{
				const int32 A = R * Sides + K, B = R * Sides + (K + 1) % Sides, C = A + Sides, D = B + Sides;
				S.TTri.Append({ A, C, B, B, C, D });
			}
		S.DV.Init(FVector::ZeroVector, DropVerts); S.DN.Init(FVector::UpVector, DropVerts); S.DUV.Init(FVector2D::ZeroVector, DropVerts);
		S.DC.Init(FLinearColor(0, 0, 0, 0), DropVerts); S.DT.Init(FProcMeshTangent(), DropVerts);
		static const int32 Oct[24] = { 0,2,4, 2,1,4, 1,3,4, 3,0,4, 2,0,5, 1,2,5, 3,1,5, 0,3,5 };
		for (int32 Dp = 0; Dp < MaxDrops; ++Dp) for (int32 K = 0; K < 24; ++K) S.DTri.Add(Dp * 6 + Oct[K]);
		Mesh->CreateMeshSection_LinearColor(0, S.TV, S.TTri, S.TN, S.TUV, S.TC, S.TT, false);
		Mesh->CreateMeshSection_LinearColor(1, S.DV, S.DTri, S.DN, S.DUV, S.DC, S.DT, false);
		if (StreamMaterial) { Mesh->SetMaterial(0, StreamMaterial); Mesh->SetMaterial(1, StreamMaterial); }
		S.bSectionsMade = true;
	}
	const FVector Anchor = S.Stream.Num() ? S.Stream.Last().P : (S.Splash.Num() ? S.Splash[0].P : FVector::ZeroVector);
	// ---- tube pieces: runs of unbroken, consecutive drops (newest first, starting at the exit)
	int32 Ring = 0;
	auto PutRing = [&](const FVector& C, const FVector& Tangent, float Radius, float Along)
	{
		if (Ring >= MaxRings) return;
		FVector T = Tangent.GetSafeNormal(); if (T.IsNearlyZero()) T = FVector::ForwardVector;
		const FVector Ref = FMath::Abs(T.Z) < .9f ? FVector::UpVector : FVector::RightVector;
		const FVector B1 = FVector::CrossProduct(T, Ref).GetSafeNormal(), B2 = FVector::CrossProduct(T, B1);
		for (int32 K = 0; K < Sides; ++K)
		{
			const float A = 2.f * UE_PI * (K + .5f * (Ring & 1)) / Sides;
			const FVector N = B1 * FMath::Cos(A) + B2 * FMath::Sin(A);
			const int32 V = Ring * Sides + K;
			S.TV[V] = C + N * Radius; S.TN[V] = N; S.TUV[V] = FVector2D(Along, float(K) / Sides);
			S.TC[V] = FLinearColor(FMath::Clamp(Radius * .5f, 0.f, 1.f), 0, 0, Radius > 0 ? 1.f : 0.f);
		}
		++Ring;
	};
	auto CR = [](const FVector& P0, const FVector& P1, const FVector& P2, const FVector& P3, float T)
	{
		return .5f * (2.f * P1 + (P2 - P0) * T + (2.f * P0 - 5.f * P1 + 4.f * P2 - P3) * T * T + (-P0 + 3.f * P1 - 3.f * P2 + P3) * T * T * T);
	};
	auto Thin = [&](const FPeeParticle& P)
	{
		// continuity: the falling rope thins as it accelerates (r ~ v^-1/2)
		const float V0 = FMath::Max(ExitSpeed * .5f, 1.f);
		return P.Radius * FMath::Clamp(FMath::Sqrt(V0 / FMath::Max(float(P.V.Size()), V0)) * 1.18f, .55f, 1.f);
	};
	int32 Hi = S.Stream.Num() - 1;
	while (Hi >= 1 && Ring < MaxRings - 2)
	{
		if (S.Stream[Hi].bBroken) { --Hi; continue; }
		int32 Lo = Hi;
		while (Lo - 1 >= 0 && !S.Stream[Lo - 1].bBroken && S.Stream[Lo - 1].Index + 1 == S.Stream[Lo].Index) --Lo;
		if (Hi - Lo >= 1)
		{
			const int32 Count = Hi - Lo + 1;
			auto At = [&](int32 J) -> const FPeeParticle& { return S.Stream[FMath::Clamp(Hi - J, Lo, Hi)]; };	// J = 0 newest
			const float Total = float((Count - 1) * Sub);
			for (int32 J = 0; J < Count - 1 && Ring < MaxRings - 1; ++J)
			{
				const FPeeParticle &P0 = At(J - 1), &P1 = At(J), &P2 = At(J + 1), &P3 = At(J + 2);
				for (int32 K = 0; K < Sub; ++K)
				{
					const float T = float(K) / Sub;
					const float U = (J * Sub + K) / Total;					// 0 at the newest end, 1 at the breaking end
					const FVector C = CR(P0.P, P1.P, P2.P, P3.P, T);
					const FVector Tan = CR(P0.P, P1.P, P2.P, P3.P, T + .05f) - C;
					float R = FMath::Lerp(Thin(P1), Thin(P2), T);
					if (J == 0 && K == 0 && Hi != S.Stream.Num() - 1) R = 0;	// a detached piece starts closed
					// pinch toward the break: a neck, then the round end of the last segment
					R *= FMath::Sqrt(FMath::Clamp((1.f - U) * Total / 2.2f, 0.f, 1.f));
					// slight varicose swell before the break, travelling with the liquid
					R *= 1.f + .16f * U * U * FMath::Sin(P1.Index * 1.9f + T * 3.8f);
					PutRing(C, Tan, R, U);
				}
			}
			PutRing(At(Count - 1).P, At(Count - 1).V, 0.f, 1.f);
		}
		Hi = Lo - 1;
	}
	const int32 UsedRings = Ring;
	for (int32 V = Ring * Sides; V < TubeVerts; ++V) { S.TV[V] = Anchor; S.TC[V] = FLinearColor(0, 0, 0, 0); }
	// ---- drops
	int32 Drop = 0;
	auto PutDrop = [&](const FVector& C, const FVector& Axis, float Half, float Width)
	{
		if (Drop >= MaxDrops) return;
		FVector A = Axis.GetSafeNormal(); if (A.IsNearlyZero()) A = FVector::UpVector;
		const FVector Ref = FMath::Abs(A.Z) < .9f ? FVector::UpVector : FVector::RightVector;
		const FVector B1 = FVector::CrossProduct(A, Ref).GetSafeNormal(), B2 = FVector::CrossProduct(A, B1);
		const FVector Dirs[6] = { B1, -B1, B2, -B2, A, -A };
		const float Ext[6] = { Width, Width, Width, Width, Half, Half };
		for (int32 K = 0; K < 6; ++K)
		{
			const int32 V = Drop * 6 + K;
			S.DV[V] = C + Dirs[K] * Ext[K]; S.DN[V] = Dirs[K];
			S.DC[V] = FLinearColor(FMath::Clamp(Width * .5f, 0.f, 1.f), 0, 0, 1);
		}
		++Drop;
	};
	for (int32 I = 0; I < S.Stream.Num(); ++I)
	{
		const FPeeParticle& P = S.Stream[I];
		if (!P.bBroken) continue;
		const float Speed = float(P.V.Size());
		const float W = Thin(P) * 1.22f;
		const float Len = FMath::Clamp(Speed * Dt * .32f, W, 2.2f);
		PutDrop(P.P, P.V, Len, W);
		// a satellite between this drop and the next older one keeps the broken rope dense
		if (I > 0 && S.Stream[I - 1].bBroken && S.Stream[I - 1].Index + 1 == P.Index)
		{
			const FPeeParticle& Q = S.Stream[I - 1];
			const FVector Mid = FMath::Lerp(P.P, Q.P, .5f) + FVector(FMath::Sin(P.Index * 2.3f), FMath::Cos(P.Index * 1.7f), 0) * W * .6f;
			PutDrop(Mid, P.V, Len * .7f, W * .72f);
		}
	}
	for (const FPeeSplash& D : S.Splash) PutDrop(D.P, D.V, FMath::Clamp(float(D.V.Size()) * Dt * .25f, D.Size, D.Size * 2.5f), D.Size);
	const int32 UsedDrops = Drop;
	for (int32 V = Drop * 6; V < DropVerts; ++V) { S.DV[V] = Anchor; S.DC[V] = FLinearColor(0, 0, 0, 0); }
	const bool bVisible = UsedRings > 0 || UsedDrops > 0;
	if (bVisible)
	{
		Mesh->UpdateMeshSection_LinearColor(0, S.TV, S.TN, S.TUV, S.TC, S.TT);
		Mesh->UpdateMeshSection_LinearColor(1, S.DV, S.DN, S.DUV, S.DC, S.DT);
	}
	Mesh->SetMeshSectionVisible(0, UsedRings > 0);
	Mesh->SetMeshSectionVisible(1, UsedDrops > 0);
	if (bVisible != S.bAnyVisible) { Mesh->SetVisibility(bVisible); S.bAnyVisible = bVisible; }
#if !UE_BUILD_SHIPPING
	DebugStats.Rings = UsedRings; DebugStats.Drops = UsedDrops;
#endif
}

UProphecyPeeComponent* UProphecyPeeLibrary::GetPeeComponent(AActor* Actor, bool bCreate)
{
	if (!Actor) return nullptr;
	if (UProphecyPeeComponent* C = Actor->FindComponentByClass<UProphecyPeeComponent>()) return C;
	if (!bCreate || !Actor->GetWorld() || !Actor->GetWorld()->IsGameWorld()) return nullptr;
	UProphecyPeeComponent* C = NewObject<UProphecyPeeComponent>(Actor, MakeUniqueObjectName(Actor, UProphecyPeeComponent::StaticClass(), TEXT("ProphecyPee")));
	Actor->AddInstanceComponent(C);
	C->RegisterComponent();
	return C;
}
