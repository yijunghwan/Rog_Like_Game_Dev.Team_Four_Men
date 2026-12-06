"""Unreal Editor Python (headless), 2026-12-04 user '늑대 출혈이나 슬라임 중독 오크 불마법 화상처럼 상태이상은 데미지 계수를 따로
적용해서 적은 데미지를 틱에 받게' + answers '틱 데미지는 0.02로 통일하고 이거만(중독) 따로 공허뎀이나 방관으로',
'장판이랑 중독 마법으로 하되 중독만 방관으로'.
Before: bleed BleedCoef 0.02 / ork lord burn FireBurnCoef 0.02 / shaman burn FireballBurnCoef 0.04 (own coefficients already);
purple slime poison had none - BP_PoisonGauge ticked the pool's BaseDamage (0.05 x AttackPower = 5) every 0.5 s for 4 s, physical.
 - BP_Ork_Shaman FireballBurnCoef 0.04 -> 0.02.
 - BP_GroundZone: var PoisonDamage (real 0) + function SetPoisonDamage(Value); both ReportPlayerInPoison Damage <-
   PoisonDamage > 0 ? PoisonDamage : BaseDamage.
 - BP_purple_Slime: var PoisonCoef 0.02; SpawnGroundZone.then -> Zone.SetPoisonDamage(PoisonCoef x own AttackPower) -> HideDecal.
 - BP_PoisonGauge: PoisonAttribute Physical -> Magic, tick request bIgnoreDefense true (pool stays magic with defense).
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

bb.TAG[0] = '[StatusTick]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/StatusTickBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
RELS = ('Ch2/BP_Ork_Shaman', 'Base/BP_GroundZone', 'Ch3/BP_purple_Slime', 'Base/BP_PoisonGauge')
for r in RELS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
pins = lambda n: {str(x.get_pin_name()): x for x in n.list_all_pins()}
done = []


def save(bp, r):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), r + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + r)


# 1 shaman burn
bp = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
c = u.get_default_object(B.generated_class(bp))
done.append(f"Shaman FireballBurnCoef {c.get_editor_property('FireballBurnCoef')} -> 0.02")
c.set_editor_property('FireballBurnCoef', 0.02)
save(bp, 'shaman')

# 2 ground zone
gz = bb.load(BPS + 'Base/BP_GroundZone')
GZ = bb.cls_path(gz)
ev = G.get_graph_editor(B.find_event_graph(gz))
need('PoisonDamage' not in [str(v) for v in B.list_member_variable_names(gz)], 'already done')
bb.add_var(gz, ev, 'PoisonDamage', bb.T('real'), 0.0, 'Zone', editable=False)
B.compile_blueprint(gz)
fed = bb.new_function(gz, 'SetPoisonDamage', inputs=[('Value', bb.T('real'))])
fe = bb.entry_of(fed)
g = GB(fed, 300, 0)
s = g.set('PoisonDamage')
link(fe, 'Value', s, 'PoisonDamage')
chain(fe, s)
B.compile_blueprint(gz)
ev = G.get_graph_editor(B.find_event_graph(gz))
reps = [n for n in ev.list_all_nodes() if t(n) == 'ReportPlayerInPoison']
need(len(reps) == 2, 'report nodes ' + str(len(reps)))
for rp in reps:
    pd = pins(rp)['Damage']
    pd.break_pin_links()
    p = rp.get_node_pos()
    g = GB(ev, p.x, p.y + 200)
    gt = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
    g.getv('PoisonDamage', gt, 'A')
    sel = g.pure(KML + 'SelectFloat')
    g.getv('PoisonDamage', sel, 'A')
    g.getv('BaseDamage', sel, 'B')
    link(gt, 'ReturnValue', sel, 'bPickA')
    link(sel, 'ReturnValue', rp, 'Damage')
done.append('GroundZone PoisonDamage + SetPoisonDamage, ReportPlayerInPoison x2 <- PoisonDamage > 0 ? PoisonDamage : BaseDamage')
save(gz, 'groundzone')

# 3 purple slime
sl = bb.load(BPS + 'Ch3/BP_purple_Slime')
ev = G.get_graph_editor(B.find_event_graph(sl))
bb.add_var(sl, ev, 'PoisonCoef', bb.T('real'), 0.02, 'Attack', editable=True)
B.compile_blueprint(sl)
ev = G.get_graph_editor(B.find_event_graph(sl))
zs = [n for n in ev.list_all_nodes() if t(n) == 'SpawnGroundZone']
need(len(zs) == 1, 'slime zone ' + str(len(zs)))
z = zs[0]
outp = pins(z)['then']
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) == 'HideDecal', 'zone next ' + str([t(o) for o, _ in nxt]))
outp.break_pin_links()
p = z.get_node_pos()
g = GB(ev, p.x + 40, p.y - 500)
call = g.call(GZ + '.SetPoisonDamage')
link(z, 'Zone', call, 'self')
sc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent')
ap = g.pure('/Script/Action_RogueLike.ARStatsComponent.GetFinalStat', StatType='AttackPower')
link(sc, 'ReturnValue', ap, 'self')
m = g.pure(KML + 'Multiply_DoubleDouble')
g.getv('PoisonCoef', m, 'A')
link(ap, 'ReturnValue', m, 'B')
link(m, 'ReturnValue', call, 'Value')
link(z, 'then', call, 'execute')
link(call, 'then', nxt[0][0], nxt[0][1])
done.append('purple slime PoisonCoef 0.02 -> Zone.SetPoisonDamage(PoisonCoef x AttackPower)')
save(sl, 'slime')

# 4 poison gauge
pg = bb.load(BPS + 'Base/BP_PoisonGauge')
c = u.get_default_object(B.generated_class(pg))
c.set_editor_property('PoisonAttribute', u.ARDamageAttribute.MAGIC)
ed = bb.graph(pg, 'ApplyPoison')
mk = [n for n in ed.list_all_nodes() if 'MakeARCombatDamageRequest' in t(n)]
need(len(mk) == 1, 'poison request ' + str(len(mk)))
bb.lit(mk[0], 'bIgnoreDefense', True)
done.append('PoisonGauge PoisonAttribute Magic, bIgnoreDefense true')
save(pg, 'gauge')
pg = bb.load(BPS + 'Base/BP_PoisonGauge')
mk = [n for n in bb.graph(pg, 'ApplyPoison').list_all_nodes() if 'MakeARCombatDamageRequest' in t(n)][0]
done.append('check bIgnoreDefense=' + str(pins(mk)['bIgnoreDefense'].get_pin_value()) + ' attr=' + str(u.get_default_object(B.generated_class(pg)).get_editor_property('PoisonAttribute')))
done.append('backup ' + str(bk))
u.log_warning('[StatusTick] DONE\n' + '\n'.join(done))
