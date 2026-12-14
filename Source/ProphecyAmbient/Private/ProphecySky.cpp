#include "ProphecySky.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/PostProcessVolume.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "HAL/IConsoleManager.h"
#include "ShaderCompiler.h"
#include "Components/PostProcessComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "Editor.h"
#include "LevelEditorViewport.h"
#endif
#include "UObject/UnrealType.h"

namespace ProphecySkyImpl
{
	// Properties are set by name through reflection: robust to engine versions that move a member between public /
	// protected or rename a setter, and the survey can print exactly what changed.
	bool Set(UObject* O, const TCHAR* Name, const FString& Value, TArray<FString>& Missing)
	{
		FProperty* P = O ? O->GetClass()->FindPropertyByName(FName(Name)) : nullptr;
		if (!P) { if (O) Missing.Add(FString::Printf(TEXT("%s.%s"), *O->GetClass()->GetName(), Name)); return false; }
		return P->ImportText_Direct(*Value, P->ContainerPtrToValuePtr<void>(O), O, PPF_None) != nullptr;
	}
	FString Fl(float V) { return FString::SanitizeFloat(V); }
	FString Bo(bool B) { return B ? TEXT("True") : TEXT("False"); }
	FString Co(const FColor& C) { return FString::Printf(TEXT("(B=%d,G=%d,R=%d,A=%d)"), C.B, C.G, C.R, C.A); }

	FString Dump(UObject* O, UClass* From)
	{
		if (!O) return TEXT("none");
		FString S;
		for (TFieldIterator<FProperty> It(O->GetClass()); It; ++It)
		{
			FProperty* P = *It;
			UClass* Owner = P->GetOwnerClass();
			if (!Owner || (From && !Owner->IsChildOf(From))) continue;
			if (!P->HasAnyPropertyFlags(CPF_Edit) || P->HasAnyPropertyFlags(CPF_Deprecated | CPF_Transient)) continue;
			FString V;
			P->ExportTextItem_Direct(V, P->ContainerPtrToValuePtr<void>(O), nullptr, O, PPF_None);
			if (V.Len() > 90) V = V.Left(90) + TEXT("...");
			S += FString::Printf(TEXT("%s=%s; "), *P->GetName(), *V);
		}
		return S;
	}

	template <class TComp, class TActor> TComp* FindOrSpawn(UWorld* W, bool bSpawn, TFunctionRef<bool(TComp*)> Pick)
	{
		TComp* Best = nullptr;
		for (TObjectIterator<TComp> It; It; ++It)
		{
			if (It->GetWorld() != W || It->IsTemplate() || !It->IsRegistered()) continue;
			if (!Best || Pick(*It)) Best = *It;
		}
		if (!Best && bSpawn)
		{
			FActorSpawnParameters P;
			P.ObjectFlags |= RF_Transient;
			if (TActor* A = W->SpawnActor<TActor>(P)) Best = A->template FindComponentByClass<TComp>();
		}
		return Best;
	}

	void CVar(const TCHAR* Name, const FString& V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(*V, ECVF_SetByGameSetting);
	}
}

AProphecySky::AProphecySky()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	CloudMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Prophecy/Ambient/Sky/MI_ProphecyClouds_RDR.MI_ProphecyClouds_RDR")));
	CloudRayMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Prophecy/Ambient/Sky/M_ProphecyCloudRays.M_ProphecyCloudRays")));
	CloudRaysPP = CreateDefaultSubobject<UPostProcessComponent>(TEXT("CloudRays"));
	CloudRaysPP->SetupAttachment(RootComponent);
	CloudRaysPP->bUnbound = true;
	CloudRaysPP->Priority = 10.f;
}

void AProphecySky::BeginPlay()
{
	Super::BeginPlay();
	if (bApplyOnBeginPlay) Apply();
}

#if WITH_EDITOR
void AProphecySky::PostEditChangeProperty(FPropertyChangedEvent& E)
{
	Super::PostEditChangeProperty(E);
	if (GetWorld() && !GetWorld()->IsGameWorld()) Apply();
}
#endif

