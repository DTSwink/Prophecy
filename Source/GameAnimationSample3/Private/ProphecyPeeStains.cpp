#include "ProphecyPeeStains.h"
#include "ProphecyPee.h"
#include "ProphecyAgent.h"
#include "Components/DecalComponent.h"
#include "Engine/Texture2D.h"
#include "TextureResource.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UObject/StrongObjectPtr.h"
#if !UE_BUILD_SHIPPING
#include "ProphecyPeeTest.h"
#endif

static TAutoConsoleVariable<int32> CVarPeeAutoAttach(TEXT("Prophecy.Pee.AutoAttach"), 1,
	TEXT("1: every Prophecy agent gets a pee component at runtime (the player toggles it with P). 0: only agents whose Blueprint adds one."));

namespace PeeStain
{
	constexpr int32 MaskSize = 512;
	constexpr float Half = 80.f;							// cm: one group covers a 1.6 m square (3.1 mm texels)
	constexpr float Texel = 2.f * Half / MaskSize;
	constexpr int32 MaxGroups = 12;
	constexpr int32 MaxSpots = 16;
	inline uint64 Ticks(float Seconds) { return uint64(FMath::Max(0.f, Seconds) * 60.f + 0.5f); }
}

struct FPeeSpot
{
	FVector2f C = FVector2f::ZeroVector, StampedC = FVector2f::ZeroVector;
	float Volume = 0, Radius = 0, StampedRadius = 0, Seed = 0;
};

struct FPeeStainGroup
{
	FProphecyPeeReceiver Receiver;
	FVector Origin, Normal, U, V;							// receiver-local plane
	FQuat Rotation;
	TArray<FColor> Pixels;									// B foam, G puddle, R damp soak
	TArray<FPeeSpot> Spots;
	TStrongObjectPtr<UTexture2D> Mask;
	TStrongObjectPtr<UDecalComponent> Decal, Gloss;
	TStrongObjectPtr<UMaterialInstanceDynamic> MID, GlossMID;
	uint64 LastWet = 0, Hold = 0, Dry = 1;
	float Amount = 1, Applied = -1;
	FIntRect Dirty, Foam;
	bool bDirty = false, bFoam = false, bPlaced = false, bUploaded = false;
	FRandomStream Rand;
	~FPeeStainGroup() { if (Decal.IsValid()) Decal->DestroyComponent(); if (Gloss.IsValid()) Gloss->DestroyComponent(); }
	void Place(const FTransform& T)
	{
		for (UDecalComponent* D : { Decal.Get(), Gloss.Get() })
			if (D) D->SetWorldLocationAndRotation(T.TransformPosition(Origin), T.GetRotation() * Rotation);
	}
	void Touch(const FIntRect& R, bool bFoamRect)
	{
		if (bDirty) Dirty.Union(R); else { Dirty = R; bDirty = true; }
		if (bFoamRect) { if (bFoam) Foam.Union(R); else { Foam = R; bFoam = true; } }
	}
	/** Max-blends an irregular soft disc into one channel. Soft = fraction of the radius over which it ramps up:
	 *  the damp soak ramps over half its radius so the material can dry it from the edge inward. */
	void Stamp(const FVector2f& C, float R, float Soft, float Lobes, float Seed, int32 Channel, float Strength)
	{
		using namespace PeeStain;
		if (R <= 0.05f || Strength <= 0) return;
		const float Reach = R * (1.f + Lobes * 1.05f);
		const int32 X0 = FMath::Clamp(FMath::FloorToInt((C.X - Reach + Half) / Texel), 0, MaskSize - 1);
		const int32 X1 = FMath::Clamp(FMath::CeilToInt((C.X + Reach + Half) / Texel), 0, MaskSize - 1);
		const int32 Y0 = FMath::Clamp(FMath::FloorToInt((C.Y - Reach + Half) / Texel), 0, MaskSize - 1);
		const int32 Y1 = FMath::Clamp(FMath::CeilToInt((C.Y + Reach + Half) / Texel), 0, MaskSize - 1);
		if (X1 <= X0 || Y1 <= Y0) return;
		const float Ramp = FMath::Max(Soft * R, Texel * 0.75f);
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const float PY = (Y + .5f) * Texel - Half - C.Y;
			FColor* Row = Pixels.GetData() + Y * MaskSize;
			for (int32 X = X0; X <= X1; ++X)
			{
				const float PX = (X + .5f) * Texel - Half - C.X;
				const float D2 = PX * PX + PY * PY;
				if (D2 > Reach * Reach) continue;
				const float D = FMath::Sqrt(D2);
				const float A = FMath::Atan2(PY, PX);
				const float RR = R * (1.f + Lobes * (.55f * FMath::Sin(3.f * A + Seed) + .3f * FMath::Sin(5.f * A + 2.1f * Seed) + .15f * FMath::Sin(9.f * A + .7f * Seed)));
				const float W = (RR - D) / Ramp;
				if (W <= 0) continue;
				const uint8 Value = uint8(FMath::Clamp(FMath::RoundToInt(255.f * FMath::Pow(FMath::Min(W, 1.f), .8f) * Strength), 0, 255));
				uint8& Ch = Channel == 0 ? Row[X].R : (Channel == 1 ? Row[X].G : Row[X].B);
				Ch = FMath::Max(Ch, Value);
			}
		}
		Touch(FIntRect(X0, Y0, X1 + 1, Y1 + 1), Channel == 2);
	}
};

