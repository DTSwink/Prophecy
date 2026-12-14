#include "TreeWindGate.h"

#include "GlobalWind.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Materials/MaterialInterface.h"
#include "Materials/Material.h"
#include "Materials/MaterialParameterCollection.h"
#include "MaterialCachedData.h"
#include "UObject/UObjectIterator.h"

DEFINE_LOG_CATEGORY_STATIC(LogTreeWindGate, Log, All);

static TAutoConsoleVariable<int32> CVarTreeWindMode(TEXT("treewind.Mode"), 1,
	TEXT("Per-tree wind gate: 0 = all trees still, 1 = trees move only while a gust is over them (default), 2 = all trees on"));
static TAutoConsoleVariable<int32> CVarTreeWindGrassRigid(TEXT("treewind.GrassRigid"), 1,
	TEXT("1 = wind-driven grass/foliage gets Rigid shadow caching (if the gate's bRigidShadowCacheGrass is on), 0 = their own setting"));
static TAutoConsoleVariable<int32> CVarTreeWindTreeDist(TEXT("treewind.TreeDistance"), -1,
	TEXT("Tree sway distance in cm, live (-1 = the gate's Tree Sway Distance; 0 = trees as they are)"));
static TAutoConsoleVariable<int32> CVarTreeWindGrassDist(TEXT("treewind.GrassDistance"), -1,
	TEXT("Grass sway distance in cm, live (-1 = the gate's Grass Sway Distance; 0 = grass as it is)"));
static TAutoConsoleVariable<int32> CVarTreeWindLog(TEXT("treewind.Log"), 0, TEXT("1 = log the tree wind gate stats once a second"));

namespace
{
	constexpr int32 CpdFade = 7;		// 1 - amplitude
	constexpr int32 CpdGust = 8;		// 8, 9, 10: gust direction xy, gust speed (m/s)
}

ATreeWindGate::ATreeWindGate()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ATreeWindGate::BeginPlay()
{
	Super::BeginPlay();
	TreeMeshSet.Reset();
	for (UStaticMesh* M : TreeMeshes) if (M) TreeMeshSet.Add(M);
	Now = 0.0;
	Scan();
	RescanTimer = 1.f;		// one early rescan for PCG output that finishes after BeginPlay
	UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate: %d trees (%d split from instanced components), wind %s, scan %.2f ms"),
		NumTrees, NumSplit, Wind.IsValid() ? TEXT("found") : TEXT("missing"), LastScanMs);
	SetGrassRigid(bRigidShadowCacheGrass && CVarTreeWindGrassRigid.GetValueOnGameThread() != 0);
	TreeWPODApplied = TreeDistanceNow();
	SetGrassDistance(GrassDistanceNow());
}

void ATreeWindGate::EndPlay(const EEndPlayReason::Type Reason)
{
	SetGrassRigid(false);
	SetGrassDistance(0);
	Grass.Reset();
	GrassChecked.Reset();
	for (auto& It : Splits) DropSplit(It.Key.Get(), It.Value);
	Splits.Reset();
	SplitComps.Reset();
	Trees.Reset();
	Plain.Reset();
	Super::EndPlay(Reason);
}

void ATreeWindGate::SwapMaterials(UStaticMeshComponent* Comp, UStaticMeshComponent* From) const
{
	const int32 N = From->GetNumMaterials();
	for (int32 k = 0; k < N; ++k)
	{
		UMaterialInterface* M = From->GetMaterial(k);
		const TObjectPtr<UMaterialInterface>* To = M ? MaterialSwaps.Find(M) : nullptr;
		if (To && *To) Comp->SetMaterial(k, *To);
		else if (Comp != From) Comp->SetMaterial(k, M);
	}
}

bool ATreeWindGate::IsWindDriven(const UStaticMeshComponent* C) const
{
	const AGlobalWind* Wd = Wind.Get();
	const FSoftObjectPath WindMPC = Wd ? Wd->Collection.ToSoftObjectPath() : FSoftObjectPath();
	const int32 N = C->GetNumMaterials();
	for (int32 k = 0; k < N; ++k)
	{
		const UMaterialInterface* MI = C->GetMaterial(k);
		const UMaterial* Base = MI ? MI->GetMaterial_Concurrent() : nullptr;
		if (!Base) continue;
		for (const FMaterialParameterCollectionInfo& P : Base->GetCachedExpressionData().ParameterCollectionInfos)
		{
			const UMaterialParameterCollection* PC = P.ParameterCollection;
			if (!PC) continue;
			if ((WindMPC.IsValid() && FSoftObjectPath(PC) == WindMPC) || PC->GetFName() == FName(TEXT("MPC_GlobalWind"))) return true;
		}
	}
	return false;
}

