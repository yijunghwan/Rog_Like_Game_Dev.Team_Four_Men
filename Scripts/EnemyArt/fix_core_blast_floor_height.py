"""Unreal Editor Python (editor closed), 2026-11-28: the new core zone warning picture (and the impact ring) sat at the blast
actor height (z 74, the character sprite plane) and turned overlapping characters / the core base black in renders.
BP_CoreBlast WarnVis and RingVis (flat floor pictures) -> relative z -52 (= z ~22, the height every other floor effect uses).
The eruption picture (standing crystals) stays at the actor height as before.
"""
import unreal as u
B = u.BlueprintEditorLibrary
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_CoreBlast')
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
done = []
for h in sub.k2_gather_subobject_data_for_blueprint(bp):
    o = SD.get_object(SD.get_data(h))
    if o and o.get_name().replace('_GEN_VARIABLE', '') in ('WarnVis', 'RingVis'):
        o.set_editor_property('relative_location', u.Vector(0, 0, -52))
        done.append(o.get_name())
assert len(set(done)) == 2, done
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[CoreBlastFloor] ' + ' '.join(done))