void AProphecySky::Apply()
{
	using namespace ProphecySkyImpl;
	UWorld* W = GetWorld();
	if (!W) return;
	TArray<FString> Missing;

	// ---- sun: the light the atmosphere and clouds use
	UDirectionalLightComponent* Sun = FindOrSpawn<UDirectionalLightComponent, ADirectionalLight>(W, true,
		[](UDirectionalLightComponent* C) { return C->IsUsedAsAtmosphereSunLight(); });
	SunLight = Sun;
	if (Sun)
	{
		Set(Sun, TEXT("bAtmosphereSunLight"), Bo(true), Missing);
		Set(Sun, TEXT("bCastCloudShadows"), Bo(true), Missing);
		Set(Sun, TEXT("CloudShadowStrength"), Fl(CloudShadowStrength), Missing);
		Set(Sun, TEXT("CloudShadowOnAtmosphereStrength"), Fl(CloudShadowOnAtmosphere), Missing);
		Set(Sun, TEXT("CloudShadowOnSurfaceStrength"), Fl(CloudShadowOnSurface), Missing);
		Set(Sun, TEXT("CloudShadowExtent"), Fl(CloudShadowExtentKm), Missing);
		Set(Sun, TEXT("CloudShadowMapResolutionScale"), Fl(CloudShadowResolutionScale), Missing);
		Set(Sun, TEXT("CloudShadowRaySampleCountScale"), Fl(CloudShadowRayScale), Missing);
		Set(Sun, TEXT("bCastShadowsOnClouds"), Bo(true), Missing);
		Set(Sun, TEXT("bCastShadowsOnAtmosphere"), Bo(true), Missing);
		Set(Sun, TEXT("bPerPixelAtmosphereTransmittance"), Bo(true), Missing);
		Set(Sun, TEXT("bEnableLightShaftBloom"), Bo(bLightShaftBloom), Missing);
		Set(Sun, TEXT("BloomScale"), Fl(ShaftBloomScale), Missing);
		Set(Sun, TEXT("BloomThreshold"), Fl(ShaftBloomThreshold), Missing);
		Set(Sun, TEXT("BloomMaxBrightness"), Fl(ShaftBloomMaxBrightness), Missing);
		Set(Sun, TEXT("BloomTint"), Co(ShaftBloomTint), Missing);
		Set(Sun, TEXT("bEnableLightShaftOcclusion"), Bo(bLightShaftBloom), Missing);
		Set(Sun, TEXT("OcclusionMaskDarkness"), Fl(ShaftOcclusionDarkness), Missing);
		Set(Sun, TEXT("VolumetricScatteringIntensity"), Fl(SunVolumetricScattering), Missing);
		Set(Sun, TEXT("bCastVolumetricShadow"), Bo(true), Missing);
		Sun->MarkRenderStateDirty();
	}

	// ---- atmosphere: a little more aerosol haze, reaching higher (RDR2's deep blue zenith over a hazy horizon)
	if (USkyAtmosphereComponent* Atm = FindOrSpawn<USkyAtmosphereComponent, ASkyAtmosphere>(W, true, [](USkyAtmosphereComponent*) { return false; }))
	{
		Set(Atm, TEXT("MieScatteringScale"), Fl(MieScatteringScale), Missing);
		Set(Atm, TEXT("MieAnisotropy"), Fl(MieAnisotropy), Missing);
		Set(Atm, TEXT("MieExponentialDistribution"), Fl(MieExponentialDistribution), Missing);
		if (!Set(Atm, TEXT("AerialPespectiveViewDistanceScale"), Fl(AerialPerspectiveScale), Missing))
			Set(Atm, TEXT("AerialPerspectiveViewDistanceScale"), Fl(AerialPerspectiveScale), Missing);
		Atm->MarkRenderStateDirty();
	}

	// ---- clouds
	if (UVolumetricCloudComponent* Cl = FindOrSpawn<UVolumetricCloudComponent, AVolumetricCloud>(W, true, [](UVolumetricCloudComponent*) { return false; }))
	{
		Set(Cl, TEXT("LayerBottomAltitude"), Fl(CloudBottomKm), Missing);
		Set(Cl, TEXT("LayerHeight"), Fl(CloudHeightKm), Missing);
		Set(Cl, TEXT("ViewSampleCountScale"), Fl(CloudViewSampleScale), Missing);
		Set(Cl, TEXT("ReflectionViewSampleCountScaleValue"), Fl(CloudReflectionSampleScale), Missing);
		Set(Cl, TEXT("ShadowViewSampleCountScale"), Fl(CloudShadowSampleScale), Missing);
		Set(Cl, TEXT("ShadowReflectionViewSampleCountScaleValue"), Fl(CloudReflectionSampleScale), Missing);
		Set(Cl, TEXT("GroundAlbedo"), Co(CloudGroundAlbedo), Missing);
		Set(Cl, TEXT("bUsePerSampleAtmosphericLightTransmittance"), Bo(true), Missing);
		Set(Cl, TEXT("SkyLightCloudBottomOcclusion"), Fl(0.6f), Missing);
		Set(Cl, TEXT("StopTracingTransmittanceThreshold"), Fl(0.005f), Missing);
		if (UMaterialInterface* M = CloudMaterial.LoadSynchronous())
		{
			CloudMID = UMaterialInstanceDynamic::Create(M, this);
			const TPair<const TCHAR*, float> Params[] = {
				{TEXT("Coverage"), CloudCoverage}, {TEXT("Extinction"), CloudExtinction},
				{TEXT("ShapeKm"), FMath::Max(CloudShapeKm, 0.1f)}, {TEXT("FieldKm"), FMath::Max(CloudFieldKm, 0.5f)},
				{TEXT("DetailKm"), FMath::Max(CloudDetailKm, 0.05f)}, {TEXT("DetailStrength"), CloudDetailStrength},
				{TEXT("Wisp"), CloudWisp}, {TEXT("TopMin"), CloudTopMin}, {TEXT("TopMax"), CloudTopMax},
				{TEXT("BaseVar"), CloudBaseVariation}, {TEXT("BaseSharp"), FMath::Max(CloudBaseSharpness, 0.001f)},
				{TEXT("BaseDensity"), CloudBaseDensity}, {TEXT("Rounding"), CloudRounding}, {TEXT("RoundExp"), CloudRoundExp},
				{TEXT("BottomPinch"), CloudBottomPinch}, {TEXT("BottomRound"), FMath::Max(CloudBottomRound, 0.001f)},
				{TEXT("VertScale"), CloudVerticalScale}, {TEXT("Swirl"), CloudSwirl},
				{TEXT("DriftKmps"), CloudDriftKmps}, {TEXT("EvolveKmps"), CloudEvolveKmps},
				{TEXT("FieldEvolve"), CloudFieldEvolve}, {TEXT("DetailRise"), CloudDetailRise},
				{TEXT("TimeOffset"), CloudTimeOffset}, {TEXT("TimeScale"), bFreezeClouds ? 0.f : CloudTimeScale},
				{TEXT("PhaseG"), CloudPhaseForward}, {TEXT("PhaseG2"), CloudPhaseBack}, {TEXT("PhaseBlend"), CloudPhaseBlend},
				{TEXT("MSContribution"), CloudMultiScatter}, {TEXT("MSOcclusion"), CloudMultiScatterOcclusion},
				{TEXT("MSEccentricity"), CloudMultiScatterEccentricity},
			};
			for (const TPair<const TCHAR*, float>& KV : Params) CloudMID->SetScalarParameterValue(KV.Key, KV.Value);
			CloudMID->SetVectorParameterValue(TEXT("Albedo"), CloudAlbedo);
			PendingCloud = Cl;
			AssignCloudMaterial();
		}
		else Missing.Add(TEXT("CloudMaterial (asset not found)"));
		Cl->MarkRenderStateDirty();
	}

	// ---- height + volumetric fog: the medium the god rays show in
	if (UExponentialHeightFogComponent* Fog = FindOrSpawn<UExponentialHeightFogComponent, AExponentialHeightFog>(W, true, [](UExponentialHeightFogComponent*) { return false; }))
	{
		Set(Fog, TEXT("FogDensity"), Fl(FogDensity), Missing);
		Set(Fog, TEXT("FogHeightFalloff"), Fl(FogHeightFalloff), Missing);
		Set(Fog, TEXT("bEnableVolumetricFog"), Bo(bVolumetricFog || bVolumetricShafts), Missing);
		Set(Fog, TEXT("VolumetricFogScatteringDistribution"), Fl(VolumetricFogScattering), Missing);
		Set(Fog, TEXT("VolumetricFogExtinctionScale"), Fl(VolumetricFogExtinction), Missing);
		Set(Fog, TEXT("VolumetricFogDistance"), Fl(bVolumetricShafts ? FMath::Max(VolumetricFogDistance, ShaftRangeKm * 100000.f) : VolumetricFogDistance), Missing);
		// the shaft haze: the fog's second layer; its density halves every ShaftHazeHeightKm (falloff is per 1000 cm, base 2)
		Set(Fog, TEXT("SecondFogData"), FString::Printf(TEXT("(FogDensity=%s,FogHeightFalloff=%s,FogHeightOffset=0.0)"),
			*Fl(bVolumetricShafts ? FMath::Max(ShaftHaze, 0.f) : 0.f), *Fl(0.01f / FMath::Max(ShaftHazeHeightKm, 0.1f))), Missing);
		Set(Fog, TEXT("VolumetricFogStartDistance"), Fl(0.f), Missing);
		Set(Fog, TEXT("VolumetricFogAlbedo"), Co(FColor(235, 238, 240)), Missing);
		Fog->MarkRenderStateDirty();
	}

	// ---- sky light: captured once (static sun), with cloud occlusion of the ambient
	if (USkyLightComponent* SL = FindOrSpawn<USkyLightComponent, ASkyLight>(W, true, [](USkyLightComponent*) { return false; }))
	{
		Set(SL, TEXT("bRealTimeCapture"), Bo(!bStaticSkyLightCapture), Missing);	// static: captured once below; otherwise every frame
		Set(SL, TEXT("bCloudAmbientOcclusion"), Bo(bSkyLightCloudOcclusion), Missing);
		Set(SL, TEXT("CloudAmbientOcclusionStrength"), Fl(SkyLightCloudOcclusionStrength), Missing);
		Set(SL, TEXT("CloudAmbientOcclusionExtent"), Fl(CloudOcclusionExtentKm), Missing);
		Set(SL, TEXT("CloudAmbientOcclusionMapResolutionScale"), Fl(CloudOcclusionResolutionScale), Missing);
		Set(SL, TEXT("VolumetricScatteringIntensity"), Fl(bVolumetricShafts ? FMath::Max(ShaftSkyLight, 0.f) : 1.f), Missing);
		SL->MarkRenderStateDirty();
		CaptureFramesLeft = PendingCloud.IsValid() ? 0 : 45;		// once clouds / fog histories have converged (after the clouds exist)
	}

	// ---- cloud rays
	SetupCloudRays();
	if (bCloudRays && !RaysMID) Missing.Add(TEXT("CloudRayMaterial (asset not found)"));

	// ---- exposure lock, on our own unbound post-process component (priority 10: above the level's volume)
	if (CloudRaysPP)
	{
		FPostProcessSettings& PS = CloudRaysPP->Settings;
		PS.bOverride_AutoExposureMinBrightness = PS.bOverride_AutoExposureMaxBrightness = bLockExposure;
		PS.AutoExposureMinBrightness = PS.AutoExposureMaxBrightness = LockedExposureEV100;	// EV100 (extended luminance range)
	}

	// ---- volumetric fog: ours to decide (Medium scalability turns it off, the god rays need it)
	CVar(TEXT("r.VolumetricFog"), (bVolumetricFog || bVolumetricShafts) ? TEXT("1") : TEXT("0"));
	if (bVolumetricShafts) CVar(TEXT("r.VolumetricFog.GridSizeZ"), FString::FromInt(FMath::Clamp(ShaftSlices, 32, 256)));

	// ---- old sky domes (a sky sphere would hide the atmosphere and clouds)
	if (bHideSkyDomes)
	{
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
		{
			if (It->GetWorld() != W || !It->GetStaticMesh()) continue;
			const FString N = It->GetStaticMesh()->GetName();
			if (N.Contains(TEXT("SkySphere")) || N.Contains(TEXT("SkyDome"))) { It->SetVisibility(false); It->SetHiddenInGame(true); }
		}
	}

	// ---- cloud ray sample budget: full samples from this trace length on (fixes grain and still-camera flicker)
	CVar(TEXT("r.VolumetricCloud.DistanceToSampleMaxCount"), FString::SanitizeFloat(FMath::Clamp(CloudFullSampleDistanceKm, 0.5f, 15.f)));

	// ---- cost for a static sun
	if (bApplyCostSettings)
	{
		CVar(TEXT("r.VolumetricCloud.StepSizeOnZeroConservativeDensity"), TEXT("4"));
		CVar(TEXT("r.VolumetricCloud.ReflectionRaySampleMaxCount"), TEXT("40"));
		CVar(TEXT("r.VolumetricCloud.ShadowMap.MaxResolution"), TEXT("1024"));
		CVar(TEXT("r.VolumetricCloud.SkyAO.MaxResolution"), TEXT("512"));
		CVar(TEXT("r.VolumetricFog.GridPixelSize"), TEXT("12"));
		if (!bVolumetricShafts) CVar(TEXT("r.VolumetricFog.GridSizeZ"), TEXT("64"));
		CVar(TEXT("r.VolumetricFog.HistoryWeight"), TEXT("0.92"));
	}
	if (Missing.Num()) UE_LOG(LogTemp, Warning, TEXT("ProphecySky: properties not found: %s"), *FString::Join(Missing, TEXT(", ")));
}

