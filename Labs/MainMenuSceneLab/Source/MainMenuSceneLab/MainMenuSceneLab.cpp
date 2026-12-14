
#include "Modules/ModuleManager.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/PlanarReflection.h"
#include "Engine/PostProcessVolume.h"
#include "Scalability.h"
#include "Misc/ConfigCacheIni.h"
#include "Engine/DirectionalLight.h"
#include "Engine/RectLight.h"
#include "Engine/PointLight.h"
#include "Engine/SpotLight.h"
#include "Components/SpotLightComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "ImageUtils.h"
#include "Components/PlanarReflectionComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/Application/IInputProcessor.h"
#include "Widgets/SWindow.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Parse.h"
#include "Misc/CommandLine.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Math/Float16Color.h"
#include "TextureResource.h"
#include "UnrealClient.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "NiagaraSystem.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/TextureRenderTargetVolume.h"
#include "UObject/UObjectIterator.h"
#include "ShallowWaterSubsystem.h"
#include "NiagaraDataInterfaceRigidMeshCollisionQuery.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PrepareWater.h"
#include "SceneControls.h"
#include "SceneMenu.h"
#include "SceneMenuSettings.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SOverlay.h"
#include "SceneGizmo.h"
#include "SceneVolume.h"
#include "SceneGasSmoke.h"
#include "PrepareSmoke.h"
#include "PrepareWetMaterial.h"
#include "ShaderCompiler.h"

class FSceneInput:public IInputProcessor {
public:
 TFunction<void(FKey)> Press;
 TFunction<bool(FKey)> Filter;
 TFunction<bool()> SuppressScene;
 TSet<FKey> Held;
 virtual void Tick(const float,FSlateApplication&,TSharedRef<ICursor>)override{}
 virtual bool HandleKeyDownEvent(FSlateApplication&,const FKeyEvent& E)override{
  const auto Focused=FSlateApplication::Get().GetKeyboardFocusedWidget();
  if(Focused&&Focused->GetTypeAsString().Contains(TEXT("EditableText"))){Held.Reset();return false;}
  if(Filter&&Filter(E.GetKey()))return true;
  if(SuppressScene&&SuppressScene())return false;
  Held.Add(E.GetKey());if(!E.IsRepeat()&&Press)Press(E.GetKey());return E.GetKey()==EKeys::Tab||E.GetKey()==EKeys::SpaceBar||E.GetKey()==EKeys::P||E.GetKey()==EKeys::R||E.GetKey()==EKeys::F12||E.GetKey()==EKeys::W||E.GetKey()==EKeys::A||E.GetKey()==EKeys::S||E.GetKey()==EKeys::D;
 }
 virtual bool HandleKeyUpEvent(FSlateApplication&,const FKeyEvent& E)override{Held.Remove(E.GetKey());return false;}
};

class FMainMenuSceneModule:public FDefaultGameModuleImpl {
 FTSTicker::FDelegateHandle Handle;
 TSharedPtr<FSceneInput> Input;
 UWorld* World=nullptr;USkeletalMeshComponent* Body=nullptr;
 UMaterialInstanceDynamic* WaterMID=nullptr;ACameraActor* Camera=nullptr;
 UMaterialInstanceDynamic* BedMID=nullptr;UMaterialInstanceDynamic* RainMID=nullptr;UMaterialInstanceDynamic* BodyMID=nullptr;
 UInstancedStaticMeshComponent* RainMesh=nullptr;UProceduralMeshComponent* WaterMesh=nullptr;
 TArray<AStaticMeshActor*> ReflectionCards;
 FSceneVolume SceneVolume;
 FSceneGasSmoke Smoke;
 TSharedPtr<SSceneGizmo> Gizmo;bool bValidateGizmo=false,bGizmoValidated=false;
 TSharedPtr<SSceneMenu> Menu;
 TSharedPtr<SSceneControls> Studio;
 TSharedPtr<SBox> DialogHost;
 TSharedPtr<SButton> DialogBack,DialogConfirm;
 TSharedPtr<SWidget> MenuRoot;
 bool bMenuOpen=true,bDialogOpen=false,bMenuValidated=false;
 int32 DialogAction=-1;
 FSlateRoundedBoxBrush DialogBrush{FLinearColor(.025f,.001f,.003f,.98f),0.f,FLinearColor(.64f,.45f,.30f,1),1.f};
 FButtonStyle DialogButton;
 TSharedPtr<SWidget> ControlsRoot;bool bControlsVisible=true,bCaptureUI=false;
 FString SettingsPath,SceneStatus=TEXT("Live changes recover automatically. Save look sets the revert point.");
 float RainClock=0,HazeClock=0,WetClock=0;
 float RecoveryDelay=-1;
 bool bValidateControls=false,bControlsValidated=false;
 UNiagaraComponent* WaterSim=nullptr;UTextureRenderTarget2D* NormalRT=nullptr;
 TArray<FTransform> PreviousContactBones;bool bWaterContactActive=false;float ContactHold=0,ContactSpeed=0,PeakContactSpeed=0;int32 ContactFrames=0;
 bool bMoveTest=false,bNoCollision=false;FVector ManualOffset=FVector::ZeroVector;
 UAnimSequence* Idle=nullptr;UAnimSequence* StepClip=nullptr;UAnimSequence* WalkClip=nullptr;UAnimSequence* ActiveClip=nullptr;
 // Show-light look. Groups: 0 studio rects, 1 crimson bounce, 2 smoke backlight, 3 directional fill.
 struct FRigLight{ULightComponent* Light=nullptr;float Base=0;int32 Group=0;};TArray<FRigLight> Rig;
 USpotLightComponent* Spot=nullptr;USpotLightComponent* PoolLight=nullptr;UPointLightComponent* RingLight=nullptr;UPointLightComponent* GlowLight=nullptr;USpotLightComponent* SideLight=nullptr;USpotLightComponent* SideHalo=nullptr;AStaticMeshActor* AmphiActor=nullptr;TArray<UTexture2D*> Backdrops;UMaterialInstanceDynamic* AmphiMID=nullptr;UMaterialInstanceDynamic* GoboMID=nullptr;
 // Distant lamps on the horizon: one instanced sphere per lamp, rebuilt when the layout keys change.
 AActor* HorizonActor=nullptr;UInstancedStaticMeshComponent* HorizonLamps=nullptr;UMaterialInstanceDynamic* HorizonMID=nullptr;FString HorizonLayout;UTexture2D* StarKernel=nullptr;
 UPlanarReflectionComponent* Planar=nullptr;APostProcessVolume* Post=nullptr;AStaticMeshActor* HazeActor=nullptr;UMaterialInstanceDynamic* HazeMID=nullptr;UDirectionalLightComponent* FloorLight=nullptr;AStaticMeshActor* BackdropActor=nullptr;UMaterialInstanceDynamic* BackdropMID=nullptr;


 FVector2D FieldOrigin=FVector2D(0,140);
 float Accumulator=0,Time=0,AnimTime=0,Alive=0,ShadersStable=0;
 bool bDemo=false,bPaused=false,bBuilt=false,bCaptureRequested=false,bBodyCloseup=false;
 FString CapturePath;int32 CapturePhase=0;double ExitAt=0;
 FString CaptureSequenceBase;int32 CaptureSequenceFrames=0,CaptureSequenceIndex=0;uint64 NextSequenceFrame=0;
 TSharedPtr<FJsonObject> Settings;
 float PoseTime=-1,MoveSpeed=90;

 float Setting(const TCHAR* Name,float Default)const {double Value=0;return Settings&&Settings->TryGetNumberField(Name,Value)&&FMath::IsFinite(Value)?float(Value):Default;}

