"""Canonical destinations for mixed sound/number importers. No runtime dependency."""
WEAPON='/Game/Game/Objects/Items/Weapons/Excalibur'
EFFECTS=WEAPON+'/Effects'
PROFILE='/Game/Game/Foundation/Data/DA_CombatPresentation'
DUMMY='/Game/Game/Tests/Blueprints/BP_CombatTestDummy'
TEST_MAP='/Game/Game/Tests/Maps/L_CombatPresentation'
def import_folder(folder,name):
    if name=='DA_CombatPresentation':return '/Game/Game/Foundation/Data'
    if name=='BP_CombatTestDummy':return '/Game/Game/Tests/Blueprints'
    if name.startswith('SFX_W'):return WEAPON+'/Audio'
    if name.startswith('SFX_P'):return '/Game/Game/Art/Characters/Player/Audio'
    if name.startswith('SFX_'):return '/Game/Game/Art/Shared/Audio'
    if name.startswith(('T_Damage_','S_Damage_','T_Critical_','S_Critical_')):
        return '/Game/Game/Art/Shared/UI/DamageNumbers/'+('Textures'if name.startswith('T_')else'Sprites')
    return folder