UMaterialInstanceDynamic* AProphecySky::GetCloudMID() const { return CloudMID.Get(); }

void AProphecySky::SetCloudParameter(FName Name, float Value)
{
	if (CloudMID) CloudMID->SetScalarParameterValue(Name, Value);
}

void AProphecySky::AssignCloudMaterial()
{
	UVolumetricCloudComponent* Cl = PendingCloud.Get();
	if (!Cl || !CloudMID) { PendingCloud.Reset(); return; }
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling()) return;		// retried in Tick
	Cl->SetMaterial(CloudMID);
	Cl->MarkRenderStateDirty();
	PendingCloud.Reset();
	CaptureFramesLeft = 45;
}

void AProphecySky::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (PendingCloud.IsValid()) AssignCloudMaterial();
	UpdateCloudRays();
	bool bCapture = false;
	if (CaptureFramesLeft > 0 && --CaptureFramesLeft == 0) bCapture = true;
	if (SkyLightRecaptureSeconds > 0.f && (RecaptureT += DeltaSeconds) >= SkyLightRecaptureSeconds) { RecaptureT = 0.f; bCapture = true; }
	if (bCapture)
	{
		for (TObjectIterator<USkyLightComponent> It; It; ++It)
			if (It->GetWorld() == GetWorld() && !It->IsTemplate() && !It->bRealTimeCapture) It->RecaptureSky();
	}
}