void ATreeWindGate::SetGrassRigid(bool bOn)
{
	int32 N = 0;
	for (const FGrass& G : Grass)
	{
		UStaticMeshComponent* C = G.Comp.Get();
		if (!C) continue;
		const EShadowCacheInvalidationBehavior Want = bOn ? EShadowCacheInvalidationBehavior::Rigid : EShadowCacheInvalidationBehavior(G.Orig);
		if (C->ShadowCacheInvalidationBehavior != Want)
		{
			C->ShadowCacheInvalidationBehavior = Want;
			C->MarkRenderStateDirty();
			++N;
		}
	}
	if (bOn != bGrassRigidNow || N)
	{
		UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate grass shadow cache %s: %d components changed (%d wind-driven, %d instances)"),
			bOn ? TEXT("Rigid") : TEXT("own setting"), N, NumGrassComps, NumGrassInstances);
	}
	bGrassRigidNow = bOn;
}

int32 ATreeWindGate::TreeDistanceNow() const
{
	const int32 V = CVarTreeWindTreeDist.GetValueOnGameThread();
	return V >= 0 ? V : WPODisableDistance;
}

int32 ATreeWindGate::GrassDistanceNow() const
{
	const int32 V = CVarTreeWindGrassDist.GetValueOnGameThread();
	return V >= 0 ? V : GrassWPODisableDistance;
}

void ATreeWindGate::SetTreeDistance(int32 D)
{
	for (const FTree& T : Trees)
	{
		UStaticMeshComponent* C = T.Comp.Get();
		const int32 Want = D > 0 ? D : T.OrigWPOD;
		if (C && C->WorldPositionOffsetDisableDistance != Want) C->SetWorldPositionOffsetDisableDistance(Want);
	}
	if (D != TreeWPODApplied) UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate tree sway distance %d cm (%d trees)"), D, Trees.Num());
	TreeWPODApplied = D;
}

void ATreeWindGate::SetGrassDistance(int32 D)
{
	int32 N = 0;
	for (const FGrass& G : Grass)
	{
		UStaticMeshComponent* C = G.Comp.Get();
		const int32 Want = D > 0 ? D : G.OrigWPOD;
		if (C && C->WorldPositionOffsetDisableDistance != Want) { C->SetWorldPositionOffsetDisableDistance(Want); ++N; }
	}
	if (D != GrassWPODApplied || N) UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate grass sway distance %d cm: %d components changed (%d wind-driven)"), D, N, Grass.Num());
	GrassWPODApplied = D;
}

void ATreeWindGate::AddTree(UStaticMeshComponent* Comp, int32 OrigWPOD)
{
	FTree T;
	T.Comp = Comp;
	T.OrigWPOD = OrigWPOD;
	T.Crown = Comp->GetComponentTransform().TransformPosition(Comp->GetStaticMesh()->GetBounds().Origin);
	Comp->SetEvaluateWorldPositionOffset(false);
	Comp->SetCustomPrimitiveDataFloat(CpdFade, 1.f);
	Trees.Add(T);
}

void ATreeWindGate::Split(UInstancedStaticMeshComponent* Src)
{
	FSplit& S = Splits.Add(Src);
	S.Count = Src->GetInstanceCount();
	UStaticMesh* Mesh = Src->GetStaticMesh();
	for (int32 i = 0; i < S.Count; ++i)
	{
		FTransform X;
		if (!Src->GetInstanceTransform(i, X, true)) continue;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetRelativeTransform(X);			// not attached: relative = world
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);		// the hidden instanced component keeps the collision
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->CastShadow = Src->CastShadow;
		C->ShadowCacheInvalidationBehavior = bRigidShadowCache ? EShadowCacheInvalidationBehavior::Rigid : Src->ShadowCacheInvalidationBehavior;
		C->LightingChannels = Src->LightingChannels;
		C->bReceivesDecals = Src->bReceivesDecals;
		C->LDMaxDrawDistance = Src->LDMaxDrawDistance;
		const int32 TreeD = TreeDistanceNow();
		C->WorldPositionOffsetDisableDistance = TreeD > 0 ? TreeD : Src->WorldPositionOffsetDisableDistance;
		C->bEvaluateWorldPositionOffset = false;
		SwapMaterials(C, Src);
		C->SetCustomPrimitiveDataFloat(CpdFade, 1.f);
		C->RegisterComponent();
		SplitComps.Add(C);
		S.Comps.Add(C);
		AddTree(C, Src->WorldPositionOffsetDisableDistance);
	}
	Src->SetVisibility(false, false);
	NumSplit += S.Comps.Num();
}