bool FProphecyPeeReceiver::Same(const FProphecyPeeReceiver& O) const
{
	if (Body.IsSet() || O.Body.IsSet())
		return Body.Slot == O.Body.Slot && Body.Generation == O.Body.Generation && Body.WorldLifetime == O.Body.WorldLifetime;
	return Component.IsValid() && Component == O.Component;
}

bool FProphecyPeeReceiver::Transform(UWorld* World, FTransform& Out) const
{
	if (Body.IsSet())
	{
		auto* Native = World ? World->GetSubsystem<UProphecyJoltWorldSubsystem>() : nullptr;
		FProphecyJoltBodyState S;
		if (!Native || !Native->OwnsBody(Body) || !Native->ReadBody(Body, S).IsSuccess()) return false;
		Out = FTransform(S.Rotation, S.PositionCm);
		return true;
	}
	if (const USceneComponent* C = Component.Get())
	{
		Out = C->GetComponentTransform();
		Out.SetScale3D(FVector::OneVector);
		return true;
	}
	return false;
}

FPeeStainGroup* UProphecyPeeStainSubsystem::FindGroup(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, bool bCreate, const FProphecyPeeStainSettings& Settings, FVector2f& OutUV)
{
	using namespace PeeStain;
	UWorld* World = GetWorld();
	FTransform T;
	if (!World || !Receiver.IsSet() || !Receiver.Transform(World, T)) return nullptr;
	const FVector LP = T.InverseTransformPosition(Point);
	const FVector LN = T.InverseTransformVectorNoScale(Normal).GetSafeNormal();
	for (const auto& G : Groups)
	{
		if (!G->Receiver.Same(Receiver) || FVector::DotProduct(LN, G->Normal) < .9f) continue;
		const FVector D = LP - G->Origin;
		if (FMath::Abs(FVector::DotProduct(D, G->Normal)) > 6.f) continue;
		const FVector2f UV(float(FVector::DotProduct(D, G->U)), float(FVector::DotProduct(D, G->V)));
		if (FMath::Abs(UV.X) < Half - 4.f && FMath::Abs(UV.Y) < Half - 4.f) { OutUV = UV; return G.Get(); }
	}
	if (!bCreate || (!Settings.TintMaterial && !Settings.GlossMaterial) || LN.IsNearlyZero()) return nullptr;
	if (Groups.Num() >= MaxGroups)
	{
		int32 Oldest = 0;
		for (int32 I = 1; I < Groups.Num(); ++I) if (Groups[I]->LastWet < Groups[Oldest]->LastWet) Oldest = I;
		RemoveGroup(Oldest);
	}
	TSharedPtr<FPeeStainGroup> G = MakeShared<FPeeStainGroup>();
	G->Receiver = Receiver;
	G->Origin = LP; G->Normal = LN;
	G->Rotation = (-LN).Rotation().Quaternion();				// same decal frame as the oil coverage (mask sampled with UV.yx)
	G->U = G->Rotation.GetAxisY(); G->V = G->Rotation.GetAxisZ();
	G->Rand.Initialize(int32(GetTypeHash(Point) ^ uint32(Clock)));
	G->Pixels.SetNumZeroed(MaskSize * MaskSize);
	G->Mask.Reset(UTexture2D::CreateTransient(MaskSize, MaskSize, PF_B8G8R8A8));
	if (!G->Mask.IsValid()) return nullptr;
	G->Mask->SRGB = false; G->Mask->Filter = TF_Bilinear; G->Mask->AddressX = TA_Clamp; G->Mask->AddressY = TA_Clamp; G->Mask->NeverStream = true;
	{
		auto& Bulk = G->Mask->GetPlatformData()->Mips[0].BulkData;
		void* Data = Bulk.Lock(LOCK_READ_WRITE);
		FMemory::Memzero(Data, MaskSize * MaskSize * 4);
		Bulk.Unlock();
		G->Mask->UpdateResource();
	}
	auto MakeDecal = [&](UMaterialInterface* Material, int32 Sort, TStrongObjectPtr<UDecalComponent>& Out, TStrongObjectPtr<UMaterialInstanceDynamic>& OutMID)
	{
		if (!Material) return;
		UDecalComponent* Decal = NewObject<UDecalComponent>(World->GetWorldSettings());
		Decal->ComponentTags.Add(TEXT("ProphecyPeeStain"));
		Decal->SetDecalMaterial(Material);
		Decal->SetFadeScreenSize(.001f);
		Decal->SortOrder = Sort;
		Decal->DecalSize = FVector(12.f, Half, Half);
		Decal->RegisterComponent();
		Out.Reset(Decal);
		if (UMaterialInstanceDynamic* MID = Decal->CreateDynamicMaterialInstance())
		{
			MID->SetTextureParameterValue(TEXT("PeeMask"), G->Mask.Get());
			MID->SetScalarParameterValue(TEXT("PeeAmount"), 1.f);
			OutMID.Reset(MID);
		}
	};
	MakeDecal(Settings.TintMaterial, 0, G->Decal, G->MID);
	MakeDecal(Settings.GlossMaterial, 1, G->Gloss, G->GlossMID);
	G->Place(T);
	G->bPlaced = true;
	OutUV = FVector2f::ZeroVector;
	Groups.Add(G);
	return G.Get();
}

