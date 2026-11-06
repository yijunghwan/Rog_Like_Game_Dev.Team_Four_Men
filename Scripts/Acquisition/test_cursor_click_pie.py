"""Real Slate click pulse, paused NPC, hotspot, restart/disable and input pass-through."""
from pathlib import Path
import sys,json,time,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
evidence=[]
def probe_button(root):
 b=unreal.new_object(unreal.Button,outer=root)
 slot=h.named(root,'ScreenCanvas').add_child_to_canvas(b)
 slot.set_position(unreal.Vector2D(300,330));slot.set_size(unreal.Vector2D(14,14))
 return b
def stable_point(c,label):
 rect=h.H.get_pixel_cursor_paint_rect(h.state['player']);mouse=h.H.get_pointer_screen_position()
 h.ck(abs(rect.z-48)<.1 and abs(rect.w-48)<.1,label+'48 pixel canvas')
 h.ck(abs(rect.x+7.5-mouse.x)<1 and abs(rect.y+7.5-mouse.y)<1,label+'native hotspot fixed')
def pulse(c,button,label):
 h.H.prepare_cursor_capture();h.shot('CursorPress_'+label+'_Idle');yield .06
 h.ck(h.H.click_widget(button,'LeftMouseButton'),label+'button receives original click')
 phase=c.get_pixel_cursor_click_progress();h.ck(0<=phase<1,label+'click starts animation')
 h.shot('CursorPress_'+label+'_Pressed')
 values=[phase];start=time.monotonic()
 for wait in [.025,.04,.06,.12]:
  yield wait
  phase=c.get_pixel_cursor_click_progress();values.append(phase);stable_point(c,label)
  if 0<=phase<1:h.shot('CursorPress_'+label+'_Return'+str(len(values)))
 h.ck(c.get_pixel_cursor_click_progress()<0,label+'pulse ends without more input')
 h.shot('CursorPress_'+label+'_Restored');yield .03  # Capture before context/visibility changes.
 evidence.append({'label':label,'phases':values,'elapsed':time.monotonic()-start})
def suite():
 yield from f.settled()
 p=h.state['player'];w=h.state['world'];c=p.get_component_by_class(unreal.ARRunUIComponent);ui=p.get_ui_manager_component()
 h.ck(c.get_pixel_cursor_click_progress()<0,'world idle has no menu pulse')
 h.ck(ui.open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'inventory opened')
 yield .3
 b=probe_button(c.get_root());yield .2
 yield from pulse(c,b,'Inventory')
 h.ck(not unreal.GameplayStatics.is_game_paused(w),'inventory still runs world')
 style=c.get_editor_property('Style');menu=style.get_editor_property('menu_cursor')
 h.ck(menu.animate_clicks and abs(menu.click_duration-.18)<.0001,'saved click configuration')
 menu.set_editor_property('animate_clicks',False);style.set_editor_property('menu_cursor',menu)
 h.ck(h.H.click_widget(b,'LeftMouseButton'),'disabled animation still passes click')
 h.ck(c.get_pixel_cursor_click_progress()<0,'animation off is respected')
 menu.set_editor_property('animate_clicks',True);style.set_editor_property('menu_cursor',menu)
 h.ck(h.H.click_widget(b,'LeftMouseButton'),'first rapid click')
 yield .03
 h.ck(h.H.click_widget(b,'LeftMouseButton'),'second rapid click')
 h.ck(0<=c.get_pixel_cursor_click_progress()<.5,'rapid click restarts one pulse')
 c.force_close();yield .2
 h.ck(c.get_pixel_cursor_click_progress()<0,'closing screen clears pulse')
 npc=f.spawn('Shop');yield from f.open_f(npc)
 b=probe_button(c.get_root());yield .2
 before=unreal.GameplayStatics.get_time_seconds(w)
 yield from pulse(c,b,'PausedShop')
 h.ck(unreal.GameplayStatics.is_game_paused(w) and abs(unreal.GameplayStatics.get_time_seconds(w)-before)<.001,'pulse runs while world remains paused')
 h.H.click_widget(b,'RightMouseButton')
 h.ck(0<=c.get_pixel_cursor_click_progress()<1,'right click also animates without consuming event')
 style.set_editor_property('use_pixel_cursors',False);yield .1
 h.ck(not c.is_pixel_cursor_installed() and c.get_pixel_cursor_click_progress()<0,'disabling releases cursor and observer')
 style.set_editor_property('use_pixel_cursors',True);yield .1
 h.ck(c.is_pixel_cursor_installed(),'cursor reinstalls after disable')
 yield from pulse(c,b,'Reinstalled')
 yield from f.close()
 (h.O/'CursorClick-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
h.suite=suite