void AProphecySky::SetupCloudRays()
{
	if (!SunLight.IsValid() && GetWorld())
	{
		for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
		{
			if (It->GetWorld() != GetWorld() || It->IsTemplate()) continue;
			if (!SunLight.IsValid() || It->IsUsedAsAtmosphereSunLight()) SunLight = *It;
		}
	}
	// a post-process material on our own unbound post-process component
	if (CloudRaysPP)
	{
		CloudRaysPP->Settings.WeightedBlendables.Array.Reset();
		RaysMID = nullptr;
		UMaterialInterface* RM = bCloudRays ? CloudRayMaterial.LoadSynchronous() : nullptr;
		if (RM)
		{
			RaysMID = UMaterialInstanceDynamic::Create(RM, this);
			RaysMID->SetFlags(RF_Transient);		// rebuilt on load; never saved into the level
			RaysMID->SetScalarParameterValue(TEXT("Intensity"), CloudRayIntensity);
			RaysMID->SetScalarParameterValue(TEXT("Length"), CloudRayLength);
			RaysMID->SetScalarParameterValue(TEXT("Decay"), CloudRayDecay);
			RaysMID->SetScalarParameterValue(TEXT("Threshold"), CloudRayThreshold);
			RaysMID->SetScalarParameterValue(TEXT("Radius"), CloudRayRadius);
			RaysMID->SetScalarParameterValue(TEXT("Samples"), CloudRaySamples);
			RaysMID->SetScalarParameterValue(TEXT("Cap"), CloudRayCap);
			RaysMID->SetVectorParameterValue(TEXT("Tint"), CloudRayTint);
			RaysMID->SetScalarParameterValue(TEXT("Facing"), 0.f);
			CloudRaysPP->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, RaysMID));
		}
	}

}