void UProphecyPeeStainSubsystem::AddLanding(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, float VolumeMl, float FoamAmount, const FProphecyPeeStainSettings& S)
{
	using namespace PeeStain;
#if !UE_BUILD_SHIPPING
	const double Begin = FPlatformTime::Seconds();
#endif
	FVector2f UV;
	FPeeStainGroup* G = FindGroup(Receiver, Point, Normal, true, S, UV);
	if (!G) return;
	G->LastWet = Clock; G->Hold = Ticks(S.HoldSeconds); G->Dry = FMath::Max<uint64>(1, Ticks(S.DrySeconds)); G->Amount = 1;
	// Liquid gathers in spots: each spot's radius grows with the volume it received (soak ~ sqrt(volume)).
	int32 Best = INDEX_NONE; float BestD = FLT_MAX;
	for (int32 I = 0; I < G->Spots.Num(); ++I)
	{
		const float D = FVector2f::Distance(G->Spots[I].C, UV);
		if (D < FMath::Max(G->Spots[I].Radius * .8f, 3.5f) && D < BestD) { Best = I; BestD = D; }
	}
	if (Best == INDEX_NONE)
	{
		if (G->Spots.Num() < MaxSpots)
		{
			FPeeSpot& New = G->Spots.AddDefaulted_GetRef(); New.C = New.StampedC = UV; New.Seed = G->Rand.FRandRange(0, 6.28f);
			Best = G->Spots.Num() - 1;
		}
		else for (int32 I = 0; I < G->Spots.Num(); ++I)
		{
			const float D = FVector2f::Distance(G->Spots[I].C, UV);
			if (D < BestD) { Best = I; BestD = D; }
		}
	}
	FPeeSpot& Spot = G->Spots[Best];
	Spot.Volume += VolumeMl;
	Spot.C += (UV - Spot.C) * (VolumeMl / FMath::Max(Spot.Volume, 1e-3f));
	Spot.Radius = FMath::Min(Half * .85f, S.Spread * (3.f + 2.f * FMath::Sqrt(Spot.Volume)));
	if (Spot.Radius > Spot.StampedRadius * 1.06f + .25f || FVector2f::Distance(Spot.C, Spot.StampedC) > 1.2f)
	{
		G->Stamp(Spot.C, Spot.Radius, .55f, .09f, Spot.Seed, 0, 1.f);
		if (Spot.Volume > 4.f)
			G->Stamp(Spot.C, Spot.Radius * .52f * FMath::Min(1.f, FMath::Sqrt(Spot.Volume / 25.f)), .3f, .17f, Spot.Seed + 1.7f, 1, 1.f);
		Spot.StampedRadius = Spot.Radius; Spot.StampedC = Spot.C;
	}
	// The exact impact point: keeps a wet trail when the aim wanders, plus the foam the stream whips up.
	G->Stamp(UV, S.Spread * G->Rand.FRandRange(1.4f, 2.4f), .6f, .12f, G->Rand.FRandRange(0, 6.28f), 0, 1.f);
	if (FoamAmount > 0)
		for (int32 K = 0; K < 2; ++K)
			G->Stamp(UV + FVector2f(G->Rand.FRandRange(-2.6f, 2.6f), G->Rand.FRandRange(-2.6f, 2.6f)), G->Rand.FRandRange(.18f, .55f), .55f, .2f, G->Rand.FRandRange(0, 6.28f), 2, FoamAmount);
#if !UE_BUILD_SHIPPING
	Stats.RasterMs += (FPlatformTime::Seconds() - Begin) * 1000.0; ++Stats.Stamps;
#endif
}

