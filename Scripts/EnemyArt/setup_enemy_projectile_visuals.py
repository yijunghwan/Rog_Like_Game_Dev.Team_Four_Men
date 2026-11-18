"""Unreal Editor Python (editor closed): enemy projectiles show their art + hit sphere fitted to the art (2026-11-18,
user '투사체 BP마다 그림을 붙이고 방향 회전', '피격 범위 구슬도 적마다 그림 크기에 적당히 맞춰줘', '크기만 맞추지 말고 그림이
다 안에 들어가게 위치도 조절').

Fit (Saved/EnemyAnimRun/projectile_bbox.json, measured from the PNG alpha by scratch bbox.py):
  sprite pivot = centre of the visible pixels (all frames) -> the art is centred on the actor = sphere centre;
  HitRadius = farthest visible pixel corner from that centre x 3.125 cm/px x sprite scale (+1 cm) -> the whole art is inside.
  Construction Script: Collision.SetSphereRadius(HitRadius) (Collision is inherited from BP_EnemyProjectile, radius 8 before).
Directional (turn with the flight like BP_GoblinArrow): BP_GoblinArrow gets HitRadius, then duplicated ->
  Ch2/BP_OrcArrow, Ch3/BP_GolemBolt (static sprite), Ch2/BP_ShamanFireball, Ch2/BP_LordFireball, Ch2/BP_LordEarthStone
  (PaperFlipbookComponent FlipbookVis under ArrowSprite, so it inherits the turn and the scale).
Water (round orb, no turn): BP_WaterBounceBall gets FlipbookVis (flat, like the enemy sprite) + OrbFlipbook/HitRadius vars,
  children Ch2/BP_ShamanWaterOrb, Ch2/BP_LordWaterOrb set the look/radius.
Wiring: Ork_Archer / Golem_Archer / Ork_Shaman ProjectileClass; OrkLord ProjectileClass = earth stone (CastEarth FireAtAngle)
  and SpawnFireball Class <- new FireballClass; Shaman / Lord FireWaterFan SpawnActor Class <- new WaterOrbClass.
"""
import json
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
ENG = '/Script/Engine.'
P = Path(u.Paths.project_dir()).resolve()
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
ART = '/Game/Game/Art/Characters/Enemies/'
BASE_ROT = u.Rotator(pitch=0.0, yaw=90.0, roll=-90.0)
PX = 3.125   # cm per art pixel at pixels_per_unreal_unit 0.32
FIT = json.loads((P / 'Saved/EnemyAnimRun/projectile_bbox.json').read_text(encoding='utf-8'))
out = []


def need(ok, label):
    if not ok:
        raise RuntimeError('[ProjVis] ' + label)


def title(n):
    try:
        return str(n.get_node_title()).splitlines()[0]
    except Exception:
        return ''


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    need(p.is_valid(), f'pin {title(node)}.{name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def link(a, an, b, bn):
    need(pin(a, an, True).try_create_connection(pin(b, bn)), f'{title(a)}.{an} -> {title(b)}.{bn}')


def at(n, x, y):
    n.set_node_pos(u.IntPoint(int(x), int(y)))
    return n


def errors_of(bp):
    r = []
    for g in B.list_graphs(bp):
        r += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
    return r


def radius(name, scale):
    return round(FIT[name]['enclose_px'] * PX * scale + 1.0, 1)


def add_var(bp, ed, name, ptype, cat):
    if name not in [str(v) for v in B.list_member_variable_names(bp)]:
        need(ed.add_member_variable(name, ptype, ''), 'var ' + name)
    B.set_blueprint_variable_category(bp, name, cat)
    B.set_blueprint_variable_instance_editable(bp, name, True)


def subobjects(bp):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    SD = u.SubobjectDataBlueprintFunctionLibrary
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m[o.get_name().replace('_GEN_VARIABLE', '')] = (h, o)
    return sub, SD, m


def add_comp(bp, parent, name, cls):
    sub, SD, m = subobjects(bp)
    if name not in m:
        need(parent in m, f'{bp.get_name()} parent {parent}: {sorted(m)}')
        h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=m[parent][0], new_class=cls, blueprint_context=bp))
        need(not str(fail), f'add {name}: {fail}')
        sub.rename_subobject(h, u.Text(name))
        sub, SD, m = subobjects(bp)
    c = m[name][1]
    try:
        c.set_collision_profile_name('NoCollision')
    except Exception:
        pass
    return c


