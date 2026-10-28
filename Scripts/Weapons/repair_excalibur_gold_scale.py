"""Match the independent accents to the existing native wind's Radius/80 scale."""
import json,sys,traceback,shutil
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT
try:
 a.need(not(OUT/'gold-scale.json').exists(),'Do not replay saved correction')
 f=P/'Content'/Path(a.PATHS['Attack'].removeprefix('/Game/')).with_suffix('.uasset');shutil.copy2(f,OUT/'BeforeGoldScale.uasset')
 bp=a.bp('Attack');ed=a.G.get_graph_editor_by_name(bp,'TickBalanceGold');nodes=[n for n in ed.list_all_nodes()if str(n.get_node_title()).replace(' ','')=='EmitEffect'];a.need(len(nodes)==4,'Four independent gold emitters')
 g=object.__new__(a.Graph);g.asset=bp;g.name='TickBalanceGold';g.ed=ed;g.used_result=False;g.cursor=None
 for n in nodes:n.find_input_pin('Scale').break_pin_links();a.put(n,'Scale',g.div(g.get('Radius'),80))
 a.compile_bp(bp);a.save(bp);(OUT/'gold-scale.json').write_text(json.dumps(dict(success=True,formula='Radius/80, identical to native ordinary1S main wind',rushAtRange100=1.875,slashAtRange100=3.125,gameplayChanged=False),indent=2),encoding='utf-8')
except Exception:(OUT/'gold-scale-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