void UProphecyPeeStainSubsystem::AddSpeckle(const FProphecyPeeReceiver& Receiver, const FVector& Point, const FVector& Normal, float RadiusCm, const FProphecyPeeStainSettings& S)
{
	FVector2f UV;
	if (FPeeStainGroup* G = FindGroup(Receiver, Point, Normal, false, S, UV))
	{
		G->Stamp(UV, RadiusCm, .6f, .22f, G->Rand.FRandRange(0, 6.28f), 0, .95f);
		G->LastWet = FMath::Max(G->LastWet, Clock);
	}
}

void UProphecyPeeStainSubsystem::RemoveGroup(int32 Index)
{
	if (Groups.IsValidIndex(Index)) Groups.RemoveAt(Index);
}

bool UProphecyPeeStainSubsystem::IsTickable() const
{
	return Groups.Num() > 0;
}

TStatId UProphecyPeeStainSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UProphecyPeeStainSubsystem, STATGROUP_Tickables);
}

void UProphecyPeeStainSubsystem::Tick(float DeltaTime)
{
	using namespace PeeStain;
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	if (!World || World->IsPaused()) return;
	++Clock;
	for (int32 I = Groups.Num() - 1; I >= 0; --I)
	{
		FPeeStainGroup& G = *Groups[I];
		FTransform T;
		if (!G.Receiver.Transform(World, T)) { RemoveGroup(I); continue; }
		const uint64 Age = Clock - G.LastWet;
		G.Amount = Age <= G.Hold ? 1.f : 1.f - float(Age - G.Hold) / float(G.Dry);
		if (G.Amount <= 0) { RemoveGroup(I); continue; }
		if (FMath::Abs(G.Amount - G.Applied) > .002f)
		{
			for (UMaterialInstanceDynamic* M : { G.MID.Get(), G.GlossMID.Get() }) if (M) M->SetScalarParameterValue(TEXT("PeeAmount"), G.Amount);
			G.Applied = G.Amount;
		}
		if (G.bFoam && Clock % 5 == 0)
		{
			// Foam bubbles pop: about 2 s to disappear once the stream moves away.
			uint8 Highest = 0;
			for (int32 Y = G.Foam.Min.Y; Y < G.Foam.Max.Y; ++Y)
				for (int32 X = G.Foam.Min.X; X < G.Foam.Max.X; ++X)
				{
					uint8& B = G.Pixels[Y * MaskSize + X].B;
					B = uint8((uint32(B) * 205u) >> 8);
					if (B < 4) B = 0;
					Highest = FMath::Max(Highest, B);
				}
			G.Touch(G.Foam, false);
			if (!Highest) G.bFoam = false;
		}
		if (G.bDirty && G.Mask.IsValid() && FApp::CanEverRender() && (Clock % 3 == 0 || !G.bUploaded))
		{
			const FIntRect R = G.Dirty;
			const int32 W = R.Width(), H = R.Height();
			if (W > 0 && H > 0)
			{
				uint8* Data = new uint8[W * H * 4];
				for (int32 Y = 0; Y < H; ++Y)
					FMemory::Memcpy(Data + Y * W * 4, G.Pixels.GetData() + (R.Min.Y + Y) * MaskSize + R.Min.X, W * 4);
				FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(R.Min.X, R.Min.Y, 0, 0, W, H);
				G.Mask->UpdateTextureRegions(0, 1, Region, W * 4, 4, Data, [](uint8* D, const FUpdateTextureRegion2D* Rg) { delete[] D; delete Rg; });
#if !UE_BUILD_SHIPPING
				++Stats.Uploads; Stats.UploadKB += W * H * 4 / 1024.0;
#endif
			}
			G.bDirty = false; G.bUploaded = true;
		}
		if (G.Receiver.bMoving) G.Place(T);
	}
#if !UE_BUILD_SHIPPING
	Stats.Groups = Groups.Num(); Stats.Spots = 0;
	for (const auto& G : Groups) Stats.Spots += G->Spots.Num();
#endif
}

