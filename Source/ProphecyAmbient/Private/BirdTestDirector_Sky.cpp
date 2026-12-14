#include "BirdTestDirector.h"
#include "ProphecySky.h"
#include "LeafFall.h"
#include "EngineUtils.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "UObject/UnrealType.h"

// -BirdTest=sky (on the light /Engine/Maps/Entry): a sky stage with the engine's default sky (what mybasic uses: sky
// atmosphere, default volumetric clouds, height fog, real-time sky light, an atmosphere sun), a meadow, a hornbeam grove
// and distant tree clumps. Shots from six cameras with the default sky ("old"), then with AProphecySky ("new"), then
// variants. GPU time per camera (BIRDPERF) and a ProfileGPU breakdown.
//
// -SkyParams=<file> tunes everything without a rebuild. One command per line, '#' comments:
//   both|old|new  <command>           stage (both passes) / old pass only / Prophecy pass (actor props before it applies)
//   var <name> <cam> <cmd> ; <cmd>     a variant shot from camera <cam>, undone afterwards
// commands:
//   actor K=V            an AProphecySky property          cloud K=V / cloudv K=R,G,B   cloud material parameter
//   comp <Class> K=V     a property of every component of that class (e.g. DirectionalLightComponent Intensity=10)
//   cvar Name=V          console variable                   pp K=V   post process setting (unbound volume)
//   sunrot <Elev> <Yaw>  sun elevation / azimuth (deg)   exec <console command>
//   profile              (in a variant) a ProfileGPU after its perf window
//   cam X Y Z Yaw Pitch Fov   (in a variant) a custom camera (cm, degrees)

static const TCHAR* GSkyCamNames[] = { TEXT("sun"), TEXT("away"), TEXT("side"), TEXT("up"), TEXT("forest"), TEXT("high") };

namespace SkyTest
{
	bool SetProp(UObject* O, const FString& Name, const FString& Value, FString* Old)
	{
		FProperty* P = O ? O->GetClass()->FindPropertyByName(FName(*Name)) : nullptr;
		if (!P) return false;
		void* Ptr = P->ContainerPtrToValuePtr<void>(O);
		if (Old) { Old->Reset(); P->ExportTextItem_Direct(*Old, Ptr, nullptr, O, PPF_None); }
		const bool bOk = P->ImportText_Direct(*Value, Ptr, O, PPF_None) != nullptr;
		if (UActorComponent* C = Cast<UActorComponent>(O)) C->MarkRenderStateDirty();
		return bOk;
	}
	FLinearColor ParseColor(const FString& V)
	{
		TArray<FString> P;
		V.ParseIntoArray(P, TEXT(","));
		FLinearColor C(0, 0, 0, 1);
		for (int32 i = 0; i < FMath::Min(P.Num(), 4); ++i) C.Component(i) = FCString::Atof(*P[i]);
		return C;
	}
	float SunElev = 17.f, SunYaw = 215.f;
}

