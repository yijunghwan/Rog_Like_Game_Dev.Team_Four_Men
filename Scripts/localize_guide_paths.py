"""Move guide folders/HTML to Korean names and update local documentation references.
MD/CSS/JS filenames and gameplay assets are preserved. Existing files are backed up.
"""
from pathlib import Path
import hashlib, json, re, shutil

ROOT = Path(__file__).resolve().parents[1]
(ROOT/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:8]
GUIDES = ROOT/'Docs/Guides'
OUT = ROOT/'Saved/GuideKoreanNames_20261107'
FOLDERS = {'common':'공통', 'environment':'맵환경', 'hhc':'적제작', 'nsh':'아이템제작',
           'precautions':'주의사항', 'assets':'공통자료'}
INNER_FOLDERS = {'bp_structure':'블루프린트구조'}
NAMES = {
 'BASIC_CONTROLS_GUIDE_KO.html':'기본조작_키배치_참고서.html',
 'BLUEPRINT_NODE_SEARCH_KO.html':'전체_블루프린트_노드검색.html',
 'CC_STAGGER_GUIDE_KO.html':'군중제어_경직_참고서.html',
 'DAMAGE_NODES_FORMULA_GUIDE_KO.html':'피해_회복_노드와공식.html',
 'OBJECT_STAT_GUIDE_KO.html':'객체별_스탯_가이드.html',
 'TEXT_MARKUP_AND_DIALOGUE_GUIDE_KO.html':'아이템설명_대사_문법안내.html',
 'UI_DESIGNER_EDITING_KO.html':'위젯_디자이너_편집안내.html',
 'ENEMY_SPAWN_GUIDE_KO.html':'적소환_확률_참고서.html',
 'ITEM_PICKUP_SPAWN_GUIDE_KO.html':'아이템_유물_픽업소환.html',
 'ITEM_SEARCH_GUIDE_KO.html':'아이템_검색_필터_추첨.html',
 'MAP_CONTENT_CREATION_GUIDE_KO.html':'층_방_소환_제작가이드.html',
 'MAP_VISUAL_AUTHORING_GUIDE_KO.html':'방을보면서_배치하는방법.html',
 'NPC_SERVICE_GUIDE_KO.html':'상점_진화_성소_대사_제작안내.html',
 'SET_DESCRIPTION_CURSOR_GUIDE_KO.html':'유물세트_설명과_도트커서.html',
 'WORLD_REWARD_CHEST_GUIDE_KO.html':'월드_보상상자_제작안내.html',
 'ENEMY_ACTION_GUIDE_KO.html':'적_액션_공격_참고서.html',
 'ENEMY_BASE_BUILD_STEPS_KO.html':'기본적_고블린_제작순서.html',
 'ENEMY_BLUEPRINT_CREATION_GUIDE_KO.html':'적_블루프린트_제작가이드.html',
 'ENEMY_DETAILS_GUIDE_KO.html':'적_상속과_디테일설정.html',
 'ENEMY_MOVEMENT_GUIDE_KO.html':'적_이동_내비메시_참고서.html',
 'ITEM_ASSET_CREATION_GUIDE_KO.html':'아이템_데이터에셋_제작가이드.html',
 'RELIC_CONTENT_REFERENCE_KO.html':'구현유물_132종_상세설명.html',
 'RELIC_RUNTIME_BLUEPRINT_NODE_GUIDE_KO.html':'아이템_런타임_기본참고서.html',
 'SKILL_RUNTIME_ACTION_GUIDE_KO.html':'아이템_스킬_런타임참고서.html',
 'ACTION_LIFECYCLE_GUIDE_KO.html':'액션핸들_생명주기_정리책임.html',
 'ENEMY_MOVEMENT_CHECKLIST_KO.html':'적_이동_주의점과진단.html',
 'SKILL_PRIORITY_GUIDE_KO.html':'스킬_우선순위_비용처리.html',
 'STAT_MODIFIER_LIFECYCLE_GUIDE_KO.html':'스탯조작_노드와생명주기.html',
 'TIME_GROUP_GUIDE_KO.html':'시간그룹_선택과주의점.html',
}

def translated(path):
    rel = path.relative_to(GUIDES)
    parts = list(rel.parts)
    for index in range(len(parts)-1):
        parts[index]=FOLDERS.get(parts[index],INNER_FOLDERS.get(parts[index],parts[index]))
    parts[-1]=NAMES.get(parts[-1],parts[-1])
    return GUIDES.joinpath(*parts)

