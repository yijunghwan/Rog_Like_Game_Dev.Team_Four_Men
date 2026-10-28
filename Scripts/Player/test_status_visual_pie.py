import json,re,time,traceback
from pathlib import Path
import unreal
OUT=Path(unreal.Paths.project_saved_dir())/'PlayerStatusVisualTest'/'status_test.json'
OUT.parent.mkdir(parents=True,exist_ok=True)
S={'phase':'waiting','start':time.monotonic(),'checks':[],'states':{},'graphs':{}}
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
def ck(ok,name):
    S['checks'].append({'name':name,'ok':bool(ok)})
    if not ok:raise AssertionError(name)
def prop(o,n):return o.get_editor_property(n)
def snap(name):
    p=S['p'];hud=p.get_ui_manager_component().get_hud_snapshot()
    status=[]
    for v in prop(hud,'StatusEffects'):
        d=prop(v,'Definition')
        status.append({'tag':str(prop(v,'StatusTag')),'name':str(prop(d,'DisplayName')) if d else None,'icon':str(prop(d,'Icon')) if d else None})
    stat=[{'name':str(prop(v,'DisplayName')),'icon':str(prop(v,'Icon')),'source':str(prop(v,'SourceId'))} for v in prop(hud,'StatEffects')]
    sprite=prop(p,'sprite');color=prop(sprite,'sprite_color')
    visible=[]
    for x in p.get_components_by_class(unreal.PaperFlipbookComponent):
        if x.is_visible() and x.get_flipbook(): visible.append(x.get_flipbook().get_name())
    expected={'stun':'FB_Status_stun','root':'FB_Status_root','armor':'FB_Status_armor','cc_immunity':'FB_Status_cc'}
    if name in expected:ck(expected[name] in visible,name+' 이펙트 표시')
    if name=='shield':ck('FB_Status_shield' in visible,'실드 표시')
    if name=='after_shield':ck('FB_Status_shield' not in visible,'실드 제거 후 표시 정리')
    if name=='armor_plus_cc_immunity':ck('FB_Status_armor' in visible and 'FB_Status_cc' in visible,'두 오라 동시 표시')
    if name in ('invulnerability','inv_overlap'):ck(visible.count(sprite.get_flipbook().get_name())==5,name+' 무적 실루엣 4방향 출력')
    if name=='inv_after':ck(visible.count(sprite.get_flipbook().get_name())==1,'모든 무적 종료 후 테두리 제거')
    if name in ('evasion','roll'):ck(color.a<.9,name+' 반투명')
    if name=='after_roll':ck(color.a>.99,'구르기 후 불투명 복원')
    S['states'][name]={'invulnerability':p.get_stats_component().has_guaranteed_invulnerability(),'evasion':p.get_stats_component().has_guaranteed_evasion(),'armor':p.get_stagger_component().is_super_armor_active(),'cc_immunity':p.get_status_effect_component().is_cc_immunity_active(),'motion':str(prop(p,'VisualMotion')),'sprite_color':str(color),'hud_status':status,'hud_stats':stat,'visible_flipbooks':visible,'flipbook_components':[x.get_name() for x in p.get_components_by_class(unreal.PaperFlipbookComponent)]}
def suite():
    p=S['p'];st=p.get_stats_component();cc=p.get_status_effect_component();sg=p.get_stagger_component()
    snap('baseline')
    for kind,label in [(unreal.ARCrowdControlType.STUN,'stun'),(unreal.ARCrowdControlType.ROOT,'root')]:
        handle,ok,*rest=unreal.ARCombatBlueprintLibrary.apply_crowd_control(p,kind,4.,False,unreal.ARSourceInfo())
        ck(ok,label+' 적용');yield .2;snap(label);ck(cc.remove_status_effect(handle),label+' 제거');yield .15
    modifier=unreal.ARStatModifierSpec();modifier.set_editor_property('stat_type',unreal.ARStatType.OVERALL_DAMAGE_REDUCTION);modifier.set_editor_property('duration',4.);modifier.set_editor_property('bGuaranteeInvulnerability',True)
    inv,ok=st.add_stat_modifier(modifier);ck(ok,'무적 적용');yield .15;snap('invulnerability'); inv2,ok=st.add_stat_modifier(modifier);ck(ok,'두번째 무적 적용');ck(st.remove_stat_modifier(inv),'첫 무적 제거');yield .15;snap('inv_overlap');ck(st.remove_stat_modifier(inv2),'마지막 무적 제거');yield .15;snap('inv_after')
    modifier=unreal.ARStatModifierSpec();modifier.set_editor_property('stat_type',unreal.ARStatType.EVASION);modifier.set_editor_property('duration',4.);modifier.set_editor_property('bGuaranteeEvasion',True)
    ev,ok=st.add_stat_modifier(modifier);ck(ok,'확정 회피 적용');yield .15;snap('evasion');ck(st.remove_stat_modifier(ev),'회피 제거')
    armor,ok=sg.add_super_armor(unreal.ARSuperArmorSpec());ck(ok,'슈퍼아머 적용');yield .15;snap('armor')
    imm,ok=cc.add_cc_immunity(unreal.ARCCImmunitySpec());ck(ok,'CC 면역 적용');yield .15;snap('armor_plus_cc_immunity')
    ck(sg.remove_super_armor(armor),'슈퍼아머 제거');yield .15;snap('cc_immunity');ck(cc.remove_cc_immunity(imm),'CC 면역 제거')
    yield .15
    sh=unreal.ARShieldSpec();sh.set_editor_property('amount',25.);handle,ok=p.get_health_component().apply_shield(sh);ck(ok,'실드 적용');yield .15;snap('shield');p.get_health_component().remove_shield(handle);yield .15;snap('after_shield')
    yield .2
    ck(p.try_start_roll(True),'실제 구르기 시작');yield .05;snap('roll')
    yield 1.;snap('after_roll')
def finish(ok,error=None):
    if S['phase']=='ending':return
    S.update(phase='ending',success=ok,error=error);level.editor_request_end_play()
def tick(dt):
    if S.get('busy'):return
    if S['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            S['phase']='done';OUT.write_text(json.dumps({k:v for k,v in S.items() if k in ('success','error','checks','states','graphs')},ensure_ascii=False,indent=2),encoding='utf8')
            unreal.unregister_slate_post_tick_callback(callback);unreal.SystemLibrary.quit_editor()
        return
    S['busy']=True
    try:
        if time.monotonic()-S['start']>150:raise RuntimeError('PIE timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if S['phase']=='waiting':
            p=unreal.GameplayStatics.get_player_character(w,0)
            if not p:return
            ck('BP_Player_Pixel' in p.get_class().get_path_name(),'실제 픽셀 플레이어')
            S.update(p=p,phase='testing',suite=suite(),deadline=0)
        if time.monotonic()<S['deadline']:return
        S['deadline']=time.monotonic()+next(S['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:S['busy']=False
try:
    bp=unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
    for graph in unreal.BlueprintEditorLibrary.list_graphs(bp):
        nodes=[]
        for node in unreal.BlueprintGraphEditor.get_graph_editor(graph).list_all_nodes():
            title=str(node.get_node_title())
            if re.search('immune|invul|evasion|armor|status|sprite.?color|material|stagger|무적|회피|면역|기절|속박|아머',title,re.I):nodes.append(title)
        if nodes:S['graphs'][graph.get_name()]=nodes
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/Game/Maps/Main/LevelTestXY')
    callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
except Exception:
    OUT.write_text(json.dumps({'success':False,'error':traceback.format_exc(),'graphs':S['graphs']},ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
