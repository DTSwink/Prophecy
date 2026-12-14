#pragma once

#include "CoreMinimal.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/HeterogeneousVolumeComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"

// Native volume integration. The renderer samples a three-dimensional density
// material inside these bounds, with its normal lighting and shadow integration.
// SceneTime is driven by the lab so pause/replay also pause the smoke advection.
struct FSceneVolume
{
 AActor* Actor = nullptr;
 UHeterogeneousVolumeComponent* Volume = nullptr;
 UMaterialInstanceDynamic* MID = nullptr;
 AExponentialHeightFog* AtmosphereActor = nullptr;
 UExponentialHeightFogComponent* Atmosphere = nullptr;
 bool bSmokeVisible = false;

 void Build(UWorld* World, UMaterialInterface* Material)
 {
  if (!World || Volume) return;
  if (Material)
  {
   Actor = World->SpawnActor<AActor>();
   Actor->SetActorLabel(TEXT("Floor smoke - native heterogeneous volume"));
   Volume = NewObject<UHeterogeneousVolumeComponent>(Actor, TEXT("FloorSmokeVolume"));
   Actor->AddInstanceComponent(Volume);
   Actor->SetRootComponent(Volume);
   Volume->SetMobility(EComponentMobility::Movable);
   Volume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
   Volume->bPivotAtCentroid = true;
   Volume->VolumeResolution = FIntVector(96,192,64);
   Volume->StepFactor = 1.f;
   Volume->ShadowStepFactor = 2.f;
   Volume->LightingDownsampleFactor = 2.f;
   Volume->SetCastShadow(true);
   MID = UMaterialInstanceDynamic::Create(Material, Volume);
   // Virtual call through the exported base API also works with this component's
   // MinimalAPI class in installed (precompiled) engine distributions.
   static_cast<UMeshComponent*>(Volume)->SetMaterial(0, MID);
   Volume->RegisterComponent();
   Volume->SetComponentTickEnabled(false); // No SVT animation/streaming to advance.
   ApplyFloor(0.f,FVector(0,140,20),FVector(260,260,18),.6f);
  }

  AtmosphereActor = World->SpawnActor<AExponentialHeightFog>(FVector(0,0,100),FRotator::ZeroRotator);
  AtmosphereActor->SetActorLabel(TEXT("Rain atmosphere - volumetric height fog"));
  Atmosphere = AtmosphereActor->GetComponent();
  Atmosphere->SetMobility(EComponentMobility::Movable);
  Atmosphere->SetFogHeightFalloff(.035f);
  Atmosphere->SetFogInscatteringColor(FLinearColor(.045f,.052f,.066f));
  Atmosphere->SetFogMaxOpacity(.6f);
  Atmosphere->SetStartDistance(80.f);
  Atmosphere->SetVolumetricFogScatteringDistribution(.25f);
  Atmosphere->SetVolumetricFogAlbedo(FColor(205,215,230));
  Atmosphere->SetVolumetricFogEmissive(FLinearColor::Black);
  Atmosphere->SetVolumetricFogExtinctionScale(1.f);
  Atmosphere->SetVolumetricFogDistance(5000.f);
  Atmosphere->SetVolumetricFogStartDistance(80.f);
  Atmosphere->SetVolumetricFogNearFadeInDistance(160.f);
  ApplyAtmosphere(.25f);
 }

 // Sampling quality of the floor smoke: voxel grid (the march step follows the smallest voxel along
 // the ray) and the lighting cache's downsample factor. Only touched when the values change.
 void SetQuality(FIntVector Resolution, float LightingDownsample)
 {
  if (!Volume) return;
  Resolution = FIntVector(FMath::Clamp(Resolution.X,4,512),FMath::Clamp(Resolution.Y,4,512),FMath::Clamp(Resolution.Z,2,512));
  if (Volume->VolumeResolution != Resolution) Volume->SetVolumeResolution(Resolution);
  if (!FMath::IsNearlyEqual(Volume->LightingDownsampleFactor, LightingDownsample)) { Volume->LightingDownsampleFactor = LightingDownsample; Volume->MarkRenderStateDirty(); }
 }

