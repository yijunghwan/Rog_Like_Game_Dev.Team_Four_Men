"""Unsaved DA fixture: generic HUD row hides and reappears without stale cells."""
from pathlib import Path
import sys,unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
def suite():
    p=h.state['player'];runtime=h.state['runtime'];w=h.state['world']
    for _ in range(150):
        if runtime.get_current_host() and not runtime.is_busy():break
        yield .1
    da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
    defs=list(da.get_editor_property('ui_state_display_definitions'))
    for d in defs:
        if str(unreal.GameplayTagLibrary.get_tag_name(d.state_id)).endswith('.Lightning'):
            d.set_editor_property('hud_line',0);d.set_editor_property('hud_hide_when_zero',True)
    da.set_editor_property('ui_state_display_definitions',defs)
    pending=p.get_loadout_component().begin_loadout_acquisition(da)
    item,status=p.get_loadout_component().commit_loadout_acquisition(pending.token)
    h.ck(item is not None and status.result==unreal.ARRequestResult.SUCCESS,'일반 표시 줄 검사 무기 실제 장착');yield .4
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    for value,count in [(0,1),(3,2),(0,1),(4,2)]:
        item.call_method('SetLightningStacks',(value,));yield .35
        host=h.named(hud,'StateCounters')
        h.ck(len(host.get_all_children())==count,'일반 표시 값 숨김/복귀 '+str(value))
        if value:
            texts=[str(x.get_text()) for child in host.get_all_children() for x in child.get_all_children() if isinstance(x,unreal.TextBlock)]
            h.ck(str(value)+'/45' in texts,'복귀한 표시 수치 갱신 '+str(value))
import test_run_ui_pie as h
h.suite=suite
