"""Keep the full cast ring; dim only its overlapping central crest for wing contrast."""
import sys,json,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
OUT=P/'Saved/ExcaliburCastReadability_20261029'
r={'success':False}
try:
    need(not(OUT/'contrast_patch.json').exists() or not json.loads((OUT/'contrast_patch.json').read_text(encoding='utf8')).get('success'),'Already applied')
    bp=A.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual')
    ed=G.get_graph_editor(B.find_graph(bp,'ShowRoyalSigils'))
    getters=[n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableGet' and n.find_output_pin('Sigil').is_valid()]
    calls=[p.get_owning_node() for getter in getters for p in pin(getter,'Sigil',True).list_connected_pins() if p.get_owning_node().find_input_pin('NewColor').is_valid()]
    need(len(calls)==1,'One crest color setter')
    colors=pin(calls[0],'NewColor').list_connected_pins();need(len(colors)==1,'One crest color')
    color=colors[0].get_owning_node();alpha=pin(color,'A');need(not alpha.list_connected_pins() and abs(float(alpha.get_pin_value())-.6)<.001,'Original crest alpha')
    g=object.__new__(Graph);g.bp=bp;g.name='ShowRoyalSigils';g.ed=ed;g.cursor=None;g.used_result=False
    value=g.math('SelectFloat',A=.22,B=.6,bPickA=g.math('EqualEqual_IntInt',A=g.get('MotionKind'),B=31))
    need(value.handle().try_create_connection(alpha),'Initial-cast crest contrast')
    compile_bp(bp);save(bp);r.update(success=True,initialCrestAlpha=.22,originalOtherCrestAlpha=.6,outerRingUnchanged=True)
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(OUT/'contrast_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
