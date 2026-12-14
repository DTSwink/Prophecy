using UnrealBuildTool;

public class TonelabEditor : ModuleRules
{
	public TonelabEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "Slate", "SlateCore", "InputCore", "UnrealEd", "ToolMenus",
			"Json", "Projects", "MaterialEditor", "AssetRegistry", "AssetTools", "DesktopPlatform",
			"WorkspaceMenuStructure", "EditorFramework"
		});
	}
}
