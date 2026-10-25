"""Connect only N086 to the shared pre-damage location snapshot. --apply saves it."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/n086_snapshot_20261016'
PATH='/Game/Game/Objects/Items/Relics/Passive/N086/Runtime/BP_Relic_N086'

def main():
    bp=unreal.load_asset(PATH)
    g=v.G.get_graph_editor_by_name(bp,'HandleDamageHit')
    context=next(n for n in g.list_all_nodes() if v.has(n,'ARDamageHitContext'))
    target=(context,'Target')
    locations=[n for n in v.matches(g,'/Script/Engine.Actor.K2_GetActorLocation') if v.pin(n,'self').list_connected_pins() and v.same_ref(v.input_ref(n,'self'),target)]
    gates=[n for n in v.matches(g,'/Script/Engine.KismetSystemLibrary.IsValid') if v.pin(n,'Object').list_connected_pins() and v.same_ref(v.input_ref(n,'Object'),target)]
    changed=False;rewired=0
    if '--apply' in sys.argv and locations:
        v.base.require(len(gates)==1,'Expected one original-target gate')
        for dest in list(v.pin(gates[0],'ReturnValue',True).list_connected_pins()):
            v.base.require(str(dest.get_pin_name())=='Condition','Unexpected original-target validity consumer')
            dest.break_pin_links()
            v.base.require(v.pin(context,'bHasTargetSpatialSnapshot',True).try_create_connection(dest),'Snapshot availability gate')
        # Never query a target that a death callback may already have destroyed.
        for loc in locations:
            for dest in list(v.pin(loc,'ReturnValue',True).list_connected_pins()):
                dest.break_pin_links()
                v.base.require(v.pin(context,'TargetLocationSnapshot',True).try_create_connection(dest),'Snapshot origin consumer')
                rewired+=1
        g.remove_nodes(locations+gates)
        v.tidy(g);v.base.require(v.B.compile_blueprint(bp),'N086 snapshot compile')
        v.base.ASSETS.set_metadata_tag(bp,'RelicTargetSnapshot','1');v.base.save(bp);changed=True
    v.base.require(not [n for n in v.matches(g,'/Script/Engine.Actor.K2_GetActorLocation') if v.pin(n,'self').list_connected_pins() and v.same_ref(v.input_ref(n,'self'),target)],'Original target location lookup remains')
    v.base.require(bool(v.pin(context,'bHasTargetSpatialSnapshot',True).list_connected_pins()),'Missing snapshot availability gate')
    v.base.require(len(v.pin(context,'TargetLocationSnapshot',True).list_connected_pins())>=4,'Missing range/visibility/chain snapshot origin')
    v.base.require(v.B.compile_blueprint(bp),'Reload N086 snapshot compile')
    visuals=[v.pin(n,'Id').get_pin_value() for n in g.list_all_nodes() if v.has(n,'Flipbook') and v.has(n,'Id')]
    v.base.require(sorted(visuals)==['FX_N086_chain','FX_N086_impact'],'N086 visual bindings changed')
    report=dict(success=True,changed=changed,asset=PATH,rewired=rewired,visuals=visuals,compile=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/('apply.json' if '--apply' in sys.argv else 'reload.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('N086_SNAPSHOT '+str(report))

if __name__=='__main__':main()
