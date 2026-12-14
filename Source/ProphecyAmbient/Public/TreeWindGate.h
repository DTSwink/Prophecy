#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TreeWindGate.generated.h"

class AGlobalWind;
class UStaticMesh;
class UMaterialInterface;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;

/**
 * Per-tree wind gate: a tree's leaves move (World Position Offset on) only while a gust from AGlobalWind is over
 * the tree, plus HoldSeconds, with a FadeSeconds ramp in and out. Calm costs nothing on the GPU.
 *
 * Place one in a level and list the tree meshes. At BeginPlay, and on a slow rescan for PCG output that appears
 * or regenerates later, every instance of a tree mesh in an instanced component becomes its own runtime
 * StaticMeshComponent owned by this actor (the instanced component is hidden and keeps its collision; nothing in
 * the level or the PCG graph is edited). Plain StaticMeshComponents of a tree mesh are used as they are.
 * MaterialSwaps replaces materials on the trees at runtime (e.g. leaves -> per-tree leaf material, bark -> still bark).
 *
 * Per tree it writes custom primitive data: [7] = 1 - fade amplitude ("LabGateFade"),
 * [8..10] = gust direction xy and gust speed in m/s ("LabTreeGust"), read by the per-tree leaf material.
 * Console: treewind.Mode 0 = all trees still, 1 = gated (default), 2 = all trees on; treewind.Log 1 = log stats.
 * Grass: see bRigidShadowCacheGrass; treewind.GrassRigid 0 gives those components their own setting back.
 * Distances: treewind.TreeDistance / treewind.GrassDistance <cm> override the two Wind Distances live (-1 = use the properties).
 * Wind-driven grass = shadow-casting non-tree StaticMeshComponents whose base material reads AGlobalWind::Collection (MPC_GlobalWind).
 */
UCLASS()
class PROPHECYAMBIENT_API ATreeWindGate : public AActor
{
	GENERATED_BODY()

public:
	ATreeWindGate();

	/** Static meshes that count as trees. */
	UPROPERTY(EditAnywhere, Category = "Trees")
	TArray<TObjectPtr<UStaticMesh>> TreeMeshes;

	/** Material on the source tree -> material used at runtime. Slots with other materials are left as they are. */
	UPROPERTY(EditAnywhere, Category = "Trees")
	TMap<TObjectPtr<UMaterialInterface>, TObjectPtr<UMaterialInterface>> MaterialSwaps;

	/** Trees farther than this from the camera (cm) do not sway; any value above 0 also keeps leaf motion out of the sun shadow. 0 = trees as they are. */
	UPROPERTY(EditAnywhere, Category = "Wind Distances", meta = (DisplayName = "Tree Sway Distance (cm)", ClampMin = "0"))
	int32 WPODisableDistance = 1550;

	/** Grass farther than this from the camera (cm) does not sway; any value above 0 also keeps grass motion out of the sun shadow. 0 = grass as it is. */
	UPROPERTY(EditAnywhere, Category = "Wind Distances", meta = (DisplayName = "Grass Sway Distance (cm)", ClampMin = "0"))
	int32 GrassWPODisableDistance = 12000;

	/** Give every tree Rigid shadow caching: leaf motion and the per-frame CPD writes then do not redraw cached shadow pages.
	 *  The sun shadow uses no WPO anyway (clipmap WPO cut above). The lab measured everything this way. */
	UPROPERTY(EditAnywhere, Category = "Tree Wind")
	bool bRigidShadowCache = true;

	/** Give the wind-driven ground foliage Rigid shadow caching at runtime, so its moving shadows stop redrawing cached
	 *  shadow pages in gusts. It applies to every registered StaticMeshComponent (plain, instanced, PCG or foliage) in this
	 *  world that casts shadows, is not a tree mesh and has a material whose base material reads the wind's parameter
	 *  collection (AGlobalWind::Collection, MPC_GlobalWind): the Wind agent's grass and foliage masters. Nothing is saved.
	 *  Off by default: measured in mybasic it saved nothing (gust cost is not the grass), and the grass self-shadows then stop following the blades. */
	UPROPERTY(EditAnywhere, Category = "Grass")
	bool bRigidShadowCacheGrass = false;