void ATreeWindGate::DropSplit(UInstancedStaticMeshComponent* Src, FSplit& S)
{
	for (UStaticMeshComponent* C : S.Comps)
	{
		if (!C) continue;
		SplitComps.Remove(C);
		C->DestroyComponent();
	}
	NumSplit -= S.Comps.Num();
	S.Comps.Reset();
	if (Src && IsValid(Src)) Src->SetVisibility(true, false);
}

void ATreeWindGate::Scan()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* W = GetWorld();
	if (!Wind.IsValid())
	{
		for (TActorIterator<AGlobalWind> It(W); It; ++It)
		{
			Wind = *It;
			AddTickPrerequisiteActor(*It);		// read this frame's gusts
			break;
		}
	}
	// instanced trees that vanished or changed (PCG regenerate): drop their runtime copies, split again below
	for (auto It = Splits.CreateIterator(); It; ++It)
	{
		UInstancedStaticMeshComponent* Src = It.Key().Get();
		if (!Src || !IsValid(Src) || !Src->IsRegistered() || Src->GetInstanceCount() != It.Value().Count)
		{
			DropSplit(Src, It.Value());
			It.RemoveCurrent();
		}
	}
	const bool bFirst = Plain.Num() == 0 && Trees.Num() == 0;
	// collect first, create components after (no new objects while the object iterator runs)
	TArray<UInstancedStaticMeshComponent*> ToSplit;
	TArray<UStaticMeshComponent*> ToAdd;
	TArray<UStaticMeshComponent*> NewGrass;
	for (TObjectIterator<UStaticMeshComponent> It(RF_ClassDefaultObject, true, EInternalObjectFlags::Garbage); It; ++It)
	{
		UStaticMeshComponent* C = *It;
		if (C->GetWorld() != W || !C->IsRegistered() || C->GetOwner() == this) continue;
		UStaticMesh* M = C->GetStaticMesh();
		if (!M) continue;
		if (!TreeMeshSet.Contains(M))
		{
			// wind-driven grass/foliage: tested once per component
			if (C->CastShadow && !GrassChecked.Contains(C))
			{
				GrassChecked.Add(C);
				if (IsWindDriven(C)) NewGrass.Add(C);
			}
			continue;
		}
		if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C))
		{
			if (!Splits.Contains(I) && I->GetInstanceCount() > 0) ToSplit.Add(I);
		}
		else if (!Plain.Contains(C))
		{
			ToAdd.Add(C);
		}
	}
	for (UInstancedStaticMeshComponent* I : ToSplit) Split(I);
	for (UStaticMeshComponent* C : ToAdd)
	{
		Plain.Add(C);
		SwapMaterials(C, C);
		// the VSM clipmap WPO cut (r.Shadow.Virtual.Clipmap.WPODisableDistance.LodBias) only applies to primitives with a disable distance
		const int32 OrigD = C->WorldPositionOffsetDisableDistance;
		const int32 TreeD = TreeDistanceNow();
		if (TreeD > 0) C->SetWorldPositionOffsetDisableDistance(TreeD);
		if (bRigidShadowCache && C->ShadowCacheInvalidationBehavior != EShadowCacheInvalidationBehavior::Rigid)
		{
			C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
			C->MarkRenderStateDirty();
		}
		AddTree(C, OrigD);
	}
	if (NewGrass.Num())
	{
		TMap<FString, int32> ByMesh;
		for (UStaticMeshComponent* C : NewGrass)
		{
			FGrass G;
			G.Comp = C;
			G.Orig = uint8(C->ShadowCacheInvalidationBehavior);
			G.OrigWPOD = C->WorldPositionOffsetDisableDistance;
			Grass.Add(G);
			const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C);
			ByMesh.FindOrAdd(FString::Printf(TEXT("%s (%s)"), *C->GetStaticMesh()->GetName(), *C->GetClass()->GetName())) += 1;
			NumGrassInstances += I ? I->GetInstanceCount() : 1;
			if (GrassWPODApplied > 0 && C->WorldPositionOffsetDisableDistance != GrassWPODApplied) C->SetWorldPositionOffsetDisableDistance(GrassWPODApplied);
			if (bGrassRigidNow && C->ShadowCacheInvalidationBehavior != EShadowCacheInvalidationBehavior::Rigid)
			{
				C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
				C->MarkRenderStateDirty();
			}
		}
		NumGrassComps = Grass.Num();
		FString List;
		for (const auto& KV : ByMesh) List += FString::Printf(TEXT("%s x%d, "), *KV.Key, KV.Value);
		UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate wind-driven grass/foliage: +%d components, now %d (%d instances): %s"),
			NewGrass.Num(), NumGrassComps, NumGrassInstances, *List);
	}
	Trees.RemoveAll([](const FTree& T) { return !T.Comp.IsValid(); });
	NumTrees = Trees.Num();
	LastScanMs = float((FPlatformTime::Seconds() - T0) * 1000.0);
	if (!bFirst && CVarTreeWindLog.GetValueOnGameThread()) UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate rescan: %d trees, %.2f ms"), NumTrees, LastScanMs);
}

