"""2026-12-15 lag fix (user: 꽂힌 검 AI 컨트롤러 안 붙게·매 프레임 처리 줄이기, '다른 보스도 그렇게 되게').
Static boss summons that never move or think get no AI controller (AutoPossessAI Disabled):
  Final/BP_ArthurRainSword (PIE peak 58 swords = 58 ARAIControllers ticking nav requests) and Ch2/BP_OrkTotem.
RainSword actor tick (extra sword pictures follow the main picture) 0 -> 0.05 s. Moving summons (wolves, core waves) unchanged."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
SET = {'Final/BP_ArthurRainSword': 0.05, 'Ch2/BP_OrkTotem': None}
bk = P / ('Saved/StaticSummonNoAIBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
log = []
for rel, tick in SET.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    name = rel.split('/')[-1]
    path = '/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.' + name
    bp = u.load_asset(path)
    cdo = u.get_default_object(B.generated_class(bp))
    old = cdo.get_editor_property('auto_possess_ai')
    cdo.set_editor_property('auto_possess_ai', u.AutoPossessAI.DISABLED)
    if tick is not None:
        pt = cdo.get_editor_property('primary_actor_tick')
        pt.set_editor_property('tick_interval', tick)
        cdo.set_editor_property('primary_actor_tick', pt)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
    c2 = u.get_default_object(B.generated_class(u.load_asset(path)))
    log.append(f"{name} AI {old}->{c2.get_editor_property('auto_possess_ai')} tick {c2.get_editor_property('primary_actor_tick').get_editor_property('tick_interval')}")
u.log_warning('[NoAI] DONE ' + ' | '.join(log) + f' backup {bk}')
