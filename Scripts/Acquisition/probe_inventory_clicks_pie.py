"""Actual rapid button clicks and first-frame captures, no saved game changes."""
from pathlib import Path
import unreal as u,os,json,sys
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_run_ui_pie as h
O=P/'Saved/UIFollowup_20261117'/os.environ.get('AR_UI_RUN_NAME','ClickProbe');O.mkdir(exist_ok=True)
def suite():
    p=h.state['player'];w=h.state['world'];ui=p.get_ui_manager_component()
    for _ in range(150):
        if h.state['runtime'].get_current_host() and not h.state['runtime'].is_busy():break
        yield .1
    ui.open_screen(u.ARUIScreen.INVENTORY,p);yield .35
    root=p.get_component_by_class(u.ARRunUIComponent).get_root();frames=[]
    for i in range(8):
        button=h.named(root,'PrimaryTab')
        assert h.H.click_widget(button,'LeftMouseButton')
        for frame in range(3):
            if i<3:h.Q.capture_screen(str(O/f'primary_{i}_{frame}.png'))
            page=h.named(root,'InventoryPage');label=h.named(root,'Heading');r=h.H.get_widget_rect(label)
            frames.append(dict(click=i,frame=frame,page=page.get_path_name(),heading=label.get_path_name(),
                               text=str(label.get_text()),rect=[r.x,r.y,r.z,r.w]))
            yield 0
    pages=len({x['page'] for x in frames});headings=len({x['heading'] for x in frames})
    (O/'frames.json').write_text(json.dumps(dict(success=True,pages=pages,headings=headings,frames=frames),ensure_ascii=False,indent=2),encoding='utf-8')
    h.ck(True,'Captured rapid real primary-tab clicks: pages='+str(pages)+', headings='+str(headings))
h.suite=suite