void ABirdTestDirector::SkyCommand(const FString& CmdIn, bool bActorPhase, bool bRecordUndo)
{
	using namespace SkyTest;
	TArray<FString> T;
	CmdIn.TrimStartAndEnd().ParseIntoArrayWS(T);
	if (T.Num() < 2) return;
	const FString Kind = T[0];
	if ((Kind == TEXT("actor")) != bActorPhase) return;
	auto KV = [](const FString& S, FString& K, FString& V) { return S.Split(TEXT("="), &K, &V); };
	FString K, V, Old;
	if (Kind == TEXT("actor"))
	{
		if (!SkyActor || !KV(T[1], K, V)) return;
		if (SetProp(SkyActor, K, V, &Old)) { if (bRecordUndo) SkyUndo.Add({ SkyActor.Get(), K, Old, false }); }
		else Log(TEXT("sky param: no actor property ") + K);
	}
	else if (Kind == TEXT("cloud") || Kind == TEXT("cloudv"))
	{
		UMaterialInstanceDynamic* M = SkyActor ? SkyActor->GetCloudMID() : nullptr;
		if (!M || !KV(T[1], K, V)) { Log(TEXT("sky param: no cloud material for ") + CmdIn); return; }
		if (Kind == TEXT("cloud"))
		{
			float O = 0.f;
			M->GetScalarParameterValue(FName(*K), O);
			M->SetScalarParameterValue(FName(*K), FCString::Atof(*V));
			if (bRecordUndo) SkyUndo.Add({ M, TEXT("s:") + K, FString::SanitizeFloat(O), false });
		}
		else
		{
			FLinearColor O;
			M->GetVectorParameterValue(FName(*K), O);
			M->SetVectorParameterValue(FName(*K), ParseColor(V));
			if (bRecordUndo) SkyUndo.Add({ M, TEXT("v:") + K, FString::Printf(TEXT("%f,%f,%f,%f"), O.R, O.G, O.B, O.A), false });
		}
	}
	else if (Kind == TEXT("comp") && T.Num() >= 3)
	{
		if (!KV(T[2], K, V)) return;
		int32 N = 0;
		for (TObjectIterator<UActorComponent> It; It; ++It)
		{
			if (It->GetWorld() != GetWorld() || It->IsTemplate() || It->GetClass()->GetName() != T[1]) continue;
			if (SetProp(*It, K, V, &Old)) { ++N; if (bRecordUndo) SkyUndo.Add({ *It, K, Old, false }); }
		}
		if (!N) Log(TEXT("sky param: nothing set for ") + CmdIn);
	}
	else if (Kind == TEXT("cvar"))
	{
		if (!KV(T[1], K, V)) return;
		IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(*K);
		if (!C) { Log(TEXT("sky param: no cvar ") + K); return; }
		if (bRecordUndo) SkyUndo.Add({ nullptr, K, C->GetString(), true });
		C->Set(*V, ECVF_SetByConsole);
	}
	else if (Kind == TEXT("pp"))
	{
		if (!KV(T[1], K, V)) return;
		APostProcessVolume* PPV = nullptr;
		for (TActorIterator<APostProcessVolume> It(GetWorld()); It; ++It) if (It->ActorHasTag(TEXT("SkyTest"))) PPV = *It;
		UScriptStruct* S = FPostProcessSettings::StaticStruct();
		FProperty* P = S->FindPropertyByName(FName(*K));
		FBoolProperty* B = CastField<FBoolProperty>(S->FindPropertyByName(FName(*(TEXT("bOverride_") + K))));
		if (!PPV || !P) { Log(TEXT("sky param: no post process setting ") + K); return; }
		void* Ptr = P->ContainerPtrToValuePtr<void>(&PPV->Settings);
		P->ExportTextItem_Direct(Old, Ptr, nullptr, nullptr, PPF_None);
		P->ImportText_Direct(*V, Ptr, nullptr, PPF_None);
		if (B) B->SetPropertyValue_InContainer(&PPV->Settings, true);
		if (bRecordUndo) SkyUndo.Add({ PPV, TEXT("pp:") + K, Old, false });
	}
	else if (Kind == TEXT("exec"))
	{
		const FString Line = CmdIn.TrimStartAndEnd().RightChop(5);
		Log(TEXT("exec ") + Line);
		if (GEngine) GEngine->Exec(GetWorld(), *Line);
	}
	else if (Kind == TEXT("cam") && T.Num() >= 7)
	{
		const FVector L(FCString::Atof(*T[1]), FCString::Atof(*T[2]), FCString::Atof(*T[3]));
		SetCam(L, L + FRotator(FCString::Atof(*T[5]), FCString::Atof(*T[4]), 0.f).Vector() * 1000.f, FCString::Atof(*T[6]));
	}
	else if (Kind == TEXT("sunrot") && T.Num() >= 3)
	{
		SunElev = FCString::Atof(*T[1]);
		SunYaw = FCString::Atof(*T[2]);
		for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It) It->SetActorRotation(FRotator(-SunElev, SunYaw + 180.f, 0.f));
	}
}

void ABirdTestDirector::SkySection(const FString& Section, bool bActorPhase)
{
	for (const FString& L : SkyLines)
	{
		FString Head, Rest;
		if (!L.TrimStart().Split(TEXT(" "), &Head, &Rest) || Head != Section) continue;
		SkyCommand(Rest, bActorPhase, false);
	}
}

