"""Unreal Editor Python (editor closed): connect the orc shaman / orc lord / totem / golem archer FX art (2026-11-18, user
'다른 이미지도 다 적용하고 전용 전조가 있으면 전조 이미지를 기존 전조 대신 사용' -> chosen: floor range telegraphs stay, the
Charge drawings play on the caster during the windup; the lord lightning floor circle is replaced by its own target-circle art).
Uses Base/BP_EnemyLoopFX + BP_EnemyBase.SpawnBodyFX / SpawnGroundFX (setup_enemy_loop_fx.py).

Orc shaman: new ShamanChargeFX(Attack) after SkillAnimByAttack in OnAttackWindupStart = element Charge at the staff tip
  (Start once -> Ready loop for the scaled windup). Lightning release: flat lightning fan (422 cm, turned to AttackDirection).
  Fireball / water orb: impact clip when the projectile ends. Tornado: BP_Tornado look (defaults = shaman).
Orc lord: Prep Fire/Water/Wind/Lightning/Earth start = element Charge over the head + element Aura behind the body (TeleTime).
  PrepLightning: BP_BossTelegraph circle -> LordLightningWarning (radius LightningRadius). CastLightning per point: strike + contact.
  PrepCurse: curse aura + curse rune under the lord. CastCurse: zone decal hidden, curse Start/Loop/End (radius CurseRadius).
  CastWind: BP_Tornado.SetVisual(lord art, x1.22 so the 205 cm drawing covers the 250 cm damage radius; pull art 700 cm).
  CastTotem: summon rune under the lord; SpawnTotemSlot: summon column at each totem. Projectiles: impact clips.
BP_OrkTotem: sprite turned into the enemy sprite plane, Inactive 0.5 s -> Active loop by TotemKind (0 red / 1 blue / 2 purple),
  death -> Destroyed clip. BP_GolemBolt: crossbow flash on its first tick.
BP_Tornado: ApplyVisual / SetVisual (body Start/Loop/End + pull loop, attached), zone decal hidden.
BP_GroundZone: new HideDecal function only.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SkillFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
SC = '/Script/Engine.SceneComponent.'
ACT = '/Script/Engine.Actor.'
PX = 3.125
REL = ['Base/BP_EnemyBase', 'Base/BP_Tornado', 'Base/BP_GroundZone', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord', 'Ch2/BP_OrkTotem',
       'Ch2/BP_ShamanFireball', 'Ch2/BP_LordFireball', 'Ch2/BP_LordEarthStone', 'Ch2/BP_WaterBounceBall', 'Ch2/BP_ShamanWaterOrb',
       'Ch2/BP_LordWaterOrb', 'Ch3/BP_GolemBolt']
bk = P / ('Saved/SkillFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
FX_CLS = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
REAL, BOOL = bb.T('real'), bb.T('bool')
FB_T = B.get_object_reference_type(u.PaperFlipbook)
ACTOR_T = B.get_object_reference_type(u.Actor)
out = []


def fb(path):
    a = u.load_asset(ART + path)
    need(a, 'flipbook ' + path)
    return a


SH = 'Ch2/OrcShaman/FX/FB_'
LO = 'Ch2/OrcLord/FX/FB_'
TO = 'Ch2/OrcLord/Totems/FB_Totem'


def norm(n):
    return bb.title(n).split('  ')[0].replace(' ', '').lower()


def find(ed, name, cls=None):
    k = name.replace(' ', '').lower()
    return [n for n in ed.list_all_nodes() if norm(n).startswith(k) and (cls is None or n.get_class().get_name() == cls)]


def one(ed, name, cls=None):
    m = find(ed, name, cls)
    need(len(m) == 1, f'{name}: {len(m)} in {ed}')
    return m[0]


def exec_targets(node, pin='then'):
    return [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(node, pin, True).list_connected_pins()]


def splice(node, first, last, pin='then', last_pin='then'):
    """node.pin -> first ... last.last_pin -> whatever node.pin went to before."""
    old = exec_targets(node, pin)
    link(node, pin, first, 'execute')
    for tn, tp in old:
        link(last, last_pin, tn, tp)


def src_of(node, pin):
    c = bb.pin(node, pin).list_connected_pins()
    need(c, f'{bb.title(node)}.{pin} not linked')
    return c[0].get_owning_node(), str(c[0].get_pin_name())


def body_fx(g, start, loop, life_src, ox, oy, depth, scale=1.0):
    lits = dict(Scale=scale, OffsetX=ox, OffsetY=oy, Depth=depth)
    if start is not None:
        lits['StartFB'] = start
    if loop is not None:
        lits['LoopFB'] = loop
    n = g.call(BASE + '.SpawnBodyFX', **lits)
    if isinstance(life_src, tuple):
        link(life_src[0], life_src[1], n, 'Life')
    else:
        lit(n, 'Life', life_src)
    return n


def ground_fx(g, loc_src, start=None, loop=None, end=None, life=0.0, scale=1.0, stretch=1.0, dir_src=None, owner=None):
    n = g.call(BASE + '.SpawnGroundFX', StretchY=stretch)
    if owner is not None:
        link(owner[0], owner[1], n, 'self')
    for k, v in (('StartFB', start), ('LoopFB', loop), ('EndFB', end)):
        if v is not None:
            lit(n, k, v)
    for k, v in (('Life', life), ('Scale', scale)):
        if isinstance(v, tuple):
            link(v[0], v[1], n, k)
        else:
            lit(n, k, v)
    link(loc_src[0], loc_src[1], n, 'Location')
    if dir_src:
        link(dir_src[0], dir_src[1], n, 'Direction')
    return n


def div(g, src, by):
    d = g.pure(KML + 'Divide_DoubleDouble', B=by)
    link(src[0], src[1], d, 'A')
    return d, 'ReturnValue'


def self_loc(g):
    n = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', n, 'self')
    return n, 'ReturnValue'


def finish(bp):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def spawn_fx_here(g, prev, prev_pin, start_src, loc_src, dir_src=None):
    sp = g.spawn(FX_CLS)
    link(prev, prev_pin, sp, 'execute')
    mt = g.pure(KML + 'MakeTransform')
    link(loc_src[0], loc_src[1], mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    if isinstance(start_src, tuple):
        link(start_src[0], start_src[1], sp, 'StartFB')
    else:
        lit(sp, 'StartFB', start_src)
    lit(sp, 'Life', 0.0)
    lit(sp, 'FXScale', 1.0)
    lit(sp, 'StretchY', 1.0)
    if dir_src:
        link(dir_src[0], dir_src[1], sp, 'Direction')
    return sp


# ================================================================ BP_GroundZone.HideDecal
gz = bb.load(BPS + 'Base/BP_GroundZone')
ed = bb.new_function(gz, 'HideDecal')
B.compile_blueprint(gz)
ed = bb.graph(gz, 'HideDecal')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sv = g.call(SC + 'SetVisibility', bNewVisibility=False)
chain(e, sv)
g.getv('ZoneDecal', sv, 'self')
finish(gz)
GZ = bb.cls_path(gz)

# ================================================================ BP_Tornado look
tor = bb.load(BPS + 'Base/BP_Tornado')
tev = G.get_graph_editor(B.find_event_graph(tor))
for n, t, d in (('VisStart', FB_T, fb(SH + 'WindStart')), ('VisLoop', FB_T, fb(SH + 'WindLoop')), ('VisEnd', FB_T, fb(SH + 'WindEnd')),
                ('VisPull', FB_T, fb(SH + 'WindPull')), ('VisScale', REAL, 1.0), ('PullScale', REAL, 1.0), ('PullStretch', REAL, 2.0),
                ('VisActor', ACTOR_T, None), ('PullActor', ACTOR_T, None)):
    bb.add_var(tor, tev, n, t, '' if isinstance(d, u.Object) or d is None else d, 'TornadoLook', editable=not n.endswith('Actor'))
ed = bb.new_function(tor, 'ApplyVisual')
ed = bb.new_function(tor, 'SetVisual', (('Start', FB_T), ('Loop', FB_T), ('End', FB_T), ('Pull', FB_T), ('Scale', REAL),
                                         ('NewPullScale', REAL), ('NewPullStretch', REAL)))
B.compile_blueprint(tor)
TOR = bb.cls_path(tor)
# ApplyVisual
ed = bb.graph(tor, 'ApplyVisual')
g = GB(ed, 0, 0)
pending = [(g._place(bb.entry_of(ed), True), 'then')]
for var in ('VisActor', 'PullActor'):
    iv = g.macro('IsValid')
    for pn, pp in pending:
        link(pn, pp, iv, 'exec')
    g.getv(var, iv, 'InputObject')
    de = g.call(ACT + 'K2_DestroyActor')
    link(iv, 'Is Valid', de, 'execute')
    g.getv(var, de, 'self')
    pending = [(de, 'then'), (iv, 'Is Not Valid')]
hd = g.call(GZ + '.HideDecal')
for pn, pp in pending:
    link(pn, pp, hd, 'execute')
prev = hd
for var, z, parts in (('VisActor', 60.0, (('StartFB', 'VisStart'), ('LoopFB', 'VisLoop'), ('EndFB', 'VisEnd'))),
                      ('PullActor', 30.0, (('LoopFB', 'VisPull'),))):
    sp = g.spawn(FX_CLS)
    chain(prev, sp)
    lz = g.pure(KML + 'Add_VectorVector', B=f'0,0,{z}')
    link(self_loc(g)[0], 'ReturnValue', lz, 'A')
    mt = g.pure(KML + 'MakeTransform')
    link(lz, 'ReturnValue', mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    for pn, vn in parts:
        g.getv(vn, sp, pn)
    if var == 'VisActor':
        lf = g.pure(KML + 'Subtract_DoubleDouble', B=0.3)
        g.getv('Lifetime', lf, 'A')
        link(lf, 'ReturnValue', sp, 'Life')
        g.getv('VisScale', sp, 'FXScale')
        lit(sp, 'StretchY', 1.0)
    else:
        g.getv('Lifetime', sp, 'Life')
        g.getv('PullScale', sp, 'FXScale')
        g.getv('PullStretch', sp, 'StretchY')
    st = g.set(var)
    chain(sp, st)
    link(sp, 'ReturnValue', st, var)
    att = g.call(ACT + 'K2_AttachToActor')
    chain(st, att)
    link(sp, 'ReturnValue', att, 'self')
    link(g.self_(), 'self', att, 'ParentActor')
    for rule in ('LocationRule', 'RotationRule', 'ScaleRule'):
        lit(att, rule, 'KeepWorld')
    prev = att
# SetVisual
ed = bb.graph(tor, 'SetVisual')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
prev = e
for src, var in (('Start', 'VisStart'), ('Loop', 'VisLoop'), ('End', 'VisEnd'), ('Pull', 'VisPull'), ('Scale', 'VisScale'),
                 ('NewPullScale', 'PullScale'), ('NewPullStretch', 'PullStretch')):
    s = g.set(var)
    chain(prev, s)
    link(e, src, s, var)
    prev = s
av = g.call(TOR + '.ApplyVisual')
chain(prev, av)
# BeginPlay: after Parent: BeginPlay
tev = G.get_graph_editor(B.find_event_graph(tor))
pbp = [n for n in tev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'beginplay' in norm(n)]
need(len(pbp) == 1, 'tornado Parent BeginPlay')
g = GB(tev, 0, -600)
# lord tornadoes are spawned with DamageName OrkLord_Wind (SpawnTornado returns a BP_GroundZone ref, no headless Cast To)
nm = g.pure('/Script/Engine.KismetStringLibrary.Conv_NameToString')
g.getv('DamageName', nm, 'InName')
has = g.pure('/Script/Engine.KismetStringLibrary.Contains', SubString='Lord', bUseCase=False, bSearchFromEnd=False)
link(nm, 'ReturnValue', has, 'SearchIn')
bl = g.branch()
link(has, 'ReturnValue', bl, 'Condition')
svl = g.call(TOR + '.SetVisual', Start=fb(LO + 'LordWindStart'), Loop=fb(LO + 'LordWindLoop'), End=fb(LO + 'LordWindEnd'),
             Pull=fb(LO + 'LordWindPullWorld'), Scale=1.22, NewPullScale=round(700 / (152 * PX), 4), NewPullStretch=1.0)
link(bl, 'then', svl, 'execute')
av = g.call(TOR + '.ApplyVisual')
link(bl, 'else', av, 'execute')
old = exec_targets(pbp[0])
link(pbp[0], 'then', bl, 'execute')
for tn, tp in old:
    link(svl, 'then', tn, tp)
    link(av, 'then', tn, tp)
finish(tor)
for k, v in (('VisStart', fb(SH + 'WindStart')), ('VisLoop', fb(SH + 'WindLoop')), ('VisEnd', fb(SH + 'WindEnd')), ('VisPull', fb(SH + 'WindPull'))):
    u.get_default_object(B.generated_class(tor)).set_editor_property(k, v)
need(A.save_loaded_asset(tor, False), 'save tornado defaults')
out.append('tornado')

# ================================================================ projectiles: impact clip when they end
IMPACT = {'Ch2/BP_ShamanFireball': SH + 'FireImpact', 'Ch2/BP_LordFireball': LO + 'LordFireImpact',
          'Ch2/BP_LordEarthStone': LO + 'LordEarthImpact', 'Ch2/BP_WaterBounceBall': SH + 'WaterContact'}
for rel, art in IMPACT.items():
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    bb.add_var(bp, ev, 'ImpactFB', FB_T, '', 'FX', editable=True)
    epn = B.add_event_override(bp, 'ReceiveEndPlay', u.IntPoint(0, 3000))
    need(epn, 'EndPlay ' + rel)
    B.compile_blueprint(bp)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    epn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'endplay' in norm(n)][0]
    g = GB(ev, 0, 3000)
    g._place(epn, True)
    iv = g.pure(KSL + 'IsValid')
    g.getv('ImpactFB', iv, 'Object')
    br = g.branch()
    chain(epn, br)
    link(iv, 'ReturnValue', br, 'Condition')
    gi = g.get('ImpactFB')
    spawn_fx_here(g, br, 'then', (gi, 'ImpactFB'), self_loc(g))
    finish(bp)
    u.get_default_object(B.generated_class(bp)).set_editor_property('ImpactFB', fb(art))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
for rel, art in (('Ch2/BP_ShamanWaterOrb', SH + 'WaterContact'), ('Ch2/BP_LordWaterOrb', LO + 'LordWaterContact')):
    bp = bb.load(BPS + rel)
    B.compile_blueprint(bp)
    u.get_default_object(B.generated_class(bp)).set_editor_property('ImpactFB', fb(art))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
out.append('impacts')

# ================================================================ golem bolt crossbow flash (first tick)
bolt = bb.load(BPS + 'Ch3/BP_GolemBolt')
ev = G.get_graph_editor(B.find_event_graph(bolt))
bb.add_var(bolt, ev, 'bFlashDone', BOOL, 'false', 'FX', editable=False)
B.compile_blueprint(bolt)
ev = G.get_graph_editor(B.find_event_graph(bolt))
tick = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'tick' in norm(n)]
need(len(tick) == 1, 'bolt tick')
tick = tick[0]
old = exec_targets(tick)
g = GB(ev, 0, -900)
bf = g.branch()
link(tick, 'then', bf, 'execute')
g.getv('bFlashDone', bf, 'Condition')
sd = g.set('bFlashDone')
lit(sd, 'bFlashDone', True)
link(bf, 'else', sd, 'execute')
vel = g.pure(ACT + 'GetVelocity')
link(g.self_(), 'self', vel, 'self')
sp = spawn_fx_here(g, sd, 'then', fb('Ch3/GolemArcher/FX/FB_CrossbowFlash'), self_loc(g), (vel, 'ReturnValue'))
for tn, tp in old:
    link(bf, 'then', tn, tp)
    link(sp, 'then', tn, tp)
finish(bolt)
out.append('bolt flash')

# ================================================================ orc shaman
sham = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
bb.new_function(sham, 'ShamanChargeFX', (('Attack', ATTACK_T),))
B.compile_blueprint(sham)
SHAM = bb.cls_path(sham)
ed = bb.graph(sham, 'ShamanChargeFX')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
life = bb.windup_time(g, e, 'Attack', BASE)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
aid = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
# staff tip (Cast R hold frames, pixel 12.5,3 of 48x64 / pivot 24,62): x -11.5 px, y +59 px; ball-shaped charges sit 6 px higher
prev, prev_pin = e, 'then'
for el, oy in (('Fire', 59), ('Water', 65), ('Wind', 65), ('Lightning', 65)):
    eq = g.pure(KML + 'EqualEqual_NameName', B=el)
    link(brk, aid, eq, 'A')
    br = g.branch()
    link(prev, prev_pin, br, 'execute')
    link(eq, 'ReturnValue', br, 'Condition')
    n = body_fx(g, fb(SH + el + 'ChargeStart'), fb(SH + el + 'ChargeReady'), (life, 'Result'), -11.5 * PX, oy * PX, 1.0)
    link(br, 'then', n, 'execute')
    prev, prev_pin = br, 'else'
ed = bb.graph(sham, 'OnAttackWindupStart')
sa = one(ed, 'SkillAnimByAttack', 'K2Node_CallFunction')
g = GB(ed, sa.get_node_pos().x, sa.get_node_pos().y - 500)
cf = g.call(SHAM + '.ShamanChargeFX')
link(src_of(sa, 'Attack')[0], src_of(sa, 'Attack')[1], cf, 'Attack')
splice(sa, cf, cf)
# lightning release: flat fan toward AttackDirection
ed = bb.graph(sham, 'OnAttackRelease')
mh = one(ed, 'SpawnMeleeHitbox', 'K2Node_CallFunction')
g = GB(ed, mh.get_node_pos().x, mh.get_node_pos().y + 400)
ad = g.get('AttackDirection')
lf = ground_fx(g, self_loc(g), start=fb(SH + 'LightningWorld'), dir_src=(ad, 'AttackDirection'))
splice(mh, lf, lf)
finish(sham)
out.append('shaman')

# ================================================================ orc lord
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
# charge: pivot over the head (Idle top y 14 of pivot 126 -> 112 px) + 4 px; ball-shaped (pivot mid) 18 px higher
CH_Y = {'Fire': 116, 'Water': 116, 'Earth': 116, 'Wind': 134, 'Lightning': 134}
for el in ('Fire', 'Water', 'Wind', 'Lightning', 'Earth'):
    ed = bb.graph(lord, 'Prep' + el)
    e = bb.entry_of(ed)
    tt = [p for p in bb.output_pins(e) if p not in ('then',) and 'tele' in p.lower()]
    need(tt, f'Prep{el} TeleTime: {bb.output_pins(e)}')
    g = GB(ed, 0, -700)
    c1 = body_fx(g, fb(LO + f'Lord{el}ChargeStart'), fb(LO + f'Lord{el}ChargeReady'), (e, tt[0]), 0.0, CH_Y[el] * PX, 1.0)
    c2 = body_fx(g, None, fb(LO + f'Lord{el}Aura'), (e, tt[0]), 0.0, 0.0, -1.0)
    chain(c1, c2)
    splice(e, c1, c2)
# PrepLightning: boss circle -> warning art
ed = bb.graph(lord, 'PrepLightning')
st = one(ed, 'ShowBossTele', 'K2Node_CallFunction')
g = GB(ed, st.get_node_pos().x, st.get_node_pos().y + 400)
prev = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(st, 'execute').list_connected_pins()]
after = exec_targets(st)
wn = ground_fx(g, src_of(st, 'Location'), loop=fb(LO + 'LordLightningWarningWorld'), life=src_of(st, 'Duration'),
               scale=div(g, src_of(st, 'Radius'), 44 * PX))
for pn, pp in prev:
    link(pn, pp, wn, 'execute')
for tn, tp in after:
    link(wn, 'then', tn, tp)
ed.remove_nodes([st])
# CastLightning: strike + ground contact at every point
ed = bb.graph(lord, 'CastLightning')
dc = one(ed, 'DamageCircleAt', 'K2Node_CallFunction')
g = GB(ed, dc.get_node_pos().x, dc.get_node_pos().y + 450)
loc = src_of(dc, 'Location')
s1 = ground_fx(g, loc, start=fb(LO + 'LordLightningStrike'))
gr = g.get('LightningRadius')
s2 = ground_fx(g, loc, start=fb(LO + 'LordLightningContactWorld'), scale=div(g, (gr, 'LightningRadius'), 44 * PX))
chain(s1, s2)
splice(dc, s1, s2)
# PrepCurse: aura + rune under the lord
ed = bb.graph(lord, 'PrepCurse')
e = bb.entry_of(ed)
tt = [p for p in bb.output_pins(e) if 'tele' in p.lower()][0]
g = GB(ed, 0, -700)
c1 = body_fx(g, None, fb(LO + 'LordCurseAura'), (e, tt), 0.0, 0.0, -1.0)
c2 = ground_fx(g, self_loc(g), loop=fb(LO + 'LordCurseCastRuneWorld'), life=(e, tt))
chain(c1, c2)
splice(e, c1, c2)
# CastCurse: hide the decal, curse art (radius CurseRadius, end clip 0.32 s inside the lifetime)
ed = bb.graph(lord, 'CastCurse')
sz = one(ed, 'SpawnGroundZone', 'K2Node_CallFunction')
g = GB(ed, sz.get_node_pos().x, sz.get_node_pos().y + 450)
zo = [p for p in bb.output_pins(sz) if p != 'then']
need(len(zo) == 1, 'SpawnGroundZone out ' + str(zo))
hd = g.call(GZ + '.HideDecal')
link(sz, zo[0], hd, 'self')
cl = g.pure(KML + 'Subtract_DoubleDouble', B=0.32)
g.getv('CurseLifetime', cl, 'A')
cr = g.get('CurseRadius')
cz = ground_fx(g, src_of(sz, 'Location'), start=fb(LO + 'LordCurseStartWorld'), loop=fb(LO + 'LordCurseLoopWorld'),
               end=fb(LO + 'LordCurseEndWorld'), life=(cl, 'ReturnValue'), scale=div(g, (cr, 'CurseRadius'), 52 * PX))
chain(hd, cz)
splice(sz, hd, cz)
# CastWind: nothing here - BP_Tornado picks the lord look from DamageName OrkLord_Wind
# CastTotem: rune; SpawnTotemSlot: column at the totem
ed = bb.graph(lord, 'CastTotem')
e = bb.entry_of(ed)
g = GB(ed, 0, -700)
rn = ground_fx(g, self_loc(g), loop=fb(LO + 'LordSummonCastRuneWorld'), life=0.72)
splice(e, rn, rn)
ed = bb.graph(lord, 'SpawnTotemSlot')
sp = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sp) == 1, 'totem spawn')
sp = sp[0]
g = GB(ed, sp.get_node_pos().x, sp.get_node_pos().y + 500)
tl = g.pure(ACT + 'K2_GetActorLocation')
link(sp, 'ReturnValue', tl, 'self')
col = ground_fx(g, (tl, 'ReturnValue'), start=fb(LO + 'LordTotemSummonColumn'))
splice(sp, col, col)
finish(lord)
out.append('lord')

# ================================================================ totem look
totem = bb.load(BPS + 'Ch2/BP_OrkTotem')
tev = G.get_graph_editor(B.find_event_graph(totem))
tev.add_custom_event_node('Evt_TotemLook')
B.compile_blueprint(totem)
TOT = bb.cls_path(totem)
tev = G.get_graph_editor(B.find_event_graph(totem))
look = [n for n in tev.list_all_nodes() if norm(n).startswith('evt_totemlook') and n.get_class().get_name() == 'K2Node_CustomEvent'][0]
g = GB(tev, 0, 4200)
g._place(look, True)
COLORS = ('Red', 'Blue', 'Purple')


def kind_switch(g, prev, prev_pin, build):
    """TotemKind 0/1/2 -> build(color, prev_node, prev_pin) for each."""
    for i, c in enumerate(COLORS):
        if i < 2:
            eq = g.pure(KML + 'EqualEqual_IntInt', B=i)
            g.getv('TotemKind', eq, 'A')
            br = g.branch()
            link(prev, prev_pin, br, 'execute')
            link(eq, 'ReturnValue', br, 'Condition')
            build(c, br, 'then')
            prev, prev_pin = br, 'else'
        else:
            build(c, prev, prev_pin)


def sprite_play(g, prev, prev_pin, flip, loop):
    sf = g.call(PFC + 'SetFlipbook', NewFlipbook=flip)
    link(prev, prev_pin, sf, 'execute')
    g.getv('Sprite', sf, 'self')
    sl = g.call(PFC + 'SetLooping', bNewLooping=loop)
    chain(sf, sl)
    g.getv('Sprite', sl, 'self')
    pf = g.call(PFC + 'PlayFromStart')
    chain(sl, pf)
    g.getv('Sprite', pf, 'self')
    return pf


def look_build(c, prev, prev_pin):
    a = sprite_play(g, prev, prev_pin, fb(f'{TO}{c}Inactive'), False)
    dl = g.call(KSL + 'Delay', Duration=0.5)
    chain(a, dl)
    sprite_play(g, dl, 'then', fb(f'{TO}{c}Active'), True)
    g.row(0, g.y + 500)


kind_switch(g, look, 'then', look_build)
bpn = [n for n in tev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'beginplay' in norm(n)][0]
g.row(0, -700)
cl = g.call(TOT + '.Evt_TotemLook')
splice(bpn, cl, cl)
dth = [n for n in tev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'death' in norm(n)]
need(len(dth) == 1, 'totem death event')
dth = dth[0]
old = exec_targets(dth)
g.row(0, 6500)


def death_build(c, prev, prev_pin):
    s = spawn_fx_here(g, prev, prev_pin, fb(f'{TO}{c}Destroyed'), self_loc(g))
    for tn, tp in old:
        link(s, 'then', tn, tp)
    g.row(0, g.y + 400)


kind_switch(g, dth, 'then', death_build)
finish(totem)
tcdo = u.get_default_object(B.generated_class(totem))
spr = tcdo.get_editor_property('Sprite')
spr.set_editor_property('relative_rotation', u.Rotator(pitch=0.0, yaw=90.0, roll=-90.0))
spr.set_editor_property('source_flipbook', fb(f'{TO}RedActive'))
need(A.save_loaded_asset(totem, False), 'save totem')
out.append('totem')
u.log_warning('[SkillFX] ' + ', '.join(out) + ' | backup ' + str(bk))