def last_exec(ucs):
    """Last node of the construction-script exec chain (start at the entry, follow 'then')."""
    n = [x for x in ucs.list_all_nodes() if x.get_class().get_name() == 'K2Node_FunctionEntry'][0]
    while True:
        t = n.find_output_pin('then')
        nxt = t.list_connected_pins() if t.is_valid() else []
        if not nxt:
            return n
        n = nxt[0].get_owning_node()


def ucs_append_radius(bp):
    """Construction Script end: Collision.SetSphereRadius(HitRadius) (skipped if already there)."""
    ucs = G.get_graph_editor_by_name(bp, 'UserConstructionScript')
    need(ucs, 'UCS ' + bp.get_name())
    if any(title(n).startswith('Set Sphere Radius') for n in ucs.list_all_nodes()):
        return ucs
    tail = last_exec(ucs)
    p = tail.get_node_pos()
    n = at(ucs.add_call_function_node(ENG + 'SphereComponent.SetSphereRadius'), p.x + 420, p.y)
    link(at(ucs.add_get_member_variable_node('Collision'), p.x + 200, p.y + 160), 'Collision', n, 'self')
    link(at(ucs.add_get_member_variable_node('HitRadius'), p.x + 200, p.y + 240), 'HitRadius', n, 'InSphereRadius')
    link(tail, 'then', n, 'execute')
    return ucs


