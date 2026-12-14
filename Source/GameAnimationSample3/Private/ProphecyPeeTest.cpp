#include "ProphecyPeeTest.h"
#include "ProphecyPee.h"
#include "ProphecyPeeStains.h"
#include "ProphecyAgent.h"
#include "Camera/CameraActor.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "RHI.h"
#include "RenderCore.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"

AProphecyPeeTestDirector::AProphecyPeeTestDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AProphecyPeeTestDirector::Log(const FString& Line)
{
	UE_LOG(LogTemp, Display, TEXT("PEETEST %s"), *Line);
	Report += Line + TEXT("\n");
	FFileHelper::SaveStringToFile(Report, *(OutDir / TEXT("report.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void AProphecyPeeTestDirector::SetCam(const FVector& Loc, const FVector& Target, float Fov)
{
	if (!Cam) return;
	Cam->SetActorLocationAndRotation(Loc, (Target - Loc).Rotation());
	Cam->GetCameraComponent()->SetFieldOfView(Fov);
}

void AProphecyPeeTestDirector::OnShot(int32 W, int32 H, const TArray<FColor>& Colors)
{
	if (Colors.Num() != W * H) return;
	IImageWrapperModule& M = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	TSharedPtr<IImageWrapper> Img = M.CreateImageWrapper(EImageFormat::JPEG);
	if (!Img.IsValid()) return;
	TArray<FColor> Opaque = Colors;
	for (FColor& C : Opaque) C.A = 255;
	Img->SetRaw(Opaque.GetData(), Opaque.Num() * sizeof(FColor), W, H, ERGBFormat::BGRA, 8);
	const FString Name = PendingName.IsEmpty() ? FString::Printf(TEXT("frame_%05d.jpg"), FrameIndex++) : PendingName + TEXT(".jpg");
	FFileHelper::SaveArrayToFile(Img->GetCompressed(PendingName.IsEmpty() ? 90 : 95), *(OutDir / Name));
	PendingName.Reset();
}

bool AProphecyPeeTestDirector::Frame(FVector& O, FVector& Fwd, FVector& Right) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	FVector D;
	if (!Pee || !Pee->DebugStream(O, D)) return false;
	Fwd = FVector(D.X, D.Y, 0).GetSafeNormal();
	Right = FVector::CrossProduct(FVector::UpVector, Fwd);
	return !Fwd.IsNearlyZero();
#endif
}

void AProphecyPeeTestDirector::LogPose(const TCHAR* Label)
{
#if !UE_BUILD_SHIPPING
	const USkeletalMeshComponent* M = Agent ? Agent->GetPoseReferenceMesh() : nullptr;
	if (!M) return;
	const FTransform P = M->GetSocketTransform(TEXT("pelvis"), RTS_World);
	auto Rel = [&](const TCHAR* Bone) { return P.InverseTransformPosition(M->GetSocketLocation(Bone)).ToString(); };
	FVector O, D; Pee->DebugStream(O, D);
	Log(FString::Printf(TEXT("pose %s: pelvis-local hand_r=%s hand_l=%s head=%s | origin=%s dir=%s"), Label, *Rel(TEXT("hand_r")), *Rel(TEXT("hand_l")), *Rel(TEXT("head")),
		*P.InverseTransformPosition(O).ToString(), *D.ToString()));
#endif
}

void AProphecyPeeTestDirector::BeginPlay()
{
	Super::BeginPlay();
	FString Out;
	OutDir = FParse::Value(FCommandLine::Get(), TEXT("PeeTestOut="), Out) ? Out : FPaths::ProjectSavedDir() / TEXT("PeeTest") / Scene;
	IFileManager::Get().MakeDirectory(*OutDir, true);
	FActorSpawnParameters P;
	Cam = GetWorld()->SpawnActor<ACameraActor>(FVector(0, 0, 300), FRotator::ZeroRotator, P);
	Cam->GetCameraComponent()->bConstrainAspectRatio = false;
	auto& PP = Cam->GetCameraComponent()->PostProcessSettings;
	PP.bOverride_AutoExposureSpeedUp = true; PP.AutoExposureSpeedUp = 6.f;
	PP.bOverride_AutoExposureSpeedDown = true; PP.AutoExposureSpeedDown = 6.f;
	PP.bOverride_MotionBlurAmount = true; PP.MotionBlurAmount = 0.f;
	ShotHandle = UGameViewportClient::OnScreenshotCaptured().AddUObject(this, &AProphecyPeeTestDirector::OnShot);
	Log(FString::Printf(TEXT("scene=%s out=%s"), *Scene, *OutDir));
}

void AProphecyPeeTestDirector::EndPlay(const EEndPlayReason::Type Reason)
{
	if (ShotHandle.IsValid()) UGameViewportClient::OnScreenshotCaptured().Remove(ShotHandle);
	Super::EndPlay(Reason);
}

void AProphecyPeeTestDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
	if (GetWorld()->IsPaused()) return;
	++Tick60;
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (PC && Cam && PC->GetViewTarget() != Cam) PC->SetViewTarget(Cam);
	auto Shot = [&](const TCHAR* Name) { PendingName = Name; FScreenshotRequest::RequestScreenshot(false); Log(FString::Printf(TEXT("shot %s t=%.2f"), Name, Tick60 / 60.0)); };
	const int32 Jobs = GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
	switch (Stage)
	{
	case 0:	// settle: shaders compiled, NN idle for a few seconds; remember where every agent stands
		if (Jobs > 0 && Tick60 < 60 * 600) { if (Tick60 % 600 == 0) Log(FString::Printf(TEXT("waiting for %d shader jobs"), Jobs)); return; }
		if (Tick60 < 60 * 6) return;
		Snapshot.Reset();
		for (TActorIterator<AProphecyAgent> It(GetWorld()); It; ++It) Snapshot.Emplace(*It, It->GetActorLocation());
		Stage = 10; LastShotTick = Tick60; return;
	case 10:	// pick the agent that stands still (the possessed one may be scripted to walk)
	{
		if (Tick60 - LastShotTick < 90) return;
		float Best = FLT_MAX;
		for (const auto& E : Snapshot)
		{
			AProphecyAgent* A = E.Key.Get();
			if (!A) continue;
			const float Moved = float(FVector::Dist(A->GetActorLocation(), E.Value));
			UProphecyPeeComponent* C = A->FindComponentByClass<UProphecyPeeComponent>();
			Log(FString::Printf(TEXT("agent %s moved=%.1f possessed=%d sword=%s pee=%d male=%d can=%d at=%s"), *A->GetName(), Moved, PC && PC->GetPawn() == A,
				*GetNameSafe(A->GetHeldSword()), C != nullptr, C && C->IsMale(), C && C->CanPee(), *A->GetActorLocation().ToString()));
			if (C && C->CanPee() && Moved < Best) { Best = Moved; Agent = A; Pee = C; }
		}
		if (!Pee || !Frame(O0, Fwd0, Right0)) { Log(TEXT("no pee component / pelvis - abort")); FGenericPlatformMisc::RequestExit(false, TEXT("PeeTest")); Stage = 99; return; }
		Base0 = Agent->GetActorLocation();
		{
			// -PeeParams=<file>: "Property=Value" lines applied to the chosen component (tuning without a rebuild)
			FString ParamsPath, Text;
			if (FParse::Value(FCommandLine::Get(), TEXT("PeeParams="), ParamsPath) && FFileHelper::LoadFileToString(Text, *ParamsPath))
			{
				TArray<FString> Lines; Text.ParseIntoArrayLines(Lines);
				for (FString L : Lines)
				{
					L.TrimStartAndEndInline();
					FString K, V;
					if (L.IsEmpty() || L.StartsWith(TEXT("#")) || !L.Split(TEXT("="), &K, &V)) continue;
					K.TrimStartAndEndInline(); V.TrimStartAndEndInline();
					FProperty* Prop = FindFProperty<FProperty>(UProphecyPeeComponent::StaticClass(), *K);
					const TCHAR* Ok = Prop ? Prop->ImportText_Direct(*V, Prop->ContainerPtrToValuePtr<void>(Pee.Get()), Pee.Get(), PPF_None) : nullptr;
					Log(FString::Printf(TEXT("param %s=%s %s"), *K, *V, Ok ? TEXT("ok") : TEXT("FAILED")));
				}
			}
		}
		Land0 = O0 + Fwd0 * 95.f - FVector::UpVector * 79.f;
		SetCam(O0 + Fwd0 * 75.f + Right0 * 310.f + FVector::UpVector * 30.f, O0 + Fwd0 * 45.f - FVector::UpVector * 22.f, 52.f);
		Log(FString::Printf(TEXT("chosen=%s moved=%.1f origin=%s fwd=%s actor=%s"), *Agent->GetName(), Best, *O0.ToString(), *Fwd0.ToString(), *Base0.ToString()));
		LogPose(TEXT("idle"));
		Stage = 1; LastShotTick = Tick60; return;
	}
	case 1:
		if (Tick60 - LastShotTick == 30) Shot(TEXT("still_before"));
		if (Tick60 - LastShotTick < 50) return;
		Log(FString::Printf(TEXT("start=%d"), Pee->StartPeeing()));
		StartTick = Tick60; bRecording = true; Stage = 2; return;
	case 2:
	{
		const double T = (Tick60 - StartTick) / 60.0;
		const FVector Drift = Agent->GetActorLocation() - Base0;
		// framing stays fixed unless the agent walks away (then it follows slowly)
		if (Drift.Size2D() > 40.f) { O0 += FVector(Drift.X, Drift.Y, 0) * .05f; Base0 += FVector(Drift.X, Drift.Y, 0) * .05f; }
		if (Pee->DebugLastLanding != FVector::ZeroVector) Land0 = FMath::Lerp(Land0, Pee->DebugLastLanding, .05f);
		if (Tick60 - StartTick == 150) LogPose(TEXT("flowing"));
		const FVector Up = FVector::UpVector;
		if (T < 3.6) SetCam(O0 + Fwd0 * 75.f + Right0 * 310.f + Up * 30.f, O0 + Fwd0 * 45.f - Up * 22.f, 52.f);				// side: man + arc + puddle
		else if (T < 6.6) SetCam(Land0 + Fwd0 * 55.f + Right0 * 85.f + Up * 22.f, Land0 - Fwd0 * 22.f + Up * 14.f, 48.f);	// low: splash, foam, puddle
		else if (T < 9.2) SetCam(O0 + Fwd0 * 150.f + Right0 * 95.f + Up * 25.f, O0 + Fwd0 * 22.f - Up * 18.f, 42.f);		// front 3/4: hands, stream
		else SetCam(O0 + Fwd0 * 75.f + Right0 * 310.f + Up * 30.f, O0 + Fwd0 * 45.f - Up * 22.f, 52.f);
		if (bRecording && (Tick60 & 1) == 0 && PendingName.IsEmpty()) FScreenshotRequest::RequestScreenshot(false);
		AccMs += Pee->DebugStats.TickMs; AccRays += Pee->DebugStats.Rays; AccDrops += Pee->DebugStats.Drops; AccRings += Pee->DebugStats.Rings; AccLand += Pee->DebugStats.Landings; ++AccN;
		if (AccN == 60)
		{
			const auto* St = GetWorld()->GetSubsystem<UProphecyPeeStainSubsystem>();
			Log(FString::Printf(TEXT("PEEPERF {\"t\":%.1f,\"phase\":%d,\"flow\":%.2f,\"tick_ms\":%.4f,\"rays\":%.1f,\"rings\":%.1f,\"drops\":%.1f,\"landings\":%d,\"jolt\":%d,\"groups\":%d,\"spots\":%d,\"stamps\":%d,\"raster_ms_total\":%.2f,\"uploads\":%d,\"upload_kb\":%.0f,\"gpu_ms\":%.2f,\"game_ms\":%.2f}"),
				T, int32(Pee->GetPeePhase()), Pee->GetFlow(), AccMs / AccN, AccRays / 60.0, AccRings / 60.0, AccDrops / 60.0, AccLand, Pee->DebugStats.bJolt,
				St ? St->Stats.Groups : -1, St ? St->Stats.Spots : -1, St ? St->Stats.Stamps : -1, St ? St->Stats.RasterMs : -1.0, St ? St->Stats.Uploads : -1, St ? St->Stats.UploadKB : -1.0,
				FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), FPlatformTime::ToMilliseconds(GGameThreadTime)));
			AccMs = 0; AccRays = AccDrops = AccRings = AccLand = AccN = 0;
		}
		if (Pee->GetPeePhase() == EProphecyPeePhase::Idle && StopTick < 0) { StopTick = Tick60; Log(FString::Printf(TEXT("pee finished after %.2f s"), T)); }
		if (StopTick >= 0 && Tick60 - StopTick > 60) { bRecording = false; Stage = 3; LastShotTick = Tick60; Log(FString::Printf(TEXT("recorded %d frames"), FrameIndex)); }
		if (T > 25) { Log(TEXT("timeout while peeing")); bRecording = false; Stage = 3; StopTick = Tick60; LastShotTick = Tick60; }
		return;
	}
	case 3:	// the stain: top-ish, then grazing (puddle gloss), then drying over time
	{
		const FVector Up = FVector::UpVector;
		const int64 A = Tick60 - StopTick;
		auto Top = [&] { SetCam(Land0 + Fwd0 * 75.f + Right0 * 45.f + Up * 145.f, Land0 - Fwd0 * 5.f, 45.f); };
		auto Graze = [&] { SetCam(Land0 + Fwd0 * 150.f + Right0 * 40.f + Up * 38.f, Land0 - Fwd0 * 15.f, 40.f); };
		if (A == 90) Top();
		if (A == 120) Shot(TEXT("stain_wet_top"));
		if (A == 150) Graze();
		if (A == 180) Shot(TEXT("stain_wet_graze"));
		if (A == 200) Top();
		const int64 Hold = int64(Pee->StainHoldSeconds * 60), Dry = int64(Pee->StainDrySeconds * 60);
		if (A == Hold + Dry / 4) Shot(TEXT("stain_dry25"));
		if (A == Hold + Dry / 2) Shot(TEXT("stain_dry50"));
		if (A == Hold + Dry * 3 / 4) Shot(TEXT("stain_dry75"));
		if (A == Hold + Dry + 30) { Shot(TEXT("stain_gone")); }
		if (A == Hold + Dry + 60)
		{
			const auto* St = GetWorld()->GetSubsystem<UProphecyPeeStainSubsystem>();
			Log(FString::Printf(TEXT("done groups_left=%d tick_enabled=%d"), St ? St->NumGroups() : -1, Pee->IsComponentTickEnabled()));
			FGenericPlatformMisc::RequestExit(false, TEXT("PeeTest"));
			Stage = 99;
		}
		return;
	}
	default: return;
	}
#endif
}
