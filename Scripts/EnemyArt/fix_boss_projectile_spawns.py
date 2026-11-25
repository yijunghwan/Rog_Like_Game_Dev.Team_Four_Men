"""Unreal Editor Python (editor closed): boss / shaman projectiles that vanished or exploded at spawn (2026-11-21, user '오크로드 불이
소환 즉시 터지거나 아서 스킬 중에도 몇개가 가끔 소환이 안되는 ... 보스 한번 싹 훑어서 ... 주술사도', '아서 유도 구슬이랑 코어의 + 분열
구슬 제거하자').

Causes found (BP_EnemyProjectile: Collision sphere BLOCKS WorldStatic / AR_WorldObstacle -> On Projectile Stop -> Destroy (+ impact
picture); on overlap with Source invalid -> Destroy):
  1. projectile HitRadius (grown to the art size) larger than the spawn height above the floor -> the sphere starts inside the floor
     and stops at once (lord fireball 48.6 cm at 36 cm). Fix: every projectile height var / literal used by the bosses, the
     shaman and the archers is raised to at least HitRadius + 10 cm (nothing lowered).
  2. Arthur sword spawn (feather ring) had no Source -> destroyed on its first overlap. Fix: Source = Self.
  3. feather swords spawned on a ring around Arthur could start inside a wall. Fix: new BP_BossBase ClampToRoom(Point, Fallback,
     Margin) (room rectangle from GetRoomCenter / RoomHalfX/Y) on that spawn location (Margin 40).
  4. giant crescent (130 cm) fired next to a wall starts inside it. Fix: BP_ArthurCrescent Construction Script sets its sphere
     to ignore WorldStatic and AR_WorldObstacle (it ends at its range like before).
Removed skills (attack list + skill gates; their functions stay until the graph clean-up): Arthur EnergyBall, Core SplitOrb.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ProjFix]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/BossProjectileFixBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
REL = ['Base/BP_BossBase', 'Ch2/BP_Boss_OrkLord', 'Ch2/BP_Ork_Shaman', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur',
       'Final/BP_ArthurCrescent', 'Ch1/BP_Goblin_Archer', 'Ch2/BP_Ork_Archer', 'Ch3/BP_Golem_Archer', 'Base/BP_Archer_Base']
for rel in REL:
    f = P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset'
    if f.exists():
        shutil.copy2(f, bk)
log = []
BOSS_BP = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(BOSS_BP)
VEC = bb.types()


def radius_of(cls):
    try:
        return float(u.get_default_object(cls).get_editor_property('HitRadius'))
    except Exception:
        return 8.0


def class_from(n, cdo):
    """projectile class a spawn / fire node uses: literal Class pin, a Get <var> on it, or the owner's ProjectileClass."""
    p = n.find_input_pin('Class')
    if p.is_valid():
        c = p.list_connected_pins()
        if c:
            var = bb.title(c[0].get_owning_node()).replace('Get ', '').strip()
            try:
                return cdo.get_editor_property(var)
            except Exception:
                return None
        v = str(p.get_pin_value())
        return u.load_object(None, v) if v and v != 'None' else None
    try:
        return cdo.get_editor_property('ProjectileClass')
    except Exception:
        return None


def height_source(n):
    """(kind, node, name): the Height pin of FireProjectile/FireAtAngle, or GetFloorLocation.Offset feeding a spawn transform."""
    hp = n.find_input_pin('Height')
    if hp.is_valid():
        return hp
    st = n.find_input_pin('SpawnTransform')
    if not st.is_valid() or not st.list_connected_pins():
        return None
    seen, todo = set(), [st.list_connected_pins()[0].get_owning_node()]
    while todo:
        x = todo.pop()
        if x.get_path_name() in seen:
            continue
        seen.add(x.get_path_name())
        if 'GetFloorLocation' in bb.title(x).replace(' ', ''):
            return x.find_input_pin('Offset')
        for p in x.list_all_pins():
            if x.find_input_pin(str(p.get_pin_name())).is_valid():
                todo += [q.get_owning_node() for q in p.list_connected_pins()]
    return None


