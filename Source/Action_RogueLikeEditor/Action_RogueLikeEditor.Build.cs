using UnrealBuildTool;

public class Action_RogueLikeEditor : ModuleRules
{
	public Action_RogueLikeEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"Paper2D",
			"GameplayTags",
			"PropertyEditor",
			"UnrealEd",
			"AssetTools",
			"BlueprintGraph",

			"UMG",
			"UMGEditor",
            "Json",
			"Slate",
			"SlateCore",
			"InputCore",
			"Action_RogueLike"
		});
	}
}
