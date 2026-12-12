"""2026-12-07 user: Downloads/echoes_of_lumen-battle-cinematic-heroic-orchestra-586988.mp3 '이거를 아서 2페로 해줘'.
Import (ascii copy Saved/BossBGMImport/BGM_Arthur_P2_Lumen.mp3) -> /Game/Game/Audio/Bosses/BGM_Arthur_P2_Lumen, same settings as
import_wire_boss_bgm.py (looping, Play When Silent, sound class copied from BGM_Arthur_P2). BP_Boss_Arthur BossBGMPhase2 -> new asset.
Old BGM_Arthur_P2 kept."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
T = u.AssetToolsHelpers.get_asset_tools(); A = u.EditorAssetLibrary
DST = '/Game/Game/Audio/Bosses'
bk = P / ('Saved/ArthurP2BgmBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
task = u.AssetImportTask()
for k, v in (('filename', str(P / 'Saved/BossBGMImport/BGM_Arthur_P2_Lumen.mp3')), ('destination_path', DST), ('destination_name', 'BGM_Arthur_P2_Lumen'),
             ('automated', True), ('replace_existing', True), ('save', False)):
    task.set_editor_property(k, v)
T.import_asset_tasks([task])
sw = u.load_asset(DST + '/BGM_Arthur_P2_Lumen'); need(sw, 'import failed')
old = u.load_asset(DST + '/BGM_Arthur_P2')
sw.set_editor_property('looping', True)
try: sw.set_editor_property('virtualization_mode', u.VirtualizationMode.PLAY_WHEN_SILENT)
except Exception as e: u.log_warning('virt ' + str(e))
for k in ('sound_class_object', 'volume', 'attenuation_settings'):
    try: sw.set_editor_property(k, old.get_editor_property(k))
    except Exception as e: u.log_warning(f'copy {k} {e}')
need(A.save_loaded_asset(sw, False), 'save sw')
ar = bb.load(BPS + 'Final/BP_Boss_Arthur'); c = u.get_default_object(B.generated_class(ar))
prev = c.get_editor_property('BossBGMPhase2')
c.set_editor_property('BossBGMPhase2', sw)
B.compile_blueprint(ar); need(not bb.errors(ar), 'err'); need(A.save_loaded_asset(ar, False), 'save arthur')
u.log_warning(f'[ArthurP2Bgm] DONE {prev.get_name() if prev else None} -> {sw.get_name()} dur {sw.get_editor_property("duration"):.1f}s class {sw.get_editor_property("sound_class_object")} backup {bk}')
