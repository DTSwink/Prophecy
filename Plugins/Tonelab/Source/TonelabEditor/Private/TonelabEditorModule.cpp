// Tonelab inside Unreal: a dockable panel (Tools > Tonelab) with the lab's presets, live knobs and "save as preset".
// Brushwork runs in /Game/Tonelab/M_Tonelab (post-process, after tonemapping, distance from SceneDepth);
// The brush and native grading use independent unbound post-process volumes.
// Presets are lab-format JSON files in Content/Tonelab/Presets (same format as the web lab's Export/Import).
#include "Modules/ModuleManager.h"
#include "Framework/Docking/TabManager.h"
#include "Framework/MultiBox/MultiBoxBuilder.h"
#include "Widgets/Docking/SDockTab.h"
#include "WorkspaceMenuStructure.h"
#include "WorkspaceMenuStructureModule.h"
#include "ToolMenus.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Input/STextComboBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SComboButton.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"
#include "Rendering/DrawElements.h"
#include "Framework/Application/SlateApplication.h"
#include "Styling/AppStyle.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Interfaces/IPluginManager.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceConstant.h"
#include "Materials/MaterialExpressionCustom.h"
#include "Materials/MaterialExpressionScalarParameter.h"
#include "Materials/MaterialExpressionSceneTexture.h"
#include "Materials/MaterialExpressionUserSceneTexture.h"
#include "MaterialEditingLibrary.h"
#include "Factories/MaterialFactoryNew.h"
#include "Factories/MaterialInstanceConstantFactoryNew.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/PostProcessVolume.h"
#include "EngineUtils.h"
#include "Editor.h"
#include "FileHelpers.h"
#include "DesktopPlatformModule.h"
#include "IDesktopPlatform.h"

#define LOCTEXT_NAMESPACE "Tonelab"

namespace Tonelab
{
	static const FName TabId(TEXT("Tonelab"));
	static const FName TuningMap(TEXT("/Game/BakeLab/mybasic_trees"));
	enum class EBrushQuality : uint8 { Original, Optimized, SemiOptimised, SemiOptimisedPlus };
	enum class EBrushPass : uint8 { Reference, Gather, Resolve, SemiGather, SemiResolve, PlusGather, PlusExtra, PlusResolve, EdgeAA };
	struct FBrushPassAssets { const TCHAR* Material; const TCHAR* Instance; };
	static constexpr FBrushPassAssets PassAssets[] = {
		{TEXT("M_Tonelab"), TEXT("MI_Tonelab")},
		{TEXT("M_TonelabFastWork"), TEXT("MI_TonelabFastWork")},
		{TEXT("M_TonelabFastResolve"), TEXT("MI_TonelabFastResolve")},
		{TEXT("M_TonelabSemiWork"), TEXT("MI_TonelabSemiWork")},
		{TEXT("M_TonelabSemiResolve"), TEXT("MI_TonelabSemiResolve")},
		{TEXT("M_TonelabPlusWork"), TEXT("MI_TonelabPlusWork")},
		{TEXT("M_TonelabPlusExtra"), TEXT("MI_TonelabPlusExtra")},
		{TEXT("M_TonelabPlusResolve"), TEXT("MI_TonelabPlusResolve")},
		{TEXT("M_TonelabEdgeAA"), TEXT("MI_TonelabEdgeAA")}
	};
	static const FName PaintTexture(TEXT("TonelabPaint"));
	static const FName ExtraPaintTexture(TEXT("TonelabExtraPaint"));

	struct FBrushParameter { const TCHAR* Material; const TCHAR* Key; bool bBlendable = false; };
	static const FBrushParameter BrushParams[] = {
		{TEXT("Radius"), TEXT("radius"), true}, {TEXT("Strength"), TEXT("strength"), true},
		{TEXT("Sharpness"), TEXT("sharp"), true}, {TEXT("Flat"), TEXT("flat"), true},
		{TEXT("Overlap"), TEXT("overlap"), true}, {TEXT("Stretch"), TEXT("stretch"), true},
		{TEXT("Variant"), TEXT("variant"), true}, {TEXT("Flow"), TEXT("flow"), true},
		{TEXT("FarSize"), TEXT("farSize")}, {TEXT("DWhat"), TEXT("dWhat")}, {TEXT("DStart"), TEXT("dStart")},
		{TEXT("DEnd"), TEXT("dEnd")}, {TEXT("MaxDistance"), TEXT("dMax")}, {TEXT("DCurve"), TEXT("dCurve")},
		{TEXT("DDir"), TEXT("dDir")}};
	static const FString BrushPath(TEXT("pp.brush."));
	static const FString BlendPath = BrushPath + TEXT("depthBlend.");
	enum class EDepthPreview : uint8 { Scene = 1, Near, Far, Mask };
	constexpr float DefaultBlendStart = 5.f;
	constexpr float DefaultBlendEnd = 40.f;
	constexpr float MaxBlendDistance = 10000.f;

	FString ContentDir() { return FPaths::ProjectContentDir() / TEXT("Tonelab"); }
	FString PresetDir() { return ContentDir() / TEXT("Presets"); }

	TSharedPtr<FJsonObject> ParseObj(const FString& Text)
	{
		TSharedPtr<FJsonObject> O;
		TSharedRef<TJsonReader<>> R = TJsonReaderFactory<>::Create(Text);
		return FJsonSerializer::Deserialize(R, O) ? O : nullptr;
	}
	FString ToText(const TSharedPtr<FJsonObject>& O)
	{
		FString S;
		TSharedRef<TJsonWriter<>> W = TJsonWriterFactory<>::Create(&S);
		FJsonSerializer::Serialize(O.ToSharedRef(), W);
		return S;
	}
	TSharedPtr<FJsonObject> Clone(const TSharedPtr<FJsonObject>& O) { return O ? ParseObj(ToText(O)) : MakeShared<FJsonObject>(); }

	double GetNum(const TSharedPtr<FJsonObject>& Root, const FString& Path, double Def)
	{
		TArray<FString> Parts; Path.ParseIntoArray(Parts, TEXT("."));
		TSharedPtr<FJsonObject> O = Root;
		for (int32 i = 0; O && i < Parts.Num() - 1; ++i)
		{
			const TSharedPtr<FJsonObject>* Next; O = O->TryGetObjectField(Parts[i], Next) ? *Next : nullptr;
		}
		double V; return (O && O->TryGetNumberField(Parts.Last(), V)) ? V : Def;
	}
	void SetNum(const TSharedPtr<FJsonObject>& Root, const FString& Path, double V)
	{
		TArray<FString> Parts; Path.ParseIntoArray(Parts, TEXT("."));
		TSharedPtr<FJsonObject> O = Root;
		for (int32 i = 0; i < Parts.Num() - 1; ++i)
		{
			const TSharedPtr<FJsonObject>* Next;
			if (O->TryGetObjectField(Parts[i], Next)) O = *Next;
			else { TSharedPtr<FJsonObject> N = MakeShared<FJsonObject>(); O->SetObjectField(Parts[i], N); O = N; }
		}
		O->SetNumberField(Parts.Last(), V);
	}

	struct FKnob { FString Path, Label, Type, Metres, Le, Ge, Hint; float Min = 0, Max = 1, Step = 0.01f, Def = 0; TArray<TSharedPtr<FString>> Options; TArray<int32> Values; };
	struct FSection { FString Title; TArray<FKnob> Knobs; bool bGrading = false; };
	struct FPreset { FString Name, File; TSharedPtr<FJsonObject> Params; };

	bool IsResolveParameter(FName Name)
	{
		static const TSet<FName> Names = {
			TEXT("BlendMode"), TEXT("BlendStart"), TEXT("BlendEnd"), TEXT("BlendCurve"), TEXT("Strength"), TEXT("FarStrength"),
			TEXT("DWhat"), TEXT("DCurve"), TEXT("DDir"), TEXT("DStart"), TEXT("DEnd"), TEXT("FarSize"), TEXT("MaxDistance")
		};
		return Names.Contains(Name);
	}

	FString BrushAssetName(const TCHAR* BaseName, bool bBeforeAA)
	{
		return FString(BaseName) + (bBeforeAA ? TEXT("BeforeAA") : TEXT(""));
	}

