"""Connect weapon-owned presentation without replacing existing inheritance graphs."""
import sys, traceback
from pathlib import Path
import unreal
P = Path(unreal.Paths.project_dir()).resolve()
OUT = P/'Saved/ExcaliburInheritanceWings_20261029'
sys.path.insert(0, str(P/'Scripts/Player'))
from blueprint_tools import *
import integrate_player_actions as integration
OUT = P/'Saved/ExcaliburInheritanceWings_20261029'

def node(bp, graph, ident):
    ed=G.get_graph_editor(B.find_graph(bp,graph))
    result=next((n for n in ed.list_all_nodes() if n.get_name()==ident),None)
    need(result,graph+' '+ident)
    return result

try:
    root='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_'
    attack=A.load_asset(root+'Attack'); effects=A.load_asset(root+'OwnerEffects')
    need(not (OUT/'patch_ok.txt').exists(), 'Patch already saved')
    for bp,name in [(attack,'BeginDragonWingsCast'),(attack,'CancelDragonWingsCast'),(effects,'CompleteDragonWingsCast'),(effects,'EndDragonWings')]:
        integration.function(bp,name)
    compile_bp(attack);compile_bp(effects)
    g=Graph(attack,'BeginDragonWingsCast')
    g.api('ExcaliburDragonWings.StartInheritancePresentation',EffectOwner=g.get('Effects'),Player=g.get('Player'))
    g.result()
    g=Graph(attack,'CancelDragonWingsCast')
    other=g.branch(g.math('EqualEqual_IntInt',A=g.get('Kind'),B=31))
    g.api('ExcaliburDragonWings.FinishInheritancePresentation',EffectOwner=g.get('Effects'),KeepWings=False)
    g.result();g.at(other);g.result()
    for name,keep in [('CompleteDragonWingsCast',True),('EndDragonWings',False)]:
        g=Graph(effects,name)
        g.api('ExcaliburDragonWings.FinishInheritancePresentation',EffectOwner=integration.self_value(g),KeepWings=keep)
        g.result()
    integration.prepend(attack,'TickInheritance','BeginDragonWingsCast')
    integration.prepend(attack,'CancelExecution','CancelDragonWingsCast')
    integration.prepend(effects,'ActivateInheritance','CompleteDragonWingsCast')
    integration.prepend(effects,'EndInheritance','EndDragonWings')
    end_pin=pin(node(attack,'InitializeExecution','K2Node_VariableSet_209'),'EndTime')
    threshold_pin=pin(node(attack,'TickInheritance','K2Node_CallFunction_4'),'Value')
    need(end_pin.get_pin_value()=='0.3' and threshold_pin.get_pin_value()=='0.3','Original cast duration expected')
    need(end_pin.set_pin_value('1.4') and threshold_pin.set_pin_value('1.4'),'Set cast duration')
    for bp in [effects,attack]:compile_bp(bp);save(bp)
    (OUT/'patch_ok.txt').write_text('Initial cast 1.4 player seconds; existing inheritance preserved; weapon-owned wings and motes.',encoding='utf-8')
except Exception:
    (OUT/'patch_failed.txt').write_text(traceback.format_exc(),encoding='utf-8')
    raise
finally:
    unreal.SystemLibrary.quit_editor()