void ABirdTestDirector::SkyRestore()
{
	bool bActor = false;
	for (int32 i = SkyUndo.Num() - 1; i >= 0; --i)
	{
		const FSkyUndo& U = SkyUndo[i];
		if (U.bCVar) { if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(*U.Prop)) C->Set(*U.Old, ECVF_SetByConsole); continue; }
		UObject* O = U.Obj.Get();
		if (!O) continue;
		if (UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(O))
		{
			if (U.Prop.StartsWith(TEXT("s:"))) M->SetScalarParameterValue(FName(*U.Prop.RightChop(2)), FCString::Atof(*U.Old));
			else M->SetVectorParameterValue(FName(*U.Prop.RightChop(2)), SkyTest::ParseColor(U.Old));
		}
		else if (APostProcessVolume* PPV = Cast<APostProcessVolume>(O))
		{
			if (FProperty* P = FPostProcessSettings::StaticStruct()->FindPropertyByName(FName(*U.Prop.RightChop(3))))
				P->ImportText_Direct(*U.Old, P->ContainerPtrToValuePtr<void>(&PPV->Settings), nullptr, PPF_None);
		}
		else
		{
			SkyTest::SetProp(O, U.Prop, U.Old, nullptr);
			bActor |= O == SkyActor.Get();
		}
	}
	SkyUndo.Reset();
	if (bActor && SkyActor) { SkyActor->Apply(); SkySection(TEXT("new"), false); }
}

void ABirdTestDirector::SpawnSkyStage()
{
	using namespace SkyTest;
	// the engine's default sky, as in a new level / mybasic
	const FTransform SunT(FRotator(-SunElev, SunYaw + 180.f, 0.f), FVector(0, 0, 500));
	ADirectionalLight* L = GetWorld()->SpawnActorDeferred<ADirectionalLight>(ADirectionalLight::StaticClass(), SunT);
	UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(L->GetLightComponent());
	LC->SetMobility(EComponentMobility::Movable);
	SetProp(LC, TEXT("bAtmosphereSunLight"), TEXT("True"), nullptr);
	SetProp(LC, TEXT("bEnableLightShaftOcclusion"), TEXT("True"), nullptr);
	L->FinishSpawning(SunT);
	ASkyLight* Sky = GetWorld()->SpawnActorDeferred<ASkyLight>(ASkyLight::StaticClass(), FTransform::Identity);
	Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Sky->GetLightComponent()->bRealTimeCapture = true;
	Sky->FinishSpawning(FTransform::Identity);
	FActorSpawnParameters P;
	GetWorld()->SpawnActor<ASkyAtmosphere>(P);
	if (AVolumetricCloud* VC = GetWorld()->SpawnActor<AVolumetricCloud>(P))
		if (UVolumetricCloudComponent* C = VC->FindComponentByClass<UVolumetricCloudComponent>())
			if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")))
				C->SetMaterial(M);
	GetWorld()->SpawnActor<AExponentialHeightFog>(P);
	if (APostProcessVolume* PPV = GetWorld()->SpawnActor<APostProcessVolume>(P)) { PPV->bUnbound = true; PPV->Tags.Add(TEXT("SkyTest")); }

	// ground: 400 km of meadow-coloured plain, a meadow of the forest's grass, a hornbeam grove, distant clumps of trees
	SpawnBox(FVector(0, 0, -50), FVector(4.0e7, 4.0e7, 100), FLinearColor(0.040f, 0.050f, 0.020f));
	UStaticMesh* T1 = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/_mygame/pcg/tree1.tree1"));
	UStaticMesh* T2 = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/_mygame/pcg/tree2.tree2"));
	const FVector Az = FRotator(0.f, SunYaw, 0.f).Vector();
	const FVector Side(-Az.Y, Az.X, 0.f);
	const FVector Fc = Side * 6000.f;
	if (T1 && T2)
	{
		AActor* Holder = GetWorld()->SpawnActor<AActor>();
		USceneComponent* Root = NewObject<USceneComponent>(Holder, TEXT("Root"));
		Holder->SetRootComponent(Root);
		Root->RegisterComponent();
		FRandomStream R(5);
		TArray<FTransform> X[2];
		auto Tree = [&](const FVector& Pos) { X[R.RandRange(0, 1)].Add(FTransform(FRotator(0.f, R.FRandRange(0.f, 360.f), 0.f), Pos - FVector(0, 0, 20), FVector(R.FRandRange(0.85f, 1.25f)))); };
		for (int32 i = 0; i < 46; ++i)																// the grove (camera inside, at its centre)
		{
			const float Rad = R.FRandRange(650.f, 3400.f), Ang = R.FRandRange(0.f, 2.f * PI);
			Tree(Fc + FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.f) * Rad);
		}
		for (int32 c = 0; c < 70; ++c)																// clumps from 150 m to 7 km
		{
			const float Rad = 15000.f + 685000.f * FMath::Square(R.FRand()), Ang = R.FRandRange(0.f, 2.f * PI);
			const FVector Cc(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, 0.f);
			if (FVector::Dist2D(Cc, Fc) < 9000.f) continue;
			const float Size = R.FRandRange(2500.f, 14000.f);
			const int32 N = int32(Size / 400.f);
			for (int32 i = 0; i < N; ++i)
			{
				const float r = Size * FMath::Sqrt(R.FRand()), a = R.FRandRange(0.f, 2.f * PI);
				Tree(Cc + FVector(FMath::Cos(a), FMath::Sin(a), 0.f) * r);
			}
		}
		for (int32 k = 0; k < 2; ++k)
		{
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder);
			C->SetMobility(EComponentMobility::Static);
			C->SetStaticMesh(k ? T2 : T1);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetupAttachment(Root);
			C->RegisterComponent();
			C->AddInstances(X[k], false, true);
		}
		Log(FString::Printf(TEXT("stage trees %d"), X[0].Num() + X[1].Num()));
	}
	else Log(TEXT("grove meshes missing"));
	LeafFall = ALeafFall::Find(this, true);
	LeafFall->RescanTrees();
	LeafFall->LeavesPerTreePerMinute = 2.f;
	LeafAnchor = FVector(1.0e7, 0, 0);			// (no leaf-test exclusions in the meadow)
	SpawnWindGrass(FVector::ZeroVector, FVector(1.0e7, 0, 0), Az, 6000.f, 52000);
	SpawnWindGrass(Fc, FVector(1.0e7, 0, 0), Az, 3600.f, 26000);
}

