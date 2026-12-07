"""2026-12-07 user requests:
 '늑대 물기를 그냥 한번 공격하는 노드로 바꿔줘' (+ '근접 연타가 문제가 있는거 같아'):
     BP_Boss_Wolf OnAttackRelease Switch.Bite: StartCombo(Hits SelectInt ComboHitsP1/P2) removed -> SpawnMeleeHitbox(Attack) -> ClearAttackTelegraph.
 '내리찍기 넓이를 좀 줄이고 2연타로': SlamHits 3 -> 2, SlamHitRadius 450 -> 350 (telegraph/damage/FX all read SlamHitRadius).
 '오크 족장 토속성 마법 같은 이름간 데미지 안 받는거 0.1초로': BP_LordEarthStone NameInterval 0.5 -> 0.1.
 '수속성은 1개 발사로': BP_Boss_OrkLord WaterShots 3 -> 1 (fan count and chain both read WaterShots)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need, GB, link, chain
import unreal as u
bb.TAG[0] = '[WolfOrk1207]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfOrk1207Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
REL = {'wolf': 'Ch1/BP_Boss_Wolf', 'ork': 'Ch2/BP_Boss_OrkLord'}
stone_path = [a.split('.')[0] for a in u.EditorAssetLibrary.list_assets('/Game/Game/Objects/Characters/Enemies/Blueprints', True) if a.split('.')[0].endswith('/BP_LordEarthStone')]
need(len(stone_path) == 1, 'stone ' + str(stone_path))
for r in REL.values():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
shutil.copy2(P / ('Content' + stone_path[0][len('/Game'):] + '.uasset'), bk)
t = lambda n: (bb.title(n) or '').splitlines()[0] if bb.title(n) else ''
done = []

def save(bp, r):
    bb.check_pending(); B.compile_blueprint(bp)
    need(not bb.errors(bp), r + ' errors ' + str(bb.errors(bp)))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + r)

# ---- wolf
wolf = bb.load(BPS + REL['wolf'])
ed = bb.graph(wolf, 'OnAttackRelease')
sw = [n for n in ed.list_all_nodes() if t(n) == 'Switch on Name' and any(str(p.get_pin_name()) == 'Bite' for p in n.list_all_pins())]
need(len(sw) == 1, 'switch')
sw = sw[0]
sc = [q.get_owning_node() for q in bb.pin(sw, 'Bite', True).list_connected_pins()]
need(len(sc) == 1 and t(sc[0]) == 'StartCombo', 'StartCombo ' + str([t(x) for x in sc]))
sc = sc[0]
rm = [sc]
sel = [q.get_owning_node() for q in bb.pin(sc, 'Hits').list_connected_pins()]
for s in sel:
    rm.append(s)
    for p in s.list_all_pins():
        for q in p.list_connected_pins():
            o = q.get_owning_node()
            if t(o).startswith('Get ComboHits') or t(o) == 'Get bPhase2':
                if all(x.get_owning_node() in (s,) for pp in o.list_all_pins() for x in pp.list_connected_pins()):
                    rm.append(o)
ed.remove_nodes(rm)
done.append('Wolf removed ' + ', '.join(t(x) for x in rm))
entry = bb.entry_of(ed)
g = GB(ed, sw.get_editor_property('node_pos_x') + 400 if False else 2000, 1400)
eb_cls = B.generated_class(bb.load(BPS + 'Base/BP_EnemyBase')).get_path_name()
smh = g.call(eb_cls + '.SpawnMeleeHitbox')
link(sw, 'Bite', smh, 'execute')
link(entry, 'Attack', smh, 'Attack')
lt = bb.pin(smh, 'Lifetime').get_pin_value(); st = bb.pin(smh, 'StunDuration').get_pin_value()
done.append(f'Wolf Bite -> SpawnMeleeHitbox (Lifetime default {lt}, Stun {st})')
ct = g.call(eb_cls + '.ClearAttackTelegraph')
chain(smh, ct)
c = u.get_default_object(B.generated_class(wolf))
done.append(f"SlamHits {c.get_editor_property('SlamHits')} -> 2, SlamHitRadius {c.get_editor_property('SlamHitRadius')} -> 350")
c.set_editor_property('SlamHits', 2); c.set_editor_property('SlamHitRadius', 350.0)
save(wolf, 'wolf')

# ---- ork
ork = bb.load(BPS + REL['ork']); c = u.get_default_object(B.generated_class(ork))
done.append(f"WaterShots {c.get_editor_property('WaterShots')} -> 1"); c.set_editor_property('WaterShots', 1)
save(ork, 'ork')
st = bb.load(stone_path[0]); c = u.get_default_object(B.generated_class(st))
done.append(f"LordEarthStone NameInterval {c.get_editor_property('NameInterval')} -> 0.1"); c.set_editor_property('NameInterval', 0.1)
save(st, 'stone')
done.append('backup ' + str(bk))
u.log_warning('[WolfOrk1207] DONE\n' + '\n'.join(done))