	/** A tree switches on when GetGustIntensityAt(crown) is above this. */
	UPROPERTY(EditAnywhere, Category = "Gate")
	float GustThreshold = 0.2f;

	/** Seconds a tree stays on after the gust has left it. */
	UPROPERTY(EditAnywhere, Category = "Gate")
	float HoldSeconds = 1.5f;

	/** Seconds of the amplitude ramp in and out. */
	UPROPERTY(EditAnywhere, Category = "Gate")
	float FadeSeconds = 0.6f;

	/** Only trees closer than this to the camera may switch on (cm); 0 = no limit. */
	UPROPERTY(EditAnywhere, Category = "Gate")
	float MaxDistance = 0.f;

	/** Seconds between rescans for new or regenerated instanced trees. */
	UPROPERTY(EditAnywhere, Category = "Gate")
	float RescanSeconds = 10.f;

	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") int32 NumTrees = 0;
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") int32 NumSplit = 0;
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") int32 NumMoving = 0;
	/** Game-thread cost of the gate tick, mean and max over the last second (ms). */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") float AvgTickMs = 0.f;
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") float MaxTickMs = 0.f;
	/** Cost of the last scan (ms). */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") float LastScanMs = 0.f;
	/** Strongest gust speed written to a tree in the last second (m/s). */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") float MaxGustMs = 0.f;
	/** Wind-driven grass/foliage components found, their instances, and whether they are Rigid now. */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") int32 NumGrassComps = 0;
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") int32 NumGrassInstances = 0;
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Stats") bool bGrassRigidNow = false;

	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	struct FTree
	{
		TWeakObjectPtr<UStaticMeshComponent> Comp;
		FVector Crown = FVector::ZeroVector;
		double LastWant = -1.0e9;
		float Amp = 0.f;
		bool bOn = false;
		int32 OrigWPOD = 0;		// the source's own WPO disable distance
	};
	struct FSplit
	{
		int32 Count = 0;
		TArray<TObjectPtr<UStaticMeshComponent>> Comps;
	};

	void Scan();
	void Split(UInstancedStaticMeshComponent* Src);
	void AddTree(UStaticMeshComponent* Comp, int32 OrigWPOD);
	int32 TreeDistanceNow() const;
	int32 GrassDistanceNow() const;
	void SetTreeDistance(int32 D);
	void SetGrassDistance(int32 D);
	void SwapMaterials(UStaticMeshComponent* Comp, UStaticMeshComponent* From) const;
	void DropSplit(UInstancedStaticMeshComponent* Src, FSplit& S);
	bool IsWindDriven(const UStaticMeshComponent* C) const;
	void SetGrassRigid(bool bOn);

	TWeakObjectPtr<AGlobalWind> Wind;
	TSet<TObjectPtr<UStaticMesh>> TreeMeshSet;
	TArray<FTree> Trees;
	TMap<TWeakObjectPtr<UInstancedStaticMeshComponent>, FSplit> Splits;
	TSet<TWeakObjectPtr<UStaticMeshComponent>> Plain;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> SplitComps;		// keeps the runtime components alive
	struct FGrass
	{
		TWeakObjectPtr<UStaticMeshComponent> Comp;
		uint8 Orig = 0;		// its own EShadowCacheInvalidationBehavior
		int32 OrigWPOD = 0;		// its own WPO disable distance
	};
	TArray<FGrass> Grass;
	TSet<TWeakObjectPtr<UStaticMeshComponent>> GrassChecked;		// every component already tested (grass or not)

	double Now = 0.0;
	int32 TreeWPODApplied = 0;
	int32 GrassWPODApplied = 0;
	float RescanTimer = 0.f;
	double TickMsSum = 0.0, TickMsMax = 0.0, StatT = 0.0;
	int32 TickN = 0;
	float GustMaxAcc = 0.f;
};
