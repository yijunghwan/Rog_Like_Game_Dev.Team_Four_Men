"""Unreal Editor Python (editor closed): 2026-11-25 user requests, one run.
 1 '검의비 ... 3초에 20개 정도가 퍼져서': Evt_RainAuto RainZoneSwords = 2 (10 zones from Excel = 20 swords), every 3 s,
   CastSwordRain cell position random 0.35..0.65 -> 0.1..0.9 of the cell.
 2 '끌어당기기가 ... 맵 어디에 있던 즉발로 끌어당길 정도로': CastShadowHand pull branch no longer needs the player on the
   telegraph line (Condition = IsValid(TargetActor)); range / delays / stun values in Excel (ShadowHand MaxRange 6000 ->
   PullRange, PullDelay 0.1, PullStunDelay 0.6, StunRadius 550).
 3 '늑대 도약 이펙트는 다른거': wolf leader LandLeap landing FX SlamImpact (the slam art) -> LeapLanding LandingImpact art
   (FB_WolfLeader_LeapContact*, imported here).
 4 '검기 ... 맞으면 바로 사라지지 않고 한번 우측으로 회전한 뒤에 사라져': the crescent EndPlay end clip spawned without a
   direction (drawn facing right) -> Direction = Facing (and the flight turns with the crescent).
"""
import os
import runpy
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1125d]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1125dBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf', 'Final/BP_ArthurCrescent'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


# 1 + 2 Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
for n in ev.list_all_nodes():
    if t(n).startswith('SetRainZoneSwords'):
        s = bb.pin(n, 'RainZoneSwords').list_connected_pins()
        if s and 'Random' in bb.title(s[0].get_owning_node()):
            bb.pin(n, 'RainZoneSwords').break_pin_links()
            lit(n, 'RainZoneSwords', 2)
            done.append('rain 2 per zone')
ed = bb.graph(art, 'CastSwordRain')
nj = 0
for n in ed.list_all_nodes():
    if 'RandomFloat' in t(n) and bb.has_pin(n, 'Min') and not bb.pin(n, 'Min').list_connected_pins():
        v = str(bb.pin(n, 'Min').get_pin_value())
        if v and abs(float(v) - 0.35) < 1e-3:
            lit(n, 'Min', 0.1)
            lit(n, 'Max', 0.9)
            nj += 1
done.append(f'rain cell spread x{nj}')
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('RainAutoMin', 3.0)
cdo.set_editor_property('RainAutoMax', 3.0)
ed = bb.graph(art, 'CastShadowHand')
brs = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse'
       and any(t(q.get_owning_node()) == 'Teleport' for q in bb.pin(n, 'then', True).list_connected_pins())]
need(len(brs) == 1, 'pull branch')
cond = bb.pin(brs[0], 'Condition').list_connected_pins()
if cond and 'IsValid' not in t(cond[0].get_owning_node()):
    bb.pin(brs[0], 'Condition').break_pin_links()
    g = GB(ed, brs[0].get_node_pos().x - 300, brs[0].get_node_pos().y + 200)
    iv = g.pure(KSL + 'IsValid')
    g.getv('TargetActor', iv, 'Object')
    link(iv, 'ReturnValue', brs[0], 'Condition')
    done.append('pull from anywhere')
finish(art, 'arthur')

# 3 wolf leap landing art
# the LandingImpact folder has no manifest: staged with a generated one (canvas, centre pivot, 50 ms frames) in Saved
os.environ['FX_SRC'] = str(P / 'Saved/LeapContactImport')
os.environ['FX_DEST'] = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/FX'
os.environ['FX_MAT'] = ''
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'import_enemy_fx_folder.py'), run_name='__main__')
R = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/FX/'
leap = u.load_asset(R + 'FB_WolfLeader_LeapContactWorld') or u.load_asset(R + 'FB_WolfLeader_LeapContact')
need(leap, 'leap contact art')
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ed = bb.graph(wolf, 'LandLeap')
nl = 0
for n in ed.list_all_nodes():
    if 'SpawnGroundFX' in t(n) and 'SlamImpact' in str(bb.pin(n, 'StartFB').get_pin_value()):
        lit(n, 'StartFB', leap)
        lit(n, 'StretchY', 1.0 if 'World' in leap.get_name() else 2.0)
        lit(n, 'Scale', 0.35)   # 512 px art, landing radius about 2.4 m
        nl += 1
need(nl == 1, 'leap landing fx ' + str(nl))
finish(wolf, 'wolf')
done.append('wolf leap art ' + leap.get_name())

# 4 crescent end direction
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
ev = G.get_graph_editor(B.find_event_graph(cr))
nd = 0
for n in ev.list_all_nodes():
    if 'SpawnActor' in t(n) and bb.has_pin(n, 'StartFB') and 'CrescentEnd' in str(bb.pin(n, 'StartFB').get_pin_value()):
        if not bb.pin(n, 'Direction').list_connected_pins():
            g = GB(ev, n.get_node_pos().x, n.get_node_pos().y + 300)
            g.getv('Facing', n, 'Direction')
            nd += 1
finish(cr, 'crescent')
done.append(f'crescent end direction x{nd}')
u.log_warning('[Fix1125d] ' + ' | '.join(done) + f' backup {bk}')
