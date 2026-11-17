"""Migrate the saved player/style and author a real, editable BP floor handler.

Run once after a full Editor build. Does not write maps, NPCs, or native floor policy.
"""
from pathlib import Path
import json,sys,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/PassiveCapacity_20261117';O.mkdir(exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import Graph,V,declare,put,pin,compile_bp
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;E=unreal.EditorAssetLibrary
R={'success':False,'saved':[]}
def save(bp):
    assert E.save_loaded_asset(bp,False),bp.get_path_name()
    R['saved'].append(bp.get_path_name())
def var(bp,name,default):
    ed=G.get_graph_editor(B.find_event_graph(bp))
    try: unreal.get_default_object(B.generated_class(bp)).get_editor_property(name)
    except Exception:
        assert ed.add_member_variable(name,B.get_basic_type_by_name('int'),str(default))
    B.set_blueprint_variable_category(bp,name,'진행|패시브 유물칸')
try:
    player=unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel');assert player
    compile_bp(player)
    p=unreal.get_default_object(B.generated_class(player))
    stats=p.get_stats_component();base=dict(stats.get_editor_property('base_stats'))
    base[unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT]=3.0
    stats.set_editor_property('base_stats',base)
    assert p.get_max_passive_relic_count()==3
    save(player)
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');assert style
    names=dict(style.get_editor_property('stat_names'));names[unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT]=unreal.Text('최대 패시브 유물 수')
    desc=dict(style.get_editor_property('stat_descriptions'))
    desc[unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT]=unreal.ARRunStatDescription(
        summary=unreal.Text('보유할 수 있는 패시브 유물의 최대 개수입니다.'),
        detail=unreal.Text('소수점 이하는 버리고 최소 0입니다. 한도가 줄어도 기존 유물은 유지하며 신규 획득만 제한합니다. 기본값은 플레이어 Stats Component, 층당 증가량은 BP_RoomManager에서 설정합니다.'))
    style.set_editor_property('stat_names',names);style.set_editor_property('stat_descriptions',desc);save(style)

    manager=unreal.load_asset('/Game/Game/Maps/System/BP_RoomManager');assert manager
    var(manager,'마지막_처리_층',0);var(manager,'층당_추가_패시브칸',2)
    B.set_blueprint_variable_instance_editable(manager,'층당_추가_패시브칸',True)
    compile_bp(manager)
    fn='패시브칸_층변경처리'
    if fn not in [x.get_name() for x in B.list_graphs(manager)]:declare(manager,fn,{'현재층':'int'})
    compile_bp(manager)
    g=Graph(manager,fn)
    number=g.input('현재층');last=g.get('마지막_처리_층')
    previous=g.math('Greater_IntInt',A=last,B=0)
    advanced=g.math('Greater_IntInt',A=number,B=last)
    skip=g.branch(g.yes(previous,advanced))
    who=V(g.engine('GameplayStatics.GetPlayerCharacter',PlayerIndex=0))
    no_player=g.branch(g.valid(who))
    make=g.action('Utilities|Struct|MakeARStatModifierSpec',StatType='MaxPassiveRelicCount',Operation='PermanentFlat',Value=g.get('층당_추가_패시브칸'))
    applied=g.api('ARStatsBlueprintLibrary.ApplyStatModifier',Target=who,Spec=V(make,'ARStatModifierSpec'))
    failed=g.branch(V(applied,'bSuccess'))
    g.set('마지막_처리_층',number);g.result()
    g.at(skip);g.set('마지막_처리_층',number);g.result()
    g.at(no_player);g.result();g.at(failed);g.result()
    for i,n in enumerate(g.ed.list_all_nodes()):n.set_node_pos(unreal.IntPoint((i//4)*400,(i%4)*240))
    g.ed.add_comment_to_nodes('실제 다음 층에서만 +N. 시작층·중복은 증가 없음. N은 클래스 기본값에서 조정.',g.ed.list_all_nodes(),40)
    compile_bp(manager)
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
    components=[lib.get_object_for_blueprint(lib.get_data(h),manager) for h in sub.k2_gather_subobject_data_for_blueprint(manager)]
    runtime=next(c for c in components if isinstance(c,unreal.ARMapRuntimeComponent))
    ed=G.get_graph_editor(B.find_event_graph(manager))
    event=ed.add_component_bound_event_node(runtime,'OnFloorChanged');assert event
    links=pin(event,'then',True).list_connected_pins()
    # A migration must not silently disconnect a designer's pre-existing handler.
    if not links:
        call=ed.add_call_function_node(B.generated_class(manager).get_path_name()+'.'+fn)
        put(call,'현재층',V(event,'FloorNumber'));assert pin(event,'then',True).try_create_connection(pin(call,'execute'))
        event.set_node_pos(unreal.IntPoint(10000,0));call.set_node_pos(unreal.IntPoint(10400,0))
        ed.add_comment_to_nodes('층 변경 완료 → 패시브칸 증가 (시작층·중복 제외)',[event,call],40)
    else:
        # Never replace an existing designer's dispatcher connection on a rerun.
        R['existing_floor_binding_preserved']=True
    compile_bp(manager);save(manager)
    R.update(success=True,player_base=3,bp_increment=2,floor_graph=fn,runtime_template=runtime.get_path_name())
except Exception:
    R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/'apply-result.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
if not R['success']:raise RuntimeError(R['error'])
