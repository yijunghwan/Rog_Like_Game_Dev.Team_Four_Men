"""Repair only the new player's inherited movement-plane default, with scope hashes."""
import hashlib, json
from pathlib import Path
import unreal

P = Path(unreal.Paths.project_dir()).resolve()
OUT = P / 'Saved/PlayerMovementFix_20261018'
OUT.mkdir(parents=True, exist_ok=True)
TARGET = 'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset'
A = unreal.EditorAssetLibrary
B = unreal.BlueprintEditorLibrary

def hashes():
    return {str(f.relative_to(P)).replace('\\', '/'): hashlib.sha256(f.read_bytes()).hexdigest()
            for root in ['Content', 'Config', 'Source/Action_RogueLike']
            for f in (P / root).rglob('*') if f.is_file()}

before = hashes()
baseline = OUT / 'protected_before.json'
if not baseline.exists():
    baseline.write_text(json.dumps(before, indent=2), encoding='utf-8')
else:
    before = json.loads(baseline.read_text(encoding='utf-8'))
bp = A.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
assert A.get_metadata_tag(bp, 'PlayerPixelRevision') == 'pixel-occlusion-v04-20261017'
assert B.compile_blueprint(bp), 'Compile before editing defaults'
cdo = unreal.get_default_object(B.generated_class(bp))
reference = unreal.get_default_object(B.generated_class(A.load_asset('/Game/Game/Tests/Player/BP_test_Player')))
movement = cdo.get_component_by_class(unreal.CharacterMovementComponent)
origin = reference.get_component_by_class(unreal.CharacterMovementComponent).get_editor_property('plane_constraint_origin')
old = movement.get_editor_property('plane_constraint_origin')
old_vector = [old.x, old.y, old.z]
assert abs(origin.z - 98) < .001, 'Unexpected reference level height; do not blindly change the player'
assert cdo.get_editor_property('move_action') == reference.get_editor_property('move_action')
speed = cdo.get_stats_component().get_final_stat(unreal.ARStatType.MOVE_SPEED)
assert speed > 0
movement.set_plane_constraint_origin(origin)
A.set_metadata_tag(bp, 'PlayerPixelMovementFix', 'movement-plane-20261018')
assert A.save_loaded_asset(bp, only_if_is_dirty=False), 'Save repaired BP'
after = hashes()
changed = [name for name in before if before[name] != after.get(name)]
created = [name for name in after if name not in before]
assert changed == [TARGET], 'Unexpected original changes: ' + repr(changed)
assert not created, 'Unexpected new gameplay files: ' + repr(created)
report = {'success': True, 'oldPlane': old_vector, 'savedPlane': [origin.x, origin.y, origin.z],
          'moveSpeedUnchanged': speed, 'changedGameplayFiles': changed, 'createdGameplayFiles': created,
          'protectedFileCount': len(before), 'existingTestPlayerModified': False}
(OUT / 'repair.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
unreal.log('PLAYER_MOVEMENT_REPAIRED ' + json.dumps(report))
