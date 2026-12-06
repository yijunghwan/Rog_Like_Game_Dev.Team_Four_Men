"""Unreal Editor Python (headless), 2026-12-04: PIE v1204 showed 'Accessed None ... GetPlayerCameraManager_ReturnValue' at
PlaySoundAtLocation in BP_LordEarthStone / BP_GolemBolt (End Play impact sound while PIE shuts down - no camera manager left).
Every PlaySoundAtLocation whose Location Z comes from GetPlayerCameraManager (fix_sound_height_wolf_1204.py) gets an IsValid
macro in front: incoming exec -> IsValid(camera manager) -> Is Valid: PlaySoundAtLocation / Is Not Valid: whatever followed
the sound (the chain goes on without it)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SndCamValid]'
A = u.EditorAssetLibrary
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
RELS = ['Base/BP_EnemyBase', 'Base/BP_BossBase', 'Ch1/BP_GoblinArrow', 'Ch2/BP_OrcArrow', 'Ch3/BP_GolemBolt', 'Ch2/BP_ShamanFireball',
        'Ch2/BP_LordFireball', 'Ch2/BP_LordEarthStone', 'Ch2/BP_WaterBounceBall', 'Ch2/BP_OrkTotem', 'Final/BP_ArthurRainSword',
        'Ch3/BP_CoreBlast', 'Ch3/BP_CoreLaser', 'Final/BP_ArthurBeam', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
done = []
total = 0


def cam_of(ps):
    """PlaySound Location <- MakeVector, its Z <- BreakVector <- GetCameraLocation <- GetPlayerCameraManager."""
    src = [q.get_owning_node() for q in bb.pin(ps, 'Location').list_connected_pins()]
    if len(src) != 1 or t(src[0]) != 'MakeVector':
        return None
    z = [q.get_owning_node() for q in bb.pin(src[0], 'Z').list_connected_pins()]
    if len(z) != 1:
        return None
    cl = [q.get_owning_node() for p in z[0].list_all_pins() if z[0].find_input_pin(str(p.get_pin_name())).is_valid()
          for q in p.list_connected_pins()]
    if len(cl) != 1 or 'GetCameraLocation' not in t(cl[0]):
        return None
    cm = [q.get_owning_node() for q in bb.pin(cl[0], 'self').list_connected_pins()]
    return cm[0] if len(cm) == 1 and 'GetPlayerCameraManager' in t(cm[0]) else None


for rel in RELS:
    bp = bb.load(BPS + rel)
    n_fix = 0
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        for ps in [n for n in ed.list_all_nodes() if 'PlaySound' in t(n) and 'Location' in t(n)]:
            cm = cam_of(ps)
            if not cm:
                continue
            ex = bb.pin(ps, 'execute')
            ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in ex.list_connected_pins()]
            if any(t(o) == 'IsValid' for o, _ in ins):
                continue
            outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ps, 'then', True).list_connected_pins()]
            p = ps.get_node_pos()
            g = GB(ed, p.x - 260, p.y - 160)
            iv = g.macro('IsValid')
            ex.break_pin_links()
            for o, pn in ins:
                link(o, pn, iv, 'exec')
            link(cm, 'ReturnValue', iv, 'InputObject')
            link(iv, 'Is Valid', ps, 'execute')
            for o, pn in outs:
                link(iv, 'Is Not Valid', o, pn)
            n_fix += 1
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    total += n_fix
    done.append(f'{rel}: {n_fix}')
done.append(f'total {total}')
u.log_warning('[SndCamValid] DONE\n' + '\n'.join(done))
