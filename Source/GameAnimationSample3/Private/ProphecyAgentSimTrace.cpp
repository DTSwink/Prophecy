#include "ProphecyAgentSimTrace.h"

#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/SimpleConstructionScript.h"
#include "Engine/SCS_Node.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "Engine/StaticMesh.h"
#include "Chaos/Convex.h"
#include "PhysicsEngine/BodySetup.h"
#include "Physics/PhysicsInterfaceCore.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintComponent.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "BoneControllers/AnimNode_ModifyBone.h"
#include "Animation/AnimInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "ProphecyAgent.h"
#include "ProphecyJoltBodyComponent.h"
#include "ProphecyJoltCharacterComponent.h"
#include "ProphecyJoltWorldSubsystem.h"
#include "ProphecyJoltBody.h"
#include "ProphecyJoltStaticBody.h"
#include "ProphecyJoltRig.h"
#include "ProphecyBodyflipRigProfile.h"
#include "Misc/Paths.h"
#include "ProphecyJoltSceneCollisionComponent.h"
#include "UObject/UObjectIterator.h"
#include "ProphecyFootPinningTypes.h"
#include "UObject/UnrealType.h"

namespace ProphecyAgentSimTraceDetail
{
const TCHAR* const TraceBones[] = { TEXT("root"), TEXT("pelvis"), TEXT("spine_03"), TEXT("head"), TEXT("upperarm_l"), TEXT("hand_l"),
	TEXT("upperarm_r"), TEXT("hand_r"), TEXT("thigh_l"), TEXT("foot_l"), TEXT("thigh_r"), TEXT("foot_r") };

// v33: -AgentSimTraceFull prints every per-frame float with %.17g (round-trip exact) instead of fixed decimals, so a
// trace can be compared bit for bit with the AgentSim lab without diagnostics inside game code.
bool bFull = false;
const TCHAR* FullFmt(const TCHAR* Fmt)
{
	if (!bFull) return Fmt;
	static TMap<const TCHAR*, FString> Cache;
	if (const FString* Hit = Cache.Find(Fmt)) return **Hit;
	FString R; const int32 N = FCString::Strlen(Fmt);
	for (int32 I = 0; I < N; ++I)
	{
		if (Fmt[I] == TCHAR('%') && I + 3 < N && Fmt[I + 1] == TCHAR('.') && FChar::IsDigit(Fmt[I + 2]) && Fmt[I + 3] == TCHAR('f')) { R += TEXT("%.17g"); I += 3; continue; }
		R.AppendChar(Fmt[I]);
	}
	return *Cache.Add(Fmt, R);
}
FString Pf(const TCHAR* Fmt, ...)
{
	TCHAR Buffer[4096];
	const TCHAR* F = FullFmt(Fmt);
	va_list Args;
	va_start(Args, Fmt);
	FCString::GetVarArgs(Buffer, UE_ARRAY_COUNT(Buffer), F, Args);
	va_end(Args);
	return FString(Buffer);
}
FString Vec(const FVector& V) { return Pf(TEXT("[%.4f,%.4f,%.4f]"), V.X, V.Y, V.Z); }
FString Xf(const FTransform& T)
{
	const FVector L = T.GetLocation(); const FQuat Q = T.GetRotation();
	return Pf(TEXT("[%.4f,%.4f,%.4f,%.5f,%.5f,%.5f,%.5f]"), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W);
}
FString Quote(const FString& S) { return TEXT("\"") + S.ReplaceCharWithEscapedChar() + TEXT("\""); }
}
namespace AgentSimTraceNs = ProphecyAgentSimTraceDetail;

bool UProphecyAgentSimTraceSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Path;
	if (!Super::ShouldCreateSubsystem(Outer) || !FParse::Value(FCommandLine::Get(), TEXT("AgentSimTrace="), Path)) return false;
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld();
}

void UProphecyAgentSimTraceSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FParse::Value(FCommandLine::Get(), TEXT("AgentSimTrace="), OutPath);
	FParse::Value(FCommandLine::Get(), TEXT("AgentSimFrames="), Frames);
	bVars = FParse::Param(FCommandLine::Get(), TEXT("AgentSimVars"));
	AgentSimTraceNs::bFull = FParse::Param(FCommandLine::Get(), TEXT("AgentSimTraceFull"));
	FString HoldText;
	if (FParse::Value(FCommandLine::Get(), TEXT("AgentSimHold="), HoldText, false))
	{
		TArray<FString> Items; HoldText.ParseIntoArray(Items, TEXT(","));
		for (const FString& Item : Items)
		{
			TArray<FString> P; Item.ParseIntoArray(P, TEXT(":"));
			if (P.Num() == 3) Holds.Add({ FKey(FName(*P[0])), FCString::Atoi(*P[1]), FCString::Atoi(*P[2]) });
		}
	}
	// The output is opened at the first recorded frame: -game also creates transient worlds (startup/entry)
	// before the requested map, and those must neither truncate the file nor end the run.
	UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: armed for %s (%d frames, %d holds)"), *GetWorld()->GetMapName(), Frames, Holds.Num());
	PreTickHandle = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UProphecyAgentSimTraceSubsystem::OnPreActorTick);
	PostTickHandle = FWorldDelegates::OnWorldPostActorTick.AddUObject(this, &UProphecyAgentSimTraceSubsystem::OnPostActorTick);
}

void UProphecyAgentSimTraceSubsystem::OnPreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds)
{
	// Diagnostics: tick state of every agent and of the NN manager at the start of the first world ticks.
	if (World != GetWorld() || PreTicks >= 3) return;
	++PreTicks;
	if (PreTicks == 1 && !Probe.IsTickFunctionRegistered())
	{
		// Second probe at the end of the frame's tick groups (after physics and publication).
		ProbeLate.Owner = this;
		ProbeLate.Name = TEXT("late");
		ProbeLate.TickGroup = TG_LastDemotable;
		ProbeLate.bCanEverTick = true;
		ProbeLate.RegisterTickFunction(World->PersistentLevel);
		Probe.Name = TEXT("afteragents");
		// Runs in TG_PrePhysics after every agent's actor tick: logs whether ReceiveTick ran this frame.
		Probe.Owner = this;
		Probe.TickGroup = TG_PrePhysics;
		Probe.bCanEverTick = true;
		Probe.RegisterTickFunction(World->PersistentLevel);
		TArray<AActor*> Agents;
		UGameplayStatics::GetAllActorsOfClass(World, AProphecyAgent::StaticClass(), Agents);
		for (AActor* A : Agents) Probe.AddPrerequisite(A, A->PrimaryActorTick);
	}
	TArray<AActor*> All;
	UGameplayStatics::GetAllActorsOfClass(World, AActor::StaticClass(), All);
	for (AActor* Actor : All)
	{
		if (!Actor || !(Actor->IsA<AProphecyAgent>() || Actor->GetClass()->GetName().Contains(TEXT("Manager")))) continue;
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: pretick %d gframe=%llu t=%.6f type=%d %s begun=%d tick_reg=%d tick_en=%d group=%d last=%.6f"),
			PreTicks, (unsigned long long)GFrameCounter, World->GetTimeSeconds(), int32(TickType), *Actor->GetName(), Actor->HasActorBegunPlay() ? 1 : 0,
			Actor->PrimaryActorTick.IsTickFunctionRegistered() ? 1 : 0, Actor->PrimaryActorTick.IsTickFunctionEnabled() ? 1 : 0,
			int32(Actor->PrimaryActorTick.TickGroup), Actor->PrimaryActorTick.GetLastTickGameTime());
		if (!Actor->IsA<AProphecyAgent>()) continue;
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace:   %s actual=[%d,%d]"), *Actor->GetName(),
			int32(Actor->PrimaryActorTick.GetActualTickGroup()), int32(Actor->PrimaryActorTick.GetActualEndTickGroup()));
		for (const FTickPrerequisite& Pre : Actor->PrimaryActorTick.GetPrerequisites())
		{
			FTickFunction* F = Pre.PrerequisiteTickFunction;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace:     prereq %s en=%d group=%d actual=[%d,%d]"), F ? *F->DiagnosticMessage() : TEXT("null"),
				F && F->IsTickFunctionEnabled() ? 1 : 0, F ? int32(F->TickGroup) : -1, F ? int32(F->GetActualTickGroup()) : -1, F ? int32(F->GetActualEndTickGroup()) : -1);
		}
		TInlineComponentArray<UActorComponent*> Comps(Actor);
		for (UActorComponent* C : Comps)
			if (C && C->PrimaryComponentTick.IsTickFunctionEnabled())
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace:     comp tick %s (%s) group=%d actual=[%d,%d] prereqs=%d"), *C->GetName(), *C->GetClass()->GetName(),
					int32(C->PrimaryComponentTick.TickGroup), int32(C->PrimaryComponentTick.GetActualTickGroup()), int32(C->PrimaryComponentTick.GetActualEndTickGroup()),
					C->PrimaryComponentTick.GetPrerequisites().Num());
	}
}

