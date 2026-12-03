"""Unreal Editor Python (editor closed): Arthur passive sword rain every 2 s (2026-11-25, user '아서 검의비 2초마다 소환으로 변경').
RainAutoMin = RainAutoMax = 2 (phase 2 still x P2TimeScale)."""
import unreal as u
B = u.BlueprintEditorLibrary
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(bp))
cdo.set_editor_property('RainAutoMin', 2.0)
cdo.set_editor_property('RainAutoMax', 2.0)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[Rain2s] done')
