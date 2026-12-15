"""2026-12-15 read-only: GameMode override / default pawn of main levels."""
import unreal as u
W = lambda s: u.log_warning('[GMP] ' + s)
for m in ('/Game/Game/Menu/L_MainMenu', '/Game/Game/Maps/Main/LevelTestXY', '/Game/Game/Maps/Main/LevelLinearXY'):
    try:
        u.EditorLoadingAndSavingUtils.load_map(m)
        w = u.EditorLevelLibrary.get_editor_world()
        ws = w.get_world_settings()
        gm = ws.get_editor_property('default_game_mode')
        pawn = None
        if gm:
            cdo = u.get_default_object(gm)
            pawn = cdo.get_editor_property('default_pawn_class')
        W(f'{m}: GameModeOverride={gm.get_path_name() if gm else None} pawn={pawn.get_path_name() if pawn else None}')
    except Exception as e:
        W(f'{m}: err {e}')
gd = u.load_class(None, '/Game/Game/Tests/Blueprints/BP_TestPlayer.BP_TestPlayer_C')
W(f'GlobalDefault BP_TestPlayer class={gd} parent={gd.get_super_class().get_name() if gd else None}')
W('DONE')