void FProphecyAgentSimProbeTick::ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent)
{
	// Logs the player's magic cube Jolt body state at this probe's point of the frame (first frames only).
	if (!Owner || ++Count > 6) return;
	UWorld* World = Owner->GetWorld();
	TArray<AActor*> Agents;
	UGameplayStatics::GetAllActorsOfClass(World, AProphecyAgent::StaticClass(), Agents);
	for (AActor* A : Agents)
	{
		if (!A->GetName().EndsWith(TEXT("_C_0"))) continue;
		FString Ticks;
		if (FProperty* P = A->GetClass()->FindPropertyByName(TEXT("ttick debug"))) P->ExportTextItem_InContainer(Ticks, A, nullptr, A, PPF_None);
		TInlineComponentArray<UProphecyJoltBodyComponent*> Bodies(A);
		for (UProphecyJoltBodyComponent* B : Bodies)
		{
			FProphecyJoltBodyState St;
			if (!B || !B->GetSourceComponent() || B->GetSourceComponent()->GetName() != TEXT("magic Cube") || !B->GetBodyState(St)) continue;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: probe %s gframe=%llu ttick=%s cube pos=(%.4f,%.4f) vel=(%.4f,%.4f) dyn=%d act=%d rev=%llu stopped=%d err=%s"),
				*Name, (unsigned long long)GFrameCounter, *Ticks, St.PositionCm.X, St.PositionCm.Y, St.CenterOfMassVelocityCmPerSecond.X, St.CenterOfMassVelocityCmPerSecond.Y,
				St.bDynamic ? 1 : 0, St.bActive ? 1 : 0, (unsigned long long)B->GetRevision(), B->IsSteppingStopped() ? 1 : 0, *B->GetLastError());
		}
	}
}

static void LogLiveCaptures(UWorld& InWorld, const TCHAR* Tag)
{
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		UStaticMeshComponent* Mesh = *It;
		if (!Mesh || Mesh->GetWorld() != &InWorld || !Mesh->IsRegistered() || !Mesh->IsSimulatingPhysics()) continue;
		FProphecyJoltBodySnapshot Snap;
		FString Error;
		if (!ProphecyJolt::Body::CaptureLiveBody(*Mesh, Snap, Error))
		{
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %s %s.%s failed: %s"), Tag, *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), *Error);
			continue;
		}
	// "<mass> | com xyz quat | inertia xyz | lin ang damping | maxang | depen(over,val) | iters p v proj | fric sfric rest fc rc | grav ccd macd inertiacond | shapes: kind dims @ xyz quat ; ..."
	const FProphecyJoltBodyData& B = Snap.Body;
	const FVector Com = B.MassFrameToBodyOrigin.GetLocation(); const FQuat CQ = B.MassFrameToBodyOrigin.GetRotation();
	FString Line = FString::Printf(TEXT("mass=%.6f com=(%.5f,%.5f,%.5f|%.6f,%.6f,%.6f,%.6f) I=(%.5f,%.5f,%.5f) damp=(%.4f,%.4f) maxang=%.4f depen=(%d,%.3f) iters=(%d,%d,%d) mat=(%.3f,%.3f,%.3f,%d,%d) flags=(%d,%d,%d,%d) shapes=%d:"),
		B.MassKg, Com.X, Com.Y, Com.Z, CQ.X, CQ.Y, CQ.Z, CQ.W, B.PrincipalInertiaKgCmSquared.X, B.PrincipalInertiaKgCmSquared.Y, B.PrincipalInertiaKgCmSquared.Z,
		B.LinearDamping, B.AngularDamping, B.MaxAngularVelocityRadiansPerSecond, B.bOverrideMaxDepenetrationVelocity ? 1 : 0, B.MaxDepenetrationVelocityCmPerSecond,
		int32(B.PositionSolverIterations), int32(B.VelocitySolverIterations), int32(B.ProjectionSolverIterations),
		B.Friction, B.StaticFriction, B.Restitution, int32(B.EffectiveFrictionCombineMode), int32(B.EffectiveRestitutionCombineMode),
		B.bGravityEnabled ? 1 : 0, B.bCCD ? 1 : 0, B.bMACD ? 1 : 0, B.bInertiaConditioning ? 1 : 0, B.Shapes.Num());
	for (const FProphecyJoltRigShape& Sh : B.Shapes)
	{
		const FVector L = Sh.LocalToBodyOrigin.GetLocation(); const FQuat Q = Sh.LocalToBodyOrigin.GetRotation();
		Line += FString::Printf(TEXT(" [k%d r=%.4f box=(%.4f,%.4f,%.4f) len=%.4f nv=%d @(%.4f,%.4f,%.4f|%.5f,%.5f,%.5f,%.5f)]"), int32(Sh.Kind), Sh.RadiusCm,
			Sh.BoxHalfExtentCm.X, Sh.BoxHalfExtentCm.Y, Sh.BoxHalfExtentCm.Z, Sh.CapsuleCylinderLengthCm, Sh.ConvexVerticesCm.Num(), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W);
	}
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %s %s.%s %s"), Tag, *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), *Line);
		// v30: full-precision mass inputs (Chaos mass frame, principal inertia, conditioning opt-in) handed to the plugin.
		{
			const FVector ML = B.MassFrameToBodyOrigin.GetLocation(); const FQuat MQ = B.MassFrameToBodyOrigin.GetRotation(); const FVector& PIn = B.PrincipalInertiaKgCmSquared;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %sm %s.%s mass=%.17g mf=%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g I=%.17g,%.17g,%.17g ic=%d"), Tag, *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(),
				B.MassKg, ML.X, ML.Y, ML.Z, MQ.X, MQ.Y, MQ.Z, MQ.W, PIn.X, PIn.Y, PIn.Z, B.bInertiaConditioning ? 1 : 0);
		}
		// v34: full-precision capture frames (component, body origin, body origin in component, attach parent).
		{
			auto X3 = [](const FTransform& T) { const FVector L = T.GetLocation(); const FQuat Q = T.GetRotation(); const FVector S3 = T.GetScale3D();
				return FString::Printf(TEXT("%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g|%.17g,%.17g,%.17g"), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W, S3.X, S3.Y, S3.Z); };
			const USceneComponent* Parent = Mesh->GetAttachParent();
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %sx %s.%s cw=%s bw=%s bc=%s pw=%s socket=%s"), Tag, *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(),
				*X3(Snap.ComponentToWorld), *X3(B.BodyOriginToWorld), *X3(Snap.BodyOriginToComponent), Parent ? *X3(Parent->GetComponentTransform()) : TEXT("-"), *Mesh->GetAttachSocketName().ToString());
		}
		// v29: full-precision captured convex vertices (first two shapes, first four vertices) and the scale inputs.
		for (int32 SI = 0; SI < FMath::Min(2, B.Shapes.Num()); ++SI)
		{
			FString V;
			for (int32 VI = 0; VI < FMath::Min(4, B.Shapes[SI].ConvexVerticesCm.Num()); ++VI)
				V += FString::Printf(TEXT(" %.17g,%.17g,%.17g"), B.Shapes[SI].ConvexVerticesCm[VI].X, B.Shapes[SI].ConvexVerticesCm[VI].Y, B.Shapes[SI].ConvexVerticesCm[VI].Z);
			const FVector CS = Mesh->GetComponentTransform().GetScale3D(); const FVector BS = Mesh->BodyInstance.Scale3D;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %sv %s.%s %d cs=%.17g,%.17g,%.17g bs=%.17g,%.17g,%.17g v=%s"), Tag, *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), SI,
				CS.X, CS.Y, CS.Z, BS.X, BS.Y, BS.Z, *V);
		}
	}
}

void UProphecyAgentSimTraceSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	// Before any actor BeginPlay (i.e. before Jolt admission): the exact native capture of every simulating
	// static mesh, for comparison with AgentSim's capture (agentsim_headless prints the same line).
	LogLiveCaptures(InWorld, TEXT("capture"));
	// v30: full-precision mass inputs of every physics-asset rig (agents and props): the plugin snapshot's Chaos mass
	// frame, principal inertia and conditioning opt-in, plus the prepared native principal moments.
	for (TObjectIterator<USkeletalMeshComponent> It; It; ++It)
	{
		USkeletalMeshComponent* SK = *It;
		if (!SK || SK->GetWorld() != &InWorld || !SK->IsRegistered() || !SK->GetPhysicsAsset()) continue;
		FProphecyJoltRigSnapshot RS; FProphecyJoltPreparedRig RP; FString RE;
		if (!ProphecyJolt::Rig::CaptureLiveRig(*SK, RS, RE) || !RP.Build(RS, RE))
		{ UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: rigm %s.%s failed: %s"), *GetNameSafe(SK->GetOwner()), *SK->GetName(), *RE); continue; }
		for (int32 BI = 0; BI < RS.Bodies.Num(); ++BI)
		{
			const FProphecyJoltRigBody& B = RS.Bodies[BI];
			const FVector ML = B.MassFrameToBodyOrigin.GetLocation(); const FQuat MQ = B.MassFrameToBodyOrigin.GetRotation(); const FVector& PIn = B.PrincipalInertiaKgCmSquared;
			double PM = 0; FQuat PQ = FQuat::Identity; FVector PP = FVector::ZeroVector;
			RP.GetBodyMassSummary(BI, PM, PQ, PP);
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: rigm %s.%s %d %s mass=%.17g mf=%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g I=%.17g,%.17g,%.17g ic=%d sim=%d pq=%.9g,%.9g,%.9g,%.9g pi=%.9g,%.9g,%.9g"),
				*GetNameSafe(SK->GetOwner()), *SK->GetName(), BI, *B.BodyName.ToString(), B.MassKg, ML.X, ML.Y, ML.Z, MQ.X, MQ.Y, MQ.Z, MQ.W, PIn.X, PIn.Y, PIn.Z,
				B.bInertiaConditioning ? 1 : 0, B.bSimulating ? 1 : 0, PQ.X, PQ.Y, PQ.Z, PQ.W, PP.X, PP.Y, PP.Z);
		}
		// v37: full-precision joint frames of the snapshot (body-origin local).
		for (int32 JI = 0; JI < RS.Joints.Num(); ++JI)
		{
			const FProphecyJoltRigJoint& J = RS.Joints[JI];
			auto X7 = [](const FTransform& T) { const FVector L = T.GetLocation(); const FQuat Q = T.GetRotation();
				return FString::Printf(TEXT("%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g"), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W); };
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: rigj %s.%s %d %s %d %d f1=%s f2=%s"), *GetNameSafe(SK->GetOwner()), *SK->GetName(), JI, *J.JointName.ToString(),
				J.Body1Index, J.Body2Index, *X7(J.Frame1), *X7(J.Frame2));
		}
	}
	// v37: full-precision constraint-component frames (UpdateConstraintFrames ran at InitializeComponent).
	for (TObjectIterator<UPhysicsConstraintComponent> It; It; ++It)
	{
		if (It->GetWorld() != &InWorld) continue;
		const FConstraintInstance& CI = It->ConstraintInstance;
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: cframe %s.%s p1=%.17g,%.17g,%.17g a1=%.17g,%.17g,%.17g s1=%.17g,%.17g,%.17g p2=%.17g,%.17g,%.17g a2=%.17g,%.17g,%.17g s2=%.17g,%.17g,%.17g"),
			*GetNameSafe(It->GetOwner()), *It->GetName(), CI.Pos1.X, CI.Pos1.Y, CI.Pos1.Z, CI.PriAxis1.X, CI.PriAxis1.Y, CI.PriAxis1.Z, CI.SecAxis1.X, CI.SecAxis1.Y, CI.SecAxis1.Z,
			CI.Pos2.X, CI.Pos2.Y, CI.Pos2.Z, CI.PriAxis2.X, CI.PriAxis2.Y, CI.PriAxis2.Z, CI.SecAxis2.X, CI.SecAxis2.Y, CI.SecAxis2.Z);
	}
	// v21: full-precision relative transforms of every scene component (the T3D export rounds to 6 decimals).
	for (TActorIterator<AActor> It(&InWorld); It; ++It)
	{
		TInlineComponentArray<USceneComponent*> Scene(*It);
		for (USceneComponent* C : Scene)
		{
			const FVector L = C->GetRelativeLocation(); const FRotator R = C->GetRelativeRotation(); const FVector S3 = C->GetRelativeScale3D();
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: xform %s %s %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g"), *It->GetName(), *C->GetName(),
				L.X, L.Y, L.Z, R.Pitch, R.Yaw, R.Roll, S3.X, S3.Y, S3.Z);
		}
	}
	// v35: full-precision relative transforms of the Blueprint class SCS templates (native code such as the holster
	// mount reads them as rest poses; the T3D export rounds them to 6 decimals). Super classes included.
	{
		TSet<const UBlueprintGeneratedClass*> Classes;
		for (TActorIterator<AActor> It(&InWorld); It; ++It)
			for (const UClass* C = It->GetClass(); C; C = C->GetSuperClass())
				if (const UBlueprintGeneratedClass* G = Cast<UBlueprintGeneratedClass>(C)) Classes.Add(G);
		for (const UBlueprintGeneratedClass* G : Classes)
			if (G->SimpleConstructionScript)
				for (const USCS_Node* N : G->SimpleConstructionScript->GetAllNodes())
					if (const USceneComponent* T = N ? Cast<USceneComponent>(N->ComponentTemplate) : nullptr)
					{
						const FVector L = T->GetRelativeLocation(); const FRotator R = T->GetRelativeRotation(); const FVector S3 = T->GetRelativeScale3D();
						UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: scsxform %s|%s %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g"), *G->GetName(), *N->GetVariableName().ToString(),
							L.X, L.Y, L.Z, R.Pitch, R.Yaw, R.Roll, S3.X, S3.Y, S3.Z);
					}
	}
	// v25: full-precision numeric properties (float/double and float structs) of project/Blueprint classes on
	// every actor and component: the T3D export prints them with 6 decimals. Written in T3D property syntax.
	{
		struct FNumText
		{
			static bool IsNumericStruct(const UScriptStruct* S)
			{
				static const TSet<FName> Names = { TEXT("Vector"), TEXT("Rotator"), TEXT("Quat"), TEXT("Transform"), TEXT("Vector2D"), TEXT("Vector3f"), TEXT("Vector4"), TEXT("LinearColor") };
				return S && Names.Contains(S->GetFName());
			}
			static bool Export(const FProperty* P, const void* V, FString& Out)
			{
				if (const FDoubleProperty* D = CastField<FDoubleProperty>(P)) { Out = FString::Printf(TEXT("%.17g"), D->GetPropertyValue(V)); return true; }
				if (const FFloatProperty* F = CastField<FFloatProperty>(P)) { Out = FString::Printf(TEXT("%.9g"), F->GetPropertyValue(V)); return true; }
				if (const FStructProperty* SP = CastField<FStructProperty>(P); SP && IsNumericStruct(SP->Struct))
				{
					Out = TEXT("(");
					bool bFirst = true;
					for (TFieldIterator<FProperty> It(SP->Struct); It; ++It)
					{
						FString Sub;
						if (!Export(*It, It->ContainerPtrToValuePtr<void>(V), Sub)) continue;
						Out += (bFirst ? TEXT("") : TEXT(",")) + It->GetName() + TEXT("=") + Sub;
						bFirst = false;
					}
					Out += TEXT(")");
					return true;
				}
				return false;
			}
		};
		auto Wanted = [](const FProperty* P)
		{
			const UClass* Owner = P->GetOwnerClass();
			if (!Owner) return false;
			const FString Pkg = Owner->GetOutermost()->GetName();
			return Pkg.StartsWith(TEXT("/Script/GameAnimationSample3")) || Pkg.StartsWith(TEXT("/Script/ProphecyJolt")) || Pkg.StartsWith(TEXT("/Game/"));
		};
		auto Dump = [&](const FString& ActorName, const FString& ObjName, UObject* O)
		{
			for (TFieldIterator<FProperty> It(O->GetClass()); It; ++It)
			{
				if (!Wanted(*It) || It->ArrayDim != 1 || It->HasAnyPropertyFlags(CPF_Transient)) continue;
				FString Text;
				if (!FNumText::Export(*It, It->ContainerPtrToValuePtr<void>(O), Text)) continue;
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: pprop %s %s %s %s"), *ActorName, *ObjName, *It->GetName().Replace(TEXT(" "), TEXT("\\s")), *Text);
			}
		};
		for (TActorIterator<AActor> It(&InWorld); It; ++It)
		{
			Dump(It->GetName(), TEXT("."), *It);
			TInlineComponentArray<UActorComponent*> Comps(*It);
			for (UActorComponent* C : Comps) if (C) Dump(It->GetName(), C->GetName().Replace(TEXT(" "), TEXT("\\s")), C);
		}
	}
	// v28: native rig profile (plugin capture + prepared mass/geometry) of each distinct non-agent physics asset,
	// e.g. the pots' hanging ropes, in the same JSON schema as AgentSim/data/native-rig.json.
	{
		TSet<const UPhysicsAsset*> SeenPA;
		for (TObjectIterator<USkeletalMeshComponent> It; It; ++It)
		{
			USkeletalMeshComponent* SK = *It;
			if (!SK || SK->GetWorld() != &InWorld || !SK->IsRegistered() || !SK->GetPhysicsAsset() || Cast<AProphecyAgent>(SK->GetOwner()) || SeenPA.Contains(SK->GetPhysicsAsset())) continue;
			SeenPA.Add(SK->GetPhysicsAsset());
			FProphecyJoltRigSnapshot RS; FProphecyJoltPreparedRig RP; FString RE, Json;
			if (!ProphecyJolt::Rig::CaptureLiveRig(*SK, RS, RE) || !RP.Build(RS, RE) || !ProphecyBodyflip::SerializeRigProfile(RS, RP, Json, RE))
			{ UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: nativerig %s.%s failed: %s"), *GetNameSafe(SK->GetOwner()), *SK->GetName(), *RE); continue; }
			const FString File = FPaths::ProjectSavedDir() / TEXT("AgentSimExport") / (TEXT("native-rig-") + SK->GetPhysicsAsset()->GetName() + TEXT(".json"));
			FFileHelper::SaveStringToFile(Json, *File);
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: nativerig %s.%s -> %s (%d bodies, %d joints)"), *GetNameSafe(SK->GetOwner()), *SK->GetName(), *File, RS.Bodies.Num(), RS.Joints.Num());
		}
	}
	// v18: cooked Chaos convex hulls (raw float vertices, cooked order) of every static mesh in the world, and
	// a MACD-off retry of the live capture for bodies the plugin rejects only because MACD is recorded.
	{
		TSet<const UStaticMesh*> Seen;
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
		{
			UStaticMeshComponent* Mesh = *It;
			if (!Mesh || Mesh->GetWorld() != &InWorld || !Mesh->GetStaticMesh() || Seen.Contains(Mesh->GetStaticMesh())) continue;
			Seen.Add(Mesh->GetStaticMesh());
			const UBodySetup* Setup = Mesh->GetStaticMesh()->GetBodySetup();
			if (!Setup) continue;
			for (int32 E = 0; E < Setup->AggGeom.ConvexElems.Num(); ++E)
			{
				const Chaos::FConvexPtr& Hull = Setup->AggGeom.ConvexElems[E].GetChaosConvexMesh();
				if (!Hull) continue;
				FString V;
				for (int32 I = 0; I < Hull->NumVertices(); ++I) { const FVector3f P = Hull->GetVertex(I); V += FString::Printf(TEXT("%s%.9g,%.9g,%.9g"), I ? TEXT(";") : TEXT(""), P.X, P.Y, P.Z); }
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: convex %s %d %d %s"), *Mesh->GetStaticMesh()->GetPathName(), E, Hull->NumVertices(), *V);
				{
					// v20: cooked hull mass properties (unscaled): volume, COM, rotation of mass, unit-mass inertia.
					const Chaos::FVec3 C = Hull->GetCenterOfMass(); const Chaos::FRotation3 R = Hull->GetRotationOfMass(); const Chaos::FMatrix33 I = Hull->GetInertiaTensor(1.0);
					UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: convexmp %s %d %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g"),
						*Mesh->GetStaticMesh()->GetPathName(), E, double(Hull->GetVolume()), double(C.X), double(C.Y), double(C.Z), double(R.X), double(R.Y), double(R.Z), double(R.W),
						double(I.M[0][0]), double(I.M[0][1]), double(I.M[0][2]), double(I.M[1][0]), double(I.M[1][1]), double(I.M[1][2]), double(I.M[2][0]), double(I.M[2][1]), double(I.M[2][2]));
				}
			}
		}
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
		{
			UStaticMeshComponent* Mesh = *It;
			if (!Mesh || Mesh->GetWorld() != &InWorld || !Mesh->IsRegistered() || !Mesh->IsSimulatingPhysics() || !Mesh->BodyInstance.IsUsingMACD()) continue;
			Mesh->BodyInstance.SetUseMACD(false);
			FProphecyJoltBodySnapshot Snap; FString Error;
			const bool bOk = ProphecyJolt::Body::CaptureLiveBody(*Mesh, Snap, Error);
			Mesh->BodyInstance.SetUseMACD(true);
			if (!bOk) { UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: capturenomacd %s.%s failed: %s"), *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), *Error); continue; }
			const FProphecyJoltBodyData& B = Snap.Body;
			const FVector Com = B.MassFrameToBodyOrigin.GetLocation(); const FQuat CQ = B.MassFrameToBodyOrigin.GetRotation();
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: capturenomacd %s.%s mass=%.6f com=(%.5f,%.5f,%.5f|%.6f,%.6f,%.6f,%.6f) I=(%.5f,%.5f,%.5f) damp=(%.4f,%.4f) maxang=%.4f iters=(%d,%d,%d) mat=(%.3f,%.3f,%.3f,%d,%d) flags=(%d,%d,%d,%d) shapes=%d"),
				*GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), B.MassKg, Com.X, Com.Y, Com.Z, CQ.X, CQ.Y, CQ.Z, CQ.W, B.PrincipalInertiaKgCmSquared.X, B.PrincipalInertiaKgCmSquared.Y, B.PrincipalInertiaKgCmSquared.Z,
				B.LinearDamping, B.AngularDamping, B.MaxAngularVelocityRadiansPerSecond, int32(B.PositionSolverIterations), int32(B.VelocitySolverIterations), int32(B.ProjectionSolverIterations),
				B.Friction, B.StaticFriction, B.Restitution, int32(B.EffectiveFrictionCombineMode), int32(B.EffectiveRestitutionCombineMode),
				B.bGravityEnabled ? 1 : 0, B.bCCD ? 1 : 0, B.bMACD ? 1 : 0, B.bInertiaConditioning ? 1 : 0, B.Shapes.Num());
		}
	}
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		UStaticMeshComponent* Mesh = *It;
		if (!Mesh || Mesh->GetWorld() != &InWorld || !Mesh->IsRegistered() || Mesh->IsSimulatingPhysics() || !Mesh->GetOwner() || !Mesh->GetOwner()->IsA<AStaticMeshActor>()) continue;
		FProphecyJoltStaticBodySnapshot SSnap;
		FString Error;
		if (!ProphecyJolt::StaticBody::CaptureStaticBody(*Mesh, INDEX_NONE, SSnap, Error, true))
		{
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: static %s.%s failed: %s"), *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), *Error);
			continue;
		}
	// Static/kinematic receiver capture summary: flags, material and a geometry checksum per shape.
	{
		// v27: full-precision body origin vs component transform (Chaos particle pose vs scene transform).
		const FTransform& BO = SSnap.BodyOriginToWorld; const FTransform& CT = SSnap.ComponentToWorld;
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: staticp %s.%s bo=%.17g %.17g %.17g %.17g %.17g %.17g %.17g ct=%.17g %.17g %.17g %.17g %.17g %.17g %.17g"), *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(),
			BO.GetLocation().X, BO.GetLocation().Y, BO.GetLocation().Z, BO.GetRotation().X, BO.GetRotation().Y, BO.GetRotation().Z, BO.GetRotation().W,
			CT.GetLocation().X, CT.GetLocation().Y, CT.GetLocation().Z, CT.GetRotation().X, CT.GetRotation().Y, CT.GetRotation().Z, CT.GetRotation().W);
	}
	FString SLine = FString::Printf(TEXT("kin=%d coll=%d obj=%d fr=%.4f rest=%.4f cm=(%d,%d) origin=(%.4f,%.4f,%.4f|%.6f,%.6f,%.6f,%.6f) simple=%d mesh=%d:"),
		SSnap.bKinematic ? 1 : 0, int32(SSnap.CollisionEnabled), int32(SSnap.ObjectType), SSnap.Friction, SSnap.Restitution,
		int32(SSnap.EffectiveFrictionCombineMode), int32(SSnap.EffectiveRestitutionCombineMode),
		SSnap.BodyOriginToWorld.GetLocation().X, SSnap.BodyOriginToWorld.GetLocation().Y, SSnap.BodyOriginToWorld.GetLocation().Z,
		SSnap.BodyOriginToWorld.GetRotation().X, SSnap.BodyOriginToWorld.GetRotation().Y, SSnap.BodyOriginToWorld.GetRotation().Z, SSnap.BodyOriginToWorld.GetRotation().W,
		SSnap.SimpleShapes.Num(), SSnap.MeshShapes.Num());
	for (const FProphecyJoltRigShape& Sh : SSnap.SimpleShapes)
	{
		double Sum = 0.0; for (const FVector& V : Sh.ConvexVerticesCm) Sum += V.X + 2.0 * V.Y + 3.0 * V.Z;
		const FVector L = Sh.LocalToBodyOrigin.GetLocation();
		SLine += FString::Printf(TEXT(" [k%d nv=%d sum=%.4f r=%.4f box=(%.4f,%.4f,%.4f) @(%.4f,%.4f,%.4f) w=%u,%u,%u,%u]"), int32(Sh.Kind), Sh.ConvexVerticesCm.Num(), Sum, Sh.RadiusCm,
			Sh.BoxHalfExtentCm.X, Sh.BoxHalfExtentCm.Y, Sh.BoxHalfExtentCm.Z, L.X, L.Y, L.Z,
			Sh.NativeSimulationFilterWords[0], Sh.NativeSimulationFilterWords[1], Sh.NativeSimulationFilterWords[2], Sh.NativeSimulationFilterWords[3]);
	}
	for (const FProphecyJoltStaticMeshShape& Sh : SSnap.MeshShapes)
	{
		double Sum = 0.0; for (const FVector& V : Sh.VerticesCm) Sum += V.X + 2.0 * V.Y + 3.0 * V.Z;
		SLine += FString::Printf(TEXT(" [mesh nv=%d nt=%d sum=%.4f]"), Sh.VerticesCm.Num(), Sh.Triangles.Num(), Sum);
	}
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: static %s.%s %s"), *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), *SLine);
		// v29: full-precision captured convex vertices (first two shapes, first four vertices) and the scale inputs.
		for (int32 SI = 0; SI < FMath::Min(2, SSnap.SimpleShapes.Num()); ++SI)
		{
			FString V;
			for (int32 VI = 0; VI < FMath::Min(4, SSnap.SimpleShapes[SI].ConvexVerticesCm.Num()); ++VI)
				V += FString::Printf(TEXT(" %.17g,%.17g,%.17g"), SSnap.SimpleShapes[SI].ConvexVerticesCm[VI].X, SSnap.SimpleShapes[SI].ConvexVerticesCm[VI].Y, SSnap.SimpleShapes[SI].ConvexVerticesCm[VI].Z);
			const FVector CS = Mesh->GetComponentTransform().GetScale3D(); const FVector BS = Mesh->BodyInstance.Scale3D;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: staticv %s.%s %d cs=%.17g,%.17g,%.17g bs=%.17g,%.17g,%.17g v=%s"), *GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), SI,
				CS.X, CS.Y, CS.Z, BS.X, BS.Y, BS.Z, *V);
		}
	}
}

