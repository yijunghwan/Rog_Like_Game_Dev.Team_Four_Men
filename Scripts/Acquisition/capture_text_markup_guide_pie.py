"""Capture the real 0.6.1 RichText renderer for documentation; no asset is saved."""
from pathlib import Path
import sys, json, os, unreal as u
P=Path(u.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
SAMPLE='''<강조>문법 표시 예시</>
<물리>물리 피해</> · <화염>화염 피해</>
<마법>마법 피해</> · <회복>체력 회복</>
<img id="골드"/> 골드 · <img id="회복"/> 회복 · <img id="마법검"/> 마법검
<강조>공성 세트 · <세트개수 태그="Set.S07"/>/4</>
<세트 태그="Set.S07" 필요="2">2개 효과: 활성 여부 표시</>
<세트 태그="Set.S07" 필요="4">4개 효과: 활성 여부 표시</>'''
DIALOGUE='<img id="골드"/> <강조>골드</>를 준비하셨군요. <회복>축복</>을 골라 보세요.'
evidence=dict(sample=SAMPLE,dialogue=DIALOGUE,captures=[],saved_assets=0)

def acquire(index):
    da=u.load_asset(f'/Game/Game/Objects/Items/Relics/Passive/N{index:03}/Data/DA_Relic_N{index:03}')
    load=h.state['player'].get_loadout_component();pending=load.begin_loadout_acquisition(da)
    item,status=load.commit_loadout_acquisition(pending.token)
    h.ck(bool(item) and status.result==u.ARRequestResult.SUCCESS,'실제 유물 장착 '+str(index))
    return item

def suite():
    yield from f.settled()
    p=h.state['player'];c=p.get_component_by_class(u.ARRunUIComponent);ui=p.get_ui_manager_component()
    p.set_max_passive_relic_count(20)
    style=c.get_editor_property('Style')
    evidence['colors']={str(k):[v.r,v.g,v.b,v.a] for k,v in style.get_editor_property('description_colors').items()}
    item=acquire(16)
    definition=item.get_item_definition()
    original_description=definition.get_editor_property('detailed_description')
    definition.set_editor_property('detailed_description',u.Text(SAMPLE))
    h.ck(ui.open_screen(u.ARUIScreen.INVENTORY,p).result==u.ARRequestResult.SUCCESS,'인벤토리 실제 열기')
    yield .4
    root=c.get_root();slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(item.get_instance_id()))
    yield from h.click(slot)
    for count in (1,4):
        if count==4:
            for index in (17,18,19):acquire(index)
            yield .5
        root=c.get_root();body=h.named(root,'Copy')
        h.ck(isinstance(body,u.ARRunRichText),'실제 Designer RichText 본문')
        # The normal item detail update calls the native RichText renderer.
        # Only this owned editor process sees the sample description; it is never saved.
        yield .3
        rendered=str(body.get_text())
        h.ck('<세트 태그=' not in rendered and '<세트개수' not in rendered,'조건 문법 실제 평가 '+str(count))
        h.ck(('세트미활성' if count==1 else '세트활성') in rendered,'세트 색상 실제 평가 '+str(count))
        filename='MarkupGuide_Set'+str(count)
        h.shot(filename);yield .15
        evidence['captures'].append(dict(name=filename,count=count,rendered=rendered))
    definition.set_editor_property('detailed_description',original_description)
    c.force_close();yield .2
    npc=f.spawn('Shrine');dialogue=npc.get_component_by_class(u.ARDialogueComponent)
    h.ck(bool(dialogue),'NPC 실제 대사 컴포넌트')
    dialogue.set_editor_property('definition',None);dialogue.set_editor_property('rules',[])
    dialogue.set_editor_property('default_line',u.Text(DIALOGUE))
    yield from f.open_f(npc)
    root=c.get_root();body=h.named(root,'Dialogue')
    h.ck(isinstance(body,u.ARRunRichText),'실제 NPC RichText 대사')
    h.ck('골드' in str(body.get_text()) and '<img id=' in str(body.get_text()),'대사 색상과 그림 평가')
    h.shot('MarkupGuide_NPC');yield .2
    evidence['captures'].append(dict(name='MarkupGuide_NPC',rendered=str(body.get_text())))
    c.force_close();yield .2
    (h.O/(os.environ.get('AR_UI_RUN_NAME','MarkupGuide')+'-evidence.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')

h.suite=suite