	UMaterial* BuildMaterial(EBrushPass Pass, bool bForce, bool bBeforeAA = false)
	{
		const FBrushPassAssets& Assets = PassAssets[static_cast<uint8>(Pass)];
		const bool bEdgeAA = Pass == EBrushPass::EdgeAA;
		const FString AssetName = BrushAssetName(Assets.Material, bBeforeAA);
		const FString Package = FString(TEXT("/Game/Tonelab")) / AssetName;
		const EBlendableLocation Location = bBeforeAA ? BL_SceneColorAfterDOF : BL_SceneColorAfterTonemapping;
		UMaterial* M = LoadObject<UMaterial>(nullptr, *(Package + TEXT(".") + AssetName), nullptr, LOAD_NoWarn | LOAD_Quiet);
		const bool bExtra = Pass == EBrushPass::PlusExtra;
		const bool bGather = bExtra || Pass == EBrushPass::Gather || Pass == EBrushPass::SemiGather || Pass == EBrushPass::PlusGather;
		const bool bResolve = Pass == EBrushPass::Resolve || Pass == EBrushPass::SemiResolve || Pass == EBrushPass::PlusResolve;
		const bool bPlus = bExtra || Pass == EBrushPass::PlusGather || Pass == EBrushPass::PlusResolve;
		const bool bReadsPaint = bResolve || bExtra;
		const FName OutputTexture = bExtra ? ExtraPaintTexture : PaintTexture;
		const bool bSemi = bPlus || Pass == EBrushPass::SemiGather || Pass == EBrushPass::SemiResolve;
		if (M && !bForce)
		{
			const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(
				UMaterialEditingLibrary::GetMaterialPropertyInputNode(M, MP_EmissiveColor));
			if (Custom && M->BlendableLocation == Location && (bEdgeAA || Custom->Inputs.ContainsByPredicate([](const FCustomInput& Input)
			{
				return Input.InputName == TEXT("BlendMode");
			})) && (!bGather || M->UserSceneTexture == OutputTexture)) return M;
		}
		FString Code;
		const TCHAR* File = bEdgeAA ? TEXT("Shaders/TonelabEdgeAA.hlsl")
			: Pass == EBrushPass::Reference ? TEXT("Shaders/TonelabBrush.hlsl") : TEXT("Shaders/TonelabOptimized.hlsl");
		const FString Hlsl = IPluginManager::Get().FindPlugin(TEXT("Tonelab"))->GetBaseDir() / File;
		if (!FFileHelper::LoadFileToString(Code, *Hlsl))
		{
			UE_LOG(LogTemp, Error, TEXT("Tonelab: missing %s"), *Hlsl);
			return nullptr;
		}
		if (!bEdgeAA && Pass != EBrushPass::Reference)
		{
			Code = FString::Printf(TEXT("#define TONELAB_RESOLVE %d\n#define TONELAB_SEMI %d\n#define TONELAB_PLUS %d\n#define TONELAB_PLUS_EXTRA %d\n"),
				bResolve ? 1 : 0, bSemi ? 1 : 0, bPlus ? 1 : 0, bExtra ? 1 : 0) + Code
				+ TEXT("\n#undef TONELAB_PLUS_EXTRA\n#undef TONELAB_PLUS\n#undef TONELAB_SEMI\n#undef TONELAB_RESOLVE\n");
		}
		if (bBeforeAA)
		{
			Code = FString(TEXT("#define TONELAB_BEFORE_AA 1\n")) + Code + TEXT("\n#undef TONELAB_BEFORE_AA\n");
		}
		if (!M)
		{
			UPackage* Pkg = CreatePackage(*Package);
			UMaterialFactoryNew* F = NewObject<UMaterialFactoryNew>();
			M = Cast<UMaterial>(F->FactoryCreateNew(UMaterial::StaticClass(), Pkg, FName(*AssetName),
				RF_Public | RF_Standalone | RF_Transactional, nullptr, GWarn));
			if (!M) return nullptr;
			FAssetRegistryModule::AssetCreated(M);
		}
		UMaterialEditingLibrary::DeleteAllMaterialExpressions(M);
		M->MaterialDomain = MD_PostProcess;
		M->BlendableLocation = Location;
		M->bDisablePreExposureScale = bBeforeAA;
		if (bEdgeAA) M->BlendablePriority = 113;
		if (bGather)
		{
			M->UserSceneTexture = OutputTexture;
			M->UserTextureDivisor = bExtra ? FIntPoint(4, 4)
				: bSemi ? FIntPoint(bPlus ? 2 : 3, 1) : FIntPoint(2, 2);
			M->BlendablePriority = bExtra ? 111 : 110;
		}
		if (bResolve) M->BlendablePriority = bPlus ? 112 : 111;

		UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(UMaterialEditingLibrary::CreateMaterialExpression(M, UMaterialExpressionCustom::StaticClass(), -200, 0));
		Custom->Code = Code;
		Custom->OutputType = CMOT_Float3;
		Custom->Description = TEXT("Tonelab brushwork");
		Custom->Inputs.Empty();
		{ FCustomInput In; In.InputName = TEXT("Scene"); Custom->Inputs.Add(In); }
		if (bReadsPaint) { FCustomInput In; In.InputName = TEXT("Paint"); Custom->Inputs.Add(In); }
		if (bPlus && bResolve) { FCustomInput In; In.InputName = TEXT("ExtraPaint"); Custom->Inputs.Add(In); }
		TArray<FString> ScalarNames;
		if (!bEdgeAA)
		{
			ScalarNames = {TEXT("BlendMode"), TEXT("BlendStart"), TEXT("BlendEnd"), TEXT("BlendCurve")};
			for (const FBrushParameter& P : BrushParams)
			{
				ScalarNames.Add(P.Material);
				if (P.bBlendable) ScalarNames.Add(FString(TEXT("Far")) + P.Material);
			}
		}
		if (bResolve && !bPlus) ScalarNames.RemoveAll([](const FString& Name) { return !IsResolveParameter(FName(*Name)); });
		for (const FString& Name : ScalarNames)
		{
			FCustomInput In;
			In.InputName = FName(*Name);
			Custom->Inputs.Add(In);
		}

		UMaterialExpressionSceneTexture* Scene = Cast<UMaterialExpressionSceneTexture>(UMaterialEditingLibrary::CreateMaterialExpression(M, UMaterialExpressionSceneTexture::StaticClass(), -600, -200));
		Scene->SceneTextureId = PPI_PostProcessInput0;
		UMaterialEditingLibrary::ConnectMaterialExpressions(Scene, TEXT("Color"), Custom, TEXT("Scene"));
		const auto ConnectPaint = [M, Custom](FName Texture, const TCHAR* InputName, int32 Y)
		{
			UMaterialExpressionUserSceneTexture* Paint = Cast<UMaterialExpressionUserSceneTexture>(
				UMaterialEditingLibrary::CreateMaterialExpression(M, UMaterialExpressionUserSceneTexture::StaticClass(), -600, Y));
			Paint->UserSceneTexture = Texture;
			UMaterialEditingLibrary::ConnectMaterialExpressions(Paint, TEXT("Color"), Custom, InputName);
		};
		if (bReadsPaint) ConnectPaint(PaintTexture, TEXT("Paint"), -140);
		if (bPlus && bResolve) ConnectPaint(ExtraPaintTexture, TEXT("ExtraPaint"), -80);
		int32 Y = 0;
		for (const FString& Name : ScalarNames)
		{
			UMaterialExpressionScalarParameter* S = Cast<UMaterialExpressionScalarParameter>(UMaterialEditingLibrary::CreateMaterialExpression(M, UMaterialExpressionScalarParameter::StaticClass(), -600, Y += 60));
			S->ParameterName = FName(*Name);
			UMaterialEditingLibrary::ConnectMaterialExpressions(S, TEXT(""), Custom, Name);
		}
		UMaterialEditingLibrary::ConnectMaterialProperty(Custom, TEXT(""), MP_EmissiveColor);
		UMaterialEditingLibrary::RecompileMaterial(M);
		M->MarkPackageDirty();
		FEditorFileUtils::PromptForCheckoutAndSave({M->GetPackage()}, false, false);
		return M;
	}

	UMaterialInstanceConstant* GetMic(EBrushPass Pass, bool bBeforeAA)
	{
		UMaterial* M = BuildMaterial(Pass, false, bBeforeAA);
		if (!M) return nullptr;
		const FBrushPassAssets& Assets = PassAssets[static_cast<uint8>(Pass)];
		const FString Name = BrushAssetName(Assets.Instance, bBeforeAA);
		const FString Package = FString(TEXT("/Game/Tonelab")) / Name;
		UMaterialInstanceConstant* Mic = LoadObject<UMaterialInstanceConstant>(nullptr, *(Package + TEXT(".") + Name),
			nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Mic) return Mic;
		UPackage* Pkg = CreatePackage(*Package);
		UMaterialInstanceConstantFactoryNew* F = NewObject<UMaterialInstanceConstantFactoryNew>();
		F->InitialParent = M;
		Mic = Cast<UMaterialInstanceConstant>(F->FactoryCreateNew(UMaterialInstanceConstant::StaticClass(), Pkg, FName(*Name),
			RF_Public | RF_Standalone | RF_Transactional, nullptr, GWarn));
		if (!Mic) return nullptr;
		FAssetRegistryModule::AssetCreated(Mic);
		FEditorFileUtils::PromptForCheckoutAndSave({Pkg}, false, false);
		return Mic;
	}

