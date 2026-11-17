"""Real rapid UI input, stable first-frame geometry and live per-source details."""
from pathlib import Path
import unreal as u,json

def check_followup(h,hud,p,style,shot,case,O):
    n=lambda root,key:h.named(root,key)
    def rect(widget):
        r=h.H.get_widget_rect(widget);return [r.x,r.y,r.z,r.w]
    cells=n(hud,'SkillStrip').get_all_children();images={str(k):v for k,v in style.images.items()}
    shift=next(x for x in cells if n(x,'InputIcon').get_editor_property('brush').resource_object==images['input.shift.left'])
    side=n(shift,'ShiftSide');key=n(shift,'Input')
    a,b=side.get_editor_property('font'),key.get_editor_property('font')
    case('followup.input_font',str(side.get_text())=='L' and a.font_object==b.font_object and a.size==b.size
         and side.get_visibility()!=u.SlateVisibility.COLLAPSED)
    value=n(hud,'HealthValue').slot;frame=n(hud,'HealthFrame').slot
    case('followup.hp_alignment',abs(value.get_position().y-frame.get_position().y-1)<.01
         and value.get_size().y+value.get_position().y<=frame.get_size().y+frame.get_position().y+.01)
    ui=p.get_ui_manager_component();connection=p.get_component_by_class(u.ARRunUIComponent)
    ui.open_screen(u.ARUIScreen.INVENTORY,p);yield .4
    root=connection.get_root()
    for _ in range(4):yield 0
    initial_page=n(root,'InventoryPage').get_path_name();initial_heading=n(root,'Heading').get_path_name()
    initial_equipment=n(root,'WeaponName').get_path_name();initial_rect=rect(n(root,'Heading'))
    frames=[]
    for i in range(8):
        assert h.H.click_widget(n(root,'PrimaryTab'),'LeftMouseButton')
        for j in range(3):
            if i<3:shot(f'Followup_Primary_{i}_{j}')
            frames.append(dict(click=i,frame=j,page=n(root,'InventoryPage').get_path_name(),
                               heading=n(root,'Heading').get_path_name(),rect=rect(n(root,'Heading'))))
            yield 0
    case('followup.inventory_reuse',all(x['page']==initial_page and x['heading']==initial_heading for x in frames)
         and n(root,'WeaponName').get_path_name()==initial_equipment)
    case('followup.first_frames',all(max(abs(a-b) for a,b in zip(x['rect'],initial_rect))<.6 for x in frames))
    (O/'inventory-rapid-frames.json').write_text(json.dumps(dict(initial=initial_rect,frames=frames),indent=2),encoding='utf-8')
    transitions=[]
    for i in range(6):
        assert h.H.click_widget(n(root,'AdditionalTab'),'LeftMouseButton');yield 0;yield 0
        assert len(n(root,'StatGroups').get_all_children())==9
        if i<2:shot(f'Followup_Groups_{i}_0');yield 0
        assert h.H.click_widget(n(root,'PrimaryTab'),'LeftMouseButton');yield 0;yield 0
        assert len(n(root,'PrimaryStats').get_all_children())==12
        assert n(root,'InventoryPage').get_path_name()==initial_page
        assert n(root,'WeaponName').get_path_name()==initial_equipment
        transitions.append(str(n(root,'Heading').get_text()))
    case('followup.rapid_navigation',len(set(transitions))==1 and n(root,'Heading').get_path_name()==initial_heading)
    def add(stat,value,operation,category,name,source):
        spec=u.ARStatModifierSpec(stat_type=stat,value=value,operation=operation,duration=-1,
            source=u.ARSourceInfo(category=category,source_id=source,display_name=name))
        handle,ok=u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec);assert ok;return handle
    handles=[]
    handles.append(add(u.ARStatType.ATTACK_POWER,7,u.ARStatModifierOperation.FLAT,u.ARModifierSourceCategory.BUFF,'출처검사 강화','SourceProbe'))
    handles.append(add(u.ARStatType.ATTACK_POWER,10,u.ARStatModifierOperation.ADDITIVE_PERCENT,u.ARModifierSourceCategory.BUFF,'출처검사 강화','SourceProbe'))
    handles.append(add(u.ARStatType.ATTACK_POWER,1.2,u.ARStatModifierOperation.MULTIPLICATIVE,u.ARModifierSourceCategory.BUFF,'출처검사 강화','SourceProbe'))
    handles.append(add(u.ARStatType.ATTACK_POWER,3,u.ARStatModifierOperation.FLAT,u.ARModifierSourceCategory.RELIC,'출처검사 유물','RelicProbe'))
    yield .25
    row=next(x for x in n(root,'PrimaryStats').get_all_children() if str(n(x,'Name').get_text())=='공격력')
    yield from h.click(n(row,'Action'))
    body=lambda:str(u.ARRunDescriptionLibrary.format_description(p,str(n(root,'Copy').get_text()),style,True))
    text=body();detail=n(root,'StatDetail').get_path_name();shot('Followup_StatSources');yield .2
    case('followup.stat_sources',all(x in text for x in ['엑스칼리버','출처검사 강화','출처검사 유물','+7','+10%','×1.2','기본·누적 영구 수치']))
    n(root,'DetailScroll').scroll_to_end();yield .2;shot('Followup_StatSources_Scrolled');yield .15
    n(root,'DetailScroll').scroll_to_start();yield .15
    # Zero-value source does not change the final stat: source refresh must still run.
    zero=add(u.ARStatType.ATTACK_POWER,0,u.ARStatModifierOperation.FLAT,u.ARModifierSourceCategory.OTHER,'출처만 변경','ZeroProbe')
    yield .35;appeared='출처만 변경' in body()
    assert u.ARStatsBlueprintLibrary.remove_stat_modifier(p,zero);yield .35
    for handle in handles:assert u.ARStatsBlueprintLibrary.remove_stat_modifier(p,handle)
    yield .35
    case('followup.source_refresh',appeared and '출처만 변경' not in body() and '출처검사 강화' not in body()
         and n(root,'StatDetail').get_path_name()==detail)
    handles=[add(u.ARStatType.PHYSICAL_DAMAGE_REDUCTION,v,u.ARStatModifierOperation.INDEPENDENT_DAMAGE_REDUCTION,
                 u.ARModifierSourceCategory.BUFF,'출처검사 독립 방어','ReductionProbe') for v in [20,30]]
    yield from h.click(n(root,'Back'));yield from h.click(n(root,'AdditionalTab'))
    groups=n(root,'StatGroups').get_all_children();yield from h.click(n(groups[5],'Action'))
    row=next(x for x in n(root,'AdditionalStats').get_all_children() if str(n(x,'Name').get_text())=='물리 피해 감소')
    n(root,'AdditionalScroll').scroll_widget_into_view(row,False);yield .25
    yield from h.click(n(row,'Action'));text=body();shot('Followup_IndependentSources');yield .2
    case('followup.independent_sources','출처검사 독립 방어' in text and '44%' in text and '독립 피해 감소' in text)
    for handle in handles:assert u.ARStatsBlueprintLibrary.remove_stat_modifier(p,handle)
    yield from h.key('Escape');yield from h.key('Escape');yield from h.key('Escape');yield from h.key('Escape')
    shot('Followup_HUD');yield .2