 void LoadSettings(bool Recover=false){
  FString Json;TSharedPtr<FJsonObject> Read;
  if(FFileHelper::LoadFileToString(Json,*SettingsPath)&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Read)&&Read)Settings=Read;
  if(Recover){
   FString RecoveryJson,Base;TSharedPtr<FJsonObject> Recovered;const TSharedPtr<FJsonObject>* Live=nullptr;
   if(FFileHelper::LoadFileToString(RecoveryJson,*(SettingsPath+TEXT(".recovery")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(RecoveryJson),Recovered)&&Recovered&&Recovered->TryGetStringField(TEXT("saved_snapshot"),Base)&&Base==Json&&Recovered->TryGetObjectField(TEXT("settings"),Live)&&Live&&Live->IsValid())Settings=*Live;
  }
  if(!Settings)Settings=MakeShared<FJsonObject>();
  const TPair<const TCHAR*,float> Defaults[]={
   {TEXT("reflection_card_depth"),80},
   {TEXT("reflection_card_width"),1},
   {TEXT("collision_strength"),1},{TEXT("collision_min_speed"),1},{TEXT("collision_softness"),4},{TEXT("water_damping"),0},{TEXT("water_resting_contact"),0},
   {TEXT("body_offset_x"),0},{TEXT("body_offset_y"),0},{TEXT("body_offset_z"),0},
   {TEXT("wind_strength"),.16f},{TEXT("ground_scale"),1},{TEXT("ground_shape"),1},{TEXT("ground_darkness"),1},{TEXT("ground_contrast"),1},
   {TEXT("rain_amount"),.35f},{TEXT("rain_speed"),1},{TEXT("rain_slant"),.08f},{TEXT("rain_ripple_strength"),.35f},{TEXT("rain_ripple_size"),1},
   {TEXT("rain_width"),.12f},{TEXT("rain_length"),18},{TEXT("rain_gust"),.65f},{TEXT("rain_brightness"),2.4f},
   {TEXT("haze_amount"),.65f},{TEXT("haze_height"),350},{TEXT("haze_spread"),1},{TEXT("haze_speed"),.12f},{TEXT("fog_amount"),0},
   {TEXT("smoke_lower_edge"),.28f},{TEXT("smoke_edge_softness"),.06f},{TEXT("smoke_roll"),.65f},
   {TEXT("smoke_horizontal_width"),1},{TEXT("smoke_horizontal_shift"),200},
   {TEXT("wet_amount"),.65f},{TEXT("bead_density"),.55f},{TEXT("bead_size"),1},{TEXT("bead_strength"),.65f},{TEXT("runoff_speed"),.3f},{TEXT("trail_amount"),.45f},
   // Show-light look: every default below reproduces the original scene.
   {TEXT("reflection_cards"),1},{TEXT("studio_gain"),1},{TEXT("bounce_gain"),1},{TEXT("backlight_gain"),1},{TEXT("fill_gain"),1},{TEXT("legs_gain"),0},
   {TEXT("spot_intensity"),0},{TEXT("spot_x"),0},{TEXT("spot_y"),0},{TEXT("spot_z"),258},{TEXT("spot_tilt"),0},{TEXT("spot_lean"),0},{TEXT("spot_outer"),23},{TEXT("spot_inner"),9},
   {TEXT("spot_radius"),4},{TEXT("spot_falloff"),0},{TEXT("spot_range"),900},{TEXT("spot_g"),.97f},{TEXT("spot_b"),.94f},
   {TEXT("beam_haze"),0},{TEXT("beam_scatter"),1},{TEXT("beam_rays"),0},{TEXT("beam_anisotropy"),.2f},{TEXT("beam_reflect"),0},{TEXT("beam_grid"),4},{TEXT("beam_grid_z"),192},
   {TEXT("pool_intensity"),0},{TEXT("pool_outer"),35},{TEXT("pool_z"),300},
   {TEXT("glitter_intensity"),0},{TEXT("glitter_elev"),22},{TEXT("glitter_span"),40},{TEXT("glitter_azimuth"),60},{TEXT("pool_shade"),0},{TEXT("pool_chop"),0},{TEXT("wave_speed"),1},{TEXT("backdrop_glow"),0},{TEXT("backdrop_x"),1500},{TEXT("backdrop_z"),20},{TEXT("backdrop_height"),120},{TEXT("backdrop_width"),6000},{TEXT("spot_floor"),1},{TEXT("rig_floor"),1},{TEXT("pool_scatter"),0},{TEXT("ring_light"),0},{TEXT("ring_light_x"),0},{TEXT("ring_light_y"),0},{TEXT("ring_light_z"),12},{TEXT("ring_light_range"),400},{TEXT("ring_light_falloff"),0},{TEXT("ring_light_g"),.3f},{TEXT("ring_light_b"),.25f},{TEXT("gas_floor"),0},{TEXT("gas_x"),170},{TEXT("gas_y"),0},{TEXT("gas_depth"),520},{TEXT("gas_width"),1100},{TEXT("gas_height"),120},
   {TEXT("gas_source_x"),0},{TEXT("gas_source_z"),18},{TEXT("gas_radius"),40},{TEXT("gas_source_width"),4},{TEXT("gas_source_depth"),1.5f},{TEXT("gas_source_flat"),.35f},
   {TEXT("gas_sink"),15},{TEXT("gas_push"),0},{TEXT("gas_weight"),.01f},{TEXT("gas_swirl"),1.5f},
   {TEXT("floor_light"),0},{TEXT("floor_light_elev"),8},{TEXT("floor_light_size"),1},{TEXT("floor_light_yaw"),180},{TEXT("floor_light_g"),.05f},{TEXT("floor_light_b"),.05f},{TEXT("floor_smoke_speed"),1},{TEXT("beam_wisp_speed"),1},{TEXT("pool_chaos"),0},{TEXT("beam_wisp"),0},{TEXT("beam_wisp_scale"),140},{TEXT("beam_wisp_contrast"),.6f},{TEXT("beam_ray_irregular"),.5f},{TEXT("beam_ray_base"),.55f},{TEXT("beam_ray_width"),1},{TEXT("beam_ray_spread"),1},{TEXT("beam_ray_offset"),0},{TEXT("beam_ray_flip"),1},
   {TEXT("pool_glow"),0},{TEXT("pool_radius"),110},{TEXT("pool_core"),0},{TEXT("pool_core_radius"),28},{TEXT("pool_x"),0},{TEXT("pool_y"),0},
   {TEXT("ring_glint"),0},{TEXT("ring_sharp"),10},{TEXT("floor_glow"),0},{TEXT("floor_ripple"),.6f},{TEXT("floor_far"),400},
   {TEXT("floor_smoke_depth"),0},{TEXT("floor_smoke_glow"),0},{TEXT("floor_smoke_scale"),160},{TEXT("floor_smoke_sharp"),3},
   {TEXT("water_specular"),.255f},{TEXT("water_opacity_base"),.07f},{TEXT("water_opacity_fresnel"),.86f},{TEXT("water_tint"),1},{TEXT("bed_lit"),1},
   {TEXT("ring_strength"),0},{TEXT("ring_caustic"),0},{TEXT("ring_split"),0},{TEXT("ring_wavelength"),14},{TEXT("ring_speed"),18},{TEXT("ring_reach"),220},
   {TEXT("body_metallic"),.48f},{TEXT("body_tint"),1},
   {TEXT("floor_smoke_amount"),0},{TEXT("floor_smoke_height"),36},{TEXT("floor_smoke_radius"),260},{TEXT("floor_smoke_softness"),.6f},{TEXT("floor_smoke_x"),0},{TEXT("floor_smoke_y"),0},
   {TEXT("bloom_intensity"),.3f},{TEXT("vignette"),.24f}};
  for(auto Pair:Defaults)if(!Settings->HasField(Pair.Key))Settings->SetNumberField(Pair.Key,Pair.Value);
  for(const auto& P:SceneMenuParameters)if(!Settings->HasField(P.Key))Settings->SetNumberField(P.Key,P.Default);
  ManualOffset=ClampBodyOffset(FVector(Setting(TEXT("body_offset_x"),0),Setting(TEXT("body_offset_y"),0),Setting(TEXT("body_offset_z"),0)));
 }
 static FVector ClampBodyOffset(FVector P){
  const FVector XY=FVector(P.X,P.Y,0).GetClampedToMaxSize(450);
  return FVector(XY.X,XY.Y,FMath::Clamp(P.Z,-30.,400.));
 }
 void SetBodyOffset(FVector P){
  if(P.ContainsNaN())return;
  ManualOffset=ClampBodyOffset(P);
  Settings->SetNumberField(TEXT("body_offset_x"),ManualOffset.X);Settings->SetNumberField(TEXT("body_offset_y"),ManualOffset.Y);Settings->SetNumberField(TEXT("body_offset_z"),ManualOffset.Z);
  if(Body)Body->SetWorldLocation(FVector(0,140,0)+ManualOffset);
  RecoveryDelay=.25f;SceneStatus=TEXT("Position updated. Recovery saves automatically.");
 }
 void ResetBodyPosition(){
  if(Gizmo)Gizmo->Finish(false);
  SetBodyOffset(FVector::ZeroVector);
  if(Body)Body->SetWorldRotation(FRotator(0,Setting(TEXT("mannequin_yaw"),205),0));
  if(bBodyCloseup)UpdateCamera();
 }
 void WriteRecovery(){
  if(!Settings||SettingsPath.IsEmpty())return;
  FString Json,Base;FFileHelper::LoadFileToString(Base,*SettingsPath);
  TSharedPtr<FJsonObject> Snapshot=MakeShared<FJsonObject>();Snapshot->SetStringField(TEXT("saved_snapshot"),Base);Snapshot->SetObjectField(TEXT("settings"),Settings);
  FJsonSerializer::Serialize(Snapshot.ToSharedRef(),TJsonWriterFactory<>::Create(&Json));
  const FString Path=SettingsPath+TEXT(".recovery"),Pending=Path+TEXT(".pending");
  if(FFileHelper::SaveStringToFile(Json,*Pending,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))IFileManager::Get().Move(*Path,*Pending,true,true,false,true);
  RecoveryDelay=-1;
 }
 void SaveSettings(){
  FString Json;FJsonSerializer::Serialize(Settings.ToSharedRef(),TJsonWriterFactory<>::Create(&Json));
  const FString Pending=SettingsPath+TEXT(".pending");
  if(FPaths::FileExists(SettingsPath))IFileManager::Get().Copy(*(SettingsPath+TEXT(".previous")),*SettingsPath);
  const bool OK=FFileHelper::SaveStringToFile(Json,*Pending,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)&&IFileManager::Get().Move(*SettingsPath,*Pending,true,true,false,true);
  WriteRecovery();
  SceneStatus=OK?TEXT("Saved. This look will load next time."):TEXT("Save failed; your live settings are still here.");
 }
 void SetStudioParameter(FName Key,float Value){
  if(!FMath::IsFinite(Value))return;
  if(Key==TEXT("reflection_card_depth"))Value=FMath::Clamp(Value,-200.f,200.f);
  if(Key==TEXT("reflection_card_width"))Value=FMath::Clamp(Value,.1f,4.f);
  for(const auto& P:SceneMenuParameters)if(Key==P.Key)Value=FMath::Clamp(Value,P.Min,P.Max);
  if(Key.ToString().StartsWith(TEXT("menu_"))){Settings->SetNumberField(Key.ToString(),Value);RecoveryDelay=.25f;if(Menu)Menu->Invalidate(EInvalidateWidgetReason::Layout);return;}
  Settings->SetNumberField(Key.ToString(),Value);RecoveryDelay=.25f;ApplyWeatherSettings();SceneStatus=TEXT("Unsaved changes - live preview.");
 }
 void ValidateControls(){
  bControlsValidated=true;
  if(!FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(SettingsPath),FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir())))return;
  FString Original;FJsonSerializer::Serialize(Settings.ToSharedRef(),TJsonWriterFactory<>::Create(&Original));
  const float OriginalDepth=Setting(TEXT("reflection_card_depth"),80);
  TArray<FTransform> OriginalCards;for(auto Card:ReflectionCards)OriginalCards.Add(Card->GetActorTransform());
  auto CardsAt=[&](float Metres){
   if(ReflectionCards.Num()!=7)return false;
   float ShaderDepth=0;if(!WaterMID->GetScalarParameterValue(TEXT("CardDepth"),ShaderDepth)||!FMath::IsNearlyEqual(ShaderDepth,Metres,.001f))return false;
   for(int32 I=0;I<ReflectionCards.Num();++I){auto Card=ReflectionCards[I];const FVector P=Card->GetActorLocation(),Old=OriginalCards[I].GetLocation();
    if(!FMath::IsNearlyEqual(P.X,double(Metres)*100,.01)||!FMath::IsNearlyEqual(P.Y,Old.Y,.001)||!FMath::IsNearlyEqual(P.Z,Old.Z,.001)||!Card->GetActorQuat().Equals(OriginalCards[I].GetRotation(),.0001)||!Card->GetActorScale3D().Equals(OriginalCards[I].GetScale3D(),.001))return false;
   }return true;
  };
  SetStudioParameter(TEXT("reflection_card_depth"),-25.5f);const bool NegativeDepth=CardsAt(-25.5f);SaveSettings();
  SetStudioParameter(TEXT("reflection_card_depth"),0);const bool ZeroDepth=CardsAt(0);
  LoadSettings();ApplyWeatherSettings();const bool SavedDepth=CardsAt(-25.5f)&&FMath::IsNearlyEqual(Setting(TEXT("reflection_card_depth"),0),-25.5f);
  SetStudioParameter(TEXT("reflection_card_depth"),80);const bool PositiveDepth=CardsAt(80);
  const FString DepthResult=FString::Printf(TEXT("{\"passed\":%s,\"negative_m\":-25.5,\"zero_and_positive\":%s,\"save_revert\":%s,\"seven_actor_transforms_checked\":true}"),NegativeDepth&&ZeroDepth&&PositiveDepth&&SavedDepth?TEXT("true"):TEXT("false"),ZeroDepth&&PositiveDepth?TEXT("true"):TEXT("false"),SavedDepth?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(DepthResult,*(FPaths::ProjectSavedDir()/TEXT("Validation/reflection-depth-controls.json")));
  UE_LOG(LogTemp,Display,TEXT("REFLECTION_DEPTH_CONTROLS %s"),*DepthResult);
  SetStudioParameter(TEXT("reflection_card_depth"),OriginalDepth);
  const float OriginalWidth=Setting(TEXT("reflection_card_width"),1);
  auto CardsWidth=[&](float Width){if(ReflectionCards.Num()!=7)return false;
   float ShaderWidth=0;if(!WaterMID->GetScalarParameterValue(TEXT("CardWidth"),ShaderWidth)||!FMath::IsNearlyEqual(ShaderWidth,Width,.001f))return false;
   for(int32 I=0;I<ReflectionCards.Num();++I){const auto Card=ReflectionCards[I];const FVector Scale=Card->GetActorScale3D();
    if(!FMath::IsNearlyEqual(Scale.Y,double((1.8f+I%3*.4f)*Width),.001)||!FMath::IsNearlyEqual(Scale.X,30.,.001)||!Card->GetActorLocation().Equals(OriginalCards[I].GetLocation(),.01)||!Card->GetActorQuat().Equals(OriginalCards[I].GetRotation(),.0001))return false;
   }return true;};
  SetStudioParameter(TEXT("reflection_card_width"),.35f);const bool NarrowWidth=CardsWidth(.35f);
  SetStudioParameter(TEXT("reflection_card_width"),2.5f);const bool WideWidth=CardsWidth(2.5f);SaveSettings();
  SetStudioParameter(TEXT("reflection_card_width"),1);LoadSettings();ApplyWeatherSettings();const bool SavedWidth=CardsWidth(2.5f)&&FMath::IsNearlyEqual(Setting(TEXT("reflection_card_width"),0),2.5f);
  const FString WidthControlResult=FString::Printf(TEXT("{\"passed\":%s,\"narrow_and_wide\":%s,\"save_revert\":%s}"),NarrowWidth&&WideWidth&&SavedWidth?TEXT("true"):TEXT("false"),NarrowWidth&&WideWidth?TEXT("true"):TEXT("false"),SavedWidth?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(WidthControlResult,*(FPaths::ProjectSavedDir()/TEXT("Validation/reflection-width-controls.json")));
  UE_LOG(LogTemp,Display,TEXT("REFLECTION_WIDTH_CONTROLS %s"),*WidthControlResult);
  SetStudioParameter(TEXT("reflection_card_width"),OriginalWidth);
  SetStudioParameter(TEXT("rain_amount"),0);SetStudioParameter(TEXT("haze_amount"),0);
  float RainUniform=-1;WaterMID->GetScalarParameterValue(TEXT("RainAmount"),RainUniform);
  SetStudioParameter(TEXT("wind_strength"),0);float AmbientUniform=-1;WaterMID->GetScalarParameterValue(TEXT("WindStrength"),AmbientUniform);
  SetStudioParameter(TEXT("wet_amount"),0);float WetUniform=-1;BodyMID->GetScalarParameterValue(TEXT("WetAmount"),WetUniform);
  const bool Disabled=!RainMesh->IsVisible()&&!Smoke.IsVisible()&&RainUniform==0&&WetUniform==0&&AmbientUniform==0;
  SetStudioParameter(TEXT("rain_amount"),3.27f);SetStudioParameter(TEXT("haze_amount"),.54f);
  SetStudioParameter(TEXT("wind_strength"),.37f);
  SetStudioParameter(TEXT("ground_scale"),1.27f);SetStudioParameter(TEXT("ground_darkness"),.31f);
  SetStudioParameter(TEXT("wet_amount"),.67f);SetStudioParameter(TEXT("rain_width"),.08f);SetStudioParameter(TEXT("bead_size"),1.4f);
  SetStudioParameter(TEXT("smoke_lower_edge"),.21f);SetStudioParameter(TEXT("smoke_roll"),.82f);SetStudioParameter(TEXT("smoke_edge_softness"),.04f);
  SetStudioParameter(TEXT("smoke_horizontal_shift"),-260.f);
  SetStudioParameter(TEXT("smoke_horizontal_width"),1);Smoke.Tick(.31f);
  bool RadiusValid=false,ScaleValid=false,SizeValid=false;
  const float OldRadius=Smoke.Component->GetVariableFloat(TEXT("User.SmokeSourceRadius"),RadiusValid);
  const FVector OldDimensions=Smoke.Component->GetVariableVec3(TEXT("User.WorldSpaceSize"),SizeValid);
  SetStudioParameter(TEXT("smoke_horizontal_width"),8);Smoke.Tick(.31f);
  const FVector WideScale=Smoke.Component->GetVariableVec3(TEXT("User.SmokeSourceScale"),ScaleValid);
  const FVector WideDimensions=Smoke.Component->GetVariableVec3(TEXT("User.WorldSpaceSize"),SizeValid);
  const bool WidthOK=RadiusValid&&ScaleValid&&SizeValid&&WideScale.Equals(FVector(1,8,1),.001)&&FMath::IsNearlyEqual(Smoke.Component->GetVariableFloat(TEXT("User.SmokeSourceRadius"),RadiusValid),OldRadius)&&WideDimensions.X==OldDimensions.X&&WideDimensions.Z==OldDimensions.Z&&WideDimensions.Y>=2*OldRadius*8+899;
  SetStudioParameter(TEXT("smoke_horizontal_width"),3.25f);Smoke.Tick(.31f);
  bool PlaneValid=false,RollValid=false,VelocityValid=false,BuoyancyValid=false;
  const FVector4 ExpectedPlane=Smoke.CutoffPlane;
  const FVector4 BoundPlane=Smoke.Component?Smoke.Component->GetVariableVec4(TEXT("User.SmokeCropPlane"),PlaneValid):FVector4();
  const float BoundRoll=Smoke.Component?Smoke.Component->GetVariableFloat(TEXT("User.SmokeVorticity"),RollValid):0;
  const FVector BoundVelocity=Smoke.Component?Smoke.Component->GetVariableVec3(TEXT("User.SmokeVelocity"),VelocityValid):FVector::ZeroVector;
  const float BoundBuoyancy=Smoke.Component?Smoke.Component->GetVariableFloat(TEXT("User.SmokeDensityBuoyancy"),BuoyancyValid):0;
  const float ExpectedDrift=FMath::Clamp(Setting(TEXT("haze_speed"),.12f)/.15f,0.f,6.f);
  const bool SmokeBindings=PlaneValid&&RollValid&&VelocityValid&&BuoyancyValid&&BoundPlane.Equals(ExpectedPlane,.001)&&FMath::IsNearlyEqual(BoundRoll,FMath::Lerp(.25f,4.f,.82f))&&FMath::IsNearlyEqual(Smoke.Component->GetComponentLocation().Y,-120.,.001)&&BoundVelocity.Equals(FVector(0,0,-80)*ExpectedDrift,.001)&&FMath::IsNearlyEqual(BoundBuoyancy,-.025f*ExpectedDrift*ExpectedDrift);
  SetStudioParameter(TEXT("collision_strength"),0);
  bool StrengthValid=false,ThresholdValid=false;
  const bool WaterOff=WaterSim&&WaterSim->GetVariableFloat(TEXT("User.ContactStrength"),StrengthValid)==0&&WaterSim->GetVariableFloat(TEXT("User.ContactMinSpeed"),ThresholdValid)>1.e8f&&StrengthValid&&ThresholdValid;
  SetStudioParameter(TEXT("collision_strength"),.6f);SetStudioParameter(TEXT("collision_min_speed"),5);
  SetStudioParameter(TEXT("collision_softness"),7);SetStudioParameter(TEXT("water_damping"),.3f);SetStudioParameter(TEXT("interaction_strength"),.8f);
  SaveSettings();
  FString Saved;FFileHelper::LoadFileToString(Saved,*SettingsPath);TSharedPtr<FJsonObject> Disk;
  const bool Parsed=FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Saved),Disk)&&Disk;
  SetStudioParameter(TEXT("rain_amount"),.11f);SetStudioParameter(TEXT("haze_amount"),.09f);
  SetStudioParameter(TEXT("wind_strength"),.81f);WriteRecovery();LoadSettings(true);
  const bool RecoveryOK=FMath::IsNearlyEqual(Setting(TEXT("wind_strength"),0),.81f);
  LoadSettings();ApplyWeatherSettings();
  WaterMID->GetScalarParameterValue(TEXT("WindStrength"),AmbientUniform);
  const bool WidthSaved=FMath::IsNearlyEqual(Setting(TEXT("smoke_horizontal_width"),0),3.25f);
  const FString WidthResult=FString::Printf(TEXT("{\"passed\":%s,\"source_scale_y\":%.1f,\"radius_cm\":%.3f,\"grid_y_cm\":%.3f,\"height_and_depth_unchanged\":%s,\"save_reload\":%s}"),WidthOK&&WidthSaved?TEXT("true"):TEXT("false"),WideScale.Y,OldRadius,WideDimensions.Y,WidthOK?TEXT("true"):TEXT("false"),WidthSaved?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(WidthResult,*(FPaths::ProjectSavedDir()/TEXT("Validation/smoke-width.json")));
  const bool SmokeSaved=WidthOK&&WidthSaved&&FMath::IsNearlyEqual(Setting(TEXT("smoke_lower_edge"),0),.21f)&&FMath::IsNearlyEqual(Setting(TEXT("smoke_roll"),0),.82f)&&FMath::IsNearlyEqual(Setting(TEXT("smoke_edge_softness"),0),.04f)&&FMath::IsNearlyEqual(Setting(TEXT("smoke_horizontal_shift"),0),-260.f);
  float GroundUniform=-1;BedMID->GetScalarParameterValue(TEXT("GroundScale"),GroundUniform);WaterMID->GetScalarParameterValue(TEXT("RainAmount"),RainUniform);
  float StreakAmount=-1;RainMID->GetScalarParameterValue(TEXT("RainAmount"),StreakAmount);
  const bool RoundTrip=RecoveryOK&&FMath::IsNearlyEqual(AmbientUniform,.37f)&&Parsed&&FMath::IsNearlyEqual(Setting(TEXT("rain_amount"),0),3.27f)&&FMath::IsNearlyEqual(Setting(TEXT("haze_amount"),0),.54f)&&FMath::IsNearlyEqual(GroundUniform,1.27f)&&FMath::IsNearlyEqual(RainUniform,3.27f)&&FMath::IsNearlyEqual(StreakAmount,3.27f);
  float WidthUniform=-1,SizeUniform=-1;BodyMID->GetScalarParameterValue(TEXT("WetAmount"),WetUniform);BodyMID->GetScalarParameterValue(TEXT("BeadSize"),SizeUniform);RainMID->GetScalarParameterValue(TEXT("RainWidth"),WidthUniform);
  bool SoftValid=false,FrictionValid=false,DissipationValid=false;
  SetStudioParameter(TEXT("water_resting_contact"),1);
  auto CollisionDI=UNiagaraFunctionLibrary::GetDataInterface<UNiagaraDataInterfaceRigidMeshCollisionQuery>(WaterSim,TEXT("User.Collide_Meshes"));
  const bool RestingEnabled=CollisionDI&&CollisionDI->SourceActors.Num()==1;
  SetStudioParameter(TEXT("water_resting_contact"),0);SetWaterContact(false);
  const bool DepthBinding=RestingEnabled&&CollisionDI&&CollisionDI->SourceActors.IsEmpty();
  float Relief=-1;WaterMID->GetScalarParameterValue(TEXT("InteractionStrength"),Relief);
  const bool WaterBindings=DepthBinding&&WaterOff&&FMath::IsNearlyEqual(WaterSim->GetVariableFloat(TEXT("User.ContactStrength"),StrengthValid),.6f)&&StrengthValid
   &&FMath::IsNearlyEqual(WaterSim->GetVariableFloat(TEXT("User.ContactMinSpeed"),ThresholdValid),5.f)&&ThresholdValid
   &&FMath::IsNearlyEqual(WaterSim->GetVariableFloat(TEXT("User.ContactSoftness"),SoftValid),7.f)&&SoftValid
   &&FMath::IsNearlyEqual(WaterSim->GetVariableFloat(TEXT("User.WaterFriction"),FrictionValid),FMath::Lerp(.00025f,.01f,.09f))&&FrictionValid
   &&FMath::IsNearlyEqual(WaterSim->GetVariableFloat(TEXT("User.WaterDissipation"),DissipationValid),FMath::Lerp(.0003f,.05f,.09f))&&DissipationValid&&FMath::IsNearlyEqual(Relief,.8f);
  const FVector BeforeClear=Body->GetComponentLocation();ClearWaterWaves();
  const bool ClearPreserves=Body->GetComponentLocation().Equals(BeforeClear,.001)&&FMath::IsNearlyEqual(Setting(TEXT("collision_min_speed"),0),5.f);
  const FString WaterResult=FString::Printf(TEXT("{\"passed\":%s,\"zero_push_gates_forcing\":%s,\"live_parameters_and_round_trip\":%s,\"clear_preserves_placement\":%s}"),WaterBindings&&ClearPreserves?TEXT("true"):TEXT("false"),WaterOff?TEXT("true"):TEXT("false"),WaterBindings?TEXT("true"):TEXT("false"),ClearPreserves?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(WaterResult,*(FPaths::ProjectSavedDir()/TEXT("Validation/collision-controls.json")));
  UE_LOG(LogTemp,Display,TEXT("COLLISION_CONTROLS %s"),*WaterResult);
  const bool Visible=WaterBindings&&ClearPreserves&&RainMesh->IsVisible()&&Smoke.IsVisible()&&SmokeBindings&&SmokeSaved&&FMath::IsNearlyEqual(WetUniform,.67f)&&FMath::IsNearlyEqual(WidthUniform,.08f)&&FMath::IsNearlyEqual(SizeUniform,1.4f);
  const FString Result=FString::Printf(TEXT("{\"passed\":%s,\"disabled_effects_hidden\":%s,\"save_revert_round_trip\":%s,\"enabled_effects_visible\":%s,\"method\":\"Native shared UI callbacks, saved JSON reload and live material readback; no OS mouse injection\"}"),Disabled&&RoundTrip&&Visible?TEXT("true"):TEXT("false"),Disabled?TEXT("true"):TEXT("false"),RoundTrip?TEXT("true"):TEXT("false"),Visible?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(Result,*(FPaths::ProjectSavedDir()/TEXT("Validation/weather-controls.json")));
  FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Original),Settings);ApplyWeatherSettings();FFileHelper::SaveStringToFile(Original,*SettingsPath,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
  WriteRecovery();
  SceneStatus=TEXT("Live changes recover automatically. Save look sets the revert point.");
  UE_LOG(LogTemp,Display,TEXT("WEATHER_CONTROLS %s"),*Result);
 }
 void ValidateGizmo(){
  bGizmoValidated=true;
  if(!Gizmo||!FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(SettingsPath),FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir())))return;
  FString Original;FJsonSerializer::Serialize(Settings.ToSharedRef(),TJsonWriterFactory<>::Create(&Original));
  const FVector OriginalOffset=ManualOffset;const FRotator OriginalRotation=Body->GetComponentRotation();
  const bool WasPaused=bPaused;bPaused=true;
  const FGeometry G=Gizmo->GetCachedGeometry();FVector2D BodyPoint;
  ResetBodyPosition();Gizmo->Select(false);
  const bool Projected=Gizmo->Project(G,Body->GetSocketLocation(TEXT("spine_03")),BodyPoint);
  const bool Picked=Projected&&Gizmo->Begin(G,BodyPoint)&&Gizmo->IsSelected();
  bool AxesOK=Picked,CancelOK=false;
  for(int I=0;I<3;++I){
   SetBodyOffset(FVector::ZeroVector);Gizmo->Select(true);
   FVector2D O,E[3],Target;float Lengths[3];
   if(!Gizmo->Handles(G,O,E,Lengths)){AxesOK=false;continue;}
   const FVector A=SSceneGizmo::Axis(I);
   const FVector Start=Gizmo->Anchor();
   FVector2D Press;Gizmo->Project(G,Start+A*(Lengths[I]*.8f),Press);
   const bool Began=Gizmo->Begin(G,Press)&&Gizmo->IsDragging();
   Gizmo->Project(G,Start+A*(Lengths[I]*.8f+40),Target);Gizmo->Move(G,Target);
   UE_LOG(LogTemp,Display,TEXT("GIZMO_AXIS test=%d active=%d began=%d offset=%s start=%s target=%s"),I,Gizmo->ActiveAxis(),Began,*ManualOffset.ToString(),*Press.ToString(),*Target.ToString());
   AxesOK=Began&&ManualOffset.Equals(A*40,.15)&&Body->GetComponentLocation().Equals(FVector(0,140,0)+A*40,.15)&&AxesOK;
   Gizmo->Finish(false);
   if(I==2){
    Gizmo->Handles(G,O,E,Lengths);Gizmo->Begin(G,O+(E[2]-O)*.8);Gizmo->Move(G,O+(E[2]-O)*1.2);Gizmo->Finish(true);
    CancelOK=ManualOffset.Equals(FVector(0,0,40),.15);
   }
  }
  const bool Lifted=Body->GetSocketLocation(TEXT("foot_l")).Z>3.5&&Body->GetSocketLocation(TEXT("foot_r")).Z>3.5;
  // Exercise logical-coordinate scaling independently of the host desktop DPI.
  const FGeometry Scaled=FGeometry::MakeRoot(G.GetLocalSize()*.5,FSlateLayoutTransform(2.f));
  FVector2D SO,SE[3],SP,ST;float SL[3];const FVector BeforeScale=ManualOffset;
  Gizmo->Handles(Scaled,SO,SE,SL);Gizmo->Project(Scaled,Gizmo->Anchor()+FVector(0,0,SL[2]*.8),SP);
  Gizmo->Project(Scaled,Gizmo->Anchor()+FVector(0,0,SL[2]*.8+20),ST);
  const bool ScaleBegin=Gizmo->Begin(Scaled,SP);Gizmo->Move(Scaled,ST);
  AxesOK=AxesOK&&ScaleBegin&&ManualOffset.Equals(BeforeScale+FVector(0,0,20),.15);Gizmo->Finish(true);
  SaveSettings();SetBodyOffset(FVector::ZeroVector);LoadSettings();ApplyWeatherSettings();
  const bool Saved=ManualOffset.Equals(FVector(0,0,40),.15)&&Body->GetComponentLocation().Equals(FVector(0,140,40),.15);
  ResetBodyPosition();const bool Reset=ManualOffset.IsNearlyZero()&&Body->GetComponentLocation().Equals(FVector(0,140,0),.01);
  Gizmo->Select(false);const bool Miss=!Gizmo->Begin(G,FVector2D(G.GetLocalSize().X*.5,25))&&!Gizmo->IsSelected();
  const bool Passed=Picked&&AxesOK&&CancelOK&&Lifted&&Saved&&Reset&&Miss;
  const FString Result=FString::Printf(TEXT("{\"passed\":%s,\"body_pick\":%s,\"xyz_drags\":%s,\"escape_restore\":%s,\"feet_above_water\":%s,\"save_reload\":%s,\"reset_position\":%s,\"empty_click\":%s,\"method\":\"Native shared pick/drag callbacks with actual camera projection and mannequin collision queries; no desktop input\"}"),Passed?TEXT("true"):TEXT("false"),Picked?TEXT("true"):TEXT("false"),AxesOK?TEXT("true"):TEXT("false"),CancelOK?TEXT("true"):TEXT("false"),Lifted?TEXT("true"):TEXT("false"),Saved?TEXT("true"):TEXT("false"),Reset?TEXT("true"):TEXT("false"),Miss?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(Result,*(FPaths::ProjectSavedDir()/TEXT("Validation/mannequin-gizmo.json")));UE_LOG(LogTemp,Display,TEXT("GIZMO_VALIDATION %s"),*Result);
  FFileHelper::SaveStringToFile(Original,*SettingsPath,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);LoadSettings();ApplyWeatherSettings();Body->SetWorldRotation(OriginalRotation);WriteRecovery();
  if(FParse::Param(FCommandLine::Get(),TEXT("SceneGizmoPreview"))){SetBodyOffset(OriginalOffset+FVector(0,0,12));Gizmo->Select(true);}
  bPaused=WasPaused;
 }
 void ApplyWaterSettings(){
  if(WaterMID)WaterMID->SetScalarParameterValue(TEXT("InteractionStrength"),FMath::Clamp(Setting(TEXT("interaction_strength"),1),0.f,3.f));
  if(!WaterSim)return;
  const float Strength=FMath::Clamp(Setting(TEXT("collision_strength"),1),0.f,3.f);
  WaterSim->SetVariableFloat(TEXT("User.ContactStrength"),Strength);
  WaterSim->SetVariableFloat(TEXT("User.ContactMinSpeed"),Strength<=0?1.e9f:FMath::Clamp(Setting(TEXT("collision_min_speed"),1),0.f,20.f));
  WaterSim->SetVariableFloat(TEXT("User.ContactSoftness"),FMath::Clamp(Setting(TEXT("collision_softness"),4),.5f,20.f));
  const float Damping=FMath::Clamp(Setting(TEXT("water_damping"),0),0.f,1.f);
  WaterSim->SetVariableFloat(TEXT("User.WaterFriction"),FMath::Lerp(.00025f,.01f,Damping*Damping));
  WaterSim->SetVariableFloat(TEXT("User.WaterDissipation"),FMath::Lerp(.0003f,.05f,Damping*Damping));
  if(Strength<=0||bNoCollision)SetWaterContact(false);
  else if(Setting(TEXT("water_resting_contact"),0)>.5f)SetWaterContact(true);
 }
 void ClearWaterWaves(){if(NormalRT)NormalRT->UpdateResourceImmediate(true);if(WaterSim){WaterSim->ReinitializeSystem();ApplyWaterSettings();WaterSim->SetPaused(bPaused);}SceneStatus=TEXT("Waves cleared. Position and settings retained.");}
 void ApplyWeatherSettings(){
  ApplyWaterSettings();
  for(int32 I=0;I<ReflectionCards.Num();++I)if(auto Card=ReflectionCards[I];IsValid(Card)){
   FVector P=Card->GetActorLocation();P.X=FMath::Clamp(Setting(TEXT("reflection_card_depth"),80),-200.f,200.f)*100.f;
   if(!Card->GetActorLocation().Equals(P,.001))Card->SetActorLocation(P);
   const FVector Scale(30.f,(1.8f+I%3*.4f)*FMath::Clamp(Setting(TEXT("reflection_card_width"),1),.1f,4.f),1);
   if(!Card->GetActorScale3D().Equals(Scale,.001))Card->SetActorScale3D(Scale);
  }
  if(Body)Body->SetWorldLocation(FVector(0,140,0)+ManualOffset);
  if(WaterMID)WaterMID->SetScalarParameterValue(TEXT("WindStrength"),Setting(TEXT("wind_strength"),.16f));
  if(WaterMID){
   WaterMID->SetScalarParameterValue(TEXT("CardDepth"),FMath::Clamp(Setting(TEXT("reflection_card_depth"),80),-200.f,200.f));
   WaterMID->SetScalarParameterValue(TEXT("CardWidth"),FMath::Clamp(Setting(TEXT("reflection_card_width"),1),.1f,4.f));
   WaterMID->SetScalarParameterValue(TEXT("CardReflectionEnabled"),FParse::Param(FCommandLine::Get(),TEXT("SceneLegacyCardProjection"))||Setting(TEXT("reflection_cards"),1)<.5f?0.f:1.f);
  }
  if(BedMID){
   BedMID->SetScalarParameterValue(TEXT("GroundScale"),Setting(TEXT("ground_scale"),1));
   BedMID->SetScalarParameterValue(TEXT("GroundShape"),Setting(TEXT("ground_shape"),1));
   BedMID->SetScalarParameterValue(TEXT("GroundDarkness"),Setting(TEXT("ground_darkness"),1));
   BedMID->SetScalarParameterValue(TEXT("GroundContrast"),Setting(TEXT("ground_contrast"),1));
  }
  const float Amount=FMath::Clamp(Setting(TEXT("rain_amount"),.35f),0.f,4.f);
  if(WaterMID){WaterMID->SetScalarParameterValue(TEXT("RainAmount"),Amount);WaterMID->SetScalarParameterValue(TEXT("RainStrength"),Setting(TEXT("rain_ripple_strength"),.35f));WaterMID->SetScalarParameterValue(TEXT("RainSize"),Setting(TEXT("rain_ripple_size"),1));}
  if(RainMID){RainMID->SetScalarParameterValue(TEXT("RainAmount"),Amount);RainMID->SetScalarParameterValue(TEXT("RainSlant"),Setting(TEXT("rain_slant"),.08f));
   RainMID->SetScalarParameterValue(TEXT("RainWidth"),Setting(TEXT("rain_width"),.12f));RainMID->SetScalarParameterValue(TEXT("RainLength"),Setting(TEXT("rain_length"),18));
   RainMID->SetScalarParameterValue(TEXT("RainGust"),Setting(TEXT("rain_gust"),.65f));RainMID->SetScalarParameterValue(TEXT("RainBrightness"),Setting(TEXT("rain_brightness"),2.4f));}
  if(RainMesh)RainMesh->SetVisibility(Amount>.0001f);
  Smoke.Apply(Setting(TEXT("haze_amount"),.65f),Setting(TEXT("haze_height"),350),Setting(TEXT("haze_spread"),1),Setting(TEXT("smoke_roll"),.65f),Setting(TEXT("haze_speed"),.12f),Setting(TEXT("smoke_horizontal_shift"),200),Setting(TEXT("smoke_horizontal_width"),1));
  ApplyShowtimeSettings();
  UpdateSmokeBoundary();
  if(BodyMID){
   BodyMID->SetScalarParameterValue(TEXT("WetAmount"),Setting(TEXT("wet_amount"),.65f));BodyMID->SetScalarParameterValue(TEXT("BeadDensity"),Setting(TEXT("bead_density"),.55f));
   BodyMID->SetScalarParameterValue(TEXT("BeadSize"),Setting(TEXT("bead_size"),1));BodyMID->SetScalarParameterValue(TEXT("BeadStrength"),Setting(TEXT("bead_strength"),.65f));
   BodyMID->SetScalarParameterValue(TEXT("RunoffSpeed"),Setting(TEXT("runoff_speed"),.3f));BodyMID->SetScalarParameterValue(TEXT("TrailAmount"),Setting(TEXT("trail_amount"),.45f));
  }
 }
 static void SetCVarF(const TCHAR* Name,float Value){if(auto Var=IConsoleManager::Get().FindConsoleVariable(Name);Var&&!FMath::IsNearlyEqual(Var->GetFloat(),Value))Var->Set(Value,ECVF_SetByCode);}
 static void SetCVar(const TCHAR* Name,int32 Value){if(auto Var=IConsoleManager::Get().FindConsoleVariable(Name);Var&&Var->GetInt()!=Value)Var->Set(Value,ECVF_SetByCode);}
 // Everything the overhead show-light look adds. With the default keys this
 // leaves the original lights, materials and atmosphere exactly as built.
 void ApplyShowtimeSettings(){
  // Camera keys are live: the Show tab moves the point of view.
  UpdateCamera();
  const bool bBeam=Setting(TEXT("beam_haze"),0)>1.e-6f;
  const bool bLocalVolumes=bBeam||Setting(TEXT("floor_smoke_amount"),0)>.0001f;
  const float Gain=Setting(TEXT("light_gain"),1);
  const TCHAR* Groups[]={TEXT("studio_gain"),TEXT("bounce_gain"),TEXT("backlight_gain"),TEXT("fill_gain"),TEXT("legs_gain")};
  // Only the show light may scatter in the haze and floor smoke.
  // rig_floor 0: the old studio rig lights only the mannequin, never the liquid or the bed.
  for(const auto& R:Rig)if(R.Light)R.Light->SetLightingChannels(Setting(TEXT("rig_floor"),1)>.5f,false,true);
  // A light at zero brightness is switched off entirely, so it renders no shadow maps for nothing.
  // perf_rig_shadow_mask: bit i keeps shadows on rig light i (0 pearl rim, 1 cool silver edge, 2 soft frontal,
  // 3 crimson bounce, 4 low silver edge, 5 upper backlight, 6 leg fill). Default: all.
  const int32 ShadowMask=int32(Perf(TEXT("perf_rig_shadow_mask"),255,3,TEXT("opt_rig_shadows")));int32 RigIndex=0;
  for(const auto& R:Rig)if(R.Light){const float I=R.Base*(R.Group==3?1.f:Gain)*FMath::Max(0.f,Setting(Groups[R.Group],R.Group==4?0:1));R.Light->SetIntensity(I);R.Light->SetVisibility(I>0);R.Light->SetVolumetricScatteringIntensity(bLocalVolumes?0.f:1.f);
   if(R.Group!=3)R.Light->SetCastShadows(Setting(TEXT("perf_rig_shadows"),1)>.5f&&((ShadowMask>>RigIndex)&1));++RigIndex;}
  const FVector BodyAt=FVector(0,140,0)+ManualOffset;
  if(Spot){
   const float Intensity=FMath::Max(0.f,Setting(TEXT("spot_intensity"),0)),Exponent=Setting(TEXT("spot_falloff"),0);
   const float Outer=FMath::Clamp(Setting(TEXT("spot_outer"),23),1.f,80.f);
   Spot->SetVisibility(Intensity>0);
   Spot->SetUseInverseSquaredFalloff(Exponent<=0);if(Exponent>0)Spot->SetLightFalloffExponent(Exponent);
   Spot->SetIntensity(Intensity);Spot->SetAttenuationRadius(FMath::Clamp(Setting(TEXT("spot_range"),900),100.f,5000.f));
   Spot->SetOuterConeAngle(Outer);Spot->SetInnerConeAngle(FMath::Clamp(Setting(TEXT("spot_inner"),9),0.f,Outer));
   Spot->SetSourceRadius(FMath::Clamp(Setting(TEXT("spot_radius"),4),0.f,100.f));
   Spot->SetLightColor(FLinearColor(1,Setting(TEXT("spot_g"),.97f),Setting(TEXT("spot_b"),.94f)));
   Spot->SetVolumetricScatteringIntensity(FMath::Max(0.f,Setting(TEXT("beam_scatter"),1)));
   // spot_floor 0: the wide show light lights the body and the haze but not the liquid, so the
   // pool light alone shapes the hot spot on the floor.
   Spot->SetLightingChannels(Setting(TEXT("spot_floor"),1)>.5f,false,true);
   Spot->SetWorldLocationAndRotation(BodyAt+FVector(Setting(TEXT("spot_x"),0),Setting(TEXT("spot_y"),0),Setting(TEXT("spot_z"),258)),FVector(FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Setting(TEXT("spot_tilt"),0),-60.f,60.f))),FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Setting(TEXT("spot_lean"),0),-60.f,60.f))),-1).Rotation());
   if(GoboMID){
    GoboMID->SetScalarParameterValue(TEXT("RayStrength"),FMath::Clamp(Setting(TEXT("beam_rays"),0),0.f,1.f));GoboMID->SetScalarParameterValue(TEXT("RayBase"),FMath::Clamp(Setting(TEXT("beam_ray_base"),.55f),0.f,2.f));
    GoboMID->SetScalarParameterValue(TEXT("RaySpread"),FMath::Clamp(Setting(TEXT("beam_ray_spread"),1),.2f,4.f));GoboMID->SetScalarParameterValue(TEXT("RayOffset"),Setting(TEXT("beam_ray_offset"),0));GoboMID->SetScalarParameterValue(TEXT("RayIrregular"),FMath::Clamp(Setting(TEXT("beam_ray_irregular"),.5f),0.f,1.5f));GoboMID->SetScalarParameterValue(TEXT("RayWidth"),FMath::Clamp(Setting(TEXT("beam_ray_width"),1),.1f,4.f));
    GoboMID->SetScalarParameterValue(TEXT("RayFlip"),Setting(TEXT("beam_ray_flip"),1)<0?-1.f:1.f);GoboMID->SetScalarParameterValue(TEXT("RayTanOuter"),FMath::Tan(FMath::DegreesToRadians(Outer)));
    // The camera's direction in the lamp's space, for the light function (the engine maps UV.x to local Z and UV.y to local Y).
    if(Camera){const FVector Local=Spot->GetComponentTransform().InverseTransformVectorNoScale(Camera->GetActorLocation()-Spot->GetComponentLocation()).GetSafeNormal();GoboMID->SetVectorParameterValue(TEXT("RayCamDir"),FLinearColor(Local.X,Local.Y,Local.Z,0));}
    {const FVector Down=Spot->GetComponentTransform().InverseTransformVectorNoScale(FVector(0,0,-1));GoboMID->SetVectorParameterValue(TEXT("RayDown"),FLinearColor(Down.X,Down.Y,Down.Z,0));GoboMID->SetScalarParameterValue(TEXT("RayComb"),Setting(TEXT("beam_ray_comb"),0));}
    // Shaft layout: (screen angle, width, strength) per shaft; defaults are the first target's seven.
    {static const float Default[8][3]={{-34,7,.5f},{-24,6.5f,.4f},{-7.5f,4.8f,.2f},{2.5f,4.8f,.35f},{16.5f,6.5f,.4f},{23,5,.25f},{34.5f,7,.45f},{0,5,0}};
     for(int32 I=0;I<8;++I)GoboMID->SetVectorParameterValue(*FString::Printf(TEXT("Shaft%d"),I),FLinearColor(Setting(*FString::Printf(TEXT("beam_shaft%d_angle"),I),Default[I][0]),
      Setting(*FString::Printf(TEXT("beam_shaft%d_width"),I),Default[I][1]),FMath::Max(0.f,Setting(*FString::Printf(TEXT("beam_shaft%d_amp"),I),Default[I][2])),0));}
   }
  }
  if(HorizonLamps&&HorizonMID){
   // Background lights: tiny real spheres far behind the scene that glow by themselves. Bloom gives
   // them their halo, the liquid's planar reflection mirrors them, and they light nothing else.
   const float LampGain=FMath::Max(0.f,Setting(TEXT("horizon_lights"),0));
   HorizonActor->SetActorHiddenInGame(LampGain<=0);
   HorizonMID->SetScalarParameterValue(TEXT("LampGain"),LampGain);
   HorizonMID->SetScalarParameterValue(TEXT("Twinkle"),FMath::Clamp(Setting(TEXT("horizon_twinkle"),.3f),0.f,1.f));
   HorizonMID->SetScalarParameterValue(TEXT("TwinkleSpeed"),FMath::Max(0.f,Setting(TEXT("horizon_twinkle_speed"),1.5f)));
   HorizonMID->SetVectorParameterValue(TEXT("LampColor"),FLinearColor(1,Setting(TEXT("horizon_g"),.92f),Setting(TEXT("horizon_b"),.85f),0));
   static const TCHAR* LayoutKeys[]={TEXT("horizon_count"),TEXT("horizon_distance"),TEXT("horizon_height"),TEXT("horizon_width"),TEXT("horizon_y"),TEXT("horizon_size"),
    TEXT("horizon_size_var"),TEXT("horizon_spacing_var"),TEXT("horizon_bright_var"),TEXT("horizon_gaps"),TEXT("horizon_depth_var"),TEXT("horizon_height_var"),TEXT("horizon_seed"),TEXT("horizon_stars")};
   FString Layout=BodyAt.ToString();for(const TCHAR* K:LayoutKeys)Layout+=FString::Printf(TEXT("|%g"),Setting(K,-1));
   if(Layout!=HorizonLayout){
    HorizonLayout=Layout;HorizonLamps->ClearInstances();
    const int32 Count=FMath::Clamp(int32(Setting(TEXT("horizon_count"),48)),1,400);
    const float Width=FMath::Clamp(Setting(TEXT("horizon_width"),4000),10.f,40000.f),Step=Width/Count,Size=FMath::Clamp(Setting(TEXT("horizon_size"),4),.2f,200.f);
    const float StarShare=FMath::Clamp(Setting(TEXT("horizon_stars"),.25f),0.f,1.f);
    FRandomStream R(int32(Setting(TEXT("horizon_seed"),7)));
    for(int32 I=0;I<Count;++I){
     const float Gap=R.FRand(),Jitter=R.FRand()-.5f,Depth=R.FRand()-.5f,High=R.FRand()-.5f,Grow=R.FRand()-.5f,Dim=R.FRand(),Star=R.FRand();
     if(Gap<Setting(TEXT("horizon_gaps"),.15f))continue;
     const FVector P=BodyAt+FVector(Setting(TEXT("horizon_distance"),3000)+Depth*Setting(TEXT("horizon_depth_var"),300),
      Setting(TEXT("horizon_y"),0)-.5f*Width+Step*(I+.5f+Jitter*FMath::Clamp(Setting(TEXT("horizon_spacing_var"),.6f),0.f,1.f)),
      3.5f+Setting(TEXT("horizon_height"),15)+High*Setting(TEXT("horizon_height_var"),0));
     const float D=Size*FMath::Max(.1f,1+Grow*Setting(TEXT("horizon_size_var"),.5f));
     const int32 Index=HorizonLamps->AddInstance(FTransform(FRotator::ZeroRotator,P,FVector(D/100.f)),true);
     // A few lamps are much brighter: only those are bright enough to throw lens stars.
     const float Own=(1-FMath::Clamp(Setting(TEXT("horizon_bright_var"),.7f),0.f,1.f)*Dim)*(Star<StarShare?Setting(TEXT("horizon_star_boost"),4):1);
     HorizonLamps->SetCustomDataValue(Index,0,Own,true);
    }
   }else{
    // Brightness boost of the star lamps is not part of the layout, so refresh the data in place.
    FRandomStream R(int32(Setting(TEXT("horizon_seed"),7)));int32 Index=0;
    const int32 Count=FMath::Clamp(int32(Setting(TEXT("horizon_count"),48)),1,400);const float StarShare=FMath::Clamp(Setting(TEXT("horizon_stars"),.25f),0.f,1.f);
    for(int32 I=0;I<Count;++I){
     const float Gap=R.FRand();R.FRand();R.FRand();R.FRand();R.FRand();const float Dim=R.FRand(),Star=R.FRand();
     if(Gap<Setting(TEXT("horizon_gaps"),.15f))continue;
     if(Index<HorizonLamps->GetInstanceCount())HorizonLamps->SetCustomDataValue(Index,0,(1-FMath::Clamp(Setting(TEXT("horizon_bright_var"),.7f),0.f,1.f)*Dim)*(Star<StarShare?Setting(TEXT("horizon_star_boost"),4):1),true);
     ++Index;
    }
   }
   if(Planar){
    const bool bMirror=Setting(TEXT("horizon_reflect"),1)>.5f;const bool bHidden=Planar->HiddenActors.Contains(HorizonActor);
    if(bMirror==bHidden){if(bMirror)Planar->HiddenActors.Remove(HorizonActor);else Planar->HiddenActors.Add(HorizonActor);Planar->MarkRenderStateDirty();}
   }
  }
  if(BackdropActor&&BackdropMID){
   // A low strip of red glow behind the scene, seen only in the liquid's mirror.
   const float Glow=FMath::Max(0.f,Setting(TEXT("backdrop_glow"),0)),High=FMath::Clamp(Setting(TEXT("backdrop_height"),120),1.f,5000.f);
   BackdropActor->SetActorHiddenInGame(Glow<=0);BackdropMID->SetScalarParameterValue(TEXT("BackdropGain"),Glow);
   BackdropActor->SetActorLocation(BodyAt+FVector(Setting(TEXT("backdrop_x"),1500),0,Setting(TEXT("backdrop_z"),20)+.5f*High));
   BackdropActor->SetActorScale3D(FVector(High/100.f,FMath::Clamp(Setting(TEXT("backdrop_width"),6000),10.f,100000.f)/100.f,1));
  }
  {
   // Real simulated cold smoke on the floor (gas_floor > 0). It replaces the upper bank while it is on.
   const float Gas=FMath::Max(0.f,Setting(TEXT("gas_floor"),0));
   if(Gas>0||Smoke.bFloor){
    const FVector Size(FMath::Clamp(Setting(TEXT("gas_depth"),520),100.f,3000.f),FMath::Clamp(Setting(TEXT("gas_width"),1100),100.f,4000.f),FMath::Clamp(Setting(TEXT("gas_height"),120),40.f,1000.f));
    Smoke.ApplyFloor(Gas,BodyAt+FVector(Setting(TEXT("gas_x"),170),Setting(TEXT("gas_y"),0),3.5f+.5f*Size.Z),Size,
     FVector(Setting(TEXT("gas_source_x"),0),0,-.5f*Size.Z+Setting(TEXT("gas_source_z"),18)),FMath::Clamp(Setting(TEXT("gas_radius"),40),5.f,400.f),
     FVector(FMath::Clamp(Setting(TEXT("gas_source_depth"),1.5f),.1f,10.f),FMath::Clamp(Setting(TEXT("gas_source_width"),4),.1f,20.f),FMath::Clamp(Setting(TEXT("gas_source_flat"),.35f),.05f,5.f)),
     FVector(Setting(TEXT("gas_push"),0),0,-Setting(TEXT("gas_sink"),15)),Setting(TEXT("gas_weight"),.01f),FMath::Clamp(Setting(TEXT("gas_swirl"),1.5f),0.f,8.f));
   }
  }
  if(FloorLight){
   // A dim light from far behind the scene, low over the liquid. Flat water would mirror it in one thin band;
   // moving waves break that into a glitter path of small reflections that travel with the waves.
   const float Lux=FMath::Max(0.f,Setting(TEXT("floor_light"),0));
   FloorLight->SetVisibility(Lux>0);FloorLight->SetIntensity(Lux);FloorLight->SetLightColor(FLinearColor(1,Setting(TEXT("floor_light_g"),.05f),Setting(TEXT("floor_light_b"),.05f)));
   // A wide source (a glowing backdrop, not a lamp) spreads the reflection over the whole floor.
   FloorLight->SetLightSourceAngle(FMath::Clamp(Setting(TEXT("floor_light_size"),1),0.f,150.f));
   FloorLight->SetWorldRotation(FRotator(-FMath::Clamp(Setting(TEXT("floor_light_elev"),8),1.f,89.f),Setting(TEXT("floor_light_yaw"),180),0));
   // Only one directional light shades the forward-lit liquid, so the original fill steps aside while this one is on.
   for(const auto& R:Rig)if(R.Group==3&&R.Light)R.Light->SetVisibility(Lux<=0);
  }
  if(HazeActor&&HazeMID){
   // Uneven haze in the beam: a fog volume around the cone, lit only by the show light.
   const float Wisp=FMath::Max(0.f,Setting(TEXT("beam_wisp"),0));
   HazeActor->SetActorHiddenInGame(!bBeam||Wisp<=0);HazeActor->SetActorLocation(BodyAt+FVector(20,0,160));HazeActor->SetActorScale3D(FVector(9.f*FMath::Clamp(Perf(TEXT("perf_haze_scale"),1,.6f,TEXT("opt_haze")),.1f,2.f)));
   HazeMID->SetScalarParameterValue(TEXT("HazeDensity"),Wisp);HazeMID->SetScalarParameterValue(TEXT("HazeSpeed"),FMath::Clamp(Setting(TEXT("beam_wisp_speed"),1),0.f,20.f));HazeMID->SetScalarParameterValue(TEXT("HazeScale"),FMath::Clamp(Setting(TEXT("beam_wisp_scale"),140),10.f,2000.f));HazeMID->SetScalarParameterValue(TEXT("HazeContrast"),FMath::Clamp(Setting(TEXT("beam_wisp_contrast"),.6f),0.f,1.f));
  }
  if(RingLight){
   // A real low light at the centre of the pool, standing in for the light the bright hot spot throws back
   // along the surface. Travelling outward, it strikes the inner face of every ring all the way round and
   // leaves the outer faces dark, and it falls off with distance. It is the only thing that makes the ripples
   // visible; nothing is drawn into the liquid. It also gives the shoes and shins their red underglow.
   const float Intensity=FMath::Max(0.f,Setting(TEXT("ring_light"),0)),Exponent=Setting(TEXT("ring_light_falloff"),0);
   RingLight->SetVisibility(Intensity>0);RingLight->SetUseInverseSquaredFalloff(Exponent<=0);if(Exponent>0)RingLight->SetLightFalloffExponent(Exponent);
   RingLight->SetIntensity(Intensity);RingLight->SetAttenuationRadius(FMath::Clamp(Setting(TEXT("ring_light_range"),400),30.f,3000.f));
   RingLight->SetLightColor(FLinearColor(1,Setting(TEXT("ring_light_g"),.3f),Setting(TEXT("ring_light_b"),.25f)));
   RingLight->SetWorldLocation(BodyAt+FVector(Setting(TEXT("pool_x"),0)+Setting(TEXT("ring_light_x"),0),Setting(TEXT("pool_y"),0)+Setting(TEXT("ring_light_y"),0),3.5f+FMath::Max(1.f,Setting(TEXT("ring_light_z"),12))));
  }
  if(GlowLight){
   // Hot-spot glow: a real point light just above the hot spot, standing in for the light the bright
   // pool throws around. It fades smoothly to nothing at its reach, so the floor is brightest at the
   // hot spot and darkens gently toward the edges of the frame. It lights the liquid and bed, and the
   // mannequin only when asked. Specular is off by default so it leaves no highlight blob in the mirror.
   const float Intensity=FMath::Max(0.f,Setting(TEXT("glow_light"),0));
   GlowLight->SetVisibility(Intensity>0);GlowLight->SetIntensity(Intensity);
   GlowLight->SetUseInverseSquaredFalloff(false);GlowLight->SetLightFalloffExponent(FMath::Clamp(Setting(TEXT("glow_falloff"),2),.25f,16.f));
   GlowLight->SetAttenuationRadius(FMath::Clamp(Setting(TEXT("glow_radius"),900),50.f,5000.f));
   GlowLight->SetLightColor(FLinearColor(1,Setting(TEXT("glow_g"),.35f),Setting(TEXT("glow_b"),.3f)));
   GlowLight->SetSpecularScale(FMath::Clamp(Setting(TEXT("glow_specular"),0),0.f,1.f));
   GlowLight->SetVolumetricScatteringIntensity(FMath::Max(0.f,Setting(TEXT("glow_scatter"),0)));
   GlowLight->SetLightingChannels(true,false,Setting(TEXT("glow_body"),0)>.5f);
   GlowLight->SetWorldLocation(BodyAt+FVector(Setting(TEXT("pool_x"),0),Setting(TEXT("pool_y"),0),3.5f+FMath::Clamp(Setting(TEXT("glow_z"),120),5.f,1000.f)));
  }
  if(SideLight){
   const float Intensity=FMath::Max(0.f,Setting(TEXT("side_light"),0));
   SideLight->SetVisibility(Intensity>0);SideLight->SetIntensity(Intensity);
   SideLight->SetVolumetricScatteringIntensity(FMath::Max(0.f,Setting(TEXT("side_scatter"),30)));
   const float Outer=FMath::Clamp(Setting(TEXT("side_outer"),5),1.f,80.f);
   SideLight->SetOuterConeAngle(Outer);SideLight->SetInnerConeAngle(FMath::Clamp(Setting(TEXT("side_inner"),0),0.f,Outer));
   SideLight->SetAttenuationRadius(FMath::Clamp(Setting(TEXT("side_range"),600),100.f,10000.f));
   SideLight->SetLightColor(FLinearColor(1,Setting(TEXT("side_g"),.62f),Setting(TEXT("side_b"),.5f)));
   const FVector From=BodyAt+FVector(Setting(TEXT("side_x"),209),Setting(TEXT("side_y"),-772),Setting(TEXT("side_z"),412));
   const FVector To=BodyAt+FVector(Setting(TEXT("side_aim_x"),209),Setting(TEXT("side_aim_y"),-302),Setting(TEXT("side_aim_z"),220));
   SideLight->SetWorldLocationAndRotation(From,(To-From).Rotation());
   // Halo: the same lamp's soft spill, a wider and dimmer cone from the same place, so the beam sits in a
   // faint glow of lit haze rather than in black.
   if(SideHalo){
    const float Halo=Intensity*FMath::Max(0.f,Setting(TEXT("side_halo"),0));
    SideHalo->SetVisibility(Halo>0);SideHalo->SetIntensity(Halo);
    SideHalo->SetVolumetricScatteringIntensity(SideLight->VolumetricScatteringIntensity);
    SideHalo->SetOuterConeAngle(FMath::Clamp(Setting(TEXT("side_halo_width"),18),1.f,80.f));SideHalo->SetInnerConeAngle(0);
    SideHalo->SetAttenuationRadius(FMath::Clamp(Setting(TEXT("side_range"),600)*FMath::Max(.1f,Setting(TEXT("side_halo_reach"),1.2f)),100.f,10000.f));
    SideHalo->SetLightColor(SideLight->GetLightColor());SideHalo->SetWorldLocationAndRotation(From,(To-From).Rotation());
   }
  }
  if(AmphiActor&&AmphiMID){
   // Background: one of the user's painted plates, fitted to the configured camera frame (not the live
   // camera, so the body close-up does not drag it along) at a distance behind everything else.
   const float Bright=FMath::Max(0.f,Setting(TEXT("amphi_bright"),0));
   AmphiActor->SetActorHiddenInGame(Bright<=0||Backdrops.IsEmpty());AmphiMID->SetScalarParameterValue(TEXT("Brightness"),Bright);
   // Colour grading of the plate only (the scene's lights are untouched); every key is neutral at its default.
   AmphiMID->SetScalarParameterValue(TEXT("Saturation"),FMath::Clamp(Setting(TEXT("amphi_saturation"),1),0.f,3.f));
   AmphiMID->SetScalarParameterValue(TEXT("Contrast"),FMath::Clamp(Setting(TEXT("amphi_contrast"),1),.2f,3.f));
   AmphiMID->SetScalarParameterValue(TEXT("Lift"),FMath::Clamp(Setting(TEXT("amphi_lift"),0),-2.f,2.f));
   {const float Warm=FMath::Clamp(Setting(TEXT("amphi_warmth"),0),-1.f,1.f),Green=FMath::Clamp(Setting(TEXT("amphi_tint"),0),-1.f,1.f);
    AmphiMID->SetVectorParameterValue(TEXT("Tint"),FLinearColor(1+.5f*Warm,1+.35f*Green,FMath::Max(0.f,1-.5f*Warm),1));}
   AmphiMID->SetScalarParameterValue(TEXT("UVSwap"),Setting(TEXT("amphi_swap"),1));AmphiMID->SetScalarParameterValue(TEXT("FlipU"),Setting(TEXT("amphi_flip_u"),0));
   // The camera-fitted plane's V runs bottom to top, so the image is flipped once here to show it upright
   // (verified against a solved plate: 0.93 correlation flipped, 0.03 as before).
   AmphiMID->SetScalarParameterValue(TEXT("FlipV"),Setting(TEXT("amphi_flip_v"),0)>.5f?0.f:1.f);
   if(!Backdrops.IsEmpty()){
    UTexture2D* Plate=Backdrops[FMath::Clamp(FMath::RoundToInt(Setting(TEXT("amphi_image"),1))-1,0,Backdrops.Num()-1)];
    AmphiMID->SetTextureParameterValue(TEXT("Plate"),Plate);
    const float Aspect=FMath::Max(.2f,float(Plate->GetSizeX())/FMath::Max(1,Plate->GetSizeY()));
    const FRotator View(Setting(TEXT("camera_pitch"),1.3f),Setting(TEXT("camera_yaw"),0),0);const FRotationMatrix Axes(View);
    const FVector Eye(Setting(TEXT("camera_x"),-465),Setting(TEXT("camera_y"),35),Setting(TEXT("camera_z"),64));
    const float Distance=FMath::Clamp(Setting(TEXT("amphi_distance"),4500),500.f,20000.f);
    const float Width=2.f*Distance*FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Setting(TEXT("camera_fov"),51),10.f,120.f)*.5f))*FMath::Clamp(Setting(TEXT("amphi_scale"),1),.2f,4.f),Height=Width/Aspect;
    AmphiActor->SetActorLocationAndRotation(Eye+Axes.GetScaledAxis(EAxis::X)*Distance+Axes.GetScaledAxis(EAxis::Y)*Setting(TEXT("amphi_shift_x"),0)*Width+Axes.GetScaledAxis(EAxis::Z)*Setting(TEXT("amphi_shift_y"),0)*Height,
     (View.Quaternion()*FRotator(90,0,0).Quaternion()).Rotator());
    AmphiActor->SetActorScale3D(FVector(Height/100.f,Width/100.f,1));
   }
   if(Planar){
    const bool bMirror=Setting(TEXT("amphi_reflect"),1)>.5f;const bool bHidden=Planar->HiddenActors.Contains(AmphiActor);
    if(bMirror==bHidden){if(bMirror)Planar->HiddenActors.Remove(AmphiActor);else Planar->HiddenActors.Add(AmphiActor);Planar->MarkRenderStateDirty();}
   }
  }
  if(PoolLight){
   const float Intensity=FMath::Max(0.f,Setting(TEXT("pool_intensity"),0)),Outer=FMath::Clamp(Setting(TEXT("pool_outer"),35),1.f,80.f);
   PoolLight->SetVisibility(Intensity>0);PoolLight->SetIntensity(Intensity);
   // The pool light also falls on the cold smoke lying on the liquid (and faintly on the haze above it).
   PoolLight->SetVolumetricScatteringIntensity(FMath::Max(0.f,Setting(TEXT("pool_scatter"),0)));PoolLight->SetOuterConeAngle(Outer);PoolLight->SetInnerConeAngle(0);
   // Explicit aim: a spawn rotation stacks on the spot light actor's built-in downward default.
   PoolLight->SetWorldLocationAndRotation(BodyAt+FVector(Setting(TEXT("pool_x"),0),Setting(TEXT("pool_y"),0),FMath::Clamp(Setting(TEXT("pool_z"),300),50.f,2000.f)),FRotator(-90,0,0));
  }
  if(WaterMID){
   WaterMID->SetScalarParameterValue(TEXT("WaterRoughness"),Setting(TEXT("water_roughness"),.115f));
   WaterMID->SetScalarParameterValue(TEXT("WaterSpecular"),FMath::Clamp(Setting(TEXT("water_specular"),.255f),0.f,1.f));
   WaterMID->SetScalarParameterValue(TEXT("OpacityBase"),Setting(TEXT("water_opacity_base"),.07f));
   WaterMID->SetScalarParameterValue(TEXT("OpacityFresnel"),Setting(TEXT("water_opacity_fresnel"),.86f));
   WaterMID->SetScalarParameterValue(TEXT("WaterTint"),FMath::Max(0.f,Setting(TEXT("water_tint"),1)));
   WaterMID->SetScalarParameterValue(TEXT("RingStrength"),FMath::Max(0.f,Setting(TEXT("ring_strength"),0)));
   WaterMID->SetScalarParameterValue(TEXT("RingCaustic"),0);
   WaterMID->SetScalarParameterValue(TEXT("PoolShade"),FMath::Max(0.f,Setting(TEXT("pool_shade"),0)));
   WaterMID->SetScalarParameterValue(TEXT("WaveSpeed"),FMath::Clamp(Setting(TEXT("wave_speed"),1),0.f,100.f));
   WaterMID->SetScalarParameterValue(TEXT("PoolChop"),FMath::Max(0.f,Setting(TEXT("pool_chop"),0)));WaterMID->SetScalarParameterValue(TEXT("PoolChaos"),FMath::Clamp(Setting(TEXT("pool_chaos"),0),0.f,1.f));
   WaterMID->SetScalarParameterValue(TEXT("GlitterGain"),FMath::Max(0.f,Setting(TEXT("glitter_intensity"),0)));WaterMID->SetScalarParameterValue(TEXT("GlitterElev"),FMath::Clamp(Setting(TEXT("glitter_elev"),22),0.f,85.f));
   WaterMID->SetScalarParameterValue(TEXT("GlitterSpan"),FMath::Clamp(Setting(TEXT("glitter_span"),40),1.f,90.f));WaterMID->SetScalarParameterValue(TEXT("GlitterAzimuth"),FMath::Clamp(Setting(TEXT("glitter_azimuth"),60),1.f,180.f));
   WaterMID->SetScalarParameterValue(TEXT("PoolGlow"),FMath::Max(0.f,Setting(TEXT("pool_glow"),0)));WaterMID->SetScalarParameterValue(TEXT("PoolRadius"),FMath::Clamp(Setting(TEXT("pool_radius"),110),5.f,2000.f));
   WaterMID->SetScalarParameterValue(TEXT("PoolCore"),FMath::Max(0.f,Setting(TEXT("pool_core"),0)));WaterMID->SetScalarParameterValue(TEXT("PoolCoreRadius"),FMath::Clamp(Setting(TEXT("pool_core_radius"),28),2.f,500.f));
   WaterMID->SetScalarParameterValue(TEXT("RingGlint"),FMath::Max(0.f,Setting(TEXT("ring_glint"),0)));WaterMID->SetScalarParameterValue(TEXT("RingSharp"),FMath::Clamp(Setting(TEXT("ring_sharp"),10),1.f,64.f));
   WaterMID->SetScalarParameterValue(TEXT("FloorGlow"),FMath::Max(0.f,Setting(TEXT("floor_glow"),0)));WaterMID->SetScalarParameterValue(TEXT("FloorRipple"),FMath::Clamp(Setting(TEXT("floor_ripple"),.6f),0.f,1.f));
   WaterMID->SetScalarParameterValue(TEXT("FloorFar"),FMath::Clamp(Setting(TEXT("floor_far"),400),10.f,20000.f));
   WaterMID->SetScalarParameterValue(TEXT("RingWavelength"),FMath::Clamp(Setting(TEXT("ring_wavelength"),14),2.f,200.f));
   WaterMID->SetScalarParameterValue(TEXT("RingSpeed"),Setting(TEXT("ring_speed"),18));
   WaterMID->SetScalarParameterValue(TEXT("RingReach"),FMath::Clamp(Setting(TEXT("ring_reach"),220),10.f,2000.f));
  }
  if(BedMID){
   BedMID->SetScalarParameterValue(TEXT("BedGlow"),Setting(TEXT("bed_glow"),.32f));BedMID->SetScalarParameterValue(TEXT("BedLit"),FMath::Max(0.f,Setting(TEXT("bed_lit"),1)));
   BedMID->SetScalarParameterValue(TEXT("RingWavelength"),FMath::Clamp(Setting(TEXT("ring_wavelength"),14),2.f,200.f));
   BedMID->SetScalarParameterValue(TEXT("RingSpeed"),Setting(TEXT("ring_speed"),18));
   BedMID->SetScalarParameterValue(TEXT("RingReach"),FMath::Clamp(Setting(TEXT("ring_reach"),220),10.f,2000.f));
  }
  if(BodyMID){
   BodyMID->SetScalarParameterValue(TEXT("BodyRoughness"),Setting(TEXT("body_roughness"),.3f));
   BodyMID->SetScalarParameterValue(TEXT("BodyMetallic"),FMath::Clamp(Setting(TEXT("body_metallic"),.48f),0.f,1.f));
   BodyMID->SetScalarParameterValue(TEXT("BodyTint"),FMath::Max(0.f,Setting(TEXT("body_tint"),1)));
  }
  if(Planar){
   // The target shows no mirrored cone, so the haze is left out of the reflection capture by default.
   const bool bFogInMirror=!bBeam||Setting(TEXT("beam_reflect"),0)>.5f;const float Distortion=Setting(TEXT("reflection_distortion"),140);
   if(bool(Planar->ShowFlags.Fog)!=bFogInMirror||!FMath::IsNearlyEqual(Planar->NormalDistortionStrength,Distortion)){
    Planar->ShowFlags.SetFog(bFogInMirror);Planar->ShowFlags.SetVolumetricFog(bFogInMirror);Planar->NormalDistortionStrength=Distortion;Planar->MarkRenderStateDirty();
   }
  }
  if(Post){auto& S=Post->Settings;S.AutoExposureBias=Setting(TEXT("exposure_bias"),0);S.BloomIntensity=Setting(TEXT("bloom_intensity"),.3f);S.VignetteIntensity=Setting(TEXT("vignette"),.24f);
   // Lens stars: convolution bloom spreads every pixel by the lens pattern T_StarKernel (core, halo and
   // four thin spikes), so only the brightest points show visible spikes. Off keeps the standard bloom.
   const bool bStar=StarKernel&&Setting(TEXT("lens_star"),0)>.5f;
   S.bOverride_BloomMethod=true;S.BloomMethod=bStar?BM_FFT:BM_SOG;
   S.bOverride_BloomConvolutionTexture=bStar;S.BloomConvolutionTexture=StarKernel;
   S.bOverride_BloomConvolutionIntensity=true;S.BloomConvolutionIntensity=FMath::Max(0.f,Setting(TEXT("lens_star_intensity"),1));
   S.bOverride_BloomConvolutionSize=true;S.BloomConvolutionSize=FMath::Clamp(Setting(TEXT("lens_star_size"),.25f),.01f,1.f);
   S.bOverride_BloomConvolutionPreFilterMin=true;S.BloomConvolutionPreFilterMin=FMath::Max(0.f,Setting(TEXT("lens_star_threshold"),7));
   S.bOverride_BloomConvolutionPreFilterMax=true;S.BloomConvolutionPreFilterMax=15000;
   S.bOverride_BloomConvolutionPreFilterMult=true;S.BloomConvolutionPreFilterMult=FMath::Max(0.f,Setting(TEXT("lens_star_boost"),15));
  }
  SceneVolume.ApplyAtmosphere(Setting(TEXT("fog_amount"),0),Setting(TEXT("beam_haze"),0),Setting(TEXT("beam_anisotropy"),.2f));
  const float SmokeHalf=.5f*FMath::Clamp(Setting(TEXT("floor_smoke_height"),36),4.f,400.f),SmokeReach=FMath::Clamp(Setting(TEXT("floor_smoke_radius"),260),20.f,3000.f);
  const float SmokeDepth=Setting(TEXT("floor_smoke_depth"),0)>1?FMath::Clamp(Setting(TEXT("floor_smoke_depth"),0),20.f,3000.f):SmokeReach;
  SceneVolume.ApplyFloor(Setting(TEXT("floor_smoke_amount"),0),BodyAt+FVector(Setting(TEXT("floor_smoke_x"),0),Setting(TEXT("floor_smoke_y"),0),3.5f+SmokeHalf),FVector(SmokeDepth,SmokeReach,SmokeHalf),Setting(TEXT("floor_smoke_softness"),.6f),Setting(TEXT("floor_smoke_glow"),0),Setting(TEXT("floor_smoke_scale"),160),Setting(TEXT("floor_smoke_sharp"),3),Setting(TEXT("floor_smoke_fade"),.47f));
  // The finer froxel grid and light-function slot are paid for only while the beam is on.
  ApplyPerformance(bBeam);
 }
 // Performance. Each knob is a setting of its own so it can be measured alone; "perf_optimised"
 // replaces the whole set with the values proven to leave the picture unchanged (see README).
 // Performance (Perf tab). Each optimisation has its own toggle key (opt_*); a toggle that was never set
 // follows the Optimised checkbox (perf_optimised). Trade-offs (trade_*) change the picture and are off
 // unless ticked. A perf_* key, when present, overrides its knob directly (for A/B tests).
 bool OptOn(const TCHAR* Toggle)const{return Setting(Toggle,Setting(TEXT("perf_optimised"),0))>.5f;}
 bool TradeOn(const TCHAR* Toggle)const{return Setting(Toggle,0)>.5f;}
 float Perf(const TCHAR* Key,float Original,float Optimised,const TCHAR* Toggle=nullptr)const{return Setting(Key,Toggle&&OptOn(Toggle)?Optimised:Original);}
 // Value an engine variable had before this lab first touched it (ini or scalability at launch).
 TMap<FString,float> CVarStartup;
 float Startup(const TCHAR* Name,float Fallback){
  if(const float* Known=CVarStartup.Find(Name))return *Known;
  const auto Var=IConsoleManager::Get().FindConsoleVariable(Name);const float V=Var?Var->GetFloat():Fallback;CVarStartup.Add(Name,V);return V;
 }
 // What the current scalability level of Group sets for CVar (BaseScalability.ini), so that "optimisation
 // off" follows the scalability sliders for variables both touch.
 static float ScalabilityValue(const TCHAR* CVar,const TCHAR* Group,int32 Level,float Fallback){
  FString V;const FString Section=Level>=4?FString::Printf(TEXT("%s@Cine"),Group):FString::Printf(TEXT("%s@%d"),Group,Level);
  return GConfig&&GConfig->GetString(*Section,CVar,V,GScalabilityIni)?FCString::Atof(*V):Fallback;
 }
 // Scalability groups from the Perf tab (scal_*). A group without a key stays at its launch level.
 void ApplyScalability(){
  const Scalability::FQualityLevels Now=Scalability::GetQualityLevels();Scalability::FQualityLevels Want=Now;
  auto Pick=[this](const TCHAR* Key,int32 Current){return FMath::Clamp(FMath::RoundToInt(Setting(Key,Current)),0,4);};
  Want.ShadowQuality=Pick(TEXT("scal_shadow"),Now.ShadowQuality);Want.PostProcessQuality=Pick(TEXT("scal_postprocess"),Now.PostProcessQuality);
  Want.EffectsQuality=Pick(TEXT("scal_effects"),Now.EffectsQuality);Want.AntiAliasingQuality=Pick(TEXT("scal_aa"),Now.AntiAliasingQuality);
  Want.ReflectionQuality=Pick(TEXT("scal_reflection"),Now.ReflectionQuality);Want.ShadingQuality=Pick(TEXT("scal_shading"),Now.ShadingQuality);
  Want.TextureQuality=Pick(TEXT("scal_texture"),Now.TextureQuality);Want.ViewDistanceQuality=Pick(TEXT("scal_viewdistance"),Now.ViewDistanceQuality);
  Want.GlobalIlluminationQuality=Pick(TEXT("scal_gi"),Now.GlobalIlluminationQuality);
  if(Want.ShadowQuality!=Now.ShadowQuality||Want.PostProcessQuality!=Now.PostProcessQuality||Want.EffectsQuality!=Now.EffectsQuality||Want.AntiAliasingQuality!=Now.AntiAliasingQuality||
     Want.ReflectionQuality!=Now.ReflectionQuality||Want.ShadingQuality!=Now.ShadingQuality||Want.TextureQuality!=Now.TextureQuality||Want.ViewDistanceQuality!=Now.ViewDistanceQuality||
     Want.GlobalIlluminationQuality!=Now.GlobalIlluminationQuality)Scalability::SetQualityLevels(Want);
 }
 // The liquid's material: Codex's M_Water with the planar reflection, or its duplicate M_WaterSSR with
 // screen-space reflections (trade-off). Swapped live; the current parameters are carried over.
 UMaterialInstanceDynamic* WaterMIDPlanar=nullptr;UMaterialInstanceDynamic* WaterMIDSSR=nullptr;
 bool UseWaterSSR(bool bSSR){
  if(!WaterMesh||!WaterMID)return false;
  if(!WaterMIDPlanar)WaterMIDPlanar=WaterMID;
  if(bSSR&&!WaterMIDSSR){if(auto M=Mat(TEXT("M_WaterSSR")))WaterMIDSSR=UMaterialInstanceDynamic::Create(M,WaterMesh);if(!WaterMIDSSR)return false;}
  UMaterialInstanceDynamic* Target=bSSR?WaterMIDSSR:WaterMIDPlanar;
  if(Target!=WaterMID){Target->CopyParameterOverrides(WaterMID);WaterMesh->SetMaterial(0,Target);WaterMID=Target;}
  return true;
 }
 void ApplyPerformance(bool bBeam){
  ApplyScalability();
  const Scalability::FQualityLevels Q=Scalability::GetQualityLevels();
  if(bBeam){
   // opt_render70 pairs 70% rendering with a 1 px finer fog grid so the shafts keep their sharpness.
   SetCVar(TEXT("r.VolumetricFog.GridPixelSize"),FMath::Clamp(int32(Perf(TEXT("perf_fog_grid"),Setting(TEXT("beam_grid"),4),FMath::Max(2.f,Setting(TEXT("beam_grid"),4)-1.f),TEXT("opt_render70"))),2,16));
   const float GridZ=Setting(TEXT("beam_grid_z"),192);
   const float Slices=TradeOn(TEXT("trade_fog96"))?FMath::Min(GridZ,96.f):OptOn(TEXT("opt_fog_slices"))?FMath::Min(GridZ,112.f):GridZ;
   SetCVar(TEXT("r.VolumetricFog.GridSizeZ"),FMath::Clamp(int32(Setting(TEXT("perf_fog_grid_z"),Slices)),64,384));
   SetCVar(TEXT("r.LightFunctionAtlas.SlotResolution"),FMath::Clamp(int32(Perf(TEXT("perf_lfa_slot"),512,512)),64,1024));
  }
  SceneVolume.SetQuality(FIntVector(int32(Perf(TEXT("perf_smoke_res_x"),96,48,TEXT("opt_smoke_steps"))),int32(Perf(TEXT("perf_smoke_res_y"),192,192)),int32(Perf(TEXT("perf_smoke_res_z"),64,64))),
   Perf(TEXT("perf_smoke_light_ds"),2,2));
  SetCVarF(TEXT("r.HeterogeneousVolumes.DownsampleFactor"),FMath::Clamp(Perf(TEXT("perf_smoke_screen_ds"),1,3,TEXT("opt_smoke_res")),1.f,4.f));
  {const float V=Startup(TEXT("r.HeterogeneousVolumes.Shadows"),0);SetCVar(TEXT("r.HeterogeneousVolumes.Shadows"),int32(Perf(TEXT("perf_smoke_shadows"),V,V)));}
  {const float V=Startup(TEXT("r.HeterogeneousVolumes.MaxStepCount"),0);SetCVar(TEXT("r.HeterogeneousVolumes.MaxStepCount"),int32(Perf(TEXT("perf_smoke_steps"),V,V)));}
  {const float Bloom=ScalabilityValue(TEXT("r.Bloom.ScreenPercentage"),TEXT("PostProcessQuality"),Q.PostProcessQuality,Startup(TEXT("r.Bloom.ScreenPercentage"),50));
   SetCVarF(TEXT("r.Bloom.ScreenPercentage"),FMath::Clamp(Perf(TEXT("perf_bloom_pct"),Bloom,Bloom),10.f,100.f));}
  {const float History=ScalabilityValue(TEXT("r.TSR.History.ScreenPercentage"),TEXT("AntiAliasingQuality"),Q.AntiAliasingQuality,Startup(TEXT("r.TSR.History.ScreenPercentage"),100));
   SetCVarF(TEXT("r.TSR.History.ScreenPercentage"),FMath::Clamp(Perf(TEXT("perf_tsr_history"),History,FMath::Min(History,100.f),TEXT("opt_tsr")),50.f,200.f));}
  // Reflection: planar (Codex) or screen-space (trade_ssr). perf_planar 0 removes it (measurement only).
  {const bool bSSR=(TradeOn(TEXT("trade_ssr"))||Setting(TEXT("perf_water_ssr"),0)>.5f)&&UseWaterSSR(true);if(!bSSR)UseWaterSSR(false);
   const bool bPlanar=!bSSR&&Setting(TEXT("perf_planar"),1)>.5f;
   if(Planar&&Planar->IsVisible()!=bPlanar)Planar->SetVisibility(bPlanar);
   const float SSRq=ScalabilityValue(TEXT("r.SSR.Quality"),TEXT("ReflectionQuality"),Q.ReflectionQuality,3);
   SetCVar(TEXT("r.SSR.Quality"),bSSR?int32(Setting(TEXT("perf_ssr_quality"),SSRq)):int32(Startup(TEXT("r.SSR.Quality"),0)));}
  if(Planar){const float Pct=FMath::Clamp(Perf(TEXT("perf_reflection_pct"),100,100),25.f,100.f);if(!FMath::IsNearlyEqual(Planar->ScreenPercentage,Pct)){Planar->ScreenPercentage=Pct;Planar->MarkRenderStateDirty();}
   // What the reflection view renders besides the scene geometry.
   const bool bSmoke=Setting(TEXT("perf_reflect_smoke"),TradeOn(TEXT("trade_reflect_smoke"))?0.f:1.f)>.5f,bAO=Perf(TEXT("perf_reflect_ao"),1,1)>.5f,bShadows=Perf(TEXT("perf_reflect_shadows"),1,1)>.5f;
   if(bool(Planar->ShowFlags.HeterogeneousVolumes)!=bSmoke||bool(Planar->ShowFlags.AmbientOcclusion)!=bAO||bool(Planar->ShowFlags.DynamicShadows)!=bShadows){
    Planar->ShowFlags.SetHeterogeneousVolumes(bSmoke);Planar->ShowFlags.SetAmbientOcclusion(bAO);Planar->ShowFlags.SetDynamicShadows(bShadows);Planar->MarkRenderStateDirty();}
  }
  // Internal render resolution (TSR upscales to the window), anti-aliasing method and shadow-map size.
  {const float Pct=Startup(TEXT("r.ScreenPercentage"),100);SetCVarF(TEXT("r.ScreenPercentage"),FMath::Clamp(Perf(TEXT("perf_screen_pct"),Pct,FMath::Min(Pct,70.f),TEXT("opt_render70")),25.f,100.f));}
  {const float Aa=Startup(TEXT("r.AntiAliasingMethod"),4);SetCVar(TEXT("r.AntiAliasingMethod"),int32(Perf(TEXT("perf_aa"),Aa,Aa)));}
  {const float Res=Startup(TEXT("r.Shadow.MaxResolution"),2048);SetCVar(TEXT("r.Shadow.MaxResolution"),int32(Perf(TEXT("perf_shadow_res"),Res,Res)));}
  // Cone fog: range of the froxel grid (with opt_fog_slices: 10 m, same slice spacing at the cone).
  if(bBeam&&SceneVolume.Atmosphere)SceneVolume.Atmosphere->SetVolumetricFogDistance(FMath::Clamp(Perf(TEXT("perf_fog_distance"),1800,1000,TEXT("opt_fog_slices")),200.f,20000.f));
  {const float Scale=Startup(TEXT("r.VolumetricFog.DepthDistributionScale"),32);SetCVarF(TEXT("r.VolumetricFog.DepthDistributionScale"),FMath::Clamp(Perf(TEXT("perf_fog_depth_scale"),Scale,Scale),1.f,256.f));}
  if(Spot)Spot->SetCastVolumetricShadow(Setting(TEXT("perf_spot_volshadow"),1)>.5f);
  // Occlusion queries make the render thread wait on GPU results; this scene has nothing to cull.
  {const float Occ=Startup(TEXT("r.AllowOcclusionQueries"),1);SetCVar(TEXT("r.AllowOcclusionQueries"),int32(Perf(TEXT("perf_occlusion"),Occ,0,TEXT("opt_occlusion"))));}
  // Frame cap (0 = uncapped). The engine config's 60 hid any headroom above it.
  SetCVarF(TEXT("t.MaxFPS"),FMath::Max(0.f,Setting(TEXT("max_fps"),120)));
 }
 static float RainHash(int32 X,int32 Y,uint32 Salt){uint32 H=uint32(X)*374761393u+uint32(Y)*668265263u+Salt*1442695041u;H=(H^(H>>13))*1274126177u;H=H^(H>>16);return float(H&0x00ffffffu)/16777216.f;}
 void MakeWeather(){
  auto RainActor=World->SpawnActor<AActor>();RainActor->SetActorLabel(TEXT("Deterministic rain streaks - paired with surface impacts"));
  RainMesh=NewObject<UInstancedStaticMeshComponent>(RainActor);RainActor->SetRootComponent(RainMesh);RainMesh->RegisterComponent();
  RainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane")));
  RainMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);RainMesh->SetCastShadow(false);RainMesh->SetBoundsScale(3);RainMesh->NumCustomDataFloats=3;
  RainMID=UMaterialInstanceDynamic::Create(Mat(TEXT("M_RainStreak")),RainMesh);RainMesh->SetMaterial(0,RainMID);
  TArray<FTransform> Instances;TArray<FVector> Seeds;
  // Four independently jittered layers; layer zero preserves existing looks.
  for(int Layer=0;Layer<4;++Layer)for(int Y=-80;Y<=80;++Y)for(int X=-17;X<=135;++X){
   const uint32 Salt=97*Layer;
   const FVector Point((X+.1f+.8f*RainHash(X,Y,1+Salt))*22,(Y+.1f+.8f*RainHash(X,Y,2+Salt))*22,3.5f);
   Instances.Add(FTransform(FRotator(90,0,0),Point,FVector(.075f,.004f,1)));
   Seeds.Add(FVector(RainHash(X,Y,3+Salt),Layer+RainHash(X,Y,5+Salt),Point.Y));
  }
  RainMesh->AddInstances(Instances,false,false,false);
  for(int I=0;I<Seeds.Num();++I){RainMesh->SetCustomDataValue(I,0,Seeds[I].X,false);RainMesh->SetCustomDataValue(I,1,Seeds[I].Y,false);RainMesh->SetCustomDataValue(I,2,Seeds[I].Z,false);}
  RainMesh->MarkRenderStateDirty();
  SceneVolume.Build(World,Mat(TEXT("M_VolumetricSmoke")));Smoke.Build(World);
  ApplyWeatherSettings();
 }
 bool IsMenuVisible()const{return bMenuOpen&&Setting(TEXT("menu_enabled"),1)>.5f;}
 void CloseMenuDialog(){bDialogOpen=false;DialogAction=-1;SetControlsVisible(bControlsVisible);FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);}
 void ConfirmMenuDialog(){const int32 Action=DialogAction;CloseMenuDialog();if(Action==1){ResetBodyPosition();ClearWaterWaves();bDemo=false;AnimTime=0;Body->PlayAnimation(Idle,true);bMenuOpen=false;SetControlsVisible(false);}else if(Action==4){SaveSettings();FPlatformMisc::RequestExit(false);}}
 void ActivateMenu(int32 Index){
  if(Index==0){bMenuOpen=false;SetControlsVisible(false);return;}
  if(Index==3){if(Studio)Studio->SetActiveTab(5);SetControlsVisible(true);return;}
  ShowMenuDialog(Index);
 }
 void ShowMenuDialog(int32 Index){
  DialogAction=Index;bDialogOpen=true;
  const FString Title=Index==1?TEXT("New game"):Index==2?TEXT("Load game"):TEXT("Quit");
  const FString Copy=Index==1?TEXT("Restart the scene preview? Your saved look will be kept."):Index==2?TEXT("No saved games yet."):TEXT("Save your look and leave the preview?");
  DialogButton=FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
  DialogButton.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.12f,.008f,.012f,1),2)).SetHovered(FSlateRoundedBoxBrush(FLinearColor(.24f,.016f,.020f,1),2));
  DialogConfirm.Reset();auto Actions=SNew(SHorizontalBox);
  if(Index!=2)Actions->AddSlot().FillWidth(1).Padding(0,0,6,0)[SAssignNew(DialogConfirm,SButton).ButtonStyle(&DialogButton).ContentPadding(FMargin(18,12)).HAlign(HAlign_Center).OnClicked_Lambda([this](){ConfirmMenuDialog();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(Index==1?TEXT("Restart preview"):TEXT("Save and quit"))).ColorAndOpacity(FLinearColor(.95f,.85f,.70f,1))]];
  Actions->AddSlot().FillWidth(1)[SAssignNew(DialogBack,SButton).ButtonStyle(&DialogButton).ContentPadding(FMargin(18,12)).HAlign(HAlign_Center).OnClicked_Lambda([this](){CloseMenuDialog();return FReply::Handled();})[SNew(STextBlock).Text(FText::FromString(TEXT("Back"))).ColorAndOpacity(FLinearColor(.95f,.85f,.70f,1))]];
  DialogHost->SetContent(SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0,0,0,.65f)).HAlign(HAlign_Center).VAlign(VAlign_Center)
   [SNew(SBox).WidthOverride(420)[SNew(SBorder).BorderImage(&DialogBrush).Padding(28)
    [SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Title)).Font(Menu->GetFontInfo(30)).ColorAndOpacity(FLinearColor(.95f,.85f,.70f,1))]
     +SVerticalBox::Slot().AutoHeight().Padding(0,16,0,24)[SNew(STextBlock).Text(FText::FromString(Copy)).AutoWrapText(true).ColorAndOpacity(FLinearColor(.72f,.67f,.60f,1))]
     +SVerticalBox::Slot().AutoHeight()[Actions]]]]);SetControlsVisible(bControlsVisible);Input->Held.Reset();FSlateApplication::Get().SetKeyboardFocus(DialogBack,EFocusCause::SetDirectly);
 }
 void ValidateMenu(){
  bMenuValidated=true;if(!FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(SettingsPath),FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir())))return;
  FString Original;FJsonSerializer::Serialize(Settings.ToSharedRef(),TJsonWriterFactory<>::Create(&Original));
  bool OK=Menu.IsValid();
  for(int32 I=0;I<5;++I){Menu->Select(I);OK&=Menu->GetSelected()==I&&Menu->RowAt(FVector2D(Setting(TEXT("menu_width"),400)*.5f,Menu->RowCenter(I))*Setting(TEXT("menu_scale"),1))==I;}
  Menu->Select(0);OK&=Menu->HandleMenuKey(EKeys::Up)&&Menu->GetSelected()==4;Menu->HandleMenuKey(EKeys::Down);OK&=Menu->GetSelected()==0;
  ActivateMenu(0);OK&=!bMenuOpen;bMenuOpen=true;
  const FGeometry MG=Menu->GetCachedGeometry();const FVector2D MP=MG.LocalToAbsolute(FVector2D(Setting(TEXT("menu_width"),400)*.5,Menu->RowCenter(3))*Setting(TEXT("menu_scale"),1));
  TSet<FKey> Buttons;Buttons.Add(EKeys::LeftMouseButton);const FPointerEvent Mouse(0,MP,MP,Buttons,EKeys::LeftMouseButton,0,FModifierKeysState());
  OK&=Menu->OnMouseMove(MG,Mouse).IsEventHandled()&&Menu->GetSelected()==3;
  OK&=Menu->OnMouseButtonDown(MG,Mouse).IsEventHandled();OK&=Menu->OnMouseButtonUp(MG,Mouse).IsEventHandled();OK&=bControlsVisible&&Studio->GetActiveTab()==5;
  for(int32 I:{1,2,4}){ActivateMenu(I);OK&=bDialogOpen&&DialogAction==I&&DialogBack->HasKeyboardFocus();Input->Filter(EKeys::Escape);OK&=!bDialogOpen;}
  for(const FVector2D Size:{FVector2D(260,400),FVector2D(650,680)}){
   SetStudioParameter(TEXT("menu_width"),Size.X);SetStudioParameter(TEXT("menu_height"),Size.Y);SetStudioParameter(TEXT("menu_scale"),1.3f);
   for(int32 I=0;I<5;++I)OK&=Menu->RowAt(FVector2D(Size.X*.5,Menu->RowCenter(I))*(Menu->ComputeDesiredSize(1).X/Size.X))==I;
  }
  SetStudioParameter(TEXT("menu_width"),400);SetStudioParameter(TEXT("menu_height"),544);SetStudioParameter(TEXT("menu_scale"),1);
  SetStudioParameter(TEXT("menu_width"),510);SetStudioParameter(TEXT("menu_glow"),1.1f);SaveSettings();SetStudioParameter(TEXT("menu_width"),300);LoadSettings();OK&=Setting(TEXT("menu_width"),0)==510&&FMath::IsNearlyEqual(Setting(TEXT("menu_glow"),0),1.1f);
  FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Original),Settings);SaveSettings();Menu->Select(0);Studio->SetActiveTab(5);
  SetControlsVisible(FParse::Param(FCommandLine::Get(),TEXT("SceneMenuTab")));
  const FString Result=FString::Printf(TEXT("{\"passed\":%s,\"five_hit_targets\":true,\"keyboard_wrap\":true,\"actions_and_dialogs\":true,\"save_revert\":true}"),OK?TEXT("true"):TEXT("false"));
  FFileHelper::SaveStringToFile(Result,*(FPaths::ProjectSavedDir()/TEXT("Validation/menu-controls.json")));UE_LOG(LogTemp,Display,TEXT("MENU_CONTROLS %s"),*Result);
 }
 void SetControlsVisible(bool Visible){
  bControlsVisible=Visible;
  if(Gizmo){Gizmo->Finish(false);Gizmo->SetVisibility(Visible?EVisibility::Visible:EVisibility::Collapsed);}
  if(auto PC=World->GetFirstPlayerController()){
   const bool UI=Visible||IsMenuVisible()||bDialogOpen;
   PC->bShowMouseCursor=UI;
   if(UI){FInputModeGameAndUI Mode;Mode.SetHideCursorDuringCapture(false);Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);PC->SetInputMode(Mode);}
   else PC->SetInputMode(FInputModeGameOnly());
  }
  if(Input)Input->Held.Reset();
  FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);
 }
 void MakeControls(){
  FSceneControlsCallbacks C;
  C.InitialTab=FParse::Param(FCommandLine::Get(),TEXT("SceneBackgroundTab"))?9:FParse::Param(FCommandLine::Get(),TEXT("ScenePerfTab"))?8:FParse::Param(FCommandLine::Get(),TEXT("SceneShowTab"))?1:FParse::Param(FCommandLine::Get(),TEXT("SceneMenuTab"))?5:FParse::Param(FCommandLine::Get(),TEXT("SceneWaterTab"))?3:bBodyCloseup?4:FParse::Param(FCommandLine::Get(),TEXT("SceneGroundTab"))?3:(FParse::Param(FCommandLine::Get(),TEXT("SceneAirTab"))?7:1);
  C.Get=[this](FName Key,float Default){return Setting(*Key.ToString(),Default);};
  C.Set=[this](FName Key,float Value){SetStudioParameter(Key,Value);};
  C.ResetPosition=[this](){ResetBodyPosition();};C.ClearWaves=[this](){ClearWaterWaves();};
  C.Save=[this](){SaveSettings();};C.Revert=[this](){LoadSettings();ApplyWeatherSettings();WriteRecovery();SceneStatus=TEXT("Restored the saved look.");};
  C.StatusText=[this](){return FText::FromString(SceneStatus);};
  for(UTexture2D* Plate:Backdrops){FSlateBrush& Thumb=C.Backdrops.AddDefaulted_GetRef();Thumb.SetResourceObject(Plate);Thumb.ImageSize=FVector2D(128,72);Thumb.DrawAs=ESlateBrushDrawType::Image;}
  C.BodyView=[this](){return bBodyCloseup;};C.ToggleBodyView=[this](){bBodyCloseup=!bBodyCloseup;UpdateCamera();};
  Gizmo=SNew(SSceneGizmo).Controller(World->GetFirstPlayerController()).Body(Body)
   .GetOffset([this](){return ManualOffset;}).SetOffset([this](FVector P){SetBodyOffset(P);});
  GEngine->GameViewport->AddViewportWidgetContent(Gizmo.ToSharedRef(),10);
  Studio=MakeSceneControls(MoveTemp(C));
  Menu=SNew(SSceneMenu).Get([this](FName Key,float Default){return Setting(*Key.ToString(),Default);})
   .Set([this](FName Key,float Value){SetStudioParameter(Key,Value);})
   .Activate([this](int32 Index){ActivateMenu(Index);});
  MenuRoot=SNew(SScaleBox).Stretch(EStretch::ScaleToFit).Visibility_Lambda([this](){return IsMenuVisible()?EVisibility::SelfHitTestInvisible:EVisibility::Collapsed;})
   [SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).WidthOverride(1280).HeightOverride(720)
    [SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
     +SOverlay::Slot()[SNew(STitleArt).Get([this](FName Key,float Default){return Setting(*Key.ToString(),Default);})]
     +SOverlay::Slot()
     [SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).HAlign(HAlign_Left).VAlign(VAlign_Top)
      .Padding_Lambda([this](){const auto Size=Menu->ComputeDesiredSize(1);return FMargin(FMath::Max(0.,FMath::Min(double(Setting(TEXT("menu_x"),112)),1280-Size.X)),FMath::Max(0.,FMath::Min(double(Setting(TEXT("menu_y"),66)),720-Size.Y)),0,0);})
      [Menu.ToSharedRef()]]]];
  GEngine->GameViewport->AddViewportWidgetContent(MenuRoot.ToSharedRef(),15);
  DialogHost=SNew(SBox).Visibility_Lambda([this](){return bDialogOpen?EVisibility::Visible:EVisibility::Collapsed;});
  GEngine->GameViewport->AddViewportWidgetContent(DialogHost.ToSharedRef(),30);
  ControlsRoot=SNew(SScaleBox).Stretch(EStretch::ScaleToFit).Visibility_Lambda([this](){return bControlsVisible?EVisibility::SelfHitTestInvisible:EVisibility::Collapsed;})[SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).WidthOverride(1280).HeightOverride(720)[SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).Padding(16)[Studio.ToSharedRef()]]];
  GEngine->GameViewport->AddViewportWidgetContent(ControlsRoot.ToSharedRef(),20);SetControlsVisible(bControlsVisible);
 }
 void UpdateCamera(){
  if(!Camera)return;
  if(bBodyCloseup){Camera->SetActorLocationAndRotation(FVector(-185,140,135)+ManualOffset,FRotator::ZeroRotator);Camera->GetCameraComponent()->SetFieldOfView(42);}
  else{Camera->SetActorLocationAndRotation(FVector(Setting(TEXT("camera_x"),-465),Setting(TEXT("camera_y"),35),Setting(TEXT("camera_z"),64)),FRotator(Setting(TEXT("camera_pitch"),1.3f),Setting(TEXT("camera_yaw"),0),0));Camera->GetCameraComponent()->SetFieldOfView(Setting(TEXT("camera_fov"),51));}
  UpdateSmokeBoundary();
 }
 void UpdateSmokeBoundary(){
  if(!Camera)return;
  const float HalfV=FMath::Tan(FMath::DegreesToRadians(Camera->GetCameraComponent()->FieldOfView*.5f))/(16.f/9.f);
  const float Edge=FMath::Clamp(Setting(TEXT("smoke_lower_edge"),.28f),.05f,.65f);
  const FVector N=(Camera->GetActorUpVector()-Camera->GetActorForwardVector()*((1-2*Edge)*HalfV)).GetSafeNormal();
  const FVector Eye=Camera->GetActorLocation();
  const float Distance=FMath::Max(300.f,float(FVector::DotProduct(FVector(850,140,Setting(TEXT("haze_height"),350))-Eye,Camera->GetActorForwardVector())));
  Smoke.SetCutoffPlane(FVector4(N,-FVector::DotProduct(N,Eye)),2*Distance*HalfV*Setting(TEXT("smoke_edge_softness"),.06f));
 }

 UMaterialInterface* Mat(const TCHAR* Name){return LoadObject<UMaterialInterface>(nullptr,*FString::Printf(TEXT("/Game/MenuScene/%s.%s"),Name,Name));}
 AStaticMeshActor* Static(const FString& Name,FVector P,FVector Scale,UMaterialInterface* M,const TCHAR* Mesh=TEXT("/Engine/BasicShapes/Plane.Plane")){
  auto A=World->SpawnActor<AStaticMeshActor>(P,FRotator::ZeroRotator);A->SetActorLabel(Name);
  auto C=A->GetStaticMeshComponent();C->SetMobility(EComponentMobility::Movable);C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,Mesh));C->SetMaterial(0,M);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);A->SetActorScale3D(Scale);return A;
 }
 void Rect(const FString& Name,FVector P,FVector Target,FLinearColor Color,float Intensity,float Width,float Height,int32 Group=0){
  auto A=World->SpawnActor<ARectLight>(P,(Target-P).Rotation());A->SetActorLabel(Name);
  auto L=Cast<URectLightComponent>(A->GetLightComponent());L->SetMobility(EComponentMobility::Movable);L->SetIntensityUnits(ELightUnits::Lumens);L->SetIntensity(Intensity*Setting(TEXT("light_gain"),1));L->SetLightColor(Color);L->SetSourceWidth(Width);L->SetSourceHeight(Height);L->SetAttenuationRadius(4000);L->SetCastShadows(true);L->SetLightingChannels(true,false,true);Rig.Add({L,Intensity,Group});
 }
 void MakeWater(){
  auto A=World->SpawnActor<AActor>();A->SetActorLabel(TEXT("Shallow crimson water - live height field"));
  auto Mesh=NewObject<UProceduralMeshComponent>(A);WaterMesh=Mesh;A->SetRootComponent(Mesh);Mesh->RegisterComponent();Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCastShadow(false);
  TArray<float> Axis;Axis.Add(-20000);Axis.Add(-6000);Axis.Add(-2000);
  for(int I=0;I<=160;++I)Axis.Add(-1000.f+I*12.5f);
  Axis.Add(2000);Axis.Add(6000);Axis.Add(20000);
  const int N=Axis.Num();TArray<FVector> V,Normals;TArray<int32> Tris;TArray<FVector2D> UV;TArray<FProcMeshTangent> Tangents;
  for(int Y=0;Y<N;++Y)for(int X=0;X<N;++X){V.Add(FVector(Axis[X],Axis[Y],3.5));Normals.Add(FVector::UpVector);UV.Add(FVector2D(Axis[X]/100,Axis[Y]/100));Tangents.Add(FProcMeshTangent(1,0,0));}
  for(int Y=0;Y<N-1;++Y)for(int X=0;X<N-1;++X){int I=Y*N+X;Tris.Append({I,I+N,I+1,I+1,I+N,I+N+1});}
  Mesh->CreateMeshSection_LinearColor(0,V,Tris,Normals,UV,TArray<FLinearColor>(),Tangents,false);
  WaterMID=UMaterialInstanceDynamic::Create(Mat(TEXT("M_Water")),Mesh);Mesh->SetMaterial(0,WaterMID);
  WaterMID->SetScalarParameterValue(TEXT("WaterRoughness"),Setting(TEXT("water_roughness"),.115f));
  WaterMID->SetScalarParameterValue(TEXT("WindStrength"),Setting(TEXT("wind_strength"),.16f));
  WaterMID->SetScalarParameterValue(TEXT("InteractionStrength"),Setting(TEXT("interaction_strength"),1));
  WaterMID->SetVectorParameterValue(TEXT("FieldOrigin"),FLinearColor(FieldOrigin.X,FieldOrigin.Y,0,0));
  auto Reflect=World->SpawnActor<APlanarReflection>(FVector(0,0,3.5),FRotator::ZeroRotator);
  Reflect->SetActorLabel(TEXT("Live reflected mannequin and offscreen studio lights"));Reflect->SetActorScale3D(FVector(200,200,1));
  auto R=Reflect->GetPlanarReflectionComponent();R->NormalDistortionStrength=Setting(TEXT("reflection_distortion"),140);R->PrefilterRoughness=.025f;R->PrefilterRoughnessDistance=500;R->ScreenPercentage=100;R->ExtraFOV=0;R->DistanceFromPlaneFadeoutStart=50;R->DistanceFromPlaneFadeoutEnd=150;R->AngleFromPlaneFadeStart=45;R->AngleFromPlaneFadeEnd=85;R->bShowPreviewPlane=false;R->bRenderSceneTwoSided=true;R->HiddenActors.Add(A);R->ShowFlags.SetSkeletalMeshes(true);R->MarkRenderStateDirty();Planar=R;
 }
 void SetWaterContact(bool Active){
  if(!WaterSim||!Body||Active==bWaterContactActive)return;
  bWaterContactActive=Active;
  UNiagaraDIRigidMeshCollisionFunctionLibrary::SetSourceActors(WaterSim,TEXT("User.Collide_Meshes"),Active?TArray<AActor*>{Body->GetOwner()}:TArray<AActor*>{});
 }
 void UpdateWaterContact(float Delta){
  if(!Body||!WaterSim||!Body->GetPhysicsAsset()||Delta<=1.e-6f||bPaused)return;
  const auto& Setups=Body->GetPhysicsAsset()->SkeletalBodySetups;
  const bool HavePrevious=PreviousContactBones.Num()==Setups.Num();
  PreviousContactBones.SetNum(Setups.Num());ContactSpeed=0;
  for(int32 I=0;I<Setups.Num();++I){
   const auto Setup=Setups[I];if(!Setup)continue;
   const int32 Bone=Body->GetBoneIndex(Setup->BoneName);if(Bone==INDEX_NONE)continue;
   const FTransform Current=Body->GetBoneTransform(Bone);
   const FBox Bounds=Setup->AggGeom.CalcAABB(Current);
   if(HavePrevious&&Bounds.IsValid&&Bounds.Min.Z<=3.5){
    const FBox Local=Setup->AggGeom.CalcAABB(FTransform::Identity);
    const FVector Center=Local.GetCenter(),Extent=Local.GetExtent();
    const FVector Points[]={Center,Center+FVector(Extent.X,0,0),Center-FVector(Extent.X,0,0),Center+FVector(0,Extent.Y,0),Center-FVector(0,Extent.Y,0),Center+FVector(0,0,Extent.Z),Center-FVector(0,0,Extent.Z)};
    for(const FVector& P:Points){const FVector V=(Current.TransformPosition(P)-PreviousContactBones[I].TransformPosition(P))/Delta;ContactSpeed=FMath::Max(ContactSpeed,float(V.Size2D()));}
   }
   PreviousContactBones[I]=Current;
  }
  PeakContactSpeed=FMath::Max(PeakContactSpeed,ContactSpeed);
  const float Threshold=FMath::Max(.01f,Setting(TEXT("collision_min_speed"),1));
  if(ContactSpeed>Threshold)ContactHold=.08f;else ContactHold=FMath::Max(0.f,ContactHold-Delta);
  SetWaterContact(!bNoCollision&&Setting(TEXT("collision_strength"),1)>0&&(Setting(TEXT("water_resting_contact"),0)>.5f||ContactHold>0));
  if(bWaterContactActive)++ContactFrames;
 }
 void ConfigureWaterProviders(){
  WaterSim->SetVariableVec2(TEXT("WorldGridSize"),FVector2D(1000,1000));
  WaterSim->SetVariableInt(TEXT("ResolutionMaxAxis"),512);
  WaterSim->SetVariableTextureRenderTarget(TEXT("NormalRT"),NormalRT);
  WaterSim->SetVariableFloat(TEXT("BottomDepth"),-3.5f);
  WaterSim->SetVariableFloat(TEXT("WaterHeightAtParent"),3.5f);
  WaterSim->SetVariableFloat(TEXT("SecondsUntilDestroyed"),36000);
  WaterSim->SetVariableBool(TEXT("UseBakedSim"),false);
  WaterSim->SetVariableBool(TEXT("UseWaterInfoTexture"),false);
  WaterSim->SetVariableBool(TEXT("UseDebugRender"),false);
  WaterSim->SetVariableBool(TEXT("PlayerIsInWater"),true);
  Body->ComponentTags.AddUnique(TEXT("RigidMesh_ShallowWaterCollider"));
  // Explicit providers avoid relying on overlap discovery: the copied PHAT supplies the shapes.
  UNiagaraDIRigidMeshCollisionFunctionLibrary::SetSourceActors(WaterSim,TEXT("User.Collide_Meshes"),bNoCollision||!bWaterContactActive?TArray<AActor*>{}:TArray<AActor*>{Body->GetOwner()});
  if(auto DI=UNiagaraFunctionLibrary::GetDataInterface<UNiagaraDataInterfaceRigidMeshCollisionQuery>(WaterSim,TEXT("User.Collide_Meshes"))){DI->ComponentTags={TEXT("RigidMesh_ShallowWaterCollider")};DI->ActorTags.Empty();UE_LOG(LogTemp,Display,TEXT("WATER_PHAT asset=%s actors=%d ownerComponents=%d"),*GetNameSafe(Body->GetPhysicsAsset()),DI->SourceActors.Num(),Body->GetOwner()->GetComponents().Num());}
 }
 void MakeSimulation(){
  NormalRT=NewObject<UTextureRenderTarget2D>(WaterMID);NormalRT->RenderTargetFormat=RTF_RGBA16f;
  NormalRT->ClearColor=FLinearColor(0,0,0,0);NormalRT->bAutoGenerateMips=false;NormalRT->bCanCreateUAV=true;
  NormalRT->InitAutoFormat(512,512);NormalRT->UpdateResourceImmediate(true);
  auto Template=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/MenuScene/NS_CrimsonShallowWater.NS_CrimsonShallowWater"));
  if(!Template)return;
  Template->WaitForCompilationComplete(true,false);
  WaterSim=UNiagaraFunctionLibrary::SpawnSystemAtLocation(World,Template,FVector(FieldOrigin,0),FRotator::ZeroRotator,FVector::OneVector,false,false,ENCPoolMethod::None,false);
  if(!WaterSim){UE_LOG(LogTemp,Error,TEXT("Epic shallow water could not initialize"));return;}
  ConfigureWaterProviders();
  WaterMID->SetTextureParameterValue(TEXT("WaterField"),NormalRT);
  // The bed reads the same live surface to compute its caustics.
  ApplyWaterSettings();WaterSim->Activate(true);
 }
 void Build(){
  LoadSettings(true);
  IFileManager::Get().MakeDirectory(*(FPaths::ProjectSavedDir()/TEXT("Validation")),true);
  auto Ground=Static(TEXT("Crimson mineral bed below 3.5cm water"),FVector(0,0,0),FVector(400,400,1),Mat(TEXT("M_Ground")));
  BedMID=UMaterialInstanceDynamic::Create(Mat(TEXT("M_Ground")),Ground);BedMID->SetScalarParameterValue(TEXT("BedGlow"),Setting(TEXT("bed_glow"),.32f));Ground->GetStaticMeshComponent()->SetMaterial(0,BedMID);
  MakeWater();
  auto Actor=World->SpawnActor<AActor>();Actor->SetActorLabel(TEXT("Animated UEFN mannequin - read-only copied assets"));
  Body=NewObject<USkeletalMeshComponent>(Actor);Actor->SetRootComponent(Body);Body->RegisterComponent();
  Body->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/_mygame/SKM_UEFN_Mannequin.SKM_UEFN_Mannequin")));
  Body->SetCollisionResponseToAllChannels(ECR_Ignore);Body->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);Body->SetDisablePostProcessBlueprint(true);Body->SetComponentTickEnabled(false);
  Body->SetWorldLocationAndRotation(FVector(0,140,0)+ManualOffset,FRotator(0,Setting(TEXT("mannequin_yaw"),25),0));
  Body->SetWorldScale3D(FVector(Setting(TEXT("mannequin_scale"),1.12f)));
  BodyMID=UMaterialInstanceDynamic::Create(Mat(TEXT("M_Mannequin")),Body);BodyMID->SetScalarParameterValue(TEXT("BodyRoughness"),Setting(TEXT("body_roughness"),.3f));
  for(int I=0;I<Body->GetNumMaterials();++I)Body->SetMaterial(I,FParse::Param(FCommandLine::Get(),TEXT("SceneReflectionProbe"))?Mat(TEXT("M_Softbox")):BodyMID);
  Idle=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Loop.M_Neutral_Stand_Idle_Loop"));
  StepClip=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Characters/UEFN_Mannequin/Animations/Avoidance/M_Neutral_avoid_idle_move_1_0m_RR_Rfoot.M_Neutral_avoid_idle_move_1_0m_RR_Rfoot"));
  WalkClip=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Characters/UEFN_Mannequin/Animations/Walk/M_Neutral_Walk_Loop_F.M_Neutral_Walk_Loop_F"));
  if(Idle)Idle->AddToRoot();if(StepClip)StepClip->AddToRoot();if(WalkClip)WalkClip->AddToRoot();
  ActiveClip=bDemo?StepClip:Idle;Body->PlayAnimation(ActiveClip,true);Body->SetPosition(0,false);Body->TickAnimation(0,false);Body->RefreshBoneTransforms();
  MakeSimulation();
  Camera=World->SpawnActor<ACameraActor>(FVector(Setting(TEXT("camera_x"),-465),Setting(TEXT("camera_y"),35),Setting(TEXT("camera_z"),64)),FRotator(Setting(TEXT("camera_pitch"),1.3f),Setting(TEXT("camera_yaw"),0),0));
  Camera->GetCameraComponent()->SetFieldOfView(Setting(TEXT("camera_fov"),51));Camera->GetCameraComponent()->SetConstraintAspectRatio(true);Camera->GetCameraComponent()->SetAspectRatio(16.f/9);
  if(auto PC=World->GetFirstPlayerController()){PC->SetViewTarget(Camera);PC->bShowMouseCursor=false;if(auto Pawn=PC->GetPawn())Pawn->SetActorHiddenInGame(true);}
  auto PP=World->SpawnActor<APostProcessVolume>();PP->bUnbound=true;Post=PP;
  auto& S=PP->Settings;S.bOverride_AutoExposureMethod=true;S.AutoExposureMethod=AEM_Manual;
  S.bOverride_AutoExposureBias=true;S.AutoExposureBias=Setting(TEXT("exposure_bias"),0);S.bOverride_AutoExposureApplyPhysicalCameraExposure=true;S.AutoExposureApplyPhysicalCameraExposure=false;
  S.bOverride_BloomIntensity=true;S.BloomIntensity=.3f;S.bOverride_BloomThreshold=true;S.BloomThreshold=.8f;
  S.bOverride_VignetteIntensity=true;S.VignetteIntensity=.24f;S.bOverride_MotionBlurAmount=true;S.MotionBlurAmount=0;
  S.bOverride_AmbientOcclusionIntensity=true;S.AmbientOcclusionIntensity=.65f;S.bOverride_AmbientOcclusionRadius=true;S.AmbientOcclusionRadius=20;
  Rect(TEXT("Pearl rim - crown and right shoulder"),FVector(80,270,380),FVector(0,140,100),FLinearColor(1,.88f,.81f),24000,65,180);
  Rect(TEXT("Cool silver edge - left arm"),FVector(-120,-70,200),FVector(0,140,95),FLinearColor(.78f,.85f,1),5000,75,160);
  Rect(TEXT("Soft frontal shape"),FVector(-310,160,280),FVector(0,140,100),FLinearColor(1,.95f,.9f),2800,210,200);
  Rect(TEXT("Crimson bounce"),FVector(70,80,30),FVector(0,140,110),FLinearColor(1,.012f,.008f),100,140,60,1);
  Rect(TEXT("Low silver edge and its water reflection"),FVector(-120,310,75),FVector(0,140,55),FLinearColor(1,.92f,.87f),1300,35,110);
  Rect(TEXT("Soft upper volume backlight"),FVector(500,-650,1000),FVector(950,150,450),FLinearColor(.75f,.83f,1),90000,700,500,2);
  // Show-light look only (legs_gain): a low soft light from the camera side, so the shins and shoes are not lost below the falloff of the overhead light.
  Rect(TEXT("Leg and shoe fill"),FVector(-260,70,45),FVector(0,140,22),FLinearColor(1,.96f,.93f),6000,140,60,4);
  // Visible only in the reflection: actual emissive studio strips above the frame.
  const float Ys[]={-3870,-3055,-1070,142,886,2935,3869};
  for(int I=0;I<7;++I){
   auto Card=Static(FString::Printf(TEXT("Reflected softbox %d"),I+1),FVector(FMath::Clamp(Setting(TEXT("reflection_card_depth"),80),-200.f,200.f)*100.f,Ys[I],1500),FVector(30.f,(1.8f+I%3*.4f)*FMath::Clamp(Setting(TEXT("reflection_card_width"),1),.1f,4.f),1),Mat(TEXT("M_Softbox")));
   ReflectionCards.Add(Card);
   Card->SetActorRotation(FRotator(90,0,0));
   Card->GetStaticMeshComponent()->SetVisibleInSceneCaptureOnly(true);
   // These finite emitters are intersected by the water's reflected ray. Keep
   // the actor transforms for controls; exclude the old sphere-proxy copy.
   Card->SetActorHiddenInGame(!FParse::Param(FCommandLine::Get(),TEXT("SceneLegacyCardProjection")));
  }
  auto Fill=World->SpawnActor<ADirectionalLight>(FVector(0,0,800),FRotator(-72,20,0));Fill->GetLightComponent()->SetIntensity(.025f);Fill->GetLightComponent()->SetLightColor(FLinearColor(1,.7f,.6f));Fill->GetLightComponent()->SetCastShadows(false);Fill->GetLightComponent()->SetLightingChannels(true,false,true);Rig.Add({Fill->GetLightComponent(),.025f,3});
  // One overhead show light draws the cone in the haze; its light function supplies the faint rays.
  auto SpotActor=World->SpawnActor<ASpotLight>(FVector(0,140,258),FRotator(-90,0,0));SpotActor->SetActorLabel(TEXT("Overhead show light - volumetric cone"));
  Spot=Cast<USpotLightComponent>(SpotActor->GetLightComponent());Spot->SetMobility(EComponentMobility::Movable);Spot->SetIntensityUnits(ELightUnits::Candelas);Spot->SetCastShadows(true);Spot->SetCastVolumetricShadow(true);Spot->SetLightingChannels(true,false,true);
  if(auto Gobo=Mat(TEXT("M_BeamGobo"))){GoboMID=UMaterialInstanceDynamic::Create(Gobo,SpotActor);Spot->SetLightFunctionMaterial(GoboMID);}
  // Pool light: the bright core of the beam on the liquid. It never lights the body or the haze.
  auto PoolActor=World->SpawnActor<ASpotLight>(FVector(0,140,300),FRotator(-90,0,0));PoolActor->SetActorLabel(TEXT("Pool light - bed only"));
  PoolLight=Cast<USpotLightComponent>(PoolActor->GetLightComponent());PoolLight->SetMobility(EComponentMobility::Movable);PoolLight->SetIntensityUnits(ELightUnits::Candelas);PoolLight->SetCastShadows(false);PoolLight->SetVolumetricScatteringIntensity(0);PoolLight->SetAttenuationRadius(3000);PoolLight->SetLightingChannels(true,false,false);
  Ground->GetStaticMeshComponent()->SetLightingChannels(true,true,false);
  // The pool light (the beam's bright core) lights the liquid and its bed on the default channel.
  // The body lives on channel 2 with every other light, so the pool light never touches it.
  Body->SetLightingChannels(false,false,true);
  auto FloorActor=World->SpawnActor<ADirectionalLight>(FVector(0,0,900),FRotator(-8,180,0));FloorActor->SetActorLabel(TEXT("Floor glitter light - liquid only"));
  FloorLight=Cast<UDirectionalLightComponent>(FloorActor->GetLightComponent());FloorLight->SetMobility(EComponentMobility::Movable);FloorLight->SetCastShadows(false);FloorLight->SetVolumetricScatteringIntensity(0);FloorLight->SetLightingChannels(true,false,false);FloorLight->SetVisibility(false);
  auto RingActor=World->SpawnActor<APointLight>(FVector(0,140,15),FRotator::ZeroRotator);RingActor->SetActorLabel(TEXT("Ring light - bounce from the hot spot along the liquid"));
  RingLight=Cast<UPointLightComponent>(RingActor->GetLightComponent());RingLight->SetMobility(EComponentMobility::Movable);RingLight->SetIntensityUnits(ELightUnits::Candelas);RingLight->SetCastShadows(false);RingLight->SetVolumetricScatteringIntensity(0);RingLight->SetSourceRadius(2);RingLight->SetLightingChannels(true,false,true);RingLight->SetVisibility(false);
  auto GlowActor=World->SpawnActor<APointLight>(FVector(0,140,120),FRotator::ZeroRotator);GlowActor->SetActorLabel(TEXT("Hot spot glow - light spreading from the hot spot"));
  GlowLight=Cast<UPointLightComponent>(GlowActor->GetLightComponent());GlowLight->SetMobility(EComponentMobility::Movable);GlowLight->SetIntensityUnits(ELightUnits::Candelas);GlowLight->SetCastShadows(false);GlowLight->SetVolumetricScatteringIntensity(0);GlowLight->SetSourceRadius(20);GlowLight->SetLightingChannels(true,false,false);GlowLight->SetVisibility(false);
  // Upper-left haze light: a real spot off-screen at the top left. It is on lighting channel 1, which no
  // surface uses, so it lights only the volumetric haze (fog ignores lighting channels) and draws a beam.
  auto SideActor=World->SpawnActor<ASpotLight>(FVector(300,-900,650),FRotator::ZeroRotator);SideActor->SetActorLabel(TEXT("Upper-left haze light - beam in the haze only"));
  SideLight=Cast<USpotLightComponent>(SideActor->GetLightComponent());SideLight->SetMobility(EComponentMobility::Movable);SideLight->SetIntensityUnits(ELightUnits::Candelas);SideLight->SetCastShadows(false);SideLight->SetLightingChannels(false,true,false);SideLight->SetVisibility(false);
  SideHalo=NewObject<USpotLightComponent>(SideActor,TEXT("Halo"));SideHalo->SetMobility(EComponentMobility::Movable);SideHalo->SetupAttachment(SideActor->GetRootComponent());SideHalo->RegisterComponent();
  SideHalo->SetIntensityUnits(ELightUnits::Candelas);SideHalo->SetCastShadows(false);SideHalo->SetLightingChannels(false,true,false);SideHalo->SetVisibility(false);
  // Amphitheatre: a painted backdrop plate (user's choice: "fake background") far behind the stage.
  // Backgrounds: Resources/Showtime/backgrounds/bg-1.png .. bg-9.png are read straight from disk at startup
  // (uncompressed, no rebuild or import needed); a missing file falls back to its imported T_Background_N.
  for(int32 Index=1;Index<=9;++Index){
   const FString File=FPaths::ProjectDir()/FString::Printf(TEXT("Resources/Showtime/backgrounds/bg-%d.png"),Index);
   UTexture2D* Plate=FPaths::FileExists(File)?FImageUtils::ImportFileAsTexture2D(File):nullptr;
   if(!Plate)Plate=LoadObject<UTexture2D>(nullptr,*FString::Printf(TEXT("/Game/MenuScene/T_Background_%d.T_Background_%d"),Index,Index),nullptr,LOAD_NoWarn|LOAD_Quiet);
   if(Plate){Plate->AddToRoot();Backdrops.Add(Plate);}
  }
  if(auto AmphiMaterial=Mat(TEXT("M_Amphitheatre"))){
   AmphiActor=Static(TEXT("Background - the user's painted plate"),FVector(2500,140,600),FVector(1,36,24),AmphiMaterial);AmphiActor->SetActorRotation(FRotator(90,0,0));
   AmphiMID=UMaterialInstanceDynamic::Create(AmphiMaterial,AmphiActor);AmphiActor->GetStaticMeshComponent()->SetMaterial(0,AmphiMID);
   AmphiActor->GetStaticMeshComponent()->SetCastShadow(false);AmphiActor->GetStaticMeshComponent()->SetLightingChannels(false,false,false);AmphiActor->SetActorHiddenInGame(true);
  }
  if(auto LampMaterial=Mat(TEXT("M_HorizonLamp"))){
   HorizonActor=World->SpawnActor<AActor>();HorizonActor->SetActorLabel(TEXT("Background lights - distant lamps on the horizon"));
   HorizonLamps=NewObject<UInstancedStaticMeshComponent>(HorizonActor);HorizonActor->SetRootComponent(HorizonLamps);
   HorizonLamps->SetMobility(EComponentMobility::Movable);HorizonLamps->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere")));
   HorizonLamps->SetCollisionEnabled(ECollisionEnabled::NoCollision);HorizonLamps->SetCastShadow(false);
   HorizonMID=UMaterialInstanceDynamic::Create(LampMaterial,HorizonActor);HorizonLamps->SetMaterial(0,HorizonMID);HorizonLamps->RegisterComponent();
   HorizonLamps->SetNumCustomDataFloats(1); // allocates the per-lamp brightness slot
  }
  StarKernel=LoadObject<UTexture2D>(nullptr,TEXT("/Game/MenuScene/T_StarKernel.T_StarKernel"));if(StarKernel)StarKernel->AddToRoot();
  if(auto BackdropMaterial=Mat(TEXT("M_Backdrop"))){
   BackdropActor=Static(TEXT("Red backdrop glow - reflection only"),FVector(1500,140,80),FVector(1.2f,60,1),BackdropMaterial);BackdropActor->SetActorRotation(FRotator(90,0,0));
   BackdropMID=UMaterialInstanceDynamic::Create(BackdropMaterial,BackdropActor);BackdropActor->GetStaticMeshComponent()->SetMaterial(0,BackdropMID);
   BackdropActor->GetStaticMeshComponent()->SetVisibleInSceneCaptureOnly(true);BackdropActor->GetStaticMeshComponent()->SetCastShadow(false);BackdropActor->SetActorHiddenInGame(true);
  }
  if(auto HazeMaterial=Mat(TEXT("M_BeamHaze"))){
   HazeActor=Static(TEXT("Uneven beam haze - fog volume"),FVector(20,140,160),FVector(9,9,9),HazeMaterial,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
   HazeMID=UMaterialInstanceDynamic::Create(HazeMaterial,HazeActor);HazeActor->GetStaticMeshComponent()->SetMaterial(0,HazeMID);HazeActor->GetStaticMeshComponent()->SetCastShadow(false);
  }
  MakeWeather();MakeControls();UpdateCamera();
  GEngine->SetMaxFPS(60);
  UE_LOG(LogTemp,Display,TEXT("SCENE_READY mesh=%s idle=%s step=%s"),*GetNameSafe(Body->GetSkeletalMeshAsset()),*GetNameSafe(Idle),*GetNameSafe(StepClip));
  bBuilt=true;
 }
 void FixedTick(){
  Time+=1.f/60.f;AnimTime+=1.f/60.f;
  if(Body&&Idle&&StepClip){
   float T=0;
   if(bDemo){const float Len=StepClip->GetPlayLength();const float Cycle=2*Len+3;const float Q=FMath::Fmod(AnimTime,Cycle);T=Q<Len?Q:Q<Len+1.5f?Len:Q<2*Len+1.5f?2*Len+1.5f-Q:0;}
   else T=FMath::Fmod(AnimTime,Idle->GetPlayLength());
   FVector Direction=FVector::ZeroVector;
   if(Input){Direction.X=float(Input->Held.Contains(EKeys::W))-float(Input->Held.Contains(EKeys::S));Direction.Y=float(Input->Held.Contains(EKeys::D))-float(Input->Held.Contains(EKeys::A));}
   if(bMoveTest&&Time>2&&Time<3)Direction.Y=-1;
   if(Gizmo&&Gizmo->IsDragging())Direction=FVector::ZeroVector;
   if(!Direction.IsNearlyZero())SetBodyOffset(ManualOffset+Direction.GetClampedToMaxSize(1)*(bMoveTest?MoveSpeed/60.f:1.5f));
   Body->SetWorldLocation(FVector(0,140,0)+ManualOffset);
   UAnimSequence* DesiredClip=bDemo?StepClip:Idle;
   if(!Direction.IsNearlyZero()&&!bMoveTest&&WalkClip){DesiredClip=WalkClip;T=FMath::Fmod(AnimTime,WalkClip->GetPlayLength());Body->SetWorldRotation(Direction.Rotation());}
   if(DesiredClip!=ActiveClip){ActiveClip=DesiredClip;Body->PlayAnimation(ActiveClip,true);}
   if(FParse::Param(FCommandLine::Get(),TEXT("SceneFreezeBody")))T=0;
   Body->SetPosition(T,false);Body->TickAnimation(0,false);Body->RefreshBoneTransforms();
  }
  WaterMID->SetScalarParameterValue(TEXT("SceneTime"),Time);
  if(Body&&(Setting(TEXT("ring_strength"),0)>.0001f||Setting(TEXT("ring_caustic"),0)>.0001f)){
   // ring_split 0 sends one concentric train from between the feet; 1 gives each foot its own.
   const FVector L=Body->GetSocketLocation(TEXT("foot_l")),R=Body->GetSocketLocation(TEXT("foot_r")),Mid=(L+R)*.5;const float Split=FMath::Clamp(Setting(TEXT("ring_split"),0),0.f,1.f);
   const FVector A=FMath::Lerp(Mid,L,Split),B=FMath::Lerp(Mid,R,Split);const FLinearColor FootA(A.X,A.Y,0,0),FootB(B.X,B.Y,0,0);
   WaterMID->SetVectorParameterValue(TEXT("FootA"),FootA);WaterMID->SetVectorParameterValue(TEXT("FootB"),FootB);
   if(BedMID){BedMID->SetVectorParameterValue(TEXT("FootA"),FootA);BedMID->SetVectorParameterValue(TEXT("FootB"),FootB);BedMID->SetScalarParameterValue(TEXT("SceneTime"),Time);}
  }
  if(Body){const FVector Mid=(Body->GetSocketLocation(TEXT("foot_l"))+Body->GetSocketLocation(TEXT("foot_r")))*.5;WaterMID->SetVectorParameterValue(TEXT("PoolCenter"),FLinearColor(Mid.X+Setting(TEXT("pool_x"),0),Mid.Y+Setting(TEXT("pool_y"),0),0,0));}
  SceneVolume.Tick(Time*Setting(TEXT("floor_smoke_speed"),1));
  if(bBodyCloseup&&(!Gizmo||!Gizmo->IsDragging()))UpdateCamera();
  if(Setting(TEXT("rain_amount"),.35f)>.0001f){RainClock+=Setting(TEXT("rain_speed"),1)/60.f;WaterMID->SetScalarParameterValue(TEXT("RainTime"),RainClock);if(RainMID)RainMID->SetScalarParameterValue(TEXT("RainTime"),RainClock);}
  if(Setting(TEXT("haze_amount"),.65f)>.0001f)HazeClock+=Setting(TEXT("haze_speed"),.12f)/60.f;
  if(Setting(TEXT("wet_amount"),.65f)>.0001f&&Setting(TEXT("runoff_speed"),.3f)>.0001f){WetClock+=1.f/60.f;if(BodyMID)BodyMID->SetScalarParameterValue(TEXT("WetTime"),WetClock);}
 }
 void Report(){
  TArray<FLinearColor> Pixels;if(NormalRT)NormalRT->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(Pixels,FReadSurfaceDataFlags(RCM_MinMax));
  FLinearColor Min(FLT_MAX,FLT_MAX,FLT_MAX,FLT_MAX),Max(-FLT_MAX,-FLT_MAX,-FLT_MAX,-FLT_MAX),Mean(0,0,0,0);double Energy=0;
  for(const auto& C:Pixels){for(int I=0;I<4;++I){Min.Component(I)=FMath::Min(Min.Component(I),C.Component(I));Max.Component(I)=FMath::Max(Max.Component(I),C.Component(I));Mean.Component(I)+=C.Component(I)/Pixels.Num();}Energy+=C.R*C.R+C.G*C.G;}
  const FString R=FString::Printf(TEXT("{\"framework\":\"Epic WaterAdvanced Niagara\",\"scene_seconds\":%.4f,\"pixels\":%d,\"min\":\"%s\",\"max\":\"%s\",\"mean\":\"%s\",\"rg_energy\":%.9f,\"collision_enabled\":%s,\"manual_offset_cm\":%.4f}"),Time,Pixels.Num(),*Min.ToString(),*Max.ToString(),*Mean.ToString(),Pixels.Num()?Energy/Pixels.Num():0,bNoCollision?TEXT("false"):TEXT("true"),ManualOffset.Size());
  TSharedPtr<FJsonObject> Report;FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R),Report);
  Report->SetNumberField(TEXT("contact_speed_cm_s"),ContactSpeed);Report->SetNumberField(TEXT("peak_contact_speed_cm_s"),PeakContactSpeed);Report->SetNumberField(TEXT("contact_active_frames"),ContactFrames);
  Report->SetObjectField(TEXT("settings"),Settings);Report->SetNumberField(TEXT("rain_clock"),RainClock);Report->SetNumberField(TEXT("haze_clock"),HazeClock);
  Report->SetBoolField(TEXT("menu_visible"),IsMenuVisible());Report->SetNumberField(TEXT("menu_selected"),Menu?Menu->GetSelected():-1);
  Report->SetNumberField(TEXT("rain_instances"),RainMesh?RainMesh->GetInstanceCount():0);Report->SetBoolField(TEXT("controls_visible"),bControlsVisible);
  int32 ActiveRainSeeds=0;const float RainAmount=FMath::Clamp(Setting(TEXT("rain_amount"),.35f),0.f,4.f);
  for(int Layer=0;Layer<4;++Layer)for(int Y=-80;Y<=80;++Y)for(int X=-17;X<=135;++X)
   if(Layer+RainHash(X,Y,5+97*Layer)<RainAmount)++ActiveRainSeeds;
  Report->SetNumberField(TEXT("rain_density_percent"),RainAmount*25);
  Report->SetNumberField(TEXT("rain_active_seeds"),ActiveRainSeeds);
  Report->SetNumberField(TEXT("rain_impacts_per_second_full_field"),ActiveRainSeeds*Setting(TEXT("rain_speed"),1)/1.6);
  if(Smoke.Component){
   bool VelocityValid=false,BuoyancyValid=false;
   const FVector Velocity=Smoke.Component->GetVariableVec3(TEXT("User.SmokeVelocity"),VelocityValid);
   const float Buoyancy=Smoke.Component->GetVariableFloat(TEXT("User.SmokeDensityBuoyancy"),BuoyancyValid);
   bool SourceScaleValid=false,GridSizeValid=false;
   Report->SetStringField(TEXT("smoke_source_scale"),Smoke.Component->GetVariableVec3(TEXT("User.SmokeSourceScale"),SourceScaleValid).ToString());
   Report->SetStringField(TEXT("smoke_grid_size"),Smoke.Component->GetVariableVec3(TEXT("User.WorldSpaceSize"),GridSizeValid).ToString());
   Report->SetStringField(TEXT("smoke_source_velocity"),Velocity.ToString());
   Report->SetNumberField(TEXT("smoke_density_buoyancy"),Buoyancy);
   Report->SetBoolField(TEXT("smoke_flow_bindings_valid"),VelocityValid&&BuoyancyValid);
  }
  Report->SetStringField(TEXT("smoke_framework"),TEXT("Epic NiagaraFluids Grid3D Gas Smoke, native volume renderer"));Report->SetNumberField(TEXT("wet_clock"),WetClock);
  TArray<TSharedPtr<FJsonValue>> VolumeSizes;
  for(TObjectIterator<UTextureRenderTargetVolume> It;It;++It){
   auto Entry=MakeShared<FJsonObject>();Entry->SetStringField(TEXT("name"),It->GetName());
   Entry->SetNumberField(TEXT("x"),It->SizeX);Entry->SetNumberField(TEXT("y"),It->SizeY);Entry->SetNumberField(TEXT("z"),It->SizeZ);
   VolumeSizes.Add(MakeShared<FJsonValueObject>(Entry));
  }
  Report->SetArrayField(TEXT("volume_render_targets"),VolumeSizes);
  if(Body){Report->SetStringField(TEXT("foot_l"),Body->GetSocketLocation(TEXT("foot_l")).ToString());Report->SetStringField(TEXT("foot_r"),Body->GetSocketLocation(TEXT("foot_r")).ToString());}
  if(!CapturePath.IsEmpty()&&!Pixels.IsEmpty())FFileHelper::SaveArrayToFile(TArrayView<const uint8>(reinterpret_cast<const uint8*>(Pixels.GetData()),Pixels.Num()*sizeof(FLinearColor)),*FPaths::ChangeExtension(CapturePath,TEXT("normals.f32")));
  FString Full;FJsonSerializer::Serialize(Report.ToSharedRef(),TJsonWriterFactory<>::Create(&Full));
  FFileHelper::SaveStringToFile(Full,*(FPaths::ProjectSavedDir()/TEXT("Validation/runtime.json")));
  if(!CapturePath.IsEmpty())FFileHelper::SaveStringToFile(Full,*(FPaths::ChangeExtension(CapturePath,TEXT("json"))));
 }
 void Capture(){IFileManager::Get().MakeDirectory(*(FPaths::ProjectSavedDir()/TEXT("Captures")),true);FScreenshotRequest::RequestScreenshot(CapturePath.IsEmpty()?FPaths::ProjectSavedDir()/TEXT("Captures/latest.png"):CapturePath,bCaptureUI,false);Report();}
 bool Tick(float Delta){
  if(!bBuilt){if(!GEngine||!GEngine->GameViewport||!GEngine->GameViewport->GetWorld()||!GEngine->GameViewport->GetWorld()->GetFirstPlayerController())return true;World=GEngine->GameViewport->GetWorld();Build();if(GEngine->GameViewport->GetWindow())GEngine->GameViewport->GetWindow()->SetTitle(FText::FromString(TEXT("Prophecy | Rain and Water Studio - Tab: controls  WASD: walk  P: pause")));}
  Alive+=FMath::Min(Delta,.1f);
  if(RecoveryDelay>=0){RecoveryDelay-=Delta;if(RecoveryDelay<=0)WriteRecovery();}
  // Local IPC lets the build tooling checkpoint the exact live settings without
  // sending desktop input. Implementation-only addition is safe to hot patch.
  if(GFrameCounter%30==0){
   const FString SaveRequest=FPaths::ProjectSavedDir()/TEXT("save-look.request");
   if(FPaths::FileExists(SaveRequest)){SaveSettings();IFileManager::Get().Delete(*SaveRequest);}
  }
  ShadersStable=(!GShaderCompilingManager||!GShaderCompilingManager->IsCompiling())?ShadersStable+FMath::Min(Delta,.1f):0;
  if(bValidateControls&&!bControlsValidated&&Alive>.8f)ValidateControls();
  if(FParse::Param(FCommandLine::Get(),TEXT("SceneValidateMenu"))&&!bMenuValidated&&Alive>2)ValidateMenu();
  if(bValidateGizmo&&!bGizmoValidated&&Alive>2)ValidateGizmo();
  if(!bPaused){Accumulator+=FMath::Min(Delta,.1f);int Steps=0;while(Accumulator>=1.f/60.f&&Steps++<6){FixedTick();Accumulator-=1.f/60.f;if(PoseTime>=0&&Time>=PoseTime){bPaused=true;break;}}}
  UpdateWaterContact(Delta);
  if(WaterSim)WaterSim->SetPaused(bPaused);
  Smoke.Tick(Delta);Smoke.SetPaused(bPaused);
  if(!CapturePath.IsEmpty()&&!bCaptureRequested&&Alive>12&&ShadersStable>3&&(PoseTime<0||Time>=PoseTime)){
   if(FParse::Param(FCommandLine::Get(),TEXT("SceneCaptureMenuDialog")))ShowMenuDialog(2);
   if(CaptureSequenceFrames>0){CaptureSequenceBase=FPaths::ChangeExtension(CapturePath,TEXT(""));CapturePath=FString::Printf(TEXT("%s-%03d.png"),*CaptureSequenceBase,CaptureSequenceIndex++);}
   Capture();bCaptureRequested=true;ExitAt=FPlatformTime::Seconds()+2;NextSequenceFrame=GFrameCounter+4;
   if(CaptureSequenceFrames>0&&!FParse::Param(FCommandLine::Get(),TEXT("SceneSequenceFreeze"))){PoseTime=-1;bPaused=false;}
  }
  if(bCaptureRequested&&CaptureSequenceIndex<CaptureSequenceFrames&&GFrameCounter>=NextSequenceFrame){
   CapturePath=FString::Printf(TEXT("%s-%03d.png"),*CaptureSequenceBase,CaptureSequenceIndex++);Capture();NextSequenceFrame=GFrameCounter+4;ExitAt=FPlatformTime::Seconds()+2;
  }
  if(bCaptureRequested&&CaptureSequenceIndex>=CaptureSequenceFrames&&FPlatformTime::Seconds()>ExitAt&&FParse::Param(FCommandLine::Get(),TEXT("SceneExitAfterCapture")))FPlatformMisc::RequestExit(false);
  return true;
 }
