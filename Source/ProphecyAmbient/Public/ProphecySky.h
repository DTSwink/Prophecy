#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProphecySky.generated.h"

class UMaterialInterface;

/**
 * Prophecy sky: one actor that tunes the level's sun, sky atmosphere, volumetric clouds, height / volumetric fog and
 * sky light into a coherent "RDR2-like" look (big sunlit cumulus with dark flat bases, hazy aerial perspective, crepuscular
 * rays from cloud gaps, god rays through the canopy, a soft bloom of the sun through leaves), for a static sun at low cost.
 * It uses the level's existing components when present and creates the missing ones. Docs/Sky.md.
 *
 * Cost levers for a static sun (all on by default): the atmosphere LUTs only rebuild on change, the sky light is captured
 * once instead of every frame, the cloud material reports a conservative density so empty sky is skipped in large steps,
 * clouds trace at quarter resolution with temporal reconstruction, the cloud shadow map and cloud sky-light occlusion only
 * cover the area in view, the volumetric fog grid is coarser with a long history.
 */
UCLASS(meta = (DisplayName = "Prophecy Sky"))
class PROPHECYAMBIENT_API AProphecySky : public AActor
{
	GENERATED_BODY()

public:
	AProphecySky();

	/** Apply on BeginPlay (and in the editor when a property changes). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky") bool bApplyOnBeginPlay = true;

	// ---- clouds
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") TSoftObjectPtr<UMaterialInterface> CloudMaterial;
	/** Cloud layer: flat bases at this altitude (km), the tallest tops at Bottom + Height. Fair-weather cumulus: bases
	 *  0.4-2 km, about 1 km wide, wider than tall (Met Office, UCAR). Was 1.4 + 4.6 km until 2026-12-08: too high and tall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") float CloudBottomKm = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") float CloudHeightKm = 2.2f;
	/** Fraction of the sky covered (material parameter). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") float CloudCoverage = 0.38f;
	/** Cloud extinction at full density (1/m, material parameter). Higher = darker, more solid bases. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") float CloudExtinction = 0.045f;
	/** Primary-ray sample budget (1 = engine default). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudViewSampleScale = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudShadowSampleScale = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudReflectionSampleScale = 0.25f;
	/** Trace length (km) from which a cloud ray gets its full sample budget (r.VolumetricCloud.DistanceToSampleMaxCount).
	 *  The engine default (15 km) starves short traces: camera in or near the layer, thin edges beside the sun. That shows
	 *  as grain and flicker on a still camera. 3 km removed both on the 2026-12-08 test view (flicker 5x, grain 3x lower)
	 *  for +0.3-0.5 ms; with CloudViewSampleScale 1.0 it costs +0.1-0.2 ms and keeps most of the gain. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost", meta = (ClampMin = "0.5", ClampMax = "15")) float CloudFullSampleDistanceKm = 3.f;

	// ---- cloud shape (material parameters of M_ProphecyClouds; Docs/Sky.md "Knobs")
	/** Size of the base noise tile (km). Smaller = smaller, more numerous clouds. The main "cloud size" knob. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (ClampMin = "0.1", UIMin = "0.5", UIMax = "15")) float CloudShapeKm = 2.f;
	/** Size of the weather pattern (km): where clouds cluster and where the sky stays clear. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (ClampMin = "0.5", UIMin = "2", UIMax = "60")) float CloudFieldKm = 9.f;
	/** Size of the erosion detail noise (km). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (ClampMin = "0.05", UIMin = "0.2", UIMax = "8")) float CloudDetailKm = 0.85f;
	/** How much the detail eats into the shape (0 = smooth blobs, 0.6 = ragged). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "0.8")) float CloudDetailStrength = 0.32f;
	/** Erosion turns from wispy (low in a cloud) to billowy (higher up); higher = billows start lower. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "10")) float CloudWisp = 4.f;
	/** Top of the flattest / the tallest cloud type, as a fraction of the layer height (CloudHeightKm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.05", UIMax = "1")) float CloudTopMin = 0.28f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.05", UIMax = "1")) float CloudTopMax = 0.95f;
	/** Spread of the base altitude between clouds (fraction of the layer height). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "0.4")) float CloudBaseVariation = 0.06f;
	/** Height over which density ramps up above a cloud's base (fraction of the cloud): small = flat, sharp bases. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.01", UIMax = "0.5")) float CloudBaseSharpness = 0.07f;
	/** Density of the cloud bases relative to the body (below 1 = thinner, softer bases). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "1")) float CloudBaseDensity = 0.55f;
	/** Domes: how much a cloud narrows toward its top, and the curve of it (higher exponent = rounder shoulders). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "2")) float CloudRounding = 1.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.3", UIMax = "4")) float CloudRoundExp = 1.3f;
	/** Rounded base corners: width at the very base (1 = none) and the height over which it widens. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "1")) float CloudBottomPinch = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.01", UIMax = "1")) float CloudBottomRound = 0.25f;
	/** Vertical squash of the base noise (higher = noise cells flatter than wide, lumpier towers). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0.25", UIMax = "6")) float CloudVerticalScale = 2.f;
	/** Swirl of the detail by the base noise (0 = none). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape", meta = (UIMin = "0", UIMax = "1")) float CloudSwirl = 0.f;
	/** Single-scattering albedo (colour of the cloud's own light). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Shape") FLinearColor CloudAlbedo = FLinearColor(0.96f, 0.96f, 0.96f, 1.f);

	// ---- cloud motion
	/** Freeze the clouds where CloudTimeOffset puts them (look development, screenshots). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion") bool bFreezeClouds = false;
	/** Drift along the global wind (km/s; 0.004 = 14 km/h). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion", meta = (UIMin = "0", UIMax = "0.03")) float CloudDriftKmps = 0.004f;
	/** Rise of the shape through the noise (km/s): clouds boil and reshape. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion", meta = (UIMin = "0", UIMax = "0.01")) float CloudEvolveKmps = 0.0006f;
	/** Change of the weather pattern (noise tiles/s): clouds form and dissolve. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion", meta = (UIMin = "0", UIMax = "0.001")) float CloudFieldEvolve = 0.00006f;
	/** Rise of the erosion detail (noise tiles/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion", meta = (UIMin = "0", UIMax = "0.02")) float CloudDetailRise = 0.002f;
	/** Shift of the cloud clock (s): another arrangement of the same clouds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion") float CloudTimeOffset = 0.f;
	/** Speed of every cloud motion (1 = as set above, 0 = frozen, 10 = time-lapse). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Motion", meta = (UIMin = "0", UIMax = "20")) float CloudTimeScale = 1.f;

	// ---- cloud lighting (phase function and multiple scattering)
	/** Forward lobe (silver lining toward the sun; 0.6-0.9) and back lobe (glow away from the sun; negative), blended. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "0", UIMax = "0.95")) float CloudPhaseForward = 0.78f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "-0.8", UIMax = "0")) float CloudPhaseBack = -0.22f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "0", UIMax = "1")) float CloudPhaseBlend = 0.28f;
	/** Multiple scattering: light added per octave, how much it is shadowed, how forward it stays. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "0", UIMax = "1")) float CloudMultiScatter = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "0", UIMax = "1")) float CloudMultiScatterOcclusion = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Lighting", meta = (UIMin = "0", UIMax = "1")) float CloudMultiScatterEccentricity = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds") FColor CloudGroundAlbedo = FColor(70, 78, 52);
	/** Cloud shadow map (ground shadows, crepuscular rays) and cloud sky-light occlusion: footprint around the camera
	 *  (km) and resolution / ray sample scales. With a fixed sun only what is in view matters (engine default 150 km). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudShadowExtentKm = 35.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudShadowResolutionScale = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudShadowRayScale = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudOcclusionExtentKm = 40.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Clouds|Cost") float CloudOcclusionResolutionScale = 0.25f;

	// ---- sun
	/** Shadows of the clouds on the ground, the atmosphere (crepuscular rays) and the fog. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float CloudShadowStrength = 0.85f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float CloudShadowOnAtmosphere = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float CloudShadowOnSurface = 0.8f;
	/** The engine's screen-space light shafts (bloom + occlusion): the soft god rays through the canopy. ~0.5 ms, only
	 *  while the sun is on screen. The cloud rays (Sky|Cloud Rays) take over when the sun is in open sky. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") bool bLightShaftBloom = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float ShaftBloomScale = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float ShaftBloomThreshold = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float ShaftBloomMaxBrightness = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") FColor ShaftBloomTint = FColor(255, 226, 190);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float ShaftOcclusionDarkness = 0.55f;
	/** Sun light scattered by the volumetric fog (god rays through the canopy). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sun") float SunVolumetricScattering = 1.6f;

	// ---- atmosphere
	/** Haze: Mie (aerosol) scattering scale and how high it reaches (km). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Atmosphere") float MieScatteringScale = 0.0048f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Atmosphere") float MieAnisotropy = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Atmosphere") float MieExponentialDistribution = 1.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Atmosphere") float AerialPerspectiveScale = 1.25f;

	// ---- fog
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") float FogDensity = 0.012f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") float FogHeightFalloff = 0.12f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") bool bVolumetricFog = true;
	/** Forward scattering of the fog (0 = isotropic, 0.9 = strong glow / rays toward the sun). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") float VolumetricFogScattering = 0.85f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") float VolumetricFogExtinction = 1.f;
	/** Range of the volumetric fog grid (cm). Closer = more resolution where the rays are. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Fog") float VolumetricFogDistance = 12000.f;

	// ---- god rays (real light shafts under the clouds; Docs/Sky.md "God rays")
	/** Light shafts in the air under the clouds: the volumetric fog, lit by the sun through the cloud shadow map, in a haze
	 *  layer below the clouds (how RDR2 / Frostbite do near-field shafts). Turns the volumetric fog on even at Medium
	 *  scalability, where the engine turns it off. The engine shades the fog with the sun's cloud shadow only when
	 *  Cloud Shadow On Surface (Sky|Sun) is above 0: at 0 there are no shafts. Cost: ~0.2-0.3 ms (fog, 854x810).
	 *  Off by default: the haze it needs greys the sky; the screen-space cloud rays below won the side-by-side (2026-12-08). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays") bool bVolumetricShafts = false;
	/** Haze the shafts show in (0.003 clear, 0.006 hazy, 0.01 heavy). More = brighter shafts and a greyer sky. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays", meta = (EditCondition = "bVolumetricShafts", ClampMin = "0", UIMax = "0.02")) float ShaftHaze = 0.006f;
	/** Height (km) over which the haze halves: about the cloud base, so it fills the air under the clouds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays", meta = (EditCondition = "bVolumetricShafts", ClampMin = "0.1", UIMax = "4")) float ShaftHazeHeightKm = 1.f;
	/** How far from the camera the shafts reach (km): the volumetric fog range (Volumetric Fog Distance if larger). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays", meta = (EditCondition = "bVolumetricShafts", ClampMin = "0.1", UIMax = "20")) float ShaftRangeKm = 6.f;
	/** Sky light in the fog and haze: lower keeps the shadowed haze dark (more contrast) and the sky blue. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays", meta = (EditCondition = "bVolumetricShafts", ClampMin = "0", UIMax = "1")) float ShaftSkyLight = 0.2f;
	/** Depth slices of the fog grid: 128 sharp, 64 softer and ~30 % cheaper. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|God Rays", meta = (EditCondition = "bVolumetricShafts", ClampMin = "32", ClampMax = "256")) int32 ShaftSlices = 128;

	// ---- exposure
	/** Auto exposure reacts to bright clouds in view and dims the whole island (measured: -8 % when clouds fill a horizon
	 *  view; the scene EV100 goes 0.43 -> 0.56). Lock it to one value to keep the island steady. What remains is real:
	 *  bright clouds in the sky light add +3..6 % ambient. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Exposure") bool bLockExposure = false;
	/** The locked exposure (EV100; higher = darker image). 0.5 is this level's auto exposure with scattered clouds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Exposure", meta = (EditCondition = "bLockExposure", UIMin = "-4", UIMax = "6")) float LockedExposureEV100 = 0.5f;

	// ---- cloud rays (screen-space crepuscular rays from the clouds; Docs/Sky.md)
	/** Rays through the gaps between clouds when looking toward the sun (a post-process radial blur of the sky). The default
	 *  god rays (picked over the volumetric shafts in Sky|God Rays, 2026-12-08). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") bool bCloudRays = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") TSoftObjectPtr<UMaterialInterface> CloudRayMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayIntensity = 1.f;
	/** Fraction of the way to the sun each pixel looks (longer rays). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayLength = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayDecay = 0.97f;
	/** Sky brightness (pre-exposed scene colour) below which the sky casts no ray. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayThreshold = 1.f;
	/** Screen radius around the sun where rays exist (1 = screen height). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayRadius = 0.8f;
	/** Samples per pixel toward the sun (jittered and resolved by the temporal upscaler); the pass cost scales with it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays", meta = (ClampMin = "4", ClampMax = "48")) float CloudRaySamples = 16.f;
	/** Most a single sky sample can add (stops an over-exposed sky, e.g. seen from a dark forest, from blowing out). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") float CloudRayCap = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cloud Rays") FLinearColor CloudRayTint = FLinearColor(1.f, 0.88f, 0.72f);

	// ---- cost
	/** Capture the sky light once (static sun) instead of every frame. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cost") bool bStaticSkyLightCapture = true;
	/** Darken the sky light under the clouds (cloud ambient occlusion). Off keeps the shade as bright as a clear sky. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sky Light") bool bSkyLightCloudOcclusion = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Sky Light", meta = (EditCondition = "bSkyLightCloudOcclusion", ClampMin = "0", ClampMax = "1")) float SkyLightCloudOcclusionStrength = 0.8f;
	/** Re-capture interval for the drifting clouds (s, 0 = never again). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cost") float SkyLightRecaptureSeconds = 0.f;
	/** Apply the cost console variables (cloud empty-space steps, fog grid, shadow map sizes). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky|Cost") bool bApplyCostSettings = true;
	/** Hide sky dome meshes (old sky spheres) that the atmosphere replaces. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky") bool bHideSkyDomes = true;

	UFUNCTION(BlueprintCallable, Category = "Sky") void Apply();
	/** Set a cloud material parameter at runtime (tuning / weather). */
	UFUNCTION(BlueprintCallable, Category = "Sky") void SetCloudParameter(FName Name, float Value);
	/** One line per component with the edited properties (used by the test director). */
	static FString Describe(UWorld* World);
	class UMaterialInstanceDynamic* GetCloudMID() const;

protected:
	virtual void BeginPlay() override;
	/** In the editor: set up the cloud rays only (the sky itself is applied when a property changes). */
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool ShouldTickIfViewportsOnly() const override { return true; }
#if WITH_EDITOR
	virtual void PostEditChangeProperty(FPropertyChangedEvent& E) override;
#endif

private:
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudMID;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<class UPostProcessComponent> CloudRaysPP;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> RaysMID;
	TWeakObjectPtr<class UDirectionalLightComponent> SunLight;
	void SetupCloudRays();
	void UpdateCloudRays();
	float RecaptureT = 0.f;
	int32 CaptureFramesLeft = 0;
	/** The cloud material is assigned once its shaders are compiled: a Volume material still compiling falls back to the
	 *  default surface material, which the cloud renderer asserts on. */
	TWeakObjectPtr<class UVolumetricCloudComponent> PendingCloud;
	void AssignCloudMaterial();
};