void ATreeWindGate::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double T0 = FPlatformTime::Seconds();
	Now += DeltaSeconds;
	RescanTimer -= DeltaSeconds;
	if (RescanTimer <= 0.f)
	{
		RescanTimer = FMath::Max(RescanSeconds, 1.f);
		Scan();
	}
	const bool bGrassWant = bRigidShadowCacheGrass && CVarTreeWindGrassRigid.GetValueOnGameThread() != 0;
	if (bGrassWant != bGrassRigidNow) SetGrassRigid(bGrassWant);
	if (TreeDistanceNow() != TreeWPODApplied) SetTreeDistance(TreeDistanceNow());
	if (GrassDistanceNow() != GrassWPODApplied) SetGrassDistance(GrassDistanceNow());
	const int32 Mode = CVarTreeWindMode.GetValueOnGameThread();
	AGlobalWind* Wd = Wind.Get();
	const float Step = DeltaSeconds / FMath::Max(FadeSeconds, 1e-3f);
	FVector Cam = FVector::ZeroVector;
	bool bCam = false;
	if (MaxDistance > 0.f)
	{
		if (const APlayerController* PC = GetWorld()->GetFirstPlayerController())
		{
			if (PC->PlayerCameraManager) { Cam = PC->PlayerCameraManager->GetCameraLocation(); bCam = true; }
		}
	}
	int32 On = 0;
	for (FTree& T : Trees)
	{
		UStaticMeshComponent* C = T.Comp.Get();
		if (!C) continue;
		bool bWant = Mode == 2;
		if (Mode == 1 && Wd)
		{
			bWant = Wd->GetGustIntensityAt(T.Crown) > GustThreshold && (!bCam || FVector::Dist(Cam, T.Crown) <= MaxDistance);
		}
		if (bWant) T.LastWant = Now;
		const bool bKeep = bWant || (Mode == 1 && Now - T.LastWant <= HoldSeconds);
		if (bKeep && !T.bOn)
		{
			T.bOn = true;
			T.Amp = 0.f;
			C->SetEvaluateWorldPositionOffset(true);
		}
		if (!T.bOn) continue;
		T.Amp = bKeep ? FMath::Min(1.f, T.Amp + Step) : FMath::Max(0.f, T.Amp - Step);
		C->SetCustomPrimitiveDataFloat(CpdFade, 1.f - T.Amp);
		if (Wd)
		{
			const FVector G = Wd->GetGustAt(T.Crown);		// cm/s
			const float U = float(G.Size2D());
			const float Inv = 1.f / FMath::Max(U, 1e-3f);
			C->SetCustomPrimitiveDataVector3(CpdGust, FVector(G.X * Inv, G.Y * Inv, U * 0.01f));
			GustMaxAcc = FMath::Max(GustMaxAcc, U * 0.01f);
		}
		if (!bKeep && T.Amp <= 0.f)
		{
			T.bOn = false;
			C->SetEvaluateWorldPositionOffset(false);
			continue;
		}
		++On;
	}
	NumMoving = On;
	const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
	TickMsSum += Ms; TickMsMax = FMath::Max(TickMsMax, Ms); ++TickN; StatT += DeltaSeconds;
	if (StatT >= 1.0)
	{
		AvgTickMs = float(TickMsSum / FMath::Max(TickN, 1));
		MaxTickMs = float(TickMsMax);
		MaxGustMs = GustMaxAcc;
		if (CVarTreeWindLog.GetValueOnGameThread())
		{
			UE_LOG(LogTreeWindGate, Log, TEXT("TreeWindGate mode %d: %d of %d trees moving, gust max %.1f m/s, tick %.3f ms (max %.3f)"),
				Mode, NumMoving, NumTrees, MaxGustMs, AvgTickMs, MaxTickMs);
		}
		TickMsSum = 0.0; TickMsMax = 0.0; TickN = 0; StatT = 0.0; GustMaxAcc = 0.f;
	}
}