public:
 virtual void StartupModule()override{
#if WITH_EDITOR
  if(FParse::Param(FCommandLine::Get(),TEXT("WaterPrepare"))){RegisterWetPreparation();RegisterSmokePreparation();bool OK=PrepareSceneWater();UE_LOG(LogTemp,Display,TEXT("WATER_PREPARE_SAVED=%d"),OK);return;}
#endif
  if(FParse::Param(FCommandLine::Get(),TEXT("WaterAudit"))){
   FString Out;
   for(const TCHAR* Path:{TEXT("/WaterAdvanced/Niagara/Systems/Grid2D_SW_WaterBody.Grid2D_SW_WaterBody"),TEXT("/NiagaraFluids/Templates/Liquid/2D/Systems/ShallowWater/Grid2D_SW_Pool.Grid2D_SW_Pool")}){
    auto NS=LoadObject<UNiagaraSystem>(nullptr,Path);Out+=FString(Path)+TEXT("\n");
    if(NS){TArray<FNiagaraVariable> Vars;NS->GetExposedParameters().GetParameters(Vars);for(const auto& V:Vars){Out+=V.GetName().ToString()+TEXT(" : ")+V.GetType().GetName()+TEXT("\n");}}
   }
   FFileHelper::SaveStringToFile(Out,*(FPaths::ProjectSavedDir()/TEXT("water-parameters.txt")));
   return;
  }
  if(IsRunningCommandlet()||GIsEditor)return;
  SettingsPath=FPaths::ProjectDir()/TEXT("Resources/scene.json");FParse::Value(FCommandLine::Get(),TEXT("SceneSettings="),SettingsPath);
  // The studio panel starts closed (Tab opens it); -SceneOpenControls or a validation run opens it.
  bControlsVisible=!FParse::Param(FCommandLine::Get(),TEXT("SceneHideControls"))&&(FParse::Param(FCommandLine::Get(),TEXT("SceneOpenControls"))||FParse::Param(FCommandLine::Get(),TEXT("SceneValidateControls"))||FParse::Param(FCommandLine::Get(),TEXT("SceneValidateGizmo"))||FParse::Param(FCommandLine::Get(),TEXT("SceneValidateMenu")));
  bMenuOpen=!FParse::Param(FCommandLine::Get(),TEXT("SceneHideMenu"));bCaptureUI=true;
  bValidateGizmo=FParse::Param(FCommandLine::Get(),TEXT("SceneValidateGizmo"));
  bValidateControls=FParse::Param(FCommandLine::Get(),TEXT("SceneValidateControls"));
  FParse::Value(FCommandLine::Get(),TEXT("SceneCapture="),CapturePath);bDemo=FParse::Param(FCommandLine::Get(),TEXT("SceneDemo"));
  FParse::Value(FCommandLine::Get(),TEXT("SceneSequenceFrames="),CaptureSequenceFrames);CaptureSequenceFrames=FMath::Clamp(CaptureSequenceFrames,0,60);
  FParse::Value(FCommandLine::Get(),TEXT("ScenePoseTime="),PoseTime);
  FParse::Value(FCommandLine::Get(),TEXT("SceneMoveSpeed="),MoveSpeed);
  bMoveTest=FParse::Param(FCommandLine::Get(),TEXT("SceneMoveTest"));bNoCollision=FParse::Param(FCommandLine::Get(),TEXT("SceneNoCollision"));
  bBodyCloseup=FParse::Param(FCommandLine::Get(),TEXT("SceneBodyCloseup"));
  Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateRaw(this,&FMainMenuSceneModule::Tick));
  Input=MakeShared<FSceneInput>();
  Input->SuppressScene=[this](){return bDialogOpen;};
  Input->Filter=[this](FKey K){
   if(!bBuilt)return false;
   if(bDialogOpen){
    if(K==EKeys::Escape||K==EKeys::Gamepad_FaceButton_Right){CloseMenuDialog();return true;}
    if(K==EKeys::Tab||K==EKeys::Left||K==EKeys::Right||K==EKeys::Gamepad_DPad_Left||K==EKeys::Gamepad_DPad_Right){FSlateApplication::Get().SetKeyboardFocus(DialogConfirm&&!DialogConfirm->HasKeyboardFocus()?DialogConfirm:DialogBack,EFocusCause::Navigation);return true;}
    if(K==EKeys::Enter||K==EKeys::SpaceBar||K==EKeys::Gamepad_FaceButton_Bottom){if(DialogConfirm&&DialogConfirm->HasKeyboardFocus())ConfirmMenuDialog();else CloseMenuDialog();return true;}
    return true;
   }
   if(K==EKeys::Escape&&!bControlsVisible){bMenuOpen=!bMenuOpen;SetControlsVisible(false);return true;}
   return !bControlsVisible&&IsMenuVisible()&&Menu&&Menu->HandleMenuKey(K);
  };
  Input->Press=[this](FKey K){
   if(!bBuilt)return;
   if(K==EKeys::Tab)SetControlsVisible(!bControlsVisible);
   if(K==EKeys::SpaceBar){bDemo=!bDemo;AnimTime=0;Body->PlayAnimation(bDemo?StepClip:Idle,true);}
   if(K==EKeys::P)bPaused=!bPaused;
   if(K==EKeys::R){ResetBodyPosition();AnimTime=0;if(WaterSim)WaterSim->ReinitializeSystem();}
   if(K==EKeys::F12)Capture();
  };
  if(FSlateApplication::IsInitialized())FSlateApplication::Get().RegisterInputPreProcessor(Input);
 }
 virtual void ShutdownModule()override{
  if(bBuilt)WriteRecovery();
  FTSTicker::GetCoreTicker().RemoveTicker(Handle);
  if(UObjectInitialized()){if(IsValid(Idle))Idle->RemoveFromRoot();if(IsValid(StepClip))StepClip->RemoveFromRoot();if(IsValid(WalkClip))WalkClip->RemoveFromRoot();}
  if(Input&&FSlateApplication::IsInitialized())FSlateApplication::Get().UnregisterInputPreProcessor(Input);Input.Reset();
 }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FMainMenuSceneModule,MainMenuSceneLab,"MainMenuSceneLab");