void ABirdTestDirector::SpawnProphecySky()
{
	const FTransform T = FTransform::Identity;
	SkyActor = GetWorld()->SpawnActorDeferred<AProphecySky>(AProphecySky::StaticClass(), T);
	SkySection(TEXT("new"), true);
	SkyActor->FinishSpawning(T);		// BeginPlay -> Apply
	SkySection(TEXT("new"), false);
	Log(TEXT("prophecy sky applied") + AProphecySky::Describe(GetWorld()));
}

void ABirdTestDirector::BuildSkyScene()
{
	FString ParamFile;
	if (FParse::Value(FCommandLine::Get(), TEXT("SkyParams="), ParamFile))
	{
		TArray<FString> Lines;
		FFileHelper::LoadFileToStringArray(Lines, *ParamFile);
		for (FString& L : Lines)
		{
			int32 Hash;
			if (L.FindChar(TEXT('#'), Hash)) L.LeftInline(Hash);
			L.TrimStartAndEndInline();
			if (!L.IsEmpty()) SkyLines.Add(L);
		}
		Log(FString::Printf(TEXT("sky params %s: %d lines"), *ParamFile, SkyLines.Num()));
	}
	if (SkyLines.Num() == 0)
		SkyLines = { TEXT("var cov30 away cloud Coverage=0.30"), TEXT("var cov55 away cloud Coverage=0.55"),
			TEXT("var ext02 away cloud Extinction=0.02"), TEXT("var ext15 away cloud Extinction=0.15") };

	// load the Prophecy cloud material now so its shaders compile during the first shader wait
	LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Prophecy/Ambient/Sky/MI_ProphecyClouds_RDR.MI_ProphecyClouds_RDR"));
	FApp::SetUseFixedTimeStep(true);
	FApp::SetFixedDeltaTime(1.0 / 30.0);
	SkySection(TEXT("both"), false);		// (sunrot before the stage is built: the grove / cameras follow the sun)
	SpawnSkyStage();
	SkySection(TEXT("both"), false);
	SkySection(TEXT("old"), false);
	AddWaitShaders(40.f);
	AddCall([this]()
	{
		Log(TEXT("survey") + AProphecySky::Describe(GetWorld()));
		const float Elev = SkyTest::SunElev, SunYaw = SkyTest::SunYaw;
		const FVector Az = FRotator(0.f, SunYaw, 0.f).Vector();
		const FVector Side(-Az.Y, Az.X, 0.f);
		const FVector Eye = GroundAt(FVector::ZeroVector) + FVector(0, 0, 170);
		auto Cam = [](const FVector& L, float Yaw, float Pitch, float Fov) { return FSkyCam{ L, L + FRotator(Pitch, Yaw, 0.f).Vector() * 1000.f, Fov }; };
		SkyCams.Reset();
		SkyCams.Add(Cam(Eye, SunYaw, FMath::Clamp(Elev - 12.f, 3.f, 40.f), 78.f));			// sun: looking into the light
		SkyCams.Add(Cam(Eye, SunYaw + 180.f, 8.f, 78.f));									// away: sunlit clouds
		SkyCams.Add(Cam(Eye, SunYaw + 95.f, 5.f, 88.f));									// side: horizon panorama
		SkyCams.Add(Cam(Eye, SunYaw + 150.f, 40.f, 85.f));									// up: clouds overhead
		SkyCams.Add(Cam(GroundAt(Side * 6000.f) + FVector(0, 0, 170), SunYaw + 8.f, FMath::Clamp(Elev - 3.f, 10.f, 48.f), 80.f));	// forest: in the grove, at the sun
		SkyCams.Add(Cam(GroundAt(-Az * 2500.f) + FVector(0, 0, 12000), SunYaw + 60.f, -6.f, 82.f));	// high: 120 m, aerial perspective, cloud shadows
		Log(FString::Printf(TEXT("sun elevation %.1f azimuth %.1f"), Elev, SunYaw));
	});
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		const TCHAR* Tag = Pass ? TEXT("new") : TEXT("old");
		if (Pass == 1)
		{
			AddCall([this]() { SpawnProphecySky(); });
			AddWaitShaders(10.f);
			AddWait(6.f);
		}
		for (int32 i = 0; i < UE_ARRAY_COUNT(GSkyCamNames); ++i)
		{
			AddCall([this, i]() { if (SkyCams.IsValidIndex(i)) SetCam(SkyCams[i].Loc, SkyCams[i].Look, SkyCams[i].Fov); });
			AddWait(4.f);		// TSR, cloud reconstruction, fog history
			AddPerfWindow(FString::Printf(TEXT("%s_%s"), Tag, GSkyCamNames[i]), 2.f);
			if (i != 2 && i != 5) AddCall([this, Tag, i]() { Log(FString::Printf(TEXT("profile %s_%s"), Tag, GSkyCamNames[i])); if (GEngine) GEngine->Exec(GetWorld(), TEXT("ProfileGPU")); });
			AddShot(FString::Printf(TEXT("%s_%s"), Tag, GSkyCamNames[i]), 1.f);
		}
	}
	// variants (each undone before the next)
	for (const FString& L : SkyLines)
	{
		TArray<FString> T;
		L.ParseIntoArrayWS(T);
		if (T.Num() < 4 || T[0] != TEXT("var")) continue;
		const FString Name = T[1];
		int32 CamIdx = 1;
		for (int32 i = 0; i < UE_ARRAY_COUNT(GSkyCamNames); ++i) if (T[2] == GSkyCamNames[i]) CamIdx = i;
		FString Body = L;
		for (int32 k = 0; k < 3; ++k) { FString A, B; Body.TrimStart().Split(TEXT(" "), &A, &B); Body = B; }
		TArray<FString> Cmds;
		Body.ParseIntoArray(Cmds, TEXT(";"));
		bool bProfile = false;
		for (int32 c = Cmds.Num() - 1; c >= 0; --c) if (Cmds[c].TrimStartAndEnd() == TEXT("profile")) { bProfile = true; Cmds.RemoveAt(c); }
		AddCall([this, Cmds, CamIdx, Name]()
		{
			if (SkyCams.IsValidIndex(CamIdx)) SetCam(SkyCams[CamIdx].Loc, SkyCams[CamIdx].Look, SkyCams[CamIdx].Fov);
			bool bActor = false;
			for (const FString& C : Cmds) { const int32 N = SkyUndo.Num(); SkyCommand(C, true, true); bActor |= SkyUndo.Num() > N; }
			if (bActor && SkyActor) { SkyActor->Apply(); SkySection(TEXT("new"), false); }
			for (const FString& C : Cmds) SkyCommand(C, false, true);
			Log(FString::Printf(TEXT("variant %s (%d changes)"), *Name, SkyUndo.Num()));
		});
		AddWait(4.f);
		AddPerfWindow(TEXT("var_") + Name, 2.f);
		if (bProfile) AddCall([this, Name]() { Log(TEXT("profile var_") + Name); if (GEngine) GEngine->Exec(GetWorld(), TEXT("ProfileGPU")); });
		AddShot(TEXT("var_") + Name, 1.f);
		AddCall([this]() { SkyRestore(); });
	}
}
