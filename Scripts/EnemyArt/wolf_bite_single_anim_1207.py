"""2026-12-07 user (quoting '한 번만 무는 그림이 필요하면 말씀해 주세요'): wolf bite is now a single hit -> single-bite body animation.
FB_WolfLeader_Bite1_R/L = keys of FB_WolfLeader_BiteCombo_R/L: Windup 0-3 + Bite1 4-8 + Recovery 29 (manifest phases, hit frame 7 kept).
BP_Boss_Wolf WolfAnimBiteComboR/L defaults -> new flipbooks (WolfSkillAnim Bite branch reads these). Old combo flipbooks kept."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[WolfBite1Anim]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
D = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/Flipbooks'
bk = P / ('Saved/WolfBite1AnimBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
KEEP = list(range(0, 9)) + [29]
done = []; new = {}
for s in ('R', 'L'):
    src = u.load_asset(f'{D}/FB_WolfLeader_BiteCombo_{s}')
    keys = list(src.get_editor_property('key_frames'))
    need(len(keys) == 30, f'{s} keys {len(keys)}')
    nm = f'FB_WolfLeader_Bite1_{s}'
    fp = f'{D}/{nm}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset(nm, D, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', src.get_editor_property('frames_per_second'))
    nk = []
    for i in KEEP:
        k = u.PaperFlipbookKeyFrame(); k.set_editor_property('sprite', keys[i].get_editor_property('sprite')); k.set_editor_property('frame_run', keys[i].get_editor_property('frame_run')); nk.append(k)
    fb.set_editor_property('key_frames', nk)
    try: fb.set_editor_property('default_material', src.get_editor_property('default_material'))
    except Exception: pass
    need(A.save_loaded_asset(fb, False), 'save ' + nm)
    new[s] = fb
    done.append(f'{nm} {len(nk)} keys {fb.get_total_duration():.2f}s (combo {src.get_total_duration():.2f}s)')
w = bb.load(BPS + 'Ch1/BP_Boss_Wolf'); c = u.get_default_object(B.generated_class(w))
for s in ('R', 'L'):
    old = c.get_editor_property(f'WolfAnimBiteCombo{s}')
    c.set_editor_property(f'WolfAnimBiteCombo{s}', new[s]); done.append(f'WolfAnimBiteCombo{s} {old.get_name() if old else None} -> {new[s].get_name()}')
B.compile_blueprint(w); need(not bb.errors(w), 'err'); need(A.save_loaded_asset(w, False), 'save wolf')
u.log_warning('[WolfBite1Anim] DONE\n' + '\n'.join(done) + f'\nbackup {bk}')