void UProphecyPeeStainSubsystem::Attach(AActor* Actor)
{
	if (!Actor || !Actor->IsA<AProphecyAgent>() || CVarPeeAutoAttach.GetValueOnGameThread() == 0) return;
	if (Actor->FindComponentByClass<UProphecyPeeComponent>()) return;
	UProphecyPeeComponent* C = NewObject<UProphecyPeeComponent>(Actor, MakeUniqueObjectName(Actor, UProphecyPeeComponent::StaticClass(), TEXT("ProphecyPee")));
	Actor->AddInstanceComponent(C);
	C->RegisterComponent();
}

void UProphecyPeeStainSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	for (TActorIterator<AProphecyAgent> It(&World); It; ++It) Attach(*It);
	SpawnHandle = World.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateUObject(this, &UProphecyPeeStainSubsystem::Attach));
#if !UE_BUILD_SHIPPING
	FString Scene;
	if (FParse::Value(FCommandLine::Get(), TEXT("PeeTest="), Scene))
	{
		FActorSpawnParameters P;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (AProphecyPeeTestDirector* D = World.SpawnActor<AProphecyPeeTestDirector>(P)) D->Scene = Scene;
	}
#endif
}

void UProphecyPeeStainSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld()) if (SpawnHandle.IsValid()) World->RemoveOnActorSpawnedHandler(SpawnHandle);
	Groups.Empty();
	Super::Deinitialize();
}