void AProphecySky::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	if (GetWorld() && !GetWorld()->IsGameWorld()) SetupCloudRays();
}

// The rays material needs the sun's position on screen: project the sun direction with the player's camera.
void AProphecySky::UpdateCloudRays()
{
	if (!RaysMID) return;
	float Facing = 0.f;
	FVector2D SunUV(0.5, -1.0);
	const UDirectionalLightComponent* L = SunLight.Get();
	// the camera: the player's in game / Play-in-Editor, otherwise the editor's perspective viewport on this world
	bool bView = false;
	FRotator CamRot = FRotator::ZeroRotator;
	float Fov = 90.f;
	FIntPoint Size(16, 9);
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const APlayerCameraManager* PCM = PC ? PC->PlayerCameraManager.Get() : nullptr;
	if (PCM && GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport && GEngine->GameViewport->GetWorld() == GetWorld())
	{
		CamRot = PCM->GetCameraRotation();
		Fov = PCM->GetFOVAngle();
		Size = GEngine->GameViewport->Viewport->GetSizeXY();
		bView = true;
	}
#if WITH_EDITOR
	if (!bView && GEditor)
	{
		FLevelEditorViewportClient* Best = nullptr;
		for (FLevelEditorViewportClient* VC : GEditor->GetLevelViewportClients())
		{
			if (!VC || !VC->Viewport || !VC->IsPerspective() || VC->GetWorld() != GetWorld()) continue;
			if (!Best || VC->Viewport == GEditor->GetActiveViewport()) Best = VC;
		}
		if (Best)
		{
			CamRot = Best->GetViewRotation();
			Fov = Best->ViewFOV;
			Size = Best->Viewport->GetSizeXY();
			bView = true;
		}
	}
#endif
	if (L && bView)
	{
		const float Aspect = Size.Y > 0 ? float(Size.X) / float(Size.Y) : 16.f / 9.f;
		const FVector ToSun = -L->GetForwardVector();
		const FVector Local = CamRot.UnrotateVector(ToSun);		// X forward, Y right, Z up
		const float TanH = FMath::Tan(FMath::DegreesToRadians(Fov * 0.5f));
		if (Local.X > 0.05 && TanH > 0.f)
		{
			SunUV.X = 0.5 + 0.5 * (Local.Y / Local.X) / TanH;
			SunUV.Y = 0.5 - 0.5 * (Local.Z / Local.X) / (TanH / Aspect);
			Facing = FMath::Clamp((float(Local.X) - 0.2f) / 0.6f, 0.f, 1.f);
		}
	}
	RaysMID->SetVectorParameterValue(TEXT("SunUV"), FLinearColor(float(SunUV.X), float(SunUV.Y), 0.f, 0.f));
	RaysMID->SetScalarParameterValue(TEXT("Facing"), Facing);
}