 // Cold smoke lying on the water around the body. Extent.Z is the half height.
 void ApplyFloor(float Amount, FVector Center, FVector Extent, float Softness, float Glow = 0.f, float Scale = 160.f, float Sharp = 3.f, float Fade = .47f)
 {
  bSmokeVisible = MID && Volume && Amount > .0001f;
  if (!Volume || !MID) return;
  Volume->SetVisibility(bSmokeVisible);
  if (!bSmokeVisible) return;
  Volume->SetWorldLocation(Center);
  Volume->SetWorldScale3D(FVector(2*Extent.X/96.f,2*Extent.Y/192.f,2*Extent.Z/64.f));
  MID->SetVectorParameterValue(TEXT("VolumeCenter"),FLinearColor(Center.X,Center.Y,Center.Z,0));
  MID->SetVectorParameterValue(TEXT("VolumeExtent"),FLinearColor(Extent.X,Extent.Y,Extent.Z,0));
  MID->SetScalarParameterValue(TEXT("SmokeDensity"),.03f*FMath::Max(0.f,Amount));
  MID->SetScalarParameterValue(TEXT("SmokeGlow"),FMath::Max(0.f,Glow));
  MID->SetScalarParameterValue(TEXT("SmokeScale"),FMath::Clamp(Scale,10.f,2000.f));
  MID->SetScalarParameterValue(TEXT("SmokeSharp"),FMath::Clamp(Sharp,.5f,16.f));
  MID->SetScalarParameterValue(TEXT("SmokeSoftness"),FMath::Clamp(Softness,0.f,1.f));
  MID->SetScalarParameterValue(TEXT("SmokeFade"),FMath::Clamp(Fade,0.f,1.f));
 }

 void Apply(float Amount, float Height, float Spread, float Softness)
 {
  bSmokeVisible = MID && Volume && Amount > .0001f;
  if (!Volume || !MID) return;
  Volume->SetVisibility(bSmokeVisible);
  const float Width = FMath::Clamp(Spread,.2f,4.f);
  const FVector Center(850.f,140.f,FMath::Clamp(Height,80.f,1500.f));
  const FVector Extent(650.f*FMath::Sqrt(Width),1350.f*Width,350.f*FMath::Pow(Width,.2f));
  Volume->SetWorldLocation(Center);
  Volume->SetWorldScale3D(FVector(2*Extent.X/96.f,2*Extent.Y/192.f,2*Extent.Z/64.f));
  MID->SetVectorParameterValue(TEXT("VolumeCenter"),FLinearColor(Center.X,Center.Y,Center.Z,0));
  MID->SetVectorParameterValue(TEXT("VolumeExtent"),FLinearColor(Extent.X,Extent.Y,Extent.Z,0));
  // Extinction is in inverse centimetres: changing the real depth changes the
  // integrated optical thickness rather than merely changing a surface opacity.
  MID->SetScalarParameterValue(TEXT("SmokeDensity"),.0024f*FMath::Clamp(Amount,0.f,1.f));
  MID->SetScalarParameterValue(TEXT("SmokeSoftness"),FMath::Clamp(Softness,0.f,1.f));
 }

 // Beam > 0 selects the show-light haze: a thin, near-uniform medium that only
 // scatters local lights, so the void stays black outside the cone. Beam == 0
 // restores the original rain atmosphere driven by Amount.
 void ApplyAtmosphere(float Amount, float Beam = 0.f, float Anisotropy = .2f)
 {
  if (!Atmosphere) return;
  const bool bBeam = Beam > 1.e-6f;
  Atmosphere->SetFogHeightFalloff(bBeam ? .001f : .035f);
  Atmosphere->SetFogInscatteringColor(bBeam ? FLinearColor::Black : FLinearColor(.045f,.052f,.066f));
  // Zero would unregister the fog entirely; a trace keeps the analytic far fog invisible.
  Atmosphere->SetFogMaxOpacity(bBeam ? .02f : .6f);
  Atmosphere->SetStartDistance(bBeam ? 0.f : 80.f);
  Atmosphere->SetVolumetricFogScatteringDistribution(bBeam ? FMath::Clamp(Anisotropy,-.9f,.9f) : .25f);
  Atmosphere->SetVolumetricFogAlbedo(bBeam ? FColor(255,255,255) : FColor(205,215,230));
  Atmosphere->SetVolumetricFogDistance(bBeam ? 1800.f : 5000.f);
  Atmosphere->SetVolumetricFogStartDistance(bBeam ? 0.f : 80.f);
  Atmosphere->SetVolumetricFogNearFadeInDistance(bBeam ? 0.f : 160.f);
  if (bBeam)
  {
   Atmosphere->SetVisibility(true);
   Atmosphere->SetVolumetricFog(true);
   Atmosphere->SetFogDensity(FMath::Clamp(Beam,0.f,1.f));
   return;
  }
  const float Strength = FMath::Clamp(Amount,0.f,1.f);
  Atmosphere->SetVisibility(Strength>.0001f);
  Atmosphere->SetVolumetricFog(Strength>.0001f);
  Atmosphere->SetFogDensity(.25f*Strength);
 }

 void Tick(float Clock)
 {
  if (IsVisible()) MID->SetScalarParameterValue(TEXT("SceneTime"),Clock);
 }

 bool IsVisible() const { return bSmokeVisible; }
};
