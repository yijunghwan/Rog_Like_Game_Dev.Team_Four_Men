"""Saved UI acceptance checks. Reuses the existing actual-input PIE harness."""
from pathlib import Path
import os,sys,json
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
from ui_check_contract import expected
import test_run_ui_pie as h
RUN=os.environ['AR_UI_CASE_RUN'];SUITES=os.environ['AR_UI_SUITES'].split(',');O=Path(os.environ['AR_UI_CASE_OUTPUT']);CASES=[]
original_write=h.write_result
def write(result):
    result.update(schema=1,run_id=RUN,cases=CASES)
    (O/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');original_write(result)
h.write_result=write
def case(name,ok):
    CASES.append(dict(id=name,ok=bool(ok)))
    if not ok:raise AssertionError(name)
def rect(x):
    q=x.slot;return [q.get_position().x,q.get_position().y,q.get_size().x,q.get_size().y]
def named(x,n):return h.named(x,n)
def visible(w):return w.get_visibility() not in (u.SlateVisibility.COLLAPSED,u.SlateVisibility.HIDDEN)
def shot(name):h.Q.capture_screen(str(O/(name+'.png')))
def suite():
    w=h.state['world'];p=h.state['player'];runtime=h.state['runtime'];ui=p.get_ui_manager_component();load=p.get_loadout_component();connection=p.get_component_by_class(u.ARRunUIComponent)
    for _ in range(150):
        if runtime.get_current_host() and not runtime.is_busy():break
        yield .1
    def equip(family):
        req=load.begin_loadout_acquisition(u.load_asset(f'/Game/Game/Objects/Items/Weapons/{family}/DA/DA_{family}'));item,status=load.commit_loadout_acquisition(req.token);assert item;return item
    yield .3
    initial_hud=u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False)[0]
    if 'hud' in SUITES:
        case('hud.empty_skills',len(named(initial_hud,'SkillStrip').get_all_children())==0 and not visible(named(initial_hud,'CompactBackdrop')) and not visible(named(initial_hud,'CompactDivider')))
        initial_style=initial_hud.get_editor_property('style')
        probe=u.ARStatModifierSpec(stat_type=u.ARStatType.ATTACK_POWER,value=1,duration=5,operation=u.ARStatModifierOperation.FLAT,hud_display=u.ARStatEffectDisplay.BUFF,hud_name='검사 강화',hud_icon=initial_style.get_editor_property('images')['service.money'],source=u.ARSourceInfo(source_id='UI_NoSkills'))
        initial_handle,ok=u.ARStatsBlueprintLibrary.apply_stat_modifier(p,probe);assert ok;yield .2
        case('hud.buff_only',len(named(initial_hud,'RunEffectIcons').get_all_children())>0 and not visible(named(initial_hud,'CompactBackdrop')))
        shot('HUD_BuffOnly');yield .2
        u.ARStatsBlueprintLibrary.remove_stat_modifier(p,initial_handle)
    actives=[]
    for ident in ['N131','N127']:
        req=load.begin_loadout_acquisition(u.load_asset(f'/Game/Game/Objects/Items/Relics/Active/{ident}/Data/DA_Relic_{ident}'));item,status=load.commit_loadout_acquisition(req.token);assert item;actives.append(item)
    yield .25
    if 'hud' in SUITES:case('hud.active_only',len(named(initial_hud,'SkillStrip').get_all_children())==0 and len(named(initial_hud,'ActiveSkillStrip').get_all_children())==2 and visible(named(initial_hud,'CompactBackdrop')))
    weapon=equip('Excalibur');yield .7
    hud=u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False)[0]
    width=int(os.environ.get('AR_UI_TEST_WIDTH','1280'));height=int(os.environ.get('AR_UI_TEST_HEIGHT','720'))
    for _ in range(5):
        r=h.H.get_widget_rect(hud)
        if abs(r.z-width)<3 and abs(r.w-height)<3:break
        assert h.H.resize_play_view(hud,width,height);yield .3
    style=hud.get_editor_property('style');images=style.get_editor_property('images');mods=[]
    def apply(stat,value,duration=-1,display=None,source=''):
        spec=u.ARStatModifierSpec(stat_type=stat,value=value,duration=duration,operation=u.ARStatModifierOperation.FLAT)
        if display is not None:spec.hud_display=display;spec.hud_name=source;spec.source=u.ARSourceInfo(source_id=source);spec.hud_icon=images['service.money']
        handle,ok=u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec);assert ok;mods.append(handle);return handle
    if 'markup' in SUITES:
        descriptions=style.get_editor_property('stat_descriptions');icons=style.get_editor_property('description_icons');colors=style.get_editor_property('description_colors')
        case('markup.styles',all(k in colors for k in ['체력','마나','스태미나','주의']) and len([k for k in icons if str(k).startswith('능력치.')])==55)
        f=lambda s,plain=False:str(u.ARRunDescriptionLibrary.format_description(p,s,style,plain))
        case('markup.compatibility','화염 피해' in f('<화염>화염 피해</>') and f('<세트개수 태그="Set.UIAbsent"/>',True)=='0' and '골드' in f('<img id="골드"/>',True))
        case('markup.fallback','unknown' in f('<img id="unknown"/>',True) and '화염 피해'==f('<화염>화염 피해</>',True))
    if 'inventory' in SUITES:
        ui.open_screen(u.ARUIScreen.INVENTORY,p);yield .4;root=connection.get_root()
        yield from h.click(named(root,'PrimaryTab'))
        rows=lambda key:named(root,key).get_all_children()
        primary=rows('PrimaryStats');positions=[h.H.get_widget_rect(x) for x in primary]
        (O/'primary-geometry.json').write_text(json.dumps([dict(widget=x.get_class().get_name(),rect=[r.x,r.y,r.z,r.w]) for x,r in zip(primary,positions)],indent=2),encoding='utf-8')
        shot('Inventory_Primary');yield .2
        painted=[r for r in positions if r.z>1 and r.w>1]
        case('inventory.primary',len(primary)==12 and len(painted)>=2 and len({round(x.x,1) for x in painted})==1 and all('IconStatRow' in x.get_class().get_name() for x in primary))
        shot('Inventory_Primary');yield .25
        yield from h.click(named(primary[0],'Action'))
        body=str(named(root,'Copy').get_text());plain=str(u.ARRunDescriptionLibrary.format_description(p,body,style,True))
        case('inventory.descriptions',all(x not in plain for x in ['합산 증가','최종 배율','고정 증가','기본값']) and '체력' in plain and named(root,'StatIcon') is not None and '현재 수치' in str(named(root,'CurrentValue').get_text()))
        shot('Inventory_Description');yield .2
        yield from h.key('Escape');yield from h.click(named(root,'AdditionalTab'))
        case('inventory.detail_categories',str(named(root,'AdditionalTabLabel').get_text())=='세부 능력치' and len(rows('StatGroups'))==9)
        shot('Inventory_Categories');yield .2
        counts=[3,3,4,8,6,9,7,6,4];allnames=[];groupnames=[]
        for i,count in enumerate(counts):
            yield from h.click(named(rows('StatGroups')[i],'Action'))
            listing=rows('AdditionalStats');assert len(listing)==count,(i,len(listing),count)
            values=[str(named(x,'Name').get_text()) for x in listing];allnames.extend(values);groupnames.append(values)
            if i in (1,6,7):shot('Inventory_Group'+str(i));yield .15
            yield from h.click(named(root,'GroupBack'))
        case('inventory.coverage',len(allnames)==50 and len(set(allnames))==50 and not any('그로기' in x for x in allnames) and any('대기시간' in x for x in groupnames[1]) and any('이동 속도' in x for x in groupnames[6]))
        yield from h.key('Escape');case('inventory.navigation',len(rows('PrimaryStats'))==12)
        current=rows('PrimaryStats')[0];font=named(current,'Name').get_editor_property('font')
        case('inventory.currency_fonts',style.get_editor_property('stat_icons')[u.ARStatType.MONEY]==images['service.money'] and font.font_object in [style.font,style.small_font,style.heading_font])
        slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(weapon.get_instance_id()))
        yield from h.click(slot);case('inventory.equipment','엑스칼리버' in str(named(root,'Name').get_text()))
        yield from h.key('Escape');yield from h.key('Escape')
        prior=p.get_max_passive_relic_count();apply(u.ARStatType.MAX_PASSIVE_RELIC_COUNT,2);yield .1
        ui.open_screen(u.ARUIScreen.INVENTORY,p);yield .3;root=connection.get_root()
        case('inventory.capacity',str(prior+2) in str(named(root,'Capacity').get_text()))
        yield from h.key('Escape')
    if 'hud' in SUITES:
        n=lambda k:named(hud,k);cells=n('SkillStrip').get_all_children();activecells=n('ActiveSkillStrip').get_all_children()
        backing=rect(n('HealthBacking'));frame=rect(n('HealthFrame'));before=rect(n('HealthTrack'))[2]
        apply(u.ARStatType.MAX_HEALTH,100);yield .15
        case('hud.resources',backing[2]==22 and backing[3]==frame[3]==14 and backing[0]+backing[2]<frame[0] and rect(n('HealthTrack'))[2]>before)
        glyphs=[named(x,'InputIcon').get_editor_property('brush').resource_object for x in cells]
        (O/'input-hints.json').write_text(json.dumps([dict(input=str(named(x,'Input').get_text()),glyph=g.get_path_name() if g else None) for x,g in zip(cells,glyphs)],indent=2),encoding='utf-8')
        case('hud.input_glyphs',images['input.mouse.right'] in glyphs and images['input.shift.left'] in glyphs and images['input.mouse.left']!=images['input.mouse.right'] and images['input.shift.left']!=images['input.shift.right'])
        shadow=rect(n('CompactBackdrop'));effects_at=rect(n('RunEffectIcons'))
        case('hud.skill_background',visible(n('CompactBackdrop')) and visible(n('CompactDivider')) and shadow[0]+shadow[2]<effects_at[0] and len(cells)==4 and len(activecells)==2)
        apply(u.ARStatType.ATTACK_POWER,1,10,u.ARStatEffectDisplay.BUFF,'UI강화');apply(u.ARStatType.MOVE_SPEED,-1,12,u.ARStatEffectDisplay.DEBUFF,'UI약화')
        yield .2;effects=n('RunEffectIcons').get_all_children();t=named(effects[0],'Remaining');percent=t.get_editor_property('percent')
        case('hud.effects',str(named(effects[0],'Count').get_text())=='1' and rect(named(effects[0],'Count'))[0]>=16)
        yield .4;case('hud.background_stable',rect(n('CompactBackdrop'))==shadow and t.get_editor_property('percent')<percent)
        assert weapon.set_item_skill_cooldown('TorchLight',2);yield .15
        shift=next(x for x in cells if named(x,'InputIcon').get_editor_property('brush').resource_object==images['input.shift.left']);mask=named(shift,'CooldownMask');first=mask.get_editor_property('percent');yield .35
        case('hud.cooldown',mask.get_editor_property('percent')<first and not named(shift,'Icon').get_is_enabled())
        shot('HUD_Cooldown');yield 2
        assert h.Q.set_mouse_capture_mode(w,2);h.K.input_player_key(w,'LeftShift',True);yield .45
        case('hud.popup',len(n('WeaponStateHost').get_all_children())>0);shot('HUD_Popup');yield .15;h.K.input_player_key(w,'LeftShift',False);yield .3
        ui.open_screen(u.ARUIScreen.INVENTORY,p);yield .25;hidden=hud.get_render_opacity()==0;yield from h.key('Escape');yield .15
        case('hud.screen_restore',hidden and hud.get_render_opacity()==1)
        weapon=equip('SealedCaliburn');yield .25;weapon_shrank=rect(n('CompactBackdrop'))[2]<shadow[2]
        with_actives=rect(n('CompactBackdrop'))
        for item in actives:load.destroy_owned_relic(item.get_instance_id(),u.ARLoadoutItemKind.ACTIVE_RELIC)
        yield .3
        case('hud.composition',weapon_shrank and len(n('ActiveSkillStrip').get_all_children())==0 and rect(n('CompactBackdrop'))[3]<with_actives[3])
        for handle in mods:u.ARStatsBlueprintLibrary.remove_stat_modifier(p,handle)
        weapon=equip('Excalibur');yield .3
        view=h.H.get_camera_rect(hud);inside=True
        for key in ['HealthFrame','ManaFrame','StaminaFrame','SkillStrip','MiniMap']:
            r=h.H.get_widget_rect(n(key));inside &= r.x>=view.x-2 and r.y>=view.y-2 and r.x+r.z<=view.x+view.z+2 and r.y+r.w<=view.y+view.w+2
        case('hud.viewport',inside);shot('HUD_Final');yield .3
    if 'tone' in SUITES:
        from ui_tone_checks import check_tone
        yield from check_tone(h,hud,p,style,apply,shot,case,O)
    if 'followup' in SUITES:
        from ui_followup_checks import check_followup
        yield from check_followup(h,hud,p,style,shot,case,O)
    assert {x['id'] for x in CASES}==expected(SUITES)
h.suite=suite