FString AProphecySky::Describe(UWorld* W)
{
	using namespace ProphecySkyImpl;
	FString S;
	auto Each = [&](UClass* Cls, UClass* From)
	{
		for (TObjectIterator<UActorComponent> It; It; ++It)
		{
			if (It->GetWorld() != W || It->IsTemplate() || !It->IsA(Cls)) continue;
			S += FString::Printf(TEXT("\n[%s %s] %s"), *Cls->GetName(), *GetNameSafe(It->GetOwner()), *Dump(*It, From));
			if (const USceneComponent* SC = Cast<USceneComponent>(*It)) S += FString::Printf(TEXT(" rot=%s"), *SC->GetComponentRotation().ToCompactString());
		}
	};
	Each(UDirectionalLightComponent::StaticClass(), ULightComponentBase::StaticClass());
	Each(USkyAtmosphereComponent::StaticClass(), USkyAtmosphereComponent::StaticClass());
	Each(UVolumetricCloudComponent::StaticClass(), UVolumetricCloudComponent::StaticClass());
	Each(UExponentialHeightFogComponent::StaticClass(), UExponentialHeightFogComponent::StaticClass());
	Each(USkyLightComponent::StaticClass(), ULightComponentBase::StaticClass());
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		if (It->GetWorld() != W || !It->GetStaticMesh()) continue;
		const FString N = It->GetStaticMesh()->GetName();
		if (N.Contains(TEXT("Sky"))) S += FString::Printf(TEXT("\n[SkyMesh %s] %s visible=%d mat=%s"), *GetNameSafe(It->GetOwner()), *N, It->IsVisible() ? 1 : 0, *GetNameSafe(It->GetMaterial(0)));
	}
	for (TActorIterator<APostProcessVolume> It(W); It; ++It)
	{
		FString O;
		const FPostProcessSettings& PS = It->Settings;
		for (TFieldIterator<FProperty> P(FPostProcessSettings::StaticStruct()); P; ++P)
		{
			const FString N = P->GetName();
			if (!N.StartsWith(TEXT("bOverride_"))) continue;
			const FBoolProperty* BP = CastField<FBoolProperty>(*P);
			if (!BP || !BP->GetPropertyValue_InContainer(&PS)) continue;
			if (FProperty* V = FPostProcessSettings::StaticStruct()->FindPropertyByName(FName(*N.RightChop(10))))
			{
				FString Val; V->ExportTextItem_Direct(Val, V->ContainerPtrToValuePtr<void>(&PS), nullptr, nullptr, PPF_None);
				O += FString::Printf(TEXT("%s=%s; "), *V->GetName(), *Val.Left(60));
			}
		}
		S += FString::Printf(TEXT("\n[PostProcessVolume %s unbound=%d] %s"), *It->GetName(), It->bUnbound ? 1 : 0, *O);
	}
	return S;
}