	bool IsTonelabBrush(const FWeightedBlendable& Blendable)
	{
		if (!Blendable.Object) return false;
		const FName Name = Blendable.Object->GetFName();
		if (Name == TEXT("M_TonelabEdgeAA")) return true;
		for (const FBrushPassAssets& Assets : PassAssets)
		{
			if (Name == FName(Assets.Instance) || Name == FName(*BrushAssetName(Assets.Instance, true))) return true;
		}
		return false;
	}

	UWorld* GetTuningWorld()
	{
		UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
		return World && World->GetOutermost()->GetFName() == TuningMap ? World : nullptr;
	}

	APostProcessVolume* GetVolume(UWorld* World, FName Tag, const TCHAR* Label)
	{
		for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		{
			if (It->GetLevel() == World->PersistentLevel && It->Tags.Contains(Tag)) return *It;
		}
		FActorSpawnParameters Spawn;
		Spawn.OverrideLevel = World->PersistentLevel;
		APostProcessVolume* V = World->SpawnActor<APostProcessVolume>(Spawn);
		if (!V) return nullptr;
		V->bUnbound = true;
		V->Priority = 10.f;
		V->Tags.Add(Tag);
		V->SetActorLabel(Label);
		return V;
	}

	void SetGradingOverrides(FPostProcessSettings& Settings, bool bGrade, bool bExposure, bool bVignette, bool bGlow, bool bFilmic)
	{
		Settings.bOverride_AutoExposureBias = bExposure;
		Settings.bOverride_WhiteTemp = bGrade;
		Settings.bOverride_WhiteTint = bGrade;
		Settings.bOverride_ColorContrast = bGrade;
		Settings.bOverride_ColorSaturation = bGrade;
		Settings.bOverride_VignetteIntensity = bVignette;
		Settings.bOverride_BloomIntensity = bGlow;
		Settings.bOverride_BloomThreshold = bGlow;
		Settings.bOverride_FilmSlope = Settings.bOverride_FilmToe = Settings.bOverride_FilmShoulder =
			Settings.bOverride_FilmBlackClip = Settings.bOverride_FilmWhiteClip = bFilmic;
	}
}

using namespace Tonelab;

class SDepthBlendCurve : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SDepthBlendCurve) {}
		SLATE_ATTRIBUTE(float, Start)
		SLATE_ATTRIBUTE(float, End)
		SLATE_ATTRIBUTE(int32, Curve)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args)
	{
		Start = Args._Start;
		End = Args._End;
		Curve = Args._Curve;
	}

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(210, 42); }

	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
		FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle&, bool) const override
	{
		const FVector2D Size = Geometry.GetLocalSize() - FVector2D(8, 8);
		const float Extent = FMath::Max(50.f, End.Get() * 1.15f);
		const auto Point = [&Size, Extent](float Metres, float Weight)
		{
			return FVector2D(4 + Metres / Extent * Size.X, 4 + (1 - Weight) * Size.Y);
		};
		const FPaintGeometry Paint = Geometry.ToPaintGeometry();
		for (float Distance : {Start.Get(), End.Get()})
		{
			const TArray<FVector2D> Guide = {Point(Distance, 0), Point(Distance, 1)};
			FSlateDrawElement::MakeLines(Elements, Layer, Paint, Guide,
				ESlateDrawEffect::None, FLinearColor(0.35f, 0.35f, 0.35f));
		}
		TArray<FVector2D> Line = {Point(0, 0), Point(Start.Get(), 0)};
		if (Curve.Get() != 5 && Start.Get() < End.Get())
		{
			for (int32 Index = 1; Index < 24; ++Index)
			{
				const float X = Index / 24.f;
				float Y = X;
				switch (Curve.Get())
				{
					case 1: Y = X * X * (3 - 2 * X); break;
					case 2: Y = X * X * X * (X * (6 * X - 15) + 10); break;
					case 3: Y = X * X; break;
					case 4: Y = 1 - FMath::Square(1 - X); break;
				}
				Line.Add(Point(FMath::Lerp(Start.Get(), End.Get(), X), Y));
			}
		}
		Line.Add(Point(Curve.Get() == 5 ? Start.Get() : End.Get(), 1));
		Line.Add(Point(Extent, 1));
		FSlateDrawElement::MakeLines(Elements, Layer + 1, Paint, MoveTemp(Line),
			ESlateDrawEffect::None, FLinearColor(0.23f, 0.68f, 0.93f), true, 2.f);
		return Layer + 1;
	}

private:
	TAttribute<float> Start;
	TAttribute<float> End;
	TAttribute<int32> Curve;
};

class STonelabPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(STonelabPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&)
	{
		LoadSchema();
		int32 SavedQuality = INDEX_NONE;
		GConfig->GetInt(TEXT("Tonelab"), TEXT("BrushQuality"), SavedQuality, GEditorPerProjectIni);
		if (SavedQuality >= 0 && SavedQuality <= static_cast<int32>(EBrushQuality::SemiOptimisedPlus))
		{
			BrushQuality = static_cast<EBrushQuality>(SavedQuality);
		}
		else
		{
			bool bWasOptimized = true;
			GConfig->GetBool(TEXT("Tonelab"), TEXT("OptimizedBrushwork"), bWasOptimized, GEditorPerProjectIni);
			BrushQuality = bWasOptimized ? EBrushQuality::Optimized : EBrushQuality::Original;
		}
		GConfig->GetBool(TEXT("Tonelab"), TEXT("BrushBeforeAA"), bBrushBeforeAA, GEditorPerProjectIni);
		GConfig->GetBool(TEXT("Tonelab"), TEXT("EdgeAAAfterBrush"), bEdgeAAAfterBrush, GEditorPerProjectIni);
		Params = MakeShared<FJsonObject>();
		NormalizeParams();
		ChildSlot
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(6, 6, 6, 2)
			[
				SNew(SHorizontalBox)
				.IsEnabled_Lambda([this] { return bHasAppliedLook && GetTuningWorld() != nullptr; })
				+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 16, 0)
				[
					SNew(SCheckBox)
					.IsChecked_Lambda([this] { return IsGradeEnabled() ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
					.OnCheckStateChanged_Lambda([this](ECheckBoxState State) { SetStageEnabled(TEXT("gradeOn"), State); })
					[SNew(STextBlock).Text(LOCTEXT("GradingToggle", "Grading"))]
				]
				+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 16, 0)
				[
					SNew(SCheckBox)
					.IsChecked_Lambda([this] { return IsPostEnabled() ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
					.OnCheckStateChanged_Lambda([this](ECheckBoxState State) { SetStageEnabled(TEXT("pp.on"), State); })
					.ToolTipText(LOCTEXT("PostToggleTip", "Enable brushwork and depth blending."))
					[SNew(STextBlock).Text(LOCTEXT("PostToggle", "Post-process"))]
				]
				+ SHorizontalBox::Slot().AutoWidth()
				[
					SNew(SComboButton).OnGetMenuContent(this, &STonelabPanel::BrushQualityMenu)
					.ToolTipText(LOCTEXT("BrushQualityTip", "Switch brush quality with the current settings."))
					.ButtonContent()
					[
						SNew(STextBlock).Text_Lambda([this] { return BrushQualityLabel(BrushQuality); })
					]
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(6, 6, 6, 2)
			[
				SNew(SVerticalBox)
				.IsEnabled_Lambda([this] { return bHasAppliedLook && GetTuningWorld() != nullptr; })
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SCheckBox)
					.IsChecked_Lambda([this] { return bBrushBeforeAA ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
					.OnCheckStateChanged_Lambda([this](ECheckBoxState State) { SetAntialiasing(State == ECheckBoxState::Checked, bEdgeAAAfterBrush); })
					.ToolTipText(LOCTEXT("BeforeAATip", "Run brushwork in HDR before temporal AA and upscaling. This can change the look."))
					[SNew(STextBlock).Text(LOCTEXT("BeforeAA", "Brushwork before temporal AA"))]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
				[
					SNew(SCheckBox)
					.IsChecked_Lambda([this] { return bEdgeAAAfterBrush ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
					.OnCheckStateChanged_Lambda([this](ECheckBoxState State) { SetAntialiasing(bBrushBeforeAA, State == ECheckBoxState::Checked); })
					.ToolTipText(LOCTEXT("AfterAATip", "Smooth high-contrast edges after brushwork and tonemapping."))
					[SNew(STextBlock).Text(LOCTEXT("AfterAA", "Edge AA after brushwork"))]
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[SNew(STextBlock).Text(LOCTEXT("Preset", "Preset"))]
				+ SHorizontalBox::Slot().FillWidth(1)[SAssignNew(PresetCombo, STextComboBox).OptionsSource(&PresetNames)
					.OnSelectionChanged_Lambda([this](TSharedPtr<FString> S, ESelectInfo::Type) { if (S) SelectPreset(PresetNames.Find(S)); })]
				+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[SNew(SButton).Text(LOCTEXT("Reload", "Reload")).OnClicked_Lambda([this] { LoadPresets(); return FReply::Handled(); })]
				+ SHorizontalBox::Slot().AutoWidth()[SNew(SButton).Text(LOCTEXT("Import", "Import lab JSON...")).OnClicked_Lambda([this] { ImportJson(); return FReply::Handled(); })]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1)[SAssignNew(NameBox, SEditableTextBox).HintText(LOCTEXT("NameHint", "New preset name"))]
				+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[SNew(SButton).Text(LOCTEXT("Save", "Save as preset")).OnClicked_Lambda([this] { SavePreset(); return FReply::Handled(); })]
				+ SHorizontalBox::Slot().AutoWidth()[SNew(SButton).Text(LOCTEXT("Rebuild", "Rebuild material")).ToolTipText(LOCTEXT("RebuildTip", "Rebuild the brush materials from Plugins/Tonelab/Shaders."))
					.IsEnabled_Lambda([] { return GetTuningWorld() != nullptr; })
					.OnClicked_Lambda([this]
					{
						for (EBrushPass Pass : {EBrushPass::Reference, EBrushPass::Gather, EBrushPass::Resolve,
							EBrushPass::SemiGather, EBrushPass::SemiResolve, EBrushPass::PlusGather, EBrushPass::PlusExtra, EBrushPass::PlusResolve})
						{
							BuildMaterial(Pass, true);
							if (bBrushBeforeAA) BuildMaterial(Pass, true, true);
						}
						if (bEdgeAAAfterBrush) BuildMaterial(EBrushPass::EdgeAA, true);
						if (bHasAppliedLook) Apply();
						return FReply::Handled();
					})]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(6, 2)[SAssignNew(Status, STextBlock).AutoWrapText(true).ColorAndOpacity(FLinearColor(1.f, 0.8f, 0.4f))]
			+ SVerticalBox::Slot().FillHeight(1).Padding(4)[SAssignNew(Knobs, SScrollBox)]
		];
		LoadPresets();
		RebuildKnobs();
		Status->SetText(LOCTEXT("ChoosePreset", "Choose a preset to preview it in the Village Tuner map."));
	}

	void OpenPreset(const FString& Name)
	{
		LoadPresets(Name);
	}

	void SetBrushQuality(EBrushQuality Quality)
	{
		if (BrushQuality == Quality) return;
		BrushQuality = Quality;
		GConfig->SetInt(TEXT("Tonelab"), TEXT("BrushQuality"), static_cast<int32>(Quality), GEditorPerProjectIni);
		if (bHasAppliedLook) Apply();
	}

	void SetAntialiasing(bool bBefore, bool bAfter)
	{
		if (bBrushBeforeAA == bBefore && bEdgeAAAfterBrush == bAfter) return;
		bBrushBeforeAA = bBefore;
		bEdgeAAAfterBrush = bAfter;
		GConfig->SetBool(TEXT("Tonelab"), TEXT("BrushBeforeAA"), bBefore, GEditorPerProjectIni);
		GConfig->SetBool(TEXT("Tonelab"), TEXT("EdgeAAAfterBrush"), bAfter, GEditorPerProjectIni);
		if (bHasAppliedLook) Apply();
	}

private:
	TArray<FSection> Sections;
	TArray<FPreset> Presets;
	TArray<TSharedPtr<FString>> PresetNames;
	TSharedPtr<FJsonObject> Params;
	TSharedPtr<STextComboBox> PresetCombo;
	TSharedPtr<SEditableTextBox> NameBox;
	TSharedPtr<STextBlock> Status;
	TSharedPtr<SScrollBox> Knobs;
	TSharedPtr<SDepthBlendCurve> DepthCurveGraph;
	bool bHasAppliedLook = false;
	bool bBrushBeforeAA = false;
	bool bEdgeAAAfterBrush = false;
	EBrushQuality BrushQuality = EBrushQuality::Optimized;
	EDepthPreview DepthPreview = EDepthPreview::Scene;

	static FText BrushQualityLabel(EBrushQuality Quality)
	{
		switch (Quality)
		{
		case EBrushQuality::Original: return LOCTEXT("BrushOriginal", "Original");
		case EBrushQuality::SemiOptimised: return LOCTEXT("BrushSemi", "Semi-optimised");
		case EBrushQuality::SemiOptimisedPlus: return LOCTEXT("BrushPlus", "Semi-optimised+");
		default: return LOCTEXT("BrushOptimized", "Optimized");
		}
	}

	TSharedRef<SWidget> BrushQualityMenu()
	{
		FMenuBuilder Menu(true, nullptr);
		for (EBrushQuality Quality : {EBrushQuality::Original, EBrushQuality::SemiOptimised, EBrushQuality::SemiOptimisedPlus, EBrushQuality::Optimized})
		{
			Menu.AddMenuEntry(BrushQualityLabel(Quality), FText::GetEmpty(), FSlateIcon(),
				FUIAction(FExecuteAction::CreateSP(this, &STonelabPanel::SetBrushQuality, Quality),
					FCanExecuteAction(), FIsActionChecked::CreateLambda([this, Quality] { return BrushQuality == Quality; })),
				NAME_None, EUserInterfaceActionType::RadioButton);
		}
		return Menu.MakeWidget();
	}

	void LoadSchema()
	{
		FString Text;
		FFileHelper::LoadFileToString(Text, *(ContentDir() / TEXT("schema.json")));
		TArray<TSharedPtr<FJsonValue>> Arr;
		TSharedRef<TJsonReader<>> R = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(R, Arr)) return;
		for (const TSharedPtr<FJsonValue>& SV : Arr)
		{
			const TSharedPtr<FJsonObject> SO = SV->AsObject();
			FSection& S = Sections.AddDefaulted_GetRef();
			S.Title = SO->GetStringField(TEXT("title"));
			SO->TryGetBoolField(TEXT("grading"), S.bGrading);
			for (const TSharedPtr<FJsonValue>& KV : SO->GetArrayField(TEXT("knobs")))
			{
				const TSharedPtr<FJsonObject> K = KV->AsObject();
				FKnob& N = S.Knobs.AddDefaulted_GetRef();
				N.Path = K->GetStringField(TEXT("path")); N.Label = K->GetStringField(TEXT("label")); N.Type = K->GetStringField(TEXT("type"));
				K->TryGetStringField(TEXT("metres"), N.Metres); K->TryGetStringField(TEXT("le"), N.Le); K->TryGetStringField(TEXT("ge"), N.Ge); K->TryGetStringField(TEXT("hint"), N.Hint);
				double D;
				if (K->TryGetNumberField(TEXT("min"), D)) N.Min = D;
				if (K->TryGetNumberField(TEXT("max"), D)) N.Max = D;
				if (K->TryGetNumberField(TEXT("step"), D)) N.Step = D;
				if (K->TryGetNumberField(TEXT("def"), D)) N.Def = D;
				const TArray<TSharedPtr<FJsonValue>>* Opts;
				if (K->TryGetArrayField(TEXT("options"), Opts)) for (auto& O : *Opts) N.Options.Add(MakeShared<FString>(O->AsString()));
				if (K->TryGetArrayField(TEXT("values"), Opts)) for (auto& O : *Opts) N.Values.Add((int32)O->AsNumber());
				if (!N.Values.IsEmpty())
				{
					N.Min = FMath::Min(N.Values);
					N.Max = FMath::Max(N.Values);
				}
			}
		}
		Sections.StableSort([](const FSection& A, const FSection& B)
		{
			return A.Title == TEXT("Brushwork") && B.Title != TEXT("Brushwork");
		});
	}

	void LoadPresets(const FString& SelectName = FString())
	{
		PresetCombo->ClearSelection();
		Presets.Reset(); PresetNames.Reset();
		TArray<FString> Files;
		IFileManager::Get().FindFiles(Files, *(PresetDir() / TEXT("*.json")), true, false);
		Files.Sort();
		for (const FString& F : Files)
		{
			FString Text; FFileHelper::LoadFileToString(Text, *(PresetDir() / F));
			TSharedPtr<FJsonObject> Root = ParseObj(Text);
			const TArray<TSharedPtr<FJsonValue>>* List;
			if (!Root || !Root->TryGetArrayField(TEXT("profiles"), List)) continue;
			for (const TSharedPtr<FJsonValue>& V : *List)
			{
				const TSharedPtr<FJsonObject> P = V->AsObject();
				const TSharedPtr<FJsonObject>* Par;
				if (!P || !P->TryGetObjectField(TEXT("params"), Par)) continue;
				Presets.Add({P->GetStringField(TEXT("name")), F, *Par});
				PresetNames.Add(MakeShared<FString>(Presets.Last().Name));
			}
		}
		PresetCombo->RefreshOptions();
		if (!SelectName.IsEmpty())
		{
			const int32 Index = Presets.IndexOfByPredicate([&SelectName](const FPreset& Preset) { return Preset.Name == SelectName; });
			if (PresetNames.IsValidIndex(Index)) PresetCombo->SetSelectedItem(PresetNames[Index]);
		}
	}

	void SelectPreset(int32 Index)
	{
		if (!Presets.IsValidIndex(Index)) return;
		Params = Clone(Presets[Index].Params);
		DepthPreview = EDepthPreview::Scene;
		NormalizeParams();
		NameBox->SetText(FText::FromString(Presets[Index].Name));
		RebuildKnobs();
		Apply();
	}

	void NormalizeParams()
	{
		for (const FSection& Section : Sections)
		{
			for (const FKnob& Knob : Section.Knobs)
			{
				SetNum(Params, Knob.Path, FMath::Clamp(Value(Knob), Knob.Min, Knob.Max));
			}
		}
		const float End = GetNum(Params, TEXT("pp.brush.dEnd"), 0.7);
		const float Start = GetNum(Params, TEXT("pp.brush.dStart"), 0.3);
		SetNum(Params, TEXT("pp.brush.dStart"), FMath::Min(Start, End));
		if (IsDepthBlendEnabled()) NormalizeDepthBlend();

		// Older preset files had a second multiplier for brush strength.
		const double LegacyAmount = FMath::Clamp(GetNum(Params, TEXT("pp.amount"), 1), 0.0, 1.0);
		if (LegacyAmount != 1)
		{
			for (const FString& Path : {BrushPath, EndpointPath(true), EndpointPath(false)})
			{
				const FString Strength = Path + TEXT("strength");
				const double Value = GetNum(Params, Strength, -1);
				if (Value >= 0) SetNum(Params, Strength, Value * LegacyAmount);
			}
			SetNum(Params, TEXT("pp.amount"), 1);
		}
	}

	float Value(const FKnob& K) const { return (float)GetNum(Params, K.Path, K.Def); }
	bool IsGradeEnabled() const { return GetNum(Params, TEXT("gradeOn"), 1) > 0; }
	bool IsExposureEnabled() const
	{
		const bool bLegacyOverride = !FMath::IsNearlyZero(GetNum(Params, TEXT("exposure"), 0));
		return GetNum(Params, TEXT("exposureOn"), bLegacyOverride ? 1 : 0) > 0;
	}
	bool IsPostEnabled() const { return GetNum(Params, TEXT("pp.on"), 1) > 0; }
	bool IsDepthBlendEnabled() const { return GetNum(Params, BlendPath + TEXT("on"), 0) > 0; }
	float BlendStart() const { return GetNum(Params, BlendPath + TEXT("from"), DefaultBlendStart); }
	float BlendEnd() const { return GetNum(Params, BlendPath + TEXT("to"), DefaultBlendEnd); }
	int32 BlendCurve() const { return FMath::RoundToInt(GetNum(Params, BlendPath + TEXT("curve"), 1)); }

	static FString EndpointPath(bool bNear) { return BlendPath + (bNear ? TEXT("near.") : TEXT("far.")); }

	static bool IsEndpointKnob(const FKnob& Knob)
	{
		for (const FBrushParameter& Param : BrushParams)
		{
			if (Param.bBlendable && Knob.Path == BrushPath + Param.Key) return true;
		}
		return false;
	}

	void NormalizeDepthBlend()
	{
		const float End = FMath::Clamp(BlendEnd(), 0.f, MaxBlendDistance);
		SetNum(Params, BlendPath + TEXT("to"), End);
		SetNum(Params, BlendPath + TEXT("from"), FMath::Clamp(BlendStart(), 0.f, End));
		SetNum(Params, BlendPath + TEXT("curve"), FMath::Clamp(BlendCurve(), 0, 5));
		for (const FSection& Section : Sections)
		{
			for (const FKnob& Knob : Section.Knobs)
			{
				if (!IsEndpointKnob(Knob)) continue;
				const FString Key = Knob.Path.RightChop(BrushPath.Len());
				const float Base = Value(Knob);
				const FString Near = EndpointPath(true) + Key;
				const FString Far = EndpointPath(false) + Key;
				const float NearDefault = Key == TEXT("strength") ? 0.f : Base;
				SetNum(Params, Near, FMath::Clamp((float)GetNum(Params, Near, NearDefault), Knob.Min, Knob.Max));
				SetNum(Params, Far, FMath::Clamp((float)GetNum(Params, Far, Base), Knob.Min, Knob.Max));
			}
		}
	}

	void SetDepthBlendEnabled(ECheckBoxState State)
	{
		SetNum(Params, BlendPath + TEXT("on"), State == ECheckBoxState::Checked ? 1 : 0);
		if (IsDepthBlendEnabled()) NormalizeDepthBlend();
		DepthPreview = EDepthPreview::Scene;
		RebuildKnobs();
		Apply();
	}

	void LoadEndpoint(bool bNear, TSharedPtr<FJsonObject> Source, FString SourcePath, bool bClean)
	{
		const FString Destination = EndpointPath(bNear);
		// Copy a preset's brush only. The volume grade and the blend's distance profile are shared.
		const bool bDisabled = SourcePath == BrushPath && GetNum(Source, BrushPath + TEXT("on"), 1) == 0;
		for (const FBrushParameter& Param : BrushParams)
		{
			if (!Param.bBlendable) continue;
			const FString Target = Destination + Param.Key;
			const float Existing = GetNum(Params, Target, 0);
			double Value = GetNum(Source, SourcePath + Param.Key, Existing);
			if (FCString::Strcmp(Param.Key, TEXT("strength")) == 0)
			{
				Value = bClean || bDisabled ? 0 : Value * FMath::Clamp(GetNum(Source, TEXT("pp.amount"), 1), 0.0, 1.0);
			}
			SetNum(Params, Target, Value);
		}
		NormalizeDepthBlend();
		RebuildKnobs();
		Apply();
	}

	TSharedRef<SWidget> EndpointMenu(bool bNear)
	{
		FMenuBuilder Menu(true, nullptr);
		Menu.AddMenuEntry(LOCTEXT("CleanBrush", "Clean"), LOCTEXT("CleanTip", "Set this look's brush strength to zero."),
			FSlateIcon(), FUIAction(FExecuteAction::CreateSP(this, &STonelabPanel::LoadEndpoint, bNear, Params, EndpointPath(bNear), true)));
		Menu.AddMenuEntry(bNear ? LOCTEXT("CopyFar", "Copy Far") : LOCTEXT("CopyNear", "Copy Near"), FText::GetEmpty(),
			FSlateIcon(), FUIAction(FExecuteAction::CreateSP(this, &STonelabPanel::LoadEndpoint, bNear, Params, EndpointPath(!bNear), false)));
		Menu.AddSeparator();
		for (const FPreset& Preset : Presets)
		{
			const FString SourcePath = GetNum(Preset.Params, BlendPath + TEXT("on"), 0) > 0 ? EndpointPath(bNear) : BrushPath;
			Menu.AddMenuEntry(FText::FromString(Preset.Name), FText::GetEmpty(), FSlateIcon(),
				FUIAction(FExecuteAction::CreateSP(this, &STonelabPanel::LoadEndpoint, bNear, Preset.Params, SourcePath, false)));
		}
		return Menu.MakeWidget();
	}

	static FText PreviewLabel(EDepthPreview Mode)
	{
		switch (Mode)
		{
			case EDepthPreview::Near: return LOCTEXT("PreviewNear", "Near only");
			case EDepthPreview::Far: return LOCTEXT("PreviewFar", "Far only");
			case EDepthPreview::Mask: return LOCTEXT("PreviewMask", "Blend mask");
			default: return LOCTEXT("PreviewScene", "In scene");
		}
	}

	TSharedRef<SWidget> PreviewMenu()
	{
		FMenuBuilder Menu(true, nullptr);
		for (EDepthPreview Mode : {EDepthPreview::Scene, EDepthPreview::Near, EDepthPreview::Far, EDepthPreview::Mask})
		{
			Menu.AddMenuEntry(PreviewLabel(Mode), FText::GetEmpty(), FSlateIcon(), FUIAction(FExecuteAction::CreateSP(
				this, &STonelabPanel::SetDepthPreview, Mode)));
		}
		return Menu.MakeWidget();
	}

	void SetDepthPreview(EDepthPreview Mode)
	{
		DepthPreview = Mode;
		Apply();
	}

	void SetStageEnabled(const TCHAR* Path, ECheckBoxState State)
	{
		SetNum(Params, Path, State == ECheckBoxState::Checked ? 1 : 0);
		Apply();
	}


	void SetValue(const FKnob& K, const FString& Path, float V)
	{
		if (!K.Le.IsEmpty()) V = FMath::Min(V, (float)GetNum(Params, K.Le, 0.7));
		if (!K.Ge.IsEmpty()) V = FMath::Max(V, (float)GetNum(Params, K.Ge, 0.3));
		SetNum(Params, Path, FMath::Clamp(V, K.Min, K.Max));
		Apply();
	}

	float MetresMax(const FKnob& K) const { return FMath::Max(1.f, (float)GetNum(Params, K.Metres, 1000)); }

	TSharedRef<SWidget> MakeKnobEditor(const FKnob& Knob, FString Path)
	{
		const FKnob* K = &Knob;
		if (K->Type == TEXT("seg"))
		{
			const int32 Cur = K->Values.Find(FMath::RoundToInt(GetNum(Params, Path, K->Def)));
			return SNew(STextComboBox).OptionsSource(const_cast<TArray<TSharedPtr<FString>>*>(&K->Options))
				.InitiallySelectedItem(K->Options.IsValidIndex(Cur) ? K->Options[Cur] : nullptr)
				.OnSelectionChanged_Lambda([this, K, Path](TSharedPtr<FString> Sel, ESelectInfo::Type Info)
				{
					const int32 I = K->Options.Find(Sel);
					if (Info != ESelectInfo::Direct && K->Values.IsValidIndex(I)) SetValue(*K, Path, K->Values[I]);
				});
		}
		if (!K->Metres.IsEmpty())
		{
			return SNew(SSpinBox<float>).MinValue(0.f).MinSliderValue(0.f)
				.MaxValue_Lambda([this, K] { return TOptional<float>(MetresMax(*K)); })
				.MaxSliderValue_Lambda([this, K] { return TOptional<float>(MetresMax(*K)); })
				.Delta(1.f)
				.Value_Lambda([this, K] { return Value(*K) * MetresMax(*K); })
				.OnValueChanged_Lambda([this, K, Path](float V) { SetValue(*K, Path, V / MetresMax(*K)); });
		}
		return SNew(SSpinBox<float>).MinValue(K->Min).MaxValue(K->Max).MinSliderValue(K->Min).MaxSliderValue(K->Max).Delta(K->Step)
			.Value_Lambda([this, K, Path] { return (float)GetNum(Params, Path, K->Def); })
			.OnValueChanged_Lambda([this, K, Path](float V) { SetValue(*K, Path, V); });
	}

	TSharedRef<SWidget> MakeDistanceEditor(bool bStart)
	{
		const FText Label = bStart ? LOCTEXT("BlendFrom", "From (m)") : LOCTEXT("BlendTo", "To (m)");
		return SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2)[SNew(STextBlock).Text(Label)]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SSpinBox<float>).Delta(0.25f)
				.MinValue_Lambda([this, bStart] { return TOptional<float>(bStart ? 0.f : BlendStart()); })
				.MaxValue_Lambda([this, bStart] { return TOptional<float>(bStart ? BlendEnd() : MaxBlendDistance); })
				.MaxSliderValue_Lambda([this, bStart] { return TOptional<float>(bStart ? BlendEnd() : FMath::Max(100.f, BlendEnd())); })
				.Value_Lambda([this, bStart] { return bStart ? BlendStart() : BlendEnd(); })
				.OnValueChanged_Lambda([this, bStart](float Distance)
				{
					SetNum(Params, BlendPath + (bStart ? TEXT("from") : TEXT("to")),
						FMath::Clamp(Distance, bStart ? 0.f : BlendStart(), bStart ? BlendEnd() : MaxBlendDistance));
					Apply();
				})
			];
	}

	void AddDepthBlendControls(const FSection& Section)
	{
		const FKnob* Curve = Section.Knobs.FindByPredicate([](const FKnob& K) { return K.Path == BrushPath + TEXT("dCurve"); });
		TSharedRef<SWidget> CurveEditor = SNullWidget::NullWidget;
		if (Curve) CurveEditor = MakeKnobEditor(*Curve, BlendPath + TEXT("curve"));
		Knobs->AddSlot().Padding(8, 4)
		[
			SNew(SBorder).BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder")).Padding(8)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 6, 0)[MakeDistanceEditor(true)]
					+ SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 6, 0)[MakeDistanceEditor(false)]
					+ SHorizontalBox::Slot().FillWidth(1)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2)[SNew(STextBlock).Text(LOCTEXT("BlendCurve", "Curve"))]
						+ SVerticalBox::Slot().AutoHeight()[CurveEditor]
					]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
				[
					SAssignNew(DepthCurveGraph, SDepthBlendCurve)
					.Start_Lambda([this] { return BlendStart(); })
					.End_Lambda([this] { return BlendEnd(); })
					.Curve_Lambda([this] { return BlendCurve(); })
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
				[
					SNew(SComboButton).OnGetMenuContent(this, &STonelabPanel::PreviewMenu)
					.ButtonContent()[SNew(STextBlock).Text_Lambda([this] { return PreviewLabel(DepthPreview); })]
				]
			]
		];
		Knobs->AddSlot().Padding(8, 3)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(0.34f)[SNullWidget::NullWidget]
			+ SHorizontalBox::Slot().FillWidth(0.33f).Padding(0, 0, 4, 0)
			[
				SNew(SComboButton).OnGetMenuContent_Lambda([this] { return EndpointMenu(true); })
				.ToolTipText(LOCTEXT("LoadNear", "Load a brush preset at the near end."))
				.ButtonContent()[SNew(STextBlock).Text(LOCTEXT("NearEndpoint", "Near look"))]
			]
			+ SHorizontalBox::Slot().FillWidth(0.33f)
			[
				SNew(SComboButton).OnGetMenuContent_Lambda([this] { return EndpointMenu(false); })
				.ToolTipText(LOCTEXT("LoadFar", "Load a brush preset at the far end."))
				.ButtonContent()[SNew(STextBlock).Text(LOCTEXT("FarEndpoint", "Far look"))]
			]
		];
		for (const FKnob& K : Section.Knobs)
		{
			if (!IsEndpointKnob(K)) continue;
			const FString Key = K.Path.RightChop(BrushPath.Len());
			Knobs->AddSlot().Padding(8, 1)
			[
				SNew(SHorizontalBox).ToolTipText(FText::FromString(K.Hint))
				+ SHorizontalBox::Slot().FillWidth(0.34f).VAlign(VAlign_Center)[SNew(STextBlock).Text(FText::FromString(K.Label))]
				+ SHorizontalBox::Slot().FillWidth(0.33f).Padding(0, 0, 4, 0)[MakeKnobEditor(K, EndpointPath(true) + Key)]
				+ SHorizontalBox::Slot().FillWidth(0.33f)[MakeKnobEditor(K, EndpointPath(false) + Key)]
			];
		}
	}

	TSharedRef<SWidget> MakeKnobRow(const FKnob& K)
	{
		const FString Label = K.Metres.IsEmpty() ? K.Label : K.Label + TEXT(" (m)");
		TSharedRef<SWidget> RowLabel = SNew(STextBlock).Text(FText::FromString(Label));
		TSharedRef<SWidget> Editor = MakeKnobEditor(K, K.Path);
		if (K.Path == TEXT("exposure"))
		{
			RowLabel = SNew(SCheckBox)
				.IsChecked_Lambda([this] { return IsExposureEnabled() ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
				.OnCheckStateChanged_Lambda([this](ECheckBoxState State) { SetStageEnabled(TEXT("exposureOn"), State); })
				.ToolTipText(LOCTEXT("ExposureToggleTip", "Override the map's exposure compensation. Uncheck to use the map's value."))
				[RowLabel];
			Editor = SNew(SBox).IsEnabled_Lambda([this] { return IsExposureEnabled(); })[Editor];
		}
		return SNew(SHorizontalBox).ToolTipText(FText::FromString(K.Hint))
			+ SHorizontalBox::Slot().FillWidth(0.4f).VAlign(VAlign_Center)[RowLabel]
			+ SHorizontalBox::Slot().FillWidth(0.6f)[Editor];
	}

	void RebuildKnobs()
	{
		const float Scroll = Knobs->GetScrollOffset();
		Knobs->ClearChildren();
		DepthCurveGraph.Reset();
		TSharedPtr<SVerticalBox> GradingControls;
		for (const FSection& Section : Sections)
		{
			if (Section.bGrading)
			{
				if (!GradingControls)
				{
					Knobs->AddSlot().Padding(4, 8, 4, 2)
					[
						SNew(STextBlock).Text(LOCTEXT("GradingSection", "Grading")).Font(FAppStyle::GetFontStyle("BoldFont"))
					];
					Knobs->AddSlot().Padding(8, 0)
					[
						SAssignNew(GradingControls, SVerticalBox).IsEnabled_Lambda([this] { return IsGradeEnabled(); })
					];
				}
				if (Section.Title != TEXT("Grading"))
				{
					GradingControls->AddSlot().AutoHeight().Padding(0, 8, 0, 2)
					[
						SNew(STextBlock).Text(FText::FromString(Section.Title)).Font(FAppStyle::GetFontStyle("BoldFont"))
					];
				}
				for (const FKnob& K : Section.Knobs)
				{
					GradingControls->AddSlot().AutoHeight().Padding(0, 1)[MakeKnobRow(K)];
				}
				continue;
			}
			const bool bBrush = Section.Title == TEXT("Brushwork");
			TSharedRef<SHorizontalBox> Header = SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
				[SNew(STextBlock).Text(FText::FromString(Section.Title)).Font(FAppStyle::GetFontStyle("BoldFont"))];
			if (bBrush)
			{
				Header->AddSlot().AutoWidth()
				[
					SNew(SCheckBox)
					.IsChecked_Lambda([this] { return IsDepthBlendEnabled() ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
					.OnCheckStateChanged(this, &STonelabPanel::SetDepthBlendEnabled)
					[SNew(STextBlock).Text(LOCTEXT("DepthBlend", "Depth blend"))]
				];
			}
			Knobs->AddSlot().Padding(4, 8, 4, 2)[Header];
			const bool bPaired = bBrush && IsDepthBlendEnabled();
			for (const FKnob& K : Section.Knobs)
			{
				if (bPaired && K.Path != BrushPath + TEXT("on")) continue;
				Knobs->AddSlot().Padding(8, 1)[MakeKnobRow(K)];
			}
			if (bPaired) AddDepthBlendControls(Section);
		}
		Knobs->SetScrollOffset(Scroll);
	}

	void Apply()
	{
		if (DepthCurveGraph) DepthCurveGraph->Invalidate(EInvalidateWidgetReason::Paint);
		UWorld* World = GetTuningWorld();
		if (!World)
		{
			Status->SetText(LOCTEXT("WrongMap", "Open BakeLab/mybasic_trees to preview Tonelab."));
			return;
		}
		APostProcessVolume* BrushVolume = GetVolume(World, TEXT("Tonelab"), TEXT("Tonelab"));
		APostProcessVolume* GradingVolume = GetVolume(World, TEXT("Tonelab.Grading"), TEXT("Tonelab Grading"));
		if (!BrushVolume || !GradingVolume)
		{
			Status->SetText(LOCTEXT("NoVolume", "Tonelab volumes could not be created."));
			return;
		}

		const bool bGrade = IsGradeEnabled();
		const bool bPost = IsPostEnabled();
		const bool bBrush = bPost && GetNum(Params, BrushPath + TEXT("on"), 0) > 0;
		const bool bBlend = IsDepthBlendEnabled();
		const FString Near = bBlend ? EndpointPath(true) : BrushPath;
		const FString Far = EndpointPath(false);
		const float NearStrength = bBrush ? GetNum(Params, Near + TEXT("strength"), 0) : 0.f;
		const float FarStrength = bBrush && bBlend ? GetNum(Params, Far + TEXT("strength"), 0) : 0.f;
		const bool bMask = bBrush && bBlend && DepthPreview == EDepthPreview::Mask;
		const bool bRenderBrush = bMask || FMath::Max(NearStrength, FarStrength) > 0;
		UMaterialInstanceConstant* Primary = nullptr;
		UMaterialInstanceConstant* Resolve = nullptr;
		UMaterialInstanceConstant* Extra = nullptr;
		const bool bPlus = BrushQuality == EBrushQuality::SemiOptimisedPlus;
		const bool bBeforeAA = bBrushBeforeAA && !bMask;
		UMaterial* EdgeAA = nullptr;
		if (bRenderBrush)
		{
			if (BrushQuality != EBrushQuality::Original && !bMask)
			{
				EBrushPass GatherPass = EBrushPass::Gather;
				EBrushPass ResolvePass = EBrushPass::Resolve;
				if (BrushQuality == EBrushQuality::SemiOptimised)
				{
					GatherPass = EBrushPass::SemiGather;
					ResolvePass = EBrushPass::SemiResolve;
				}
				else if (bPlus)
				{
					GatherPass = EBrushPass::PlusGather;
					ResolvePass = EBrushPass::PlusResolve;
				}
				Primary = GetMic(GatherPass, bBeforeAA);
				if (Primary && bPlus) Extra = GetMic(EBrushPass::PlusExtra, bBeforeAA);
				if (Primary && (!bPlus || Extra)) Resolve = GetMic(ResolvePass, bBeforeAA);
				if (!Resolve)
				{
					Status->SetText(LOCTEXT("NoOptimizedMaterial", "The selected brush materials could not be loaded."));
					return;
				}
			}
			else Primary = GetMic(EBrushPass::Reference, bBeforeAA);
			if (bEdgeAAAfterBrush && !bMask) EdgeAA = BuildMaterial(EBrushPass::EdgeAA, false);
			if (!Primary || (bEdgeAAAfterBrush && !bMask && !EdgeAA))
			{
				Status->SetText(LOCTEXT("NoMaterial", "Tonelab material could not be loaded."));
				return;
			}
		}
		const auto SetScalar = [Primary, Extra, Resolve, bPlus](FName Name, float Value)
		{
			const FMaterialParameterInfo Info(Name);
			if (Primary) Primary->SetScalarParameterValueEditorOnly(Info, Value);
			if (Extra) Extra->SetScalarParameterValueEditorOnly(Info, Value);
			if (Resolve && (bPlus || IsResolveParameter(Name))) Resolve->SetScalarParameterValueEditorOnly(Info, Value);
		};
		for (const FBrushParameter& P : BrushParams)
		{
			const bool bStrength = FCString::Strcmp(P.Key, TEXT("strength")) == 0;
			const float Default = FCString::Strcmp(P.Key, TEXT("dMax")) == 0 ? 1000.f : 0.f;
			SetScalar(FName(P.Material), bStrength ? NearStrength : GetNum(Params, (P.bBlendable ? Near : BrushPath) + P.Key, Default));
			if (bBlend && P.bBlendable)
			{
				SetScalar(FName(*(FString(TEXT("Far")) + P.Material)), bStrength ? FarStrength : GetNum(Params, Far + P.Key, 0));
			}
		}
		SetScalar(TEXT("BlendMode"), bBlend ? static_cast<float>(DepthPreview) : 0.f);
		if (bBlend)
		{
			SetScalar(TEXT("BlendStart"), BlendStart());
			SetScalar(TEXT("BlendEnd"), BlendEnd());
			SetScalar(TEXT("BlendCurve"), BlendCurve());
		}
		if (Primary) Primary->MarkPackageDirty();
		if (Extra) Extra->MarkPackageDirty();
		if (Resolve) Resolve->MarkPackageDirty();

		BrushVolume->Modify();
		FPostProcessSettings& BrushSettings = BrushVolume->Settings;
		// The existing actor owns the brush. Clear native overrides from older Tonelab versions.
		SetGradingOverrides(BrushSettings, false, false, false, false, false);
		BrushSettings.WeightedBlendables.Array.RemoveAll(IsTonelabBrush);
		if (Primary) BrushSettings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, Primary));
		if (Extra) BrushSettings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, Extra));
		if (Resolve) BrushSettings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, Resolve));
		if (EdgeAA) BrushSettings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, EdgeAA));

		GradingVolume->Modify();
		GradingVolume->Priority = BrushVolume->Priority;
		GradingVolume->BlendWeight = bGrade ? GetNum(Params, TEXT("gradeAmount"), 1) : 0.f;
		FPostProcessSettings& S = GradingVolume->Settings;
		S.AutoExposureBias = GetNum(Params, TEXT("exposure"), 0);
		S.WhiteTemp = GetNum(Params, TEXT("temperature"), 6500);
		S.WhiteTint = GetNum(Params, TEXT("tint"), 0);
		const float C = GetNum(Params, TEXT("contrast"), 1), Sat = GetNum(Params, TEXT("saturation"), 1);
		S.ColorContrast = FVector4(C, C, C, 1);
		S.ColorSaturation = FVector4(Sat, Sat, Sat, 1);
		S.VignetteIntensity = 2.f * GetNum(Params, TEXT("pp.vignette.amount"), 0.25);
		S.BloomIntensity = GetNum(Params, TEXT("pp.glow.intensity"), 0.4);
		S.BloomThreshold = GetNum(Params, TEXT("pp.glow.threshold"), 0.7);

		FString Op = TEXT("ue_filmic"); Params->TryGetStringField(TEXT("op"), Op);
		const bool bFilmic = bGrade && Op == TEXT("ue_filmic");
		SetGradingOverrides(S, bGrade, bGrade && IsExposureEnabled(),
			bGrade && GetNum(Params, TEXT("pp.vignette.on"), 0) > 0,
			bGrade && GetNum(Params, TEXT("pp.glow.on"), 0) > 0, bFilmic);
		if (bFilmic)
		{
			S.FilmSlope = GetNum(Params, TEXT("tm.ue_filmic.slope"), 0.88); S.FilmToe = GetNum(Params, TEXT("tm.ue_filmic.toe"), 0.55);
			S.FilmShoulder = GetNum(Params, TEXT("tm.ue_filmic.shoulder"), 0.26); S.FilmBlackClip = GetNum(Params, TEXT("tm.ue_filmic.blackClip"), 0);
			S.FilmWhiteClip = GetNum(Params, TEXT("tm.ue_filmic.whiteClip"), 0.04);
		}
		BrushVolume->MarkPackageDirty();
		GradingVolume->MarkPackageDirty();
		bHasAppliedLook = true;
		Status->SetText(!bGrade || bFilmic ? FText::GetEmpty()
			: FText::Format(LOCTEXT("OpNote", "This preset uses '{0}' in the web lab. The Unreal preview uses Filmic."), FText::FromString(Op)));
	}

	void SavePreset()
	{
		const FString Name = NameBox->GetText().ToString().TrimStartAndEnd();
		if (Name.IsEmpty()) { Status->SetText(LOCTEXT("NeedName", "Type a preset name first.")); return; }
		if (Presets.ContainsByPredicate([&Name](const FPreset& Preset) { return Preset.Name.Equals(Name, ESearchCase::IgnoreCase); }))
		{
			Status->SetText(LOCTEXT("DuplicatePreset", "Choose a new preset name."));
			return;
		}
		TSharedPtr<FJsonObject> Prof = MakeShared<FJsonObject>();
		Prof->SetStringField(TEXT("name"), Name);
		Prof->SetObjectField(TEXT("params"), Clone(Params));
		TSharedPtr<FJsonObject> Root = MakeShared<FJsonObject>();
		Root->SetStringField(TEXT("app"), TEXT("Tonelab"));
		Root->SetNumberField(TEXT("version"), 1);
		Root->SetArrayField(TEXT("profiles"), {MakeShared<FJsonValueObject>(Prof)});
		FString Out;
		TSharedRef<TJsonWriter<>> W = TJsonWriterFactory<>::Create(&Out);
		FJsonSerializer::Serialize(Root.ToSharedRef(), W);
		const FString File = PresetDir() / (TEXT("user_") + FPaths::MakeValidFileName(Name, TEXT('_')) + TEXT(".json"));
		if (IFileManager::Get().FileExists(*File) || !FFileHelper::SaveStringToFile(Out, *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
		{
			Status->SetText(LOCTEXT("PresetWriteFailed", "Could not save this preset. Check the name and try again."));
			return;
		}
		LoadPresets(Name);
		Status->SetText(FText::Format(LOCTEXT("Saved", "Saved '{0}' to {1}"), FText::FromString(Name), FText::FromString(File)));
	}

	void ImportJson()
	{
		IDesktopPlatform* DP = FDesktopPlatformModule::Get();
		TArray<FString> Picked;
		if (!DP || !DP->OpenFileDialog(FSlateApplication::Get().FindBestParentWindowHandleForDialogs(nullptr), TEXT("Import Tonelab profiles"),
			FPaths::GetPath(PresetDir()), TEXT(""), TEXT("Tonelab JSON (*.json)|*.json"), EFileDialogFlags::Multiple, Picked)) return;
		for (const FString& P : Picked) IFileManager::Get().Copy(*(PresetDir() / (TEXT("imported_") + FPaths::GetCleanFilename(P))), *P);
		LoadPresets();
	}
};

class FTonelabEditorModule : public IModuleInterface
{
	IConsoleObject* OpenCommand = nullptr;

public:
	virtual void StartupModule() override
	{
		FGlobalTabmanager::Get()->RegisterNomadTabSpawner(TabId, FOnSpawnTab::CreateLambda([](const FSpawnTabArgs&)
		{
			return SNew(SDockTab).TabRole(ETabRole::NomadTab)[SNew(STonelabPanel)];
		}))
		.SetDisplayName(LOCTEXT("TabName", "Tonelab"))
		.SetTooltipText(LOCTEXT("TabTip", "Painterly post-process presets and live knobs"))
		.SetGroup(WorkspaceMenu::GetMenuStructure().GetToolsCategory());

		OpenCommand = IConsoleManager::Get().RegisterConsoleCommand(
			TEXT("Tonelab.Open"), TEXT("Open Tonelab with an optional preset and --original, --optimized, --semi-optimised, or --semi-optimised+. Use --aa=00, 01, 10, or 11 for the before and after toggles."),
			FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
			{
				if (!GetTuningWorld()) return;
				if (TSharedPtr<SDockTab> Tab = FGlobalTabmanager::Get()->TryInvokeTab(TabId))
				{
					TSharedRef<STonelabPanel> Panel = StaticCastSharedRef<STonelabPanel>(Tab->GetContent());
					TArray<FString> PresetArgs = Args;
					TOptional<FString> AA;
					if (!PresetArgs.IsEmpty() && PresetArgs.Last().StartsWith(TEXT("--aa=")))
					{
						const FString Flag = PresetArgs.Last().Mid(5);
						if (Flag == TEXT("00") || Flag == TEXT("01") || Flag == TEXT("10") || Flag == TEXT("11"))
						{
							AA = Flag;
							PresetArgs.Pop();
						}
					}
					if (AA.IsSet()) Panel->SetAntialiasing(AA.GetValue()[0] == TEXT('1'), AA.GetValue()[1] == TEXT('1'));
					if (!PresetArgs.IsEmpty())
					{
						const FString& Flag = PresetArgs.Last();
						TOptional<EBrushQuality> Quality;
						if (Flag == TEXT("--original")) Quality = EBrushQuality::Original;
						else if (Flag == TEXT("--semi-optimised")) Quality = EBrushQuality::SemiOptimised;
						else if (Flag == TEXT("--semi-optimised+")) Quality = EBrushQuality::SemiOptimisedPlus;
						else if (Flag == TEXT("--optimized")) Quality = EBrushQuality::Optimized;
						if (Quality.IsSet())
						{
							PresetArgs.Pop();
							Panel->SetBrushQuality(Quality.GetValue());
						}
					}
					if (!PresetArgs.IsEmpty()) Panel->OpenPreset(FString::Join(PresetArgs, TEXT(" ")));
				}
			}));

		UToolMenus::RegisterStartupCallback(FSimpleMulticastDelegate::FDelegate::CreateLambda([]
		{
			UToolMenu* Menu = UToolMenus::Get()->ExtendMenu(TEXT("LevelEditor.MainMenu.Tools"));
			Menu->FindOrAddSection(TEXT("Tonelab"), LOCTEXT("Section", "Tonelab")).AddMenuEntry(TEXT("OpenTonelab"),
				LOCTEXT("Open", "Tonelab"), LOCTEXT("OpenTip", "Open the Tonelab post-process panel"), FSlateIcon(),
				FUIAction(FExecuteAction::CreateLambda([] { FGlobalTabmanager::Get()->TryInvokeTab(TabId); }),
					FCanExecuteAction::CreateLambda([] { return GetTuningWorld() != nullptr; })));
		}));
	}
	virtual void ShutdownModule() override
	{
		if (OpenCommand) IConsoleManager::Get().UnregisterConsoleObject(OpenCommand);
		if (FSlateApplication::IsInitialized()) FGlobalTabmanager::Get()->UnregisterNomadTabSpawner(TabId);
	}
};

IMPLEMENT_MODULE(FTonelabEditorModule, TonelabEditor)

#undef LOCTEXT_NAMESPACE