# ---------------------------------------------------------------- BP_BossBase.ClampToRoom
need(not G.get_graph_editor_by_name(BOSS_BP, 'ClampToRoom'), 'ClampToRoom exists')
bb.new_function(BOSS_BP, 'ClampToRoom', (('Point', VEC), ('Fallback', VEC), ('Margin', bb.T('real'))), (('Clamped', VEC),))
B.compile_blueprint(BOSS_BP)
ed = bb.graph(BOSS_BP, 'ClampToRoom')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
gc = g.call(BOSS + '.GetRoomCenter')
chain(e, gc)
link(e, 'Fallback', gc, 'Fallback')
cb = g.pure(KML + 'BreakVector')
link(gc, 'Center', cb, 'InVec')
pb = g.pure(KML + 'BreakVector')
link(e, 'Point', pb, 'InVec')
mv = g.pure(KML + 'MakeVector')
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    inner = g.pure(KML + 'Subtract_DoubleDouble')
    g.getv(half, inner, 'A')
    link(e, 'Margin', inner, 'B')
    lo = g.pure(KML + 'Subtract_DoubleDouble')
    link(cb, ax, lo, 'A')
    link(inner, 'ReturnValue', lo, 'B')
    hi = g.pure(KML + 'Add_DoubleDouble')
    link(cb, ax, hi, 'A')
    link(inner, 'ReturnValue', hi, 'B')
    cl = g.pure(KML + 'FClamp')
    link(pb, ax, cl, 'Value')
    link(lo, 'ReturnValue', cl, 'Min')
    link(hi, 'ReturnValue', cl, 'Max')
    link(cl, 'ReturnValue', mv, ax)
link(pb, 'Z', mv, 'Z')
r = g._place(bb.result_of(ed), True)
chain(gc, r)
link(mv, 'ReturnValue', r, 'Clamped')
bb.check_pending()
B.compile_blueprint(BOSS_BP)
need(not bb.errors(BOSS_BP), 'BossBase ' + str(bb.errors(BOSS_BP)))
need(A.save_loaded_asset(BOSS_BP, False), 'save BossBase')

# ---------------------------------------------------------------- 1. heights >= radius + 10
for rel in ('Ch2/BP_Boss_OrkLord', 'Ch2/BP_Ork_Shaman', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur',
            'Ch1/BP_Goblin_Archer', 'Ch2/BP_Ork_Archer', 'Ch3/BP_Golem_Archer', 'Base/BP_Archer_Base'):
    if not A.does_asset_exist(BPS + rel):
        continue
    bp = bb.load(BPS + rel)
    cdo = u.get_default_object(B.generated_class(bp))
    changed = False
    for gr in B.list_graphs(bp):
        for n in G.get_graph_editor(gr).list_all_nodes():
            t = bb.title(n).replace(' ', '')
            if not (t.startswith('FireProjectile') or t.startswith('FireAtAngle') or t.startswith('SpawnActor')):
                continue
            cls = class_from(n, cdo)
            if cls is None or not u.get_default_object(cls).get_class().get_name().endswith('_C'):
                continue
            try:
                is_proj = B.generated_class(bb.load(BPS + 'Base/BP_EnemyProjectile')) in [cls] or \
                    u.MathLibrary.class_is_child_of(cls, B.generated_class(bb.load(BPS + 'Base/BP_EnemyProjectile')))
            except Exception:
                is_proj = False
            if not is_proj:
                continue
            need_h = round(radius_of(cls) + 10.0, 1)
            hp = height_source(n)
            if hp is None:
                log.append(f'{rel} [{gr.get_name()}] {bb.title(n)[:30]} {cls.get_name()}: no height source found')
                continue
            src = hp.list_connected_pins()
            if src:
                var = bb.title(src[0].get_owning_node()).replace('Get ', '').strip()
                cur = float(cdo.get_editor_property(var))
                if cur < need_h:
                    cdo.set_editor_property(var, need_h)
                    changed = True
                    log.append(f'{rel} {var} {cur} -> {need_h} ({cls.get_name()} r{radius_of(cls)})')
            else:
                cur = float(hp.get_pin_value() or 0)
                if cur < need_h:
                    hp.set_pin_value(str(need_h))
                    changed = True
                    log.append(f'{rel} [{gr.get_name()}] literal {cur} -> {need_h} ({cls.get_name()} r{radius_of(cls)})')
    if changed:
        B.compile_blueprint(bp)
        need(not bb.errors(bp), rel + ' ' + str(bb.errors(bp)))
        need(A.save_loaded_asset(bp, False), 'save ' + rel)