void UProphecyAgentSimTraceSubsystem::Deinitialize()
{
	if (Probe.IsTickFunctionRegistered()) Probe.UnRegisterTickFunction();
	if (ProbeLate.IsTickFunctionRegistered()) ProbeLate.UnRegisterTickFunction();
	FWorldDelegates::OnWorldPreActorTick.Remove(PreTickHandle);
	FWorldDelegates::OnWorldPostActorTick.Remove(PostTickHandle);
	if (!bDone && Out) Finish(FString::Printf(TEXT("world ended after %d frames"), Frame));
	Super::Deinitialize();
}

TStatId UProphecyAgentSimTraceSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UProphecyAgentSimTraceSubsystem, STATGROUP_Tickables);
}

void UProphecyAgentSimTraceSubsystem::Finish(const FString& Message)
{
	bDone = true;
	if (Out) { Out->Close(); delete Out; Out = nullptr; }
	FFileHelper::SaveStringToFile(Message, *(OutPath + TEXT(".done")));
	UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: %s"), *Message);
	FGenericPlatformMisc::RequestExit(false, TEXT("AgentSimTrace"));
}

void UProphecyAgentSimTraceSubsystem::ApplyHolds(UWorld& World)
{
	// Called after frame (Frame - 1) was recorded: edges for frame Frame are seen by its PlayerController tick.
	APlayerController* PC = World.GetFirstPlayerController();
	if (!PC || !PC->PlayerInput) return;
	for (const FHold& H : Holds)
	{
		if (Frame == H.From) PC->PlayerInput->InputKey(FInputKeyEventArgs::CreateSimulated(H.Key, IE_Pressed, 1.0f));
		if (Frame == H.To) PC->PlayerInput->InputKey(FInputKeyEventArgs::CreateSimulated(H.Key, IE_Released, 0.0f));
	}
}

void UProphecyAgentSimTraceSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
}

void UProphecyAgentSimTraceSubsystem::OnPostActorTick(UWorld* InWorld, ELevelTick TickType, float DeltaSeconds)
{
	// Sampled after every tick group (TG_LastDemotable included), i.e. the final state of the world tick.
	UWorld* World = GetWorld();
	if (InWorld != World) return;
	if (bDone || !World || !World->HasBegunPlay()) return;
	TArray<AActor*> Agents;
	UGameplayStatics::GetAllActorsOfClass(World, AProphecyAgent::StaticClass(), Agents);
	if (Agents.IsEmpty()) return;
	if (!Out)
	{
		IFileManager::Get().Delete(*(OutPath + TEXT(".done")), false, true, true);
		Out = IFileManager::Get().CreateFileWriter(*OutPath);
		if (!Out) { bDone = true; UE_LOG(LogTemp, Error, TEXT("AgentSimTrace: cannot write %s"), *OutPath); return; }
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: recording %s to %s"), *World->GetMapName(), *OutPath);
	}
	if (Frame == 1) LogLiveCaptures(*World, TEXT("capture1"));
	if (Frame == 2)
	{
		// v26: cooked hulls of meshes swapped in at runtime (e.g. the sword's training mesh after EquipSword).
		TSet<const UStaticMesh*> Seen;
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
		{
			UStaticMeshComponent* Mesh = *It;
			if (!Mesh || Mesh->GetWorld() != World || !Mesh->GetStaticMesh() || Seen.Contains(Mesh->GetStaticMesh())) continue;
			Seen.Add(Mesh->GetStaticMesh());
			const UBodySetup* Setup = Mesh->GetStaticMesh()->GetBodySetup();
			if (!Setup) continue;
			for (int32 E = 0; E < Setup->AggGeom.ConvexElems.Num(); ++E)
			{
				const Chaos::FConvexPtr& Hull = Setup->AggGeom.ConvexElems[E].GetChaosConvexMesh();
				if (!Hull) continue;
				FString V;
				for (int32 I = 0; I < Hull->NumVertices(); ++I) { const FVector3f P = Hull->GetVertex(I); V += FString::Printf(TEXT("%s%.9g,%.9g,%.9g"), I ? TEXT(";") : TEXT(""), P.X, P.Y, P.Z); }
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: convex2 %s %d %d %s"), *Mesh->GetStaticMesh()->GetPathName(), E, Hull->NumVertices(), *V);
				const Chaos::FVec3 C = Hull->GetCenterOfMass(); const Chaos::FRotation3 R = Hull->GetRotationOfMass(); const Chaos::FMatrix33 I = Hull->GetInertiaTensor(1.0);
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: convexmp2 %s %d %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g"),
					*Mesh->GetStaticMesh()->GetPathName(), E, double(Hull->GetVolume()), double(C.X), double(C.Y), double(C.Z), double(R.X), double(R.Y), double(R.Z), double(R.W),
					double(I.M[0][0]), double(I.M[0][1]), double(I.M[0][2]), double(I.M[1][0]), double(I.M[1][1]), double(I.M[1][2]), double(I.M[2][0]), double(I.M[2][1]), double(I.M[2][2]));
			}
		}
		// v32: full-precision Chaos mass of every dynamic static-mesh body after runtime mesh swaps (e.g. the equipped
		// swords, whose Chaos simulation is off once Jolt owns them), read exactly as the plugin capture reads it.
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
		{
			UStaticMeshComponent* Mesh = *It;
			if (!Mesh || Mesh->GetWorld() != World || !Mesh->IsRegistered()) continue;
			const FBodyInstance* BI = Mesh->GetBodyInstance();
			if (!BI || !BI->GetPhysicsActor()) continue;
			FTransform MF = FTransform::Identity; double M = 0; FVector PIn = FVector::ZeroVector; bool bDyn = false;
			FPhysicsCommand::ExecuteRead(BI->GetPhysicsActor(), [&](const FPhysicsActorHandle& Actor)
			{
				bDyn = FPhysicsInterface::IsDynamic(Actor);
				if (!bDyn) return;
				MF = FPhysicsInterface::GetComTransformLocal_AssumesLocked(Actor);
				M = FPhysicsInterface::GetMass_AssumesLocked(Actor);
				PIn = FPhysicsInterface::GetLocalInertiaTensor_AssumesLocked(Actor);
			});
			if (!bDyn) continue;
			const FVector ML = MF.GetLocation(); const FQuat MQ = MF.GetRotation(); const FVector CS = Mesh->GetComponentTransform().GetScale3D();
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: capture2m %s.%s mass=%.17g mf=%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g I=%.17g,%.17g,%.17g ic=%d sim=%d cs=%.17g,%.17g,%.17g mesh=%s"),
				*GetNameSafe(Mesh->GetOwner()), *Mesh->GetName(), M, ML.X, ML.Y, ML.Z, MQ.X, MQ.Y, MQ.Z, MQ.W, PIn.X, PIn.Y, PIn.Z, BI->IsInertiaConditioningEnabled() ? 1 : 0,
				Mesh->IsSimulatingPhysics() ? 1 : 0, CS.X, CS.Y, CS.Z, *GetPathNameSafe(Mesh->GetStaticMesh()));
		}
	}
	if (Frame < 40)
	{
		// v24: per-frame native world counters (a gap in slots = bodies created and destroyed in between).
		if (UProphecyJoltWorldSubsystem* JWD = World->GetSubsystem<UProphecyJoltWorldSubsystem>())
		{
			FProphecyJoltWorldDiagnostics D;
			if (JWD->GetDiagnostics(D).IsSuccess())
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: diag f=%d steps=%llu csteps=%d bodies=%u active=%u constraints=%u joints=%u suppressed=%u profiles=%u fails=%llu"),
					Frame, (unsigned long long)D.CompletedSteps, D.LastCollisionSteps, D.BodyCount, D.ActiveRigidBodyCount, D.ConstraintCount, D.GenericJointCount, D.SuppressedBodyPairCount, D.CollisionProfileCount, (unsigned long long)D.BodyCreationFailures);
		}
	}
	if (Frame < 40)
	{
		// v23: adapter slot (creation order) of every Jolt body: standalone adapters, scene collision, rig bones.
		// v24: full lists on frames 0, 1, 31, 32; otherwise only slots >= 99 (bodies beyond the initial set).
		const bool bFull = Frame < 2 || Frame == 31 || Frame == 32;
		auto LogSlot = [&](const TCHAR* Kind, const FString& Name, const FProphecyJoltBodyHandle& H)
		{
			if (!bFull && H.Slot < 99) return;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: slot f=%d %s %s %d %llu"), Frame, Kind, *Name, H.Slot, (unsigned long long)H.Generation);
		};
		for (TObjectIterator<UProphecyJoltBodyComponent> It; It; ++It)
		{
			FProphecyJoltBodyHandle H;
			if (It->GetWorld() != World || !It->GetSourceComponent() || !It->GetBodyHandle(H)) continue;
			LogSlot(TEXT("body"), GetNameSafe(It->GetSourceComponent()->GetOwner()) + TEXT(".") + It->GetSourceComponent()->GetName(), H);
		}
		for (TObjectIterator<UProphecyJoltSceneCollisionComponent> It; It; ++It)
		{
			if (It->GetWorld() != World) continue;
			for (TObjectIterator<UPrimitiveComponent> P; P; ++P)
			{
				FProphecyJoltBodyHandle H;
				if (P->GetWorld() != World || !It->GetBodyHandle(**P, INDEX_NONE, H)) continue;
				LogSlot(TEXT("scene"), GetNameSafe(P->GetOwner()) + TEXT(".") + P->GetName(), H);
			}
		}
		for (TActorIterator<AProphecyAgent> A(World); A; ++A)
		{
			UProphecyJoltCharacterComponent* JC = A->GetJoltCharacterComponent();
			if (!JC) continue;
			TSet<FName> Seen;
			TInlineComponentArray<USkeletalMeshComponent*> SM(*A);
			for (USkeletalMeshComponent* S : SM)
				if (UPhysicsAsset* PA = S ? S->GetPhysicsAsset() : nullptr)
					for (USkeletalBodySetup* BS : PA->SkeletalBodySetups)
					{
						FProphecyJoltBodyHandle H;
						if (!BS || Seen.Contains(BS->BoneName) || !JC->GetBodyHandle(BS->BoneName, H)) continue;
						Seen.Add(BS->BoneName);
						LogSlot(TEXT("rig"), A->GetName() + TEXT(".") + BS->BoneName.ToString(), H);
					}
		}
	}
	if (Frame < 4)
	{
		// v22: full-precision time step and kinematic fence state.
		UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: hp f=%d dt=%.17g appdt=%.17g time=%.17g"), Frame, double(World->GetDeltaSeconds()), FApp::GetDeltaTime(), World->GetTimeSeconds());
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			if (It->GetName() != TEXT("StaticMeshActor_7")) continue;
			const FTransform T = It->GetRootComponent()->GetComponentTransform(); const FQuat Q = T.GetRotation(); const FRotator R = It->GetRootComponent()->GetRelativeRotation();
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: hp f=%d fence q=%.17g %.17g %.17g %.17g rot=%.17g %.17g %.17g"), Frame, Q.X, Q.Y, Q.Z, Q.W, R.Pitch, R.Yaw, R.Roll);
		}
	}
	if (Frame < 2 && AgentSimTraceNs::bFull)
		for (TObjectIterator<UPhysicsConstraintComponent> It; It; ++It)
		{
			if (It->GetWorld() != World) continue;
			const FConstraintInstance& CI = It->ConstraintInstance;
			UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: cframe%d %s.%s p1=%.17g,%.17g,%.17g a1=%.17g,%.17g,%.17g s1=%.17g,%.17g,%.17g p2=%.17g,%.17g,%.17g a2=%.17g,%.17g,%.17g s2=%.17g,%.17g,%.17g"), Frame,
				*GetNameSafe(It->GetOwner()), *It->GetName(), CI.Pos1.X, CI.Pos1.Y, CI.Pos1.Z, CI.PriAxis1.X, CI.PriAxis1.Y, CI.PriAxis1.Z, CI.SecAxis1.X, CI.SecAxis1.Y, CI.SecAxis1.Z,
				CI.Pos2.X, CI.Pos2.Y, CI.Pos2.Z, CI.PriAxis2.X, CI.PriAxis2.Y, CI.PriAxis2.Z, CI.SecAxis2.X, CI.SecAxis2.Y, CI.SecAxis2.Z);
		}
	if (Frame < 2)
	{
		// v15: PhysicalMesh leg chain (bone-space vs mesh ref pose) and post-process ModifyBone node values.
		for (AActor* AA : Agents)
		{
			TInlineComponentArray<USkeletalMeshComponent*> SM(AA);
			for (USkeletalMeshComponent* C : SM)
			{
				UAnimInstance* PP = C->GetPostProcessInstance();
				UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: legs f=%d %s.%s anim=%s pp=%s disablepp=%d"), Frame, *AA->GetName(), *C->GetName(),
					*GetNameSafe(C->GetAnimInstance()), *GetNameSafe(PP), C->GetDisablePostProcessBlueprint() ? 1 : 0);
				if (PP && Frame == 0)
					for (TFieldIterator<FStructProperty> It(PP->GetClass()); It; ++It)
					{
						if (It->Struct != FAnimNode_ModifyBone::StaticStruct()) continue;
						const FAnimNode_ModifyBone* N = It->ContainerPtrToValuePtr<FAnimNode_ModifyBone>(PP);
						UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: ppnode %s.%s %s bone=%s alpha=%.6f T=(%.6f,%.6f,%.6f) R=(%.6f,%.6f,%.6f) S=(%.6f,%.6f,%.6f) mode=(%d,%d,%d) space=(%d,%d,%d) lod=%d"),
							*AA->GetName(), *C->GetName(), *It->GetName(), *N->BoneToModify.BoneName.ToString(), N->Alpha, N->Translation.X, N->Translation.Y, N->Translation.Z,
							N->Rotation.Pitch, N->Rotation.Yaw, N->Rotation.Roll, N->Scale.X, N->Scale.Y, N->Scale.Z,
							int32(N->TranslationMode), int32(N->RotationMode), int32(N->ScaleMode), int32(N->TranslationSpace), int32(N->RotationSpace), int32(N->ScaleSpace), N->LODThreshold);
					}
				const TArray<FTransform>& Local = C->GetBoneSpaceTransforms();
				const TArray<FTransform> CS = C->GetComponentSpaceTransforms();
				const FReferenceSkeleton* Ref = C->GetSkinnedAsset() ? &C->GetSkinnedAsset()->GetRefSkeleton() : nullptr;
				// v36: every bone's local and component-space transform at full precision (-AgentSimTraceFull only).
				if (AgentSimTraceNs::bFull)
					for (int32 I = 0; I < FMath::Min(Local.Num(), CS.Num()); ++I)
					{
						auto X17 = [](const FTransform& Tr) { const FVector L = Tr.GetLocation(); const FQuat Q = Tr.GetRotation(); const FVector S3 = Tr.GetScale3D();
							return FString::Printf(TEXT("%.17g,%.17g,%.17g|%.17g,%.17g,%.17g,%.17g|%.17g,%.17g,%.17g"), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W, S3.X, S3.Y, S3.Z); };
						UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: bonex f=%d %s.%s %d %s local=%s cs=%s"), Frame, *AA->GetName(), *C->GetName(), I,
							*C->GetBoneName(I).ToString(), *X17(Local[I]), *X17(CS[I]));
					}
				for (const TCHAR* Bone : {TEXT("pelvis"), TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), TEXT("ball_l"), TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), TEXT("ball_r"), TEXT("head")})
				{
					const int32 I = C->GetBoneIndex(Bone);
					if (I == INDEX_NONE) continue;
					auto X = [](const FTransform& Tr) { const FVector L = Tr.GetLocation(); const FQuat Q = Tr.GetRotation(); const FVector S3 = Tr.GetScale3D();
						return FString::Printf(TEXT("(%.6f,%.6f,%.6f|%.7f,%.7f,%.7f,%.7f|%.6f,%.6f,%.6f)"), L.X, L.Y, L.Z, Q.X, Q.Y, Q.Z, Q.W, S3.X, S3.Y, S3.Z); };
					UE_LOG(LogTemp, Display, TEXT("AgentSimTrace: bone f=%d %s.%s %s local=%s ref=%s cs=%s"), Frame, *AA->GetName(), *C->GetName(), Bone,
						Local.IsValidIndex(I) ? *X(Local[I]) : TEXT("-"), Ref && Ref->GetRefBonePose().IsValidIndex(I) ? *X(Ref->GetRefBonePose()[I]) : TEXT("-"), CS.IsValidIndex(I) ? *X(CS[I]) : TEXT("-"));
				}
			}
		}
	}
	const double T = World->GetTimeSeconds();
	if (LastTime >= 0.0 && FMath::Abs(T - LastTime) < 1e-9) return;
	const double Dt = LastTime < 0.0 ? 0.0 : T - LastTime;
	LastTime = T;

	FString Row = AgentSimTraceNs::Pf(TEXT("{\"frame\":%d,\"gframe\":%llu,\"dt\":%.6f,\"time\":%.6f,\"agents\":{"), Frame, (unsigned long long)GFrameCounter, Dt, T);
	for (int32 A = 0; A < Agents.Num(); ++A)
	{
		AProphecyAgent* Agent = Cast<AProphecyAgent>(Agents[A]);
		const FRotator R = Agent->GetActorRotation();
		Row += (A ? TEXT(",") : TEXT("")) + AgentSimTraceNs::Quote(Agent->GetName()) + AgentSimTraceNs::Pf(TEXT(":{\"loc\":%s,\"rot\":[%.4f,%.4f,%.4f],\"meshes\":{"),
			*AgentSimTraceNs::Vec(Agent->GetActorLocation()), R.Pitch, R.Yaw, R.Roll);
		TInlineComponentArray<USkeletalMeshComponent*> Meshes(Agent);
		for (int32 M = 0; M < Meshes.Num(); ++M)
		{
			Row += (M ? TEXT(",") : TEXT("")) + AgentSimTraceNs::Quote(Meshes[M]->GetName()) + TEXT(":{");
			bool bFirst = true;
			for (const TCHAR* Bone : AgentSimTraceNs::TraceBones)
			{
				if (!Meshes[M]->DoesSocketExist(Bone)) continue;
				Row += (bFirst ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Bone) + TEXT(":") + AgentSimTraceNs::Xf(Meshes[M]->GetSocketTransform(Bone, RTS_World));
				bFirst = false;
			}
			Row += TEXT("}");
		}
		Row += TEXT("},\"props\":{");
		TInlineComponentArray<UStaticMeshComponent*> Props(Agent);
		for (int32 P = 0; P < Props.Num(); ++P)
			Row += (P ? TEXT(",") : TEXT("")) + AgentSimTraceNs::Quote(Props[P]->GetName()) + TEXT(":") + AgentSimTraceNs::Xf(Props[P]->GetComponentTransform());
		Row += TEXT("},\"pstate\":{");
		TInlineComponentArray<UProphecyJoltBodyComponent*> JoltBodies(Agent);
		for (int32 P = 0; P < Props.Num(); ++P)
		{
			// [simulating, collision enabled, attached, |linear velocity|, Jolt adapter]
			UStaticMeshComponent* C = Props[P];
			int32 Jolt = 0;
			for (UProphecyJoltBodyComponent* B : JoltBodies) if (B && B->GetSourceComponent() == C && B->IsJoltBody()) Jolt = 1;
			Row += (P ? TEXT(",") : TEXT("")) + AgentSimTraceNs::Quote(C->GetName()) + AgentSimTraceNs::Pf(TEXT(":[%d,%d,%d,%.3f,%d]"), C->IsSimulatingPhysics() ? 1 : 0,
				int32(C->GetCollisionEnabled()), C->GetAttachParent() ? 1 : 0, C->GetPhysicsLinearVelocity().Size(), Jolt);
		}
		Row += TEXT("},\"jolt\":{");
		{
			// Each Jolt body adapter: source -> [pos xyz, COM velocity xyz, dynamic, active, revision]
			bool bFirstJ = true;
			for (UProphecyJoltBodyComponent* B : JoltBodies)
			{
				FProphecyJoltBodyState St;
				if (!B || !B->GetSourceComponent() || !B->GetBodyState(St)) continue;
				Row += (bFirstJ ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(B->GetSourceComponent()->GetName()) + AgentSimTraceNs::Pf(TEXT(":[%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d,%d,%llu]"),
					St.PositionCm.X, St.PositionCm.Y, St.PositionCm.Z, St.CenterOfMassVelocityCmPerSecond.X, St.CenterOfMassVelocityCmPerSecond.Y, St.CenterOfMassVelocityCmPerSecond.Z,
					St.bDynamic ? 1 : 0, St.bActive ? 1 : 0, (unsigned long long)B->GetRevision());
				bFirstJ = false;
			}
		}
		Row += TEXT("},\"rig\":{");
		{
			// v16: Jolt rig body of each traced bone -> [COM velocity xyz, angular velocity xyz, active]
			bool bFirstR = true;
			UProphecyJoltWorldSubsystem* JW = World->GetSubsystem<UProphecyJoltWorldSubsystem>();
			UProphecyJoltCharacterComponent* JC = Agent->GetJoltCharacterComponent();
			if (JW && JC)
				for (const TCHAR* Bone : AgentSimTraceNs::TraceBones)
				{
					FProphecyJoltBodyHandle H; FProphecyJoltBodyState St;
					if (!JC->GetBodyHandle(Bone, H) || !JW->ReadBody(H, St).IsSuccess()) continue;
					Row += (bFirstR ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Bone) + AgentSimTraceNs::Pf(TEXT(":[%.4f,%.4f,%.4f,%.5f,%.5f,%.5f,%d]"),
						St.CenterOfMassVelocityCmPerSecond.X, St.CenterOfMassVelocityCmPerSecond.Y, St.CenterOfMassVelocityCmPerSecond.Z,
						St.AngularVelocityRadiansPerSecond.X, St.AngularVelocityRadiansPerSecond.Y, St.AngularVelocityRadiansPerSecond.Z, St.bActive ? 1 : 0);
					bFirstR = false;
				}
		}
		Row += TEXT("},\"nn\":{");
		{
			// NN pose targets (interpolated world transforms) of the traced bones, and the controller class.
			TArray<FName> Names; TArray<FTransform> Future, Interp; float Alpha = 1.f;
			bool bFirstN = true;
			if (Agent->ReadNNFutureWorldPose(Names, Future, Interp, Alpha))
				for (int32 I = 0; I < Names.Num(); ++I)
					for (const TCHAR* Bone : AgentSimTraceNs::TraceBones)
						if (Names[I] == FName(Bone) && Interp.IsValidIndex(I))
						{
							Row += (bFirstN ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Bone) + TEXT(":") + AgentSimTraceNs::Xf(Interp[I]);
							bFirstN = false;
						}
			Row += (bFirstN ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Pf(TEXT("\"alpha\":%.5f,\"ctrl\":%s"), Alpha,
				*AgentSimTraceNs::Quote(Agent->GetController() ? Agent->GetController()->GetClass()->GetName() : FString(TEXT("None"))));
			Row += AgentSimTraceNs::Pf(TEXT(",\"held\":%d,\"hassword\":%d,\"gaze\":[%.5f,%.5f]"), IsValid(Agent->GetHeldSword()) ? 1 : 0, Agent->bUpperNNHasSword ? 1 : 0,
				Agent->UpperNNGazeYawNormalized, Agent->UpperNNGazePitchNormalized);
			if (const UCameraComponent* Cam = Agent->GetAgentCamera()) Row += TEXT(",\"cam\":") + AgentSimTraceNs::Xf(Cam->GetComponentTransform());
			if (const USpringArmComponent* Arm = Agent->GetAgentSpringArm()) Row += TEXT(",\"arm\":") + AgentSimTraceNs::Xf(Arm->GetComponentTransform());
			if (const AController* C = Agent->GetController())
			{
				const FRotator CR = C->GetControlRotation();
				Row += AgentSimTraceNs::Pf(TEXT(",\"ctrlrot\":[%.5f,%.5f,%.5f]"), CR.Pitch, CR.Yaw, CR.Roll);
			}
		}
		Row += TEXT("},\"dbg\":{");
		FProphecyFootPinningSample Pin;
		bool bDbg = false;
		if (Agent->GetLocomotionFootPinning(Pin))
		{
			Row += AgentSimTraceNs::Pf(TEXT("\"pin_raw\":[%.5f,%.5f],\"pin_eff\":[%.5f,%.5f]"), Pin.RawNetworkOutput.X, Pin.RawNetworkOutput.Y,
				Pin.EffectivePinning.X, Pin.EffectivePinning.Y);
			bDbg = true;
		}
		FVector Lin, Ang;
		if (Agent->GetRootVelocity(Lin, Ang)) { Row += (bDbg ? TEXT(",") : TEXT("")) + FString(TEXT("\"root_vel\":")) + AgentSimTraceNs::Vec(Lin); bDbg = true; }
		Row += (bDbg ? TEXT(",") : TEXT("")) + AgentSimTraceNs::Pf(TEXT("\"tick_en\":%d,\"tick_last\":%.6f"),
			Agent->PrimaryActorTick.IsTickFunctionEnabled() ? 1 : 0, Agent->PrimaryActorTick.GetLastTickGameTime());
		Row += TEXT("}");
		if (bVars)
		{
			// Blueprint-declared variables (AgentSim compares them with the VM's), containers skipped.
			Row += TEXT(",\"vars\":{");
			bool bFirstVar = true;
			for (TFieldIterator<FProperty> It(Agent->GetClass(), EFieldIteratorFlags::IncludeSuper); It; ++It)
			{
				FProperty* Prop = *It;
				if (!Cast<UBlueprintGeneratedClass>(Prop->GetOwnerClass()) || Prop->IsA<FArrayProperty>() || Prop->IsA<FMapProperty>() || Prop->IsA<FSetProperty>()) continue;
				FString Value;
				Prop->ExportTextItem_InContainer(Value, Agent, nullptr, Agent, PPF_None);
				Row += (bFirstVar ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Prop->GetName()) + TEXT(":") + AgentSimTraceNs::Quote(Value);
				bFirstVar = false;
			}
			Row += TEXT("}");
		}
		Row += TEXT("}");
	}
	Row += TEXT("},\"swords\":{");
	TArray<AActor*> All;
	UGameplayStatics::GetAllActorsOfClass(World, AActor::StaticClass(), All);
	bool bFirstSword = true;
	for (AActor* Actor : All)
	{
		if (!Actor || !Actor->GetClass()->GetName().Contains(TEXT("Sword"))) continue;
		Row += (bFirstSword ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Actor->GetName()) + TEXT(":") + AgentSimTraceNs::Xf(Actor->GetActorTransform());
		bFirstSword = false;
	}
	// Placed StaticMeshActors (balls, props): root component transform.
	Row += TEXT("},\"statics\":{");
	bool bFirstStatic = true;
	for (AActor* Actor : All)
	{
		if (!Actor || !Actor->IsA<AStaticMeshActor>() || !Actor->GetRootComponent()) continue;
		Row += (bFirstStatic ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Actor->GetName()) + TEXT(":") + AgentSimTraceNs::Xf(Actor->GetRootComponent()->GetComponentTransform());
		bFirstStatic = false;
	}
	// v19: every standalone Jolt body adapter in the world: owner.source -> [pos, quat, COM vel, ang vel, active]
	Row += TEXT("},\"bodies\":{");
	{
		bool bFirstB = true;
		for (TObjectIterator<UProphecyJoltBodyComponent> It; It; ++It)
		{
			FProphecyJoltBodyState St;
			if (It->GetWorld() != World || !It->GetSourceComponent() || !It->GetBodyState(St)) continue;
			Row += (bFirstB ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(GetNameSafe(It->GetSourceComponent()->GetOwner()) + TEXT(".") + It->GetSourceComponent()->GetName())
				+ AgentSimTraceNs::Pf(TEXT(":[%.5f,%.5f,%.5f,%.7f,%.7f,%.7f,%.7f,%.5f,%.5f,%.5f,%.6f,%.6f,%.6f,%d]"),
					St.PositionCm.X, St.PositionCm.Y, St.PositionCm.Z, St.Rotation.X, St.Rotation.Y, St.Rotation.Z, St.Rotation.W,
					St.CenterOfMassVelocityCmPerSecond.X, St.CenterOfMassVelocityCmPerSecond.Y, St.CenterOfMassVelocityCmPerSecond.Z,
					St.AngularVelocityRadiansPerSecond.X, St.AngularVelocityRadiansPerSecond.Y, St.AngularVelocityRadiansPerSecond.Z, St.bActive ? 1 : 0);
			bFirstB = false;
		}
	}
	// v16: native Jolt state of kinematic/static scene bodies (pos, rot, COM velocity, angular velocity).
	Row += TEXT("},\"sjolt\":{");
	bool bFirstSJ = true;
	if (UProphecyJoltWorldSubsystem* JW = World->GetSubsystem<UProphecyJoltWorldSubsystem>())
		for (TObjectIterator<UProphecyJoltSceneCollisionComponent> It; It; ++It)
		{
			if (It->GetWorld() != World) continue;
			for (AActor* Actor : All)
			{
				UPrimitiveComponent* Root = Actor && Actor->IsA<AStaticMeshActor>() ? Cast<UPrimitiveComponent>(Actor->GetRootComponent()) : nullptr;
				FProphecyJoltBodyHandle H; FProphecyJoltBodyState St;
				if (!Root || !It->GetBodyHandle(*Root, INDEX_NONE, H) || !JW->ReadBody(H, St).IsSuccess()) continue;
				Row += (bFirstSJ ? TEXT("") : TEXT(",")) + AgentSimTraceNs::Quote(Actor->GetName()) + AgentSimTraceNs::Pf(TEXT(":[%.5f,%.5f,%.5f,%.7f,%.7f,%.7f,%.7f,%.5f,%.5f,%.5f,%.6f,%.6f,%.6f,%d]"),
					St.PositionCm.X, St.PositionCm.Y, St.PositionCm.Z, St.Rotation.X, St.Rotation.Y, St.Rotation.Z, St.Rotation.W,
					St.CenterOfMassVelocityCmPerSecond.X, St.CenterOfMassVelocityCmPerSecond.Y, St.CenterOfMassVelocityCmPerSecond.Z,
					St.AngularVelocityRadiansPerSecond.X, St.AngularVelocityRadiansPerSecond.Y, St.AngularVelocityRadiansPerSecond.Z, St.bActive ? 1 : 0);
				bFirstSJ = false;
			}
		}
	Row += TEXT("}}\n");
	const FTCHARToUTF8 Utf8(*Row);
	Out->Serialize(const_cast<ANSICHAR*>(Utf8.Get()), Utf8.Length());
	++Frame;
	if (Frame >= Frames) { Finish(FString::Printf(TEXT("done %d frames"), Frame)); return; }
	ApplyHolds(*World);
}
