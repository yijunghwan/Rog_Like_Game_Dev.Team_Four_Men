"""Unreal Editor Python (editor closed), 2026-12-04 user batch:
 1 '던전 코어 웨이브를 클리어 하면 아무것도 안하는 상태 ... 아예 그로기 상태로': BP_Boss_DungeonCore Evt_CheckWave clear path
   (Set bWaveActive false) -> SavedGroggyTime = GroggyStunTime -> GroggyStunTime = WaveInterval + WavePrePause ->
   StaggerComponent.ForceGroggyDeplete (BossBase gauge groggy: stun + CancelBossEffects + groggy anim, same as a gauge break)
   -> GroggyStunTime = SavedGroggyTime -> the old chain (status mark, clear damage, crack anim, next-wave timer).
   '웨이브에 엘리트 1개씩 더': WaveEliteNow = RandomIntegerInRange(1, 2) -> (2, 3).
 2 '아서 순간이동하면서 공격하는거를 ... 스킬로': Slash joins SkillIds (first use 0, lock 0.9 like Crescent).
 3 '아서 2페이즈 원기옥 ... 작동하던 스킬이 있으면 캔슬 ... 기 모으는 거만, 모으는 시간 좀 더': Evt_SafeRound start ->
   CancelBossEffects -> destroy every BP_BossTelegraph -> LockUntil = now + SafeWarn + 0.2 -> every attack PushAttackReady(LockUntil)
   -> the old round chain. SafeWarn 5.4 -> 7.0, SafeBlast Recovery -> SafeWarn + 0.2 = 7.2 (stands still while charging).
 4 '오크 주술사의 물 스케일 1.2배로 키워주고 1개만 발사로 오크 로드 물은 3개만 발사로': shaman FireWaterFan spawn scale 1.2,
   shaman WaterShots 3 -> 1, ork lord WaterShots 5 -> 3.
 5 '늑대 보스 전조는 다른 디자인으로' / '굳이 문양을 넣을 필요 없어': re-import the regenerated BossTele_Wolf_* frames
   (plain fill + plain rim, same sizes -> the sprites/flipbooks stay).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, GPS, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Batch1204b]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
bk = P / ('Saved/Batch1204bBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []
W = lambda s: u.log_warning('[Batch1204b] ' + s)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def cls_of(n):
    return n.get_class().get_name()


def save(bp):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def nexts(n, pin='then'):
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, pin, True).list_connected_pins()]


def ppin(node, word, output):
    m = [x for x in node.list_all_pins() if str(x.get_pin_name()).split('_')[0] == word
         and (node.find_input_pin(str(x.get_pin_name())).is_valid() != output)]
    need(len(m) == 1, f'pin {word} on {t(node)}')
    return m[0]


BOSSB = bb.load(BPS + 'Base/BP_BossBase')
BOSSP = bb.cls_path(BOSSB)


def lock_all(g, prev, prev_pin, add_src_node, add_pin):
    """LockUntil = value -> ForEach Attacks PushAttackReady(Id, Cooldown, LockUntil). Returns the ForEach (exit pin Completed)."""
    sl = g.set('LockUntil')
    link(add_src_node, add_pin, sl, 'LockUntil')
    link(prev, prev_pin, sl, 'execute')
    fa = g.macro('ForEachLoop')
    g.getv('Attacks', fa, 'Array')
    chain(sl, fa, 'then', 'Exec')
    brk = g.node(g.find_action('BreakSEnemyAttack'), False)
    link(fa, 'Array Element', brk, [str(x.get_pin_name()) for x in brk.list_all_pins() if brk.find_input_pin(str(x.get_pin_name())).is_valid()][0])
    pr = g.call(BOSSP + '.PushAttackReady')
    link(fa, 'LoopBody', pr, 'execute')
    link(brk, str(ppin(brk, 'AttackId', True).get_pin_name()), pr, 'Id')
    link(brk, str(ppin(brk, 'Cooldown', True).get_pin_name()), pr, 'Cooldown')
    g.getv('LockUntil', pr, 'ReadyAt')
    return fa


# ---------------------------------------------------------------- 1 core: groggy on wave clear, +1 elite
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
if not any(t(n) == 'SetSavedGroggyTime' for n in ev.list_all_nodes()):
    bb.add_var(core, ev, 'SavedGroggyTime', bb.T('real'), 3.0, 'Core', editable=False)
    B.compile_blueprint(core)
    ev = G.get_graph_editor(B.find_event_graph(core))
    sw = [n for n in ev.list_all_nodes() if t(n) == 'SetbWaveActive' and any(t(o) == 'HideStatusMark' for o, _ in nexts(n))]
    need(len(sw) == 1, f'clear Set bWaveActive {len(sw)}')
    sw = sw[0]
    old = nexts(sw)
    bb.pin(sw, 'then', True).break_pin_links()
    p = sw.get_node_pos()
    g = GB(ev, p.x, p.y - 700)
    s1 = g.set('SavedGroggyTime')
    g.getv('GroggyStunTime', s1, 'SavedGroggyTime')
    chain(sw, s1)
    s2 = g.set('GroggyStunTime')
    ad = g.pure(KML + 'Add_DoubleDouble')
    g.getv('WaveInterval', ad, 'A')
    g.getv('WavePrePause', ad, 'B')
    link(ad, 'ReturnValue', s2, 'GroggyStunTime')
    chain(s1, s2)
    sc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStaggerComponent')
    fg = g.call('/Script/Action_RogueLike.ARStaggerComponent.ForceGroggyDeplete')
    link(sc, 'ReturnValue', fg, 'self')
    chain(s2, fg)
    s3 = g.set('GroggyStunTime')
    g.getv('SavedGroggyTime', s3, 'GroggyStunTime')
    chain(fg, s3)
    for o, op in old:
        link(s3, 'then', o, op)
    done.append('core: wave clear -> forced groggy for WaveInterval + WavePrePause')
ev = G.get_graph_editor(B.find_event_graph(core))
se = [n for n in ev.list_all_nodes() if t(n) == 'SetWaveEliteNow']
need(len(se) == 1, 'Set WaveEliteNow')
src = [q.get_owning_node() for q in bb.pin(se[0], 'WaveEliteNow').list_connected_pins()]
need(len(src) == 1 and 'RandomIntegerInRange' in t(src[0]), 'elite random')
lit(src[0], 'Min', 2)
lit(src[0], 'Max', 3)
done.append('core: elites per wave 1-2 -> 2-3')
save(core)
W('core ok')

# ---------------------------------------------------------------- 2/3 arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(art))
ids = [str(x) for x in c.get_editor_property('SkillIds')]
if 'Slash' not in ids:
    c.set_editor_property('SkillIds', [u.Name(x) for x in ids + ['Slash']])
    c.set_editor_property('SkillFirstDelays', list(c.get_editor_property('SkillFirstDelays')) + [0.0])
    c.set_editor_property('SkillLocks', list(c.get_editor_property('SkillLocks')) + [0.9])
done.append('arthur: Slash is a skill (first 0, lock 0.9)')
c.set_editor_property('SafeWarn', 7.0)
atk = list(c.get_editor_property('Attacks'))
for a in atk:
    if str(a.get_editor_property('AttackId')) == 'SafeBlast':
        a.set_editor_property('RecoverySeconds', 7.2)
c.set_editor_property('Attacks', atk)
W('arthur GroggyCancelEvents ' + str([str(x) for x in c.get_editor_property('GroggyCancelEvents')]))
ev = G.get_graph_editor(B.find_event_graph(art))
sr = [n for n in ev.list_all_nodes() if cls_of(n) == 'K2Node_CustomEvent' and t(n) == 'Evt_SafeRound']
need(len(sr) == 1, 'Evt_SafeRound')
sr = sr[0]
old = nexts(sr)
need(len(old) == 1 and t(old[0][0]) == 'Clear', 'SafeRound first node ' + str([t(o) for o, _ in old]))
bb.pin(sr, 'then', True).break_pin_links()
p = sr.get_node_pos()
g = GB(ev, p.x, p.y - 900)
cb = g.call(BOSSP + '.CancelBossEffects')
link(sr, 'then', cb, 'execute')
ga = g.call(GPS + 'GetAllActorsOfClass', ActorClass=B.generated_class(bb.load(BPS + 'Base/BP_BossTelegraph')))
chain(cb, ga)
fe = g.macro('ForEachLoop')
link(ga, 'OutActors', fe, 'Array')
chain(ga, fe, 'then', 'Exec')
da = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'LoopBody', da, 'execute')
link(fe, 'Array Element', da, 'self')
now = g.pure(GPS + 'GetTimeSeconds')
a1 = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', a1, 'A')
a2 = g.pure(KML + 'Add_DoubleDouble', B=0.2)
g.getv('SafeWarn', a2, 'A')
link(a2, 'ReturnValue', a1, 'B')
fa = lock_all(g, fe, 'Completed', a1, 'ReturnValue')
link(fa, 'Completed', old[0][0], old[0][1])
save(art)
done.append('arthur: SafeRound start cancels running skill effects + telegraphs, locks skills for the charge; SafeWarn 7.0')
W('arthur ok')

# ---------------------------------------------------------------- 4 water
sh = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
fw = bb.graph(sh, 'FireWaterFan')
mt = [n for n in fw.list_all_nodes() if t(n) == 'MakeTransform']
need(len(mt) == 1, 'shaman MakeTransform')
lit(mt[0], 'Scale', '1.200000,1.200000,1.200000')
u.get_default_object(B.generated_class(sh)).set_editor_property('WaterShots', 1)
save(sh)
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
u.get_default_object(B.generated_class(lord)).set_editor_property('WaterShots', 3)
save(lord)
done.append('water: shaman 1 shot scale 1.2, lord 3 shots')
W('water ok')

# ---------------------------------------------------------------- 5 wolf telegraph re-import
SRC = P / 'ArtSource/Characters/Enemies/Production/TelegraphPixel_20261204'
DSTB = '/Game/Game/Art/Characters/Enemies/_Shared/Telegraph/Boss'
man = json.loads((SRC / 'Telegraph_Manifest_v2.json').read_text(encoding='utf-8'))
nt = 0
for name, m in man.items():
    if not name.startswith('BossTele_Wolf_'):
        continue
    for i in range(m['frames']):
        nm = f'{name}_{i:02}'
        need(A.does_asset_exist(f'{DSTB}/T_{nm}'), 'existing ' + nm)
        task = u.AssetImportTask()
        for k, v in (('filename', str(SRC / name / f'{nm}.png')), ('destination_path', DSTB), ('destination_name', 'T_' + nm),
                     ('automated', True), ('replace_existing', True), ('save', False)):
            task.set_editor_property(k, v)
        T.import_asset_tasks([task])
        tex = u.load_asset(f'{DSTB}/T_{nm}')
        for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                     ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                     ('compression_settings', u.TextureCompressionSettings.TC_BC7), ('srgb', True)):
            tex.set_editor_property(k, v)
        A.save_loaded_asset(tex, False)
        nt += 1
done.append(f'wolf telegraph textures re-imported {nt}')
W('DONE ' + ' | '.join(done) + f' | backup {bk}')
