"""Unreal Editor Python (editor closed), 2026-11-27.
 1 Dungeon core barrier picture (CoreBarrier, a separate BP_EnemyLoopFX that is not attached) still stood after the core died
   (PIE: left after clear). BP_BossBase: new empty function OnBossDeathCleanup, called in Event On Character Death right after
   KillSummons; BP_Boss_DungeonCore overrides it: IsValid(CoreBarrier) -> Destroy Actor.
 2 User '오크 주술사 불이랑 물을 로드꺼 쓰지 말고 주술사용꺼로 다시 바꿔줘': BP_ShamanFireball FlipbookVis = FB_ShamanFireball,
   HitRadius 25.3; BP_ShamanWaterOrb OrbFlipbook = FB_ShamanWaterOrb, HitRadius 25.4 (the values from
   setup_enemy_projectile_visuals.py: enclose px x 3.125 + 1).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreShaman]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/Ch2/OrcShaman/Projectiles/'
bk = P / ('Saved/CoreShamanBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_BossBase', 'Ch3/BP_Boss_DungeonCore', 'Ch2/BP_ShamanFireball', 'Ch2/BP_ShamanWaterOrb'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


bs = bb.load(BPS + 'Base/BP_BossBase')
if not G.get_graph_editor_by_name(bs, 'OnBossDeathCleanup'):
    ed = bb.new_function(bs, 'OnBossDeathCleanup')
    en = bb.entry_of(ed)
    res = bb.result_of(ed)
    chain(en, res)
    B.compile_blueprint(bs)
    ev = G.get_graph_editor(B.find_event_graph(bs))
    ks = [n for n in ev.list_all_nodes() if t(n) == 'KillSummons' and n.get_class().get_name() == 'K2Node_CallFunction']
    need(len(ks) == 1, 'KillSummons')
    ks = ks[0]
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ks, 'then', True).list_connected_pins()]
    bb.pin(ks, 'then', True).break_pin_links()
    g = GB(ev, ks.get_node_pos().x + 60, ks.get_node_pos().y - 300)
    c = g.call(bb.cls_path(bs) + '.OnBossDeathCleanup')
    link(ks, 'then', c, 'execute')
    for o, op in nxt:
        link(c, 'then', o, op)
    save(bs)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ed, en, par = bb.override(core, 'OnBossDeathCleanup')
need(not [n for n in ed.list_all_nodes() if t(n) == 'DestroyActor'], 'already built')
g = GB(ed, par.get_node_pos().x + 300, par.get_node_pos().y)
iv = g.macro('IsValid')
g.getv('CoreBarrier', iv, 'InputObject')
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(par, 'then', True).list_connected_pins()]
if not bb.pin(par, 'execute').list_connected_pins():
    link(en, 'then', par, 'execute')
bb.pin(par, 'then', True).break_pin_links()
chain(par, iv, 'then', 'exec')
d = g.call('/Script/Engine.Actor.K2_DestroyActor')
g.getv('CoreBarrier', d, 'self')
link(iv, 'Is Valid', d, 'execute')
for o, op in after:
    link(d, 'then', o, op)
    link(iv, 'Is Not Valid', o, op)
bb.check_pending()
save(core)

sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
fbp = u.load_asset(BPS + 'Ch2/BP_ShamanFireball')
for h in sub.k2_gather_subobject_data_for_blueprint(fbp):
    o = SD.get_object(SD.get_data(h))
    if o and o.get_name().replace('_GEN_VARIABLE', '') == 'FlipbookVis':
        o.set_editor_property('source_flipbook', u.load_asset(ART + 'FB_ShamanFireball'))
B.compile_blueprint(fbp)
u.get_default_object(B.generated_class(fbp)).set_editor_property('HitRadius', 25.3)
save(fbp)
wbp = u.load_asset(BPS + 'Ch2/BP_ShamanWaterOrb')
B.compile_blueprint(wbp)
wc = u.get_default_object(B.generated_class(wbp))
wc.set_editor_property('OrbFlipbook', u.load_asset(ART + 'FB_ShamanWaterOrb'))
wc.set_editor_property('HitRadius', 25.4)
save(wbp)
u.log_warning(f'[CoreShaman] core barrier cleanup on death, shaman projectiles back to shaman art, backup {bk}')
