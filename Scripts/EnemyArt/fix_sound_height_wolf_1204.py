"""Unreal Editor Python (editor closed), 2026-12-04:
 1 user '아니면 높이만 카메라 높이로 변경하거나': every monster PlaySoundAtLocation whose Location comes from GetActorLocation now plays
   at (actor X, actor Y, player camera Z) - horizontal direction / distance kept, the 25 m camera height no longer attenuates.
   SA_Monster back to inner 600 cm + falloff 2000 (fix_monster_attenuation_1204.py had widened it to 3100).
 2 '늑대 보스 돌진 4400으로': BP_Boss_Wolf DashSpeed 4900 -> 4400.
 3 '늑대 돌진 전조도 조금 늘리고': Dash WindupSeconds 0.77 -> 0.92 (x1.2).
 4 '늑대 보스 내리찍기도 전조원 표시하는 시간 좀더 늘리고': GroundSlam WindupSeconds 0.77 -> 0.92, SlamInterval 0.72 -> 0.86 (x1.2).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SndHeight]'
A = u.EditorAssetLibrary
GS = '/Script/Engine.GameplayStatics.'
W = lambda s: u.log_warning('[SndHeight] ' + s)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
done = []
sa = u.load_asset('/Game/Game/Audio/Enemies/SA_Monster')
st = sa.get_editor_property('attenuation')
st.set_editor_property('attenuation_shape_extents', u.Vector(600, 0, 0))
st.set_editor_property('falloff_distance', 2000.0)
sa.set_editor_property('attenuation', st)
need(A.save_loaded_asset(sa, False), 'save SA')
done.append('SA_Monster 600 + 2000')

RELS = ['Base/BP_EnemyBase', 'Base/BP_BossBase', 'Ch1/BP_GoblinArrow', 'Ch2/BP_OrcArrow', 'Ch3/BP_GolemBolt', 'Ch2/BP_ShamanFireball',
        'Ch2/BP_LordFireball', 'Ch2/BP_LordEarthStone', 'Ch2/BP_WaterBounceBall', 'Ch2/BP_OrkTotem', 'Final/BP_ArthurRainSword',
        'Ch3/BP_CoreBlast', 'Ch3/BP_CoreLaser', 'Final/BP_ArthurBeam', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
for rel in RELS:
    bp = bb.load(BPS + rel)
    n_fix = 0
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        for ps in [n for n in ed.list_all_nodes() if 'PlaySound' in t(n) and 'Location' in t(n)]:
            src = [q.get_owning_node() for q in bb.pin(ps, 'Location').list_connected_pins()]
            if len(src) != 1 or t(src[0]) != 'GetActorLocation':
                continue
            p = ps.get_node_pos()
            g = GB(ed, p.x + 40, p.y + 260)
            bv = g.pure(KML + 'BreakVector')
            link(src[0], 'ReturnValue', bv, 'InVec')
            cm = g.pure(GS + 'GetPlayerCameraManager', PlayerIndex=0)
            cl = g.pure('/Script/Engine.PlayerCameraManager.GetCameraLocation')
            link(cm, 'ReturnValue', cl, 'self')
            cb = g.pure(KML + 'BreakVector')
            link(cl, 'ReturnValue', cb, 'InVec')
            mv = g.pure(KML + 'MakeVector')
            link(bv, 'X', mv, 'X')
            link(bv, 'Y', mv, 'Y')
            link(cb, 'Z', mv, 'Z')
            bb.pin(ps, 'Location').break_pin_links()
            link(mv, 'ReturnValue', ps, 'Location')
            n_fix += 1
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(f'{rel} sound nodes -> camera height: {n_fix}')

wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(wolf))
c.set_editor_property('DashSpeed', 4400.0)
c.set_editor_property('SlamInterval', 0.86)
atk = list(c.get_editor_property('Attacks'))
for a in atk:
    aid = str(a.get_editor_property('AttackId'))
    if aid in ('Dash', 'GroundSlam'):
        old = a.get_editor_property('WindupSeconds')
        a.set_editor_property('WindupSeconds', 0.92)
        done.append(f'wolf {aid} windup {old} -> 0.92')
c.set_editor_property('Attacks', atk)
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors')
need(A.save_loaded_asset(wolf, False), 'save wolf')
done.append('wolf DashSpeed 4400, SlamInterval 0.86')
W('DONE\n' + '\n'.join(done))
