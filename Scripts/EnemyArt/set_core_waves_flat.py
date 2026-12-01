"""Unreal Editor Python (editor closed), 2026-11-28 user '웨이브는 성장하는 느낌이 아니고 그냥 계속 일정하게'.
BP_Boss_DungeonCore: every wave the same mix - WaveLowCounts 3 (floor 1/2 normals), WaveHighCounts 3 (floor 3 normals),
WaveEliteCounts 1 (random floor 1/2/3 elite) x 10 waves = 7 per wave.
"""
import unreal as u
B = u.BlueprintEditorLibrary
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore')
c = u.get_default_object(B.generated_class(bp))
c.set_editor_property('WaveLowCounts', [3] * 10)
c.set_editor_property('WaveHighCounts', [3] * 10)
c.set_editor_property('WaveEliteCounts', [1] * 10)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[CoreWavesFlat] 3 / 3 / 1 every wave')
