"""Weapon-owned read-only UI publication. No action, cost, damage or timing rule changes."""
from pathlib import Path
import json,os,sys,shutil,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
R={'success':False,'saved':[]}
def backup(asset):
    rel=asset.get_path_name().split('.')[0].replace('/Game/','Content/')+'.uasset';target=P.parent/'_Backups/HUD_Left_20261103'/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(P/rel,target)
def signatures(asset):
    return {gr.get_name():sorted(json.dumps({'name':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in a.G.get_graph_editor(gr).list_all_nodes()) for gr in a.B.list_graphs(asset)}
def state(g,suffix,current,maximum):
    g.api('ARLoadoutItemInstance.SetItemUIState',StateId='(TagName="Item.State.Excalibur.'+suffix+'")',CurrentValue=current,MaximumValue=maximum)
try:
    runtime=a.bp('Runtime');backup(runtime);before=signatures(runtime)
    g=a.Graph(runtime,'PublishRunHUDState');steps=g.sequence(3)
    g.at(steps[0]);state(g,'Lightning',g.get('Lightning'),g.get('MaximumLightning'))
    g.branch(g.get('HasMagicSwords'));state(g,'MagicSwords',g.array_length(g.get('HeldSwords')),4)
    for index,suffix,kind in [(1,'Charging',21),(2,'Casting',31)]:
        g.at(steps[index]);g.branch(g.get('HasChargedTorch' if kind==21 else 'HasInheritance'))
        state(g,suffix,0,3 if kind==21 else 1.4)
        g.branch(g.valid(g.get('Execution')));execution=g.cast(g.get('Execution'),'Attack')
        g.branch(g.no(g.get('Finished',execution,'Attack')));g.branch(g.eq(g.get('Kind',execution,'Attack'),kind))
        age=g.sub(g.now(),g.get('StartTime',execution,'Attack'))
        if kind==21:
            g.branch(g.no(g.get('Released',execution,'Attack')))
            state(g,suffix,g.math('FClamp',Value=age,Min=.001,Max=3),3)
        else:
            duration=g.get('EndTime',execution,'Attack')
            state(g,suffix,g.math('FMax',A=g.sub(duration,age),B=0),duration)
    a.compile_bp(runtime)
    changed=[name for name,sig in signatures(runtime).items() if before.get(name)!=sig]
    assert changed==['PublishRunHUDState'],changed
    a.save(runtime);R['saved'].append(runtime.get_path_name());R['only_changed_graphs']=changed
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family);backup(da)
        before=unreal.ARRunUIAuthoringLibrary.definition_gameplay_snapshot(da)
        defs=list(da.get_editor_property('ui_state_display_definitions'))
        for d in defs:
            if str(unreal.GameplayTagLibrary.get_tag_name(d.state_id)).endswith('.Recharge'):d.set_editor_property('hud_skill_id','KnightSwordsmanship')
        for suffix,label,seconds in [('Charging','2S 차징',False),('Casting','계승 시전',True)]:
            if suffix=='Charging' and family=='SealedCaliburn':continue
            if suffix=='Casting' and family!='Excalibur':continue
            tag=unreal.GameplayTag();assert tag.import_text('(TagName="Item.State.Excalibur.'+suffix+'")')
            d=next((x for x in defs if str(unreal.GameplayTagLibrary.get_tag_name(x.state_id)).endswith('.'+suffix)),None)
            if d is None:d=unreal.ARUIStateDisplayDefinition();defs.append(d)
            for key,value in [('state_id',tag),('display_name',unreal.Text(label)),('hud_short_label',unreal.Text(label)),('hud_line',2),('hud_hide_when_zero',True),('hud_time_seconds',seconds),('display_type',unreal.ARItemUIStateDisplayType.GAUGE)]:d.set_editor_property(key,value)
        da.set_editor_property('ui_state_display_definitions',defs)
        after=unreal.ARRunUIAuthoringLibrary.definition_gameplay_snapshot(da)
        core=lambda value:[line for line in value.splitlines() if not line.startswith('UIStateDisplayDefinitions=')]
        assert core(before)==core(after),'Combat definition changed '+family
        a.save(da);R['saved'].append(da.get_path_name())
    R['success']=True
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','LeftHUDPhases')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