def backup(path):
    dest=OUT/'Before'/path.relative_to(ROOT)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists(): shutil.copy2(path,dest)

def rewrite(text, guide_context=False):
    # File basenames are unique and can occur as relative links or generator outputs.
    for old,new in NAMES.items(): text=text.replace(old,new)
    for old,new in {**FOLDERS,**INNER_FOLDERS}.items():
        for sep in ('/', '\\'):
            text=text.replace('Docs'+sep+'Guides'+sep+old, 'Docs'+sep+'Guides'+sep+new)
        text=text.replace('../'+old+'/', '../'+new+'/')
        text=text.replace('Guides/'+old+'/', 'Guides/'+new+'/')
        # Relative path literals, HTML attributes, and URL lists; not code identifiers.
        text=re.sub(r'([\'"(])'+re.escape(old)+r'/',lambda m:m[1]+new+'/',text)
        text=re.sub(r"(/\s*['\"])"+re.escape(old)+r"(['\"]\s*/)",lambda m:m[1]+new+m[2],text)
    return text

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'migration.json').exists():
        print('Migration already completed; existing edited guides are preserved.')
        return
    backup_guides=OUT/'Before/Docs/Guides'
    # Resume a partially completed move using the original, verified backup paths.
    original=([GUIDES/p.relative_to(backup_guides) for p in backup_guides.rglob('*') if p.is_file()]
              if backup_guides.exists() else [p for p in GUIDES.rglob('*') if p.is_file()])
    moves={p:translated(p) for p in original}
    assert len(set(moves.values()))==len(moves)
    for src,dst in moves.items():
        assert src.resolve().is_relative_to(GUIDES.resolve())
        assert dst.resolve().is_relative_to(GUIDES.resolve())
        if src!=dst and src.exists(): assert not dst.exists(),dst
        if src.exists(): backup(src)
        else: assert dst.is_file(),dst
    mapping={p.relative_to(ROOT).as_posix():q.relative_to(ROOT).as_posix() for p,q in moves.items() if p!=q}
    before={p.relative_to(ROOT).as_posix():hashlib.sha256((OUT/'Before'/p.relative_to(ROOT)).read_bytes()).hexdigest() for p in original}
    for src,dst in moves.items():
        if src!=dst and src.exists():
            dst.parent.mkdir(parents=True,exist_ok=True)
            src.rename(dst)
    # Only remove verified empty old directories, never recursive deletion.
    for folder in FOLDERS:
        old=GUIDES/folder
        if old.exists():
            assert old.resolve().is_relative_to(GUIDES.resolve())
            for nested in sorted((p for p in old.rglob('*') if p.is_dir()),key=lambda p:len(p.parts),reverse=True):
                assert nested.resolve().is_relative_to(old.resolve())
                if not any(nested.iterdir()): nested.rmdir()
            old.rmdir()
    candidates=list((ROOT/'Docs').rglob('*'))+list((ROOT/'Scripts').rglob('*'))
    candidates += [p for p in ROOT.glob('*') if p.is_file()]
    edited=[]
    for path in candidates:
        if not path.is_file() or path.suffix.lower() not in ('.html','.md','.py','.ps1','.js','.css','.json','.txt'): continue
        if path.resolve()==Path(__file__).resolve(): continue
        try: text=path.read_text(encoding='utf-8-sig')
        except UnicodeError: continue
        next_text=rewrite(text,path.is_relative_to(GUIDES))
        if next_text!=text:
            backup(path);path.write_text(next_text,encoding='utf-8');edited.append(path.relative_to(ROOT).as_posix())
    # These MD names intentionally stay English; generators must not infer old HTML names.
    for script,name in [('build_npc_service_guide.py','상점_진화_성소_대사_제작안내.html'),
                        ('build_world_chest_guide.py','월드_보상상자_제작안내.html'),
                        ('build_sets_cursor_guide.py','유물세트_설명과_도트커서.html')]:
        path=ROOT/'Scripts/Acquisition'/script
        text=path.read_text(encoding='utf-8');next_text=text.replace("md.with_suffix('.html')",f"md.with_name('{name}')")
        if next_text!=text:
            backup(path);path.write_text(next_text,encoding='utf-8')
    (ROOT/'Scripts/guide_paths_ko.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'migration.json').write_text(json.dumps(dict(moves=mapping,edited=edited,before=before),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Moved',len(mapping),'guide files; HTML names',len(NAMES),'folders',len(FOLDERS),'reference files',len(edited))

if __name__=='__main__': main()