def save(bp, defaults=None):
    B.compile_blueprint(bp)
    need(not errors_of(bp), bp.get_name() + ' errors: ' + str(errors_of(bp)))
    if defaults:
        cdo = u.get_default_object(B.generated_class(bp))
        for k, v in defaults.items():
            cdo.set_editor_property(k, v)
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ---------------------------------------------------------------- backup
bk = P / ('Saved/ProjectileVisualBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Ch1/BP_GoblinArrow', 'Ch2/BP_WaterBounceBall', 'Ch2/BP_Ork_Archer', 'Ch3/BP_Golem_Archer', 'Ch2/BP_Ork_Shaman',
            'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
shutil.copy2(P / 'Content/Game/Art/Characters/Enemies/Ch1/GoblinArcher/Projectiles/SPR_GoblinArrow.uasset', bk)

# ---------------------------------------------------------------- 1) sprite pivot = centre of the visible pixels
ART_DIR = {'GoblinArrow': 'Ch1/GoblinArcher', 'OrcArrow': 'Ch2/OrcArcher', 'GolemBolt': 'Ch3/GolemArcher',
           'ShamanFireball': 'Ch2/OrcShaman', 'ShamanWaterOrb': 'Ch2/OrcShaman', 'LordFireball': 'Ch2/OrcLord',
           'LordWaterOrb': 'Ch2/OrcLord', 'LordEarth': 'Ch2/OrcLord'}
for name, d in ART_DIR.items():
    cx, cy = FIT[name]['center']
    names = [f'SPR_{name}_{i:02}' for i in range(FIT[name]['frames'])] if FIT[name]['frames'] > 1 else [f'SPR_{name}']
    for s in names:
        spr = u.load_asset(f'{ART}{d}/Projectiles/{s}')
        need(spr, s)
        spr.set_editor_property('pivot_mode', u.SpritePivotMode.CUSTOM)
        spr.set_editor_property('custom_pivot_point', u.Vector2D(cx, cy))
        need(A.save_loaded_asset(spr, False), 'save ' + s)
    out.append(f'{name} pivot ({cx},{cy})')

FLT = B.get_basic_type_by_name('real')
FB_T = B.get_object_reference_type(u.PaperFlipbook)

# ---------------------------------------------------------------- 2) BP_GoblinArrow HitRadius (template for the copies)
arrow = u.load_asset(BPS + 'Ch1/BP_GoblinArrow')
ev = G.get_graph_editor(B.find_event_graph(arrow))
add_var(arrow, ev, 'HitRadius', FLT, 'Arrow')
B.compile_blueprint(arrow)
ucs_append_radius(arrow)
r = radius('GoblinArrow', 1.2)   # user-set ArrowSprite scale 1.2
save(arrow, {'HitRadius': r})
out.append(f'BP_GoblinArrow r={r}')

# ---------------------------------------------------------------- 3) directional copies
DIRS = [  # BP path, art name, flipbook?
    ('Ch2/BP_OrcArrow', 'OrcArrow', False),
    ('Ch3/BP_GolemBolt', 'GolemBolt', False),
    ('Ch2/BP_ShamanFireball', 'ShamanFireball', True),
    ('Ch2/BP_LordFireball', 'LordFireball', True),
    ('Ch2/BP_LordEarthStone', 'LordEarth', True),
]
made = {}
for rel, name, anim in DIRS:
    path = BPS + rel
    if not A.does_asset_exist(path):
        need(A.duplicate_asset(BPS + 'Ch1/BP_GoblinArrow', path), 'duplicate ' + rel)
    bp = u.load_asset(path)
    _, _, m = subobjects(bp)
    spr_c = m['ArrowSprite'][1]
    spr_c.set_editor_property('relative_scale3d', u.Vector(1, 1, 1))
    if anim:
        spr_c.set_editor_property('source_sprite', None)
        fb = add_comp(bp, 'ArrowSprite', 'FlipbookVis', u.PaperFlipbookComponent)
        fb.set_editor_property('source_flipbook', u.load_asset(f'{ART}{ART_DIR[name]}/Projectiles/FB_{name}'))
        fb.set_editor_property('relative_location', u.Vector(0, 0, 0))
        fb.set_editor_property('relative_rotation', u.Rotator(0, 0, 0))
        fb.set_editor_property('relative_scale3d', u.Vector(1, 1, 1))
    else:
        spr_c.set_editor_property('source_sprite', u.load_asset(f'{ART}{ART_DIR[name]}/Projectiles/SPR_{name}'))
    r = radius(name, 1.0)
    save(bp, {'HitRadius': r})
    made[rel] = B.generated_class(bp)
    out.append(f'{rel} r={r}')

# ---------------------------------------------------------------- 4) water orbs
water = u.load_asset(BPS + 'Ch2/BP_WaterBounceBall')
wev = G.get_graph_editor(B.find_event_graph(water))
add_var(water, wev, 'HitRadius', FLT, 'Water')
add_var(water, wev, 'OrbFlipbook', FB_T, 'Water')
fbc = add_comp(water, 'Collision', 'FlipbookVis', u.PaperFlipbookComponent)
fbc.set_editor_property('relative_rotation', BASE_ROT)
fbc.set_editor_property('relative_scale3d', u.Vector(1, 1, 1))
B.compile_blueprint(water)
ucs = G.get_graph_editor_by_name(water, 'UserConstructionScript')
if not any(title(n).startswith('Set Flipbook') for n in ucs.list_all_nodes()):
    tail = last_exec(ucs)
    p = tail.get_node_pos()
    vis = at(ucs.add_call_function_node(ENG + 'SceneComponent.SetVisibility'), p.x + 400, p.y)
    link(at(ucs.add_get_member_variable_node('Visual'), p.x + 180, p.y + 160), 'Visual', vis, 'self')
    pin(vis, 'bNewVisibility').set_pin_value('false')
    link(tail, 'then', vis, 'execute')
    setfb = at(ucs.add_call_function_node('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook'), p.x + 800, p.y)
    link(at(ucs.add_get_member_variable_node('FlipbookVis'), p.x + 580, p.y + 160), 'FlipbookVis', setfb, 'self')
    link(at(ucs.add_get_member_variable_node('OrbFlipbook'), p.x + 580, p.y + 240), 'OrbFlipbook', setfb, 'NewFlipbook')
    link(vis, 'then', setfb, 'execute')
ucs_append_radius(water)
save(water, {'HitRadius': radius('ShamanWaterOrb', 1.0),
             'OrbFlipbook': u.load_asset(f'{ART}Ch2/OrcShaman/Projectiles/FB_ShamanWaterOrb')})
water_cls = B.generated_class(water)
for rel, name, d in (('Ch2/BP_ShamanWaterOrb', 'ShamanWaterOrb', 'Ch2/OrcShaman'), ('Ch2/BP_LordWaterOrb', 'LordWaterOrb', 'Ch2/OrcLord')):
    path = BPS + rel
    if A.does_asset_exist(path):
        bp = u.load_asset(path)
    else:
        f = u.BlueprintFactory()
        f.set_editor_property('parent_class', water_cls)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(rel.split('/')[1], BPS.rstrip('/') + '/' + rel.split('/')[0], u.Blueprint, f)
    need(bp, rel)
    r = radius(name, 1.0)
    save(bp, {'HitRadius': r, 'OrbFlipbook': u.load_asset(f'{ART}{d}/Projectiles/FB_{name}')})
    made[rel] = B.generated_class(bp)
    out.append(f'{rel} r={r}')


# ---------------------------------------------------------------- 5) wiring
def class_var_into(bp, graph_name, var, var_cls, match, old_getter=None):
    """var (class of var_cls) -> Class pin of the SpawnActor in graph_name whose title contains match."""
    ed = G.get_graph_editor_by_name(bp, graph_name)
    need(ed, graph_name)
    add_var(bp, G.get_graph_editor(B.find_event_graph(bp)), var, B.get_class_reference_type(var_cls), 'Projectile')
    B.compile_blueprint(bp)
    ed = G.get_graph_editor_by_name(bp, graph_name)
    sp = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass' and match in title(n)]
    need(len(sp) == 1, f'{graph_name} spawn {match}: {[title(n) for n in ed.list_all_nodes() if "Spawn" in title(n)]}')
    sp = sp[0]
    cp = pin(sp, 'Class')
    if any(title(x.get_owning_node()) == 'Get ' + var for x in cp.list_connected_pins()):
        return
    before = {str(p.get_pin_name()): sorted(x.get_owning_node().get_name() + '.' + str(x.get_pin_name()) for x in p.list_connected_pins())
              for p in sp.list_all_pins() if str(p.get_pin_name()) != 'Class'}
    olds = [x.get_owning_node() for x in cp.list_connected_pins()]
    pos = sp.get_node_pos()
    g = at(ed.add_get_member_variable_node(var), pos.x - 260, pos.y - 80)
    cp.break_all_pin_links() if hasattr(cp, 'break_all_pin_links') else None
    link(g, var, sp, 'Class')
    after = {str(p.get_pin_name()): sorted(x.get_owning_node().get_name() + '.' + str(x.get_pin_name()) for x in p.list_connected_pins())
             for p in sp.list_all_pins() if str(p.get_pin_name()) != 'Class'}
    lost = {k: v for k, v in before.items() if v and after.get(k) != v}
    need(not lost, f'{graph_name} links lost: {lost}')
    dead = [n for n in olds if title(n) == old_getter and not any(p.list_connected_pins() for p in n.list_all_pins())]
    if dead:
        ed.remove_nodes(dead)


for rel, cls_key in (('Ch2/BP_Ork_Archer', 'Ch2/BP_OrcArrow'), ('Ch3/BP_Golem_Archer', 'Ch3/BP_GolemBolt')):
    bp = u.load_asset(BPS + rel)
    save(bp, {'ProjectileClass': made[cls_key]})
    out.append(f'{rel}.ProjectileClass={cls_key}')

proj_cls = B.generated_class(u.load_asset(BPS + 'Base/BP_EnemyProjectile'))
shaman = u.load_asset(BPS + 'Ch2/BP_Ork_Shaman')
class_var_into(shaman, 'FireWaterFan', 'WaterOrbClass', water_cls, 'Water Bounce')
save(shaman, {'ProjectileClass': made['Ch2/BP_ShamanFireball'], 'WaterOrbClass': made['Ch2/BP_ShamanWaterOrb']})
out.append('Shaman fire=BP_ShamanFireball water=BP_ShamanWaterOrb')

lord = u.load_asset(BPS + 'Ch2/BP_Boss_OrkLord')
class_var_into(lord, 'FireWaterFan', 'WaterOrbClass', water_cls, 'Water Bounce')
class_var_into(lord, 'SpawnFireball', 'FireballClass', proj_cls, 'SpawnActor', old_getter='Get ProjectileClass')
save(lord, {'ProjectileClass': made['Ch2/BP_LordEarthStone'], 'FireballClass': made['Ch2/BP_LordFireball'],
            'WaterOrbClass': made['Ch2/BP_LordWaterOrb']})
out.append('Lord fire=BP_LordFireball earth=BP_LordEarthStone water=BP_LordWaterOrb')
u.log_warning('[ProjVis] ' + ' | '.join(out) + ' | backup ' + str(bk))
