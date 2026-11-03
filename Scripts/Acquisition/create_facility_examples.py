"""Create only new service examples; never resave original NPCs, maps, or user settings."""
from pathlib import Path
import json,unreal
P=Path(unreal.Paths.project_dir()).resolve()
print('\n'.join((P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]))
ROOT='/Game/Game/Maps/Facilities/Services';O=P/'Saved/NPCServices_20261103';O.mkdir(exist_ok=True)
TOOLS=unreal.AssetToolsHelpers.get_asset_tools();created=[]
def newpath(name):
    path=ROOT+'/'+name
    if unreal.EditorAssetLibrary.does_asset_exist(path):raise RuntimeError('기존 에셋은 덮어쓰지 않음: '+path)
    return path
def icon(key):return unreal.load_asset('/Game/Game/UI/Art/T_service_'+key)
def group(key,name,kind,minimum,maximum,low,high):
    g=unreal.ARShopGroup();g.id=key;g.name=name;g.kind=kind;g.minimum=minimum;g.maximum=maximum
    g.price=unreal.ARMoneyRange(minimum=low,maximum=high);g.weight=1;return g
def rules():
    out=[]
    for key,event,line in [('Welcome','열기','필요한 것이 있으면 천천히 살펴보세요.'),('Done','구매성공','좋은 선택이에요.'),('Evolution','진화성공','검에 잠든 힘이 한 겹 깨어났어요.'),('Healing','회복성공','다시 나아갈 힘이 생겼군요.'),('Removal','제거성공','내려놓은 자리에는 새로운 길이 열릴 거예요.'),('Gift','선물성공','지금은 부족한 것이 없군요. 이것을 받아주세요.')]:
        r=unreal.ARDialogueRule();r.id=key;r.event=event;r.lines=[line];out.append(r)
    r=unreal.ARDialogueRule();r.id='Used';r.event='열기';r.priority=10;r.lines=['이번 축복은 이미 받으셨군요. 다음 여정을 응원할게요.']
    c=unreal.ARDialogueCondition();c.value=unreal.ARDialogueValue.USED;c.number=1
    g=unreal.ARDialogueConditionGroup();g.conditions=[c];r.groups=[g];out.append(r)
    r=unreal.ARDialogueRule();r.id='NoGold';r.event='실패';r.priority=20;r.lines=['골드가 조금 부족하네요. 나중에 다시 와도 괜찮아요.']
    c=unreal.ARDialogueCondition();c.value=unreal.ARDialogueValue.RESULT_REASON;c.key='NotEnoughMoney';c.number=1
    g=unreal.ARDialogueConditionGroup();g.conditions=[c];r.groups=[g];out.append(r)
    return out
unreal.EditorAssetLibrary.make_directory(ROOT)
factory=unreal.DataAssetFactory();factory.set_editor_property('data_asset_class',unreal.ARDialogueDefinition)
path=newpath('DA_NPCDialogue_Example')
dialog=TOOLS.create_asset(path.rsplit('/',1)[-1],ROOT,None,factory);dialog.set_editor_property('Rules',rules())
unreal.EditorAssetLibrary.save_loaded_asset(dialog);created.append(path)
for original,name,title,speaker,portrait in [
    ('Fox','BP_ServiceShop_Example','여우의 잡화점','여우 상인','shop'),
    ('Lake','BP_ServiceEvolution_Example','호수의 진화','호수의 요정','evolution'),
    ('Stag','BP_ServiceShrine_Example','고요한 성소','성소의 수호자','shrine')]:
    path=newpath(name);bp=unreal.EditorAssetLibrary.duplicate_asset('/Game/Game/Maps/Facilities/BP_'+original+'Facility',path)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp);cdo=unreal.get_default_object(unreal.load_class(None,path+'.'+name+'_C'))
    s=cdo.get_editor_property('Services');d=cdo.get_editor_property('Dialogue')
    if s.get_outer()!=cdo or d.get_outer()!=cdo:raise RuntimeError('사본의 고유 컴포넌트가 아니므로 변경 중단')
    cdo.modify();s.modify();d.modify();bp.modify()
    s.set_editor_property('Title',title);s.set_editor_property('Speaker',speaker)
    s.set_editor_property('Portrait',unreal.load_asset('/Game/Game/UI/Art/T_npc_portrait_'+portrait))
    d.set_editor_property('Definition',dialog)
    if original=='Fox':
        groups=[]
        for tier,low,high,minimum,maximum in [('T3',60,90,1,3),('T2',110,140,0,2),('T1',180,220,0,1)]:
            g=group(tier,tier+' 유물',unreal.ARShopProduct.RELIC,minimum,maximum,low,high)
            tag=unreal.GameplayTag();tag.import_text('(TagName="Item.Type.PassiveRelic")')
            f=g.relic_filter;f.type_filter=tag;f.tags=[tier];g.relic_filter=f;groups.append(g)
        g=group('Stat','무작위 강화',unreal.ARShopProduct.RANDOM_STAT,1,1,90,110);g.icon=icon('stat');g.description='구매 즉시 무작위 영구 강화를 받습니다.'
        candidates=[]
        for id_,label,stat,value in [('HP','최대 체력 +10',unreal.ARStatType.MAX_HEALTH,10),('Power','공격력 +5',unreal.ARStatType.ATTACK_POWER,5)]:
            st=unreal.ARRewardStatDefinition();st.reward_id=id_;st.name=label;st.description=label;st.icon=icon('stat')
            mod=st.modifier;mod.stat_type=stat;mod.value=value;st.modifier=mod;candidates.append(st)
        g.stats=candidates;groups.append(g)
        g=group('Remove','유물 제거기',unreal.ARShopProduct.REMOVAL,1,1,50,70);g.icon=icon('remove');g.description='패시브 하나를 선택하여 파괴합니다. 최종 확정 때만 결제합니다.';groups.append(g)
        g=group('Chest','보상 상자',unreal.ARShopProduct.CHEST,1,1,130,160)
        wood=unreal.load_class(None,'/Game/Game/Maps/Rewards/BP_RewardChest_Wood.BP_RewardChest_Wood_C')
        g.icon=unreal.get_default_object(wood).get_editor_property('ClosedSprite').get_editor_property('SourceTexture')
        g.chest_class=unreal.load_class(None,'/Game/Game/Maps/Rewards/BP_ChestSelector_Example.BP_ChestSelector_Example_C');g.description='근처에 보상 상자를 만듭니다. 대화를 마친 뒤 F로 여세요.';groups.append(g)
        g=group('Gold','행운의 주머니',unreal.ARShopProduct.RANDOM_GOLD,1,1,20,30);g.gold=unreal.ARMoneyRange(minimum=10,maximum=60);g.icon=icon('money');g.description='10~60 골드 중 하나를 얻습니다. 상점 추첨에 행운은 적용되지 않습니다.';groups.append(g)
        settings=s.get_editor_property('Settings');settings.groups=groups;settings.offer_count=6;s.set_editor_property('Settings',settings)
    unreal.EditorAssetLibrary.save_loaded_asset(bp);created.append(path)
(O/'example-assets.json').write_text(json.dumps(created,ensure_ascii=False,indent=2),encoding='utf-8')
print('Created new examples:',created)
