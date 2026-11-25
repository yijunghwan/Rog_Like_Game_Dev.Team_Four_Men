"""Unreal Editor Python, read only (2026-11-24, user '지금 한번 싹 훑어서 문제 있을 만한거 싹 정리하고', '보스 이펙트는 각 보스의 폴더에
있는거만 사용'). Report -> Saved/EnemyAudit_<time>/report.txt

 1. folder ownership: every asset a boss family Blueprint depends on (hard + soft) must come from its own chapter / boss folders,
    Base/, the shared Foundation data or engine/plugin content. Families: Ch1 (wolf), Ch2 (orc), Ch3 (core / golems), Final (Arthur).
 2. synchronous self calls: a custom event whose exec chain (not through a timer delegate) calls the same event -> infinite loop risk.
 3. custom events / functions with the same name prefix as another one in the same Blueprint (the cause of the 11-24 bugs) - info.
 4. nodes the compiler marks with errors or warnings; Blueprints that fail to compile.
 5. timers whose delegate event is the event that owns the timer (re-arming loops, fine if gated) - info.
"""
import sys
import time
from pathlib import Path
sys.path.insert(0, r'C:\unreal\Rog_Like_Game_Dev.Team_Four_Men\Scripts\EnemyArt')
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS  # noqa: E402
import unreal as u  # noqa: E402

P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
out_dir = P / ('Saved/EnemyAudit_' + time.strftime('%Y%m%d_%H%M%S'))
out_dir.mkdir(parents=True, exist_ok=True)
AR = u.AssetRegistryHelpers.get_asset_registry()
OPT = u.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
ART = '/Game/Game/Art/Characters/Enemies/'
FAM = {'Ch1': ('Ch1/',), 'Ch2': ('Ch2/',), 'Ch3': ('Ch3/',), 'Final': ('Final/',)}
rep = []


def title(n):
    return bb.title(n).splitlines()[0].strip()


paths = [p.split('.')[0] for p in A.list_assets(BPS, recursive=True, include_folder=False)]
for p in paths:
    bp = u.load_asset(p)
    if not isinstance(bp, u.Blueprint):
        continue
    rel = p.split('/Blueprints/')[1]
    fam = rel.split('/')[0]
    # 1. ownership
    if fam in FAM:
        for d in [str(x) for x in (AR.get_dependencies(p, OPT) or [])]:
            for root in (BPS, ART):
                if d.startswith(root):
                    sub = d[len(root):]
                    other = sub.split('/')[0]
                    if other in FAM and other != fam:
                        rep.append(f'[OWN] {rel} uses {d}')
    # 2/5. event chains
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        if not ed:
            continue
        nodes = ed.list_all_nodes()
        evs = {title(n): n for n in nodes if n.get_class().get_name() == 'K2Node_CustomEvent'}
        for name, e in evs.items():
            seen, todo = set(), [e]
            while todo:
                x = todo.pop()
                if x.get_path_name() in seen:
                    continue
                seen.add(x.get_path_name())
                if x is not e and title(x) == name and x.get_class().get_name() == 'K2Node_CallFunction':
                    rep.append(f'[LOOP] {rel}.{gr.get_name()}: {name} calls itself synchronously')
                if 'SetTimer' in title(x).replace(' ', '') and any(q.get_owning_node() == e for q in bb.pin(x, 'Delegate').list_connected_pins()):
                    rep.append(f'[INFO re-arm] {rel}: {name} re-arms itself by timer')
                for pn in ('then', 'else', 'Is Valid', 'Is Not Valid', 'LoopBody', 'Completed', 'then_0', 'then_1', 'then_2', 'exec', 'Exec'):
                    pin = x.find_output_pin(pn)
                    if pin.is_valid():
                        todo += [q.get_owning_node() for q in pin.list_connected_pins()]
        names = sorted(evs)
        for i, a in enumerate(names):
            for b2 in names[i + 1:]:
                if b2.startswith(a) or a.startswith(b2):
                    rep.append(f'[INFO prefix] {rel}: {a} / {b2}')
    # 4. compile
    B.compile_blueprint(bp)
    errs = bb.errors(bp)
    if errs:
        rep.append(f'[ERR] {rel}: {errs}')
    try:
        for gr in B.list_graphs(bp):
            ed = G.get_graph_editor(gr)
            for n in (ed.list_nodes_with_errors() if ed and hasattr(ed, 'list_nodes_with_errors') else []):
                rep.append(f'[NODE] {rel}.{gr.get_name()}: {title(n)}')
    except Exception as ex:
        rep.append(f'[NODE?] {rel}: {ex}')
(out_dir / 'report.txt').write_text('\n'.join(rep), encoding='utf-8')
u.log_warning(f'[Audit] done {len(rep)} lines -> {out_dir}')
