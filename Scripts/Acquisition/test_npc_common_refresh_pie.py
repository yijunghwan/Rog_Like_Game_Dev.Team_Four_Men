"""Final common-path first-frame reproduction plus real menu cursor regression."""
from pathlib import Path
import sys,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import diagnose_npc_reflow_pie as reflow
import test_cursor_click_pie as cursor
import test_npc_incremental_pie as offers

def suite():
 yield from reflow.suite()
 yield from cursor.suite()
 f=reflow.f;h=reflow.h
 npc=f.spawn('Shop');yield from f.open_f(npc)
 tile=offers.tiles()[0]
 h.H.move_pointer(tile,unreal.Vector2D(12,12))
 yield .35
 tip=tile.get_editor_property('ToolTipWidget');scale=h.H.find_named_widget(tip,'TooltipScale')
 h.ck(tile.is_hovered() and scale is not None and scale.get_render_opacity()>.99,'valid offer hover shows tooltip')
 h.shot('NPCCommonTooltip_Hover');yield .06
 h.ck(h.H.click_widget(f.button('상품 리롤'),'LeftMouseButton'),'native click leaves old tooltip source')
 for frame in range(3):
  h.shot('NPCCommonTooltip_After'+str(frame));yield 0
 h.ck(not tile.is_hovered(),'old offer is no longer hovered')
 h.H.move_pointer(tile,unreal.Vector2D(12,12))
 yield .35
 h.ck(tile.is_hovered() and scale.get_render_opacity()>.99,'same tooltip can show again after leaving')
 h.shot('NPCCommonTooltip_Return');yield .06
 yield from f.close()
reflow.h.suite=suite
