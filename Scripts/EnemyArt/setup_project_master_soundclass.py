"""Unreal Editor Python (editor closed), 2026-12-03: SC_Monster under the engine Master was not linked at runtime (the parent's
ChildClasses lives in the engine asset, which the project cannot save). Project-owned hierarchy instead: /Game/Game/Audio/SC_Master
(ChildClasses = SC_Monster) and Config DefaultSoundClassName = SC_Master. The menu (ARMenuFlowSubsystem::ApplyMix) puts Master x Effects
on the default sound class, so it now reaches SC_Monster; sounds without a class keep using the default class as before.
"""
import unreal as u
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
p = '/Game/Game/Audio/SC_Master'
m = u.load_asset(p) if A.does_asset_exist(p) else T.create_asset('SC_Master', '/Game/Game/Audio', u.SoundClass, u.SoundClassFactory())
mon = u.load_asset('/Game/Game/Audio/Enemies/SC_Monster')
mon.set_editor_property('parent_class', m)
kids = list(m.get_editor_property('child_classes'))
if mon not in kids:
    kids.append(mon)
    m.set_editor_property('child_classes', kids)
assert A.save_loaded_asset(m, False) and A.save_loaded_asset(mon, False)
u.log_warning('[MasterSC] SC_Master children ' + str([c.get_name() for c in m.get_editor_property('child_classes')]))