# ---------------------------------------------------------------- 2./3. Arthur feather swords
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
sw = [n for n in ev.list_all_nodes() if 'ArthurSword' in bb.title(n).replace(' ', '') and n.find_input_pin('Source').is_valid()
      and not n.find_input_pin('Source').list_connected_pins()]
need(len(sw) == 1, 'sword spawn without Source: ' + str(len(sw)))
sw = sw[0]
p = sw.get_node_pos()
g = GB(ev, p.x, p.y + 520)
link(g.self_(), 'self', sw, 'Source')
mt = sw.find_input_pin('SpawnTransform').list_connected_pins()[0].get_owning_node()
lp = mt.find_input_pin('Location')
loc_src = lp.list_connected_pins()[0]
ein = sw.find_input_pin('execute')
prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in ein.list_connected_pins()]
ein.break_pin_links()
lp.break_pin_links()
cl = g.call(BOSS + '.ClampToRoom', Margin=40.0)
for pn, pp in prevs:
    link(pn, pp, cl, 'execute')
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), cl, 'Point')
g.getv('HomeLocation', cl, 'Fallback')
link(cl, 'then', sw, 'execute')
link(cl, 'Clamped', mt, 'Location')
log.append('Arthur feather sword: Source = Self, location via ClampToRoom(40)')

# ---------------------------------------------------------------- removed skills
for bp, aid in ((art, 'EnergyBall'), (bb.load(BPS + 'Ch3/BP_Boss_DungeonCore'), 'SplitOrb')):
    cdo = u.get_default_object(B.generated_class(bp))
    atks = list(cdo.get_editor_property('Attacks'))
    keep = [a for a in atks if str(a.get_editor_property('AttackId')) != aid]
    need(len(keep) == len(atks) - 1, f'{aid} attack entry')
    cdo.set_editor_property('Attacks', keep)
    ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
    if aid in ids:
        i = ids.index(aid)
        for k in ('SkillIds', 'SkillFirstDelays', 'SkillLocks'):
            arr = list(cdo.get_editor_property(k))
            del arr[i]
            cdo.set_editor_property(k, arr)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), aid + ' ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + aid)
    log.append(f'removed {aid}: attacks {[str(a.get_editor_property("AttackId")) for a in cdo.get_editor_property("Attacks")]}')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

# ---------------------------------------------------------------- 4. crescent ignores walls
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
ucs = G.get_graph_editor_by_name(cr, 'UserConstructionScript')
tail = [n for n in ucs.list_all_nodes() if 'SetRelativeScale3D' in bb.title(n).replace(' ', '')]
need(len(tail) == 1, 'crescent UCS tail')
g = GB(ucs, tail[0].get_node_pos().x + 340, 0)
prev = tail[0]
for ch in ('WorldStatic', 'AR_WorldObstacle'):
    sc = g.call('/Script/Engine.PrimitiveComponent.SetCollisionResponseToChannel', NewResponse='ECR_Ignore')
    chain(prev, sc)
    g.getv('Collision', sc, 'self')
    bb.lit(sc, 'Channel', 'ECC_WorldStatic' if ch == 'WorldStatic' else 'ECC_GameTraceChannel7')   # 7 = ARWorldObstacle
    prev = sc
B.compile_blueprint(cr)
need(not bb.errors(cr), 'crescent ' + str(bb.errors(cr)))
need(A.save_loaded_asset(cr, False), 'save crescent')

errs = {}
for path in A.list_assets(BPS, recursive=True, include_folder=False):
    b = u.load_asset(path)
    if isinstance(b, u.Blueprint):
        B.compile_blueprint(b)
        if bb.errors(b):
            errs[path] = bb.errors(b)
for line in log:
    u.log_warning('[ProjFix] ' + line)
u.log_warning(f'[ProjFix] done errors={errs} backup {bk}')
