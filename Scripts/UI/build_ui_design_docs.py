from pathlib import Path
import html,re,json,sys
from html.parser import HTMLParser
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[2]
IS_EXECUTION='--execution' in sys.argv[1:]
MD=ROOT/'Docs/Plans/YJH'/('ACQUISITION_NPC_UI_IMPLEMENTATION_PLAN_KO.md' if IS_EXECUTION else 'ACQUISITION_NPC_UI_FINAL_REVIEW_KO.md')
HTML=MD.with_suffix('.html')
source=MD.read_text(encoding='utf-8')

def inline(s):
    saved=[]
    def reserve(v):
        saved.append(v);return f'@@TOKEN{len(saved)-1}@@'
    s=re.sub(r'`([^`]+)`',lambda m:reserve('<code>'+html.escape(m[1])+'</code>'),s)
    def link(m):
        href=m[2]
        assert not re.match(r'(?i)(javascript|data):',href)
        return reserve('<a href="'+html.escape(href,quote=True)+'">'+html.escape(m[1])+'</a>')
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',link,s)
    s=html.escape(s)
    s=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)
    for i,v in enumerate(saved):s=s.replace(f'@@TOKEN{i}@@',v)
    return s

lines=source.splitlines();out=[];toc=[];i=0;list_kind=None;section_open=False;section_no=0
def close_list():
    global list_kind
    if list_kind:out.append('</'+list_kind+'>');list_kind=None

while i<len(lines):
    s=lines[i]
    if not s.strip():close_list();i+=1;continue
    if s.startswith('```'):
        close_list();i+=1;code=[]
        while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
        out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');i+=1;continue
    if s.startswith('# '):i+=1;continue
    if s.startswith('## '):
        close_list()
        if section_open:out.append('</section>')
        section_open=True;section_no+=1;title=s[3:];sid='section-'+str(section_no);toc.append((sid,title))
        out.append(f'<section id="{sid}"><h2>'+inline(title)+'</h2>');i+=1;continue
    if s.startswith('### '):close_list();out.append('<h3>'+inline(s[4:])+'</h3>');i+=1;continue
    if s.startswith('|'):
        close_list();rows=[]
        while i<len(lines) and lines[i].startswith('|'):
            row=[v.strip() for v in lines[i].strip().strip('|').split('|')]
            if not all(re.fullmatch(r':?-{3,}:?',v) for v in row):rows.append(row)
            i+=1
        out.append('<div class="table-wrap"><table><thead><tr>'+''.join('<th scope="col">'+inline(c)+'</th>' for c in rows[0])+'</tr></thead><tbody>')
        for row in rows[1:]:
            assert len(row)==len(rows[0]),row
            out.append('<tr>'+''.join('<td>'+inline(c)+'</td>' for c in row)+'</tr>')
        out.append('</tbody></table></div>');continue
    match=re.match(r'^(-|\d+\.) (.*)',s)
    if match:
        kind='ul' if match[1]=='-' else 'ol'
        if list_kind!=kind:close_list();out.append('<'+kind+'>');list_kind=kind
        value=match[2]
        if value.startswith('[ ] '):out.append('<li class="check"><label><input type="checkbox"> <span>'+inline(value[4:])+'</span></label></li>')
        else:out.append('<li>'+inline(value)+'</li>')
        i+=1;continue
    close_list();out.append('<p>'+inline(s)+'</p>');i+=1
close_list()
if section_open:out.append('</section>')

nav=''.join(f'<a href="#{sid}">{html.escape(title)}</a>' for sid,title in toc)
template='''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>획득·NPC·UI 최종 검토 및 구현 설계</title>
<style>
:root{color-scheme:light;--ink:#22333b;--muted:#52676d;--gold:#8b6935;--line:#cbd4cf;--paper:#f5f4ee;--nav:#152b34}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:16px}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.85 "Malgun Gothic","Apple SD Gothic Neo",sans-serif}a{color:#235a6b;text-underline-offset:3px}a:hover{color:var(--gold)}a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid #b48c49;outline-offset:3px}.layout{max-width:1580px;margin:auto;display:grid;grid-template-columns:260px minmax(0,1fr);gap:28px;padding:24px}aside{align-self:start;position:sticky;top:20px;background:var(--nav);color:#f1e9d7;border-top:4px solid #ac8a52;padding:18px;border-radius:4px;max-height:calc(100vh - 40px);overflow:auto}aside p{font-size:12px;color:#bfcacb}nav{display:grid;gap:4px}nav a{color:#dfdfd2;text-decoration:none;padding:6px 4px;font-size:13px;border-bottom:1px solid #314750}nav a:hover{color:#f3cf88}main{min-width:0}header{background:#fffef9;border:1px solid var(--line);border-top:5px solid var(--gold);padding:28px;margin-bottom:24px}h1{font-size:28px;line-height:1.5;margin:6px 0 12px}h2{font-size:22px;line-height:1.55;margin:0 0 20px;padding-bottom:12px;border-bottom:2px solid #a88b55}h3{font-size:18px;margin:28px 0 10px}.kicker{font-size:13px;letter-spacing:.08em;color:var(--gold)}.notice{background:#ede9d9;border-left:4px solid #a98843;padding:12px 16px;margin:16px 0}.buttons{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.buttons a,.buttons button{background:#1b3d48;color:#f8f1dc;border:0;padding:8px 14px;font:inherit;font-size:14px;text-decoration:none;cursor:pointer;border-radius:3px}.buttons button{background:#e5e9e5;color:var(--ink)}section{background:white;border:1px solid var(--line);padding:26px;margin-bottom:24px;border-radius:4px}p{margin:12px 0}li{margin:8px 0}ul,ol{padding-left:24px}strong{color:#5c431f}code{font:13px/1.6 Consolas,monospace;background:#edf0ec;padding:2px 5px;overflow-wrap:anywhere}pre{background:#182b34;color:#e5eadf;padding:18px;overflow:auto;border-left:4px solid #a98c57}pre code{background:transparent;padding:0;color:inherit;overflow-wrap:normal;font-size:13px}.table-wrap{width:100%;overflow-x:auto;margin:15px 0}table{border-collapse:collapse;width:100%;min-width:620px;font-size:14px;line-height:1.75}th,td{padding:12px;border:1px solid var(--line);text-align:left;vertical-align:top}th{background:#e6ede8;color:#28434a}td:first-child{font-weight:600;min-width:130px}tr:nth-child(even) td{background:#f7f8f4}.check{list-style:none;margin-left:-24px;border:1px solid #d7dfd7;padding:9px 12px;background:#fafbf7}.check label{display:flex;align-items:flex-start;gap:8px;cursor:pointer}.check input{margin-top:7px;accent-color:#7d653f;width:16px;height:16px;flex-shrink:0}.route{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin:18px 0}.route span{border:1px solid #bac8bf;padding:5px 10px;background:#f4f6ef;font-size:13px}.route b{color:#937b48}footer{padding:15px;color:var(--muted);font-size:13px}.muted{color:var(--muted)}@media(max-width:1000px){.layout{grid-template-columns:1fr;padding:14px;gap:14px}aside{position:static;max-height:none}nav{grid-template-columns:repeat(2,minmax(0,1fr))}header,section{padding:19px}h1{font-size:24px}}@media(max-width:520px){body{font-size:14px}.layout{padding:8px}nav{grid-template-columns:1fr}section{padding:14px}h2{font-size:20px}}@media print{body{background:white;color:black;font-size:10pt}.layout{display:block;padding:0}aside,.buttons{display:none}header,section{border:0;padding:0;margin:0 0 22px;box-shadow:none}h2,h3{break-after:avoid}tr,li{break-inside:avoid}.table-wrap{overflow:visible}table{min-width:0;font-size:9pt}th,td{padding:7px}pre{white-space:pre-wrap;background:#eee;color:black}a{color:inherit}a[href^="http"]:after{content:" (" attr(href) ")";font-size:8pt}footer{border-top:1px solid #999}}
</style></head><body><div class="layout"><aside><b>최종 검토 목차</b><p>어떻게 만들어지고<br>어디에서 설정하는지 확인합니다.</p><nav>__NAV__</nav><p>체크박스는 이번 열람의 메모입니다.<br>승인/저장/게임 상태를 변경하지 않습니다.</p></aside><main><header><div class="kicker">ACTION ROGUELIKE · 개발 전 검토 · 2026-11-02</div><h1>획득·NPC·UI<br>최종 검토 및 구현 설계</h1><p class="muted">확정 규칙 · 실제 구현 구조 · 콘텐츠 편집 방법 · 단계별 완료 조건</p><div class="notice"><b>현재 단계:</b> 설계와 아트 준비 완료 → 최종 검토. 이 문서는 구현 계획이며 실제 게임 연결은 아직 시작하지 않았습니다.</div><div class="route" aria-label="전체 연결 흐름"><span>방 DA</span><b>→</b><span>상자 추첨 BP</span><b>→</b><span>실제 상자</span><b>→</b><span>지급·거래</span><b>→</b><span>기존 소유·스탯</span><b>→</b><span>HUD·인벤토리</span></div><div class="buttons"><a href="../../../ArtSource/UI/UI_Asset_Pack_20261102/Review/index.html">화면·연출 검토본</a><a href="ACQUISITION_NPC_UI_FINAL_REVIEW_KO.md">AI/개발자용 MD</a><button type="button" onclick="window.print()">인쇄 / PDF 저장</button></div><p class="muted">빠르게 검토하려면 2번 구조 → 8번 개발 순서 → 9번 제작 방법 → 10번 남은 선택 → 11번 체크리스트 순으로 봅니다. 아트 원본은 로컬 별도 전달 자료입니다.</p></header>__BODY__<footer>문서 작성·소스 읽기 검토 결과입니다. 브라우저 실제 조작·Unreal 빌드·PIE를 통과한 결과가 아닙니다. 실제 노드/파일은 구현 후 제작 가이드에 갱신합니다.</footer></main></div></body></html>'''
if IS_EXECUTION:
    template=template.replace('최종 검토 및 구현 설계','구현 실행 설계와 체크리스트')
    template=template.replace('설계와 아트 준비 완료 → 최종 검토.','최종 질문 답변 반영·실행 설계 완료 → 구현 대기.')
    template=template.replace('ACQUISITION_NPC_UI_FINAL_REVIEW_KO.md',MD.name)
    template=template.replace('빠르게 검토하려면 2번 구조 → 8번 개발 순서 → 9번 제작 방법 → 10번 남은 선택 → 11번 체크리스트 순으로 봅니다.','빠르게 검토하려면 1번 최종 답변 → 2번 구현 구성 → 10번 단계/완료 기준 → 11번 체크리스트 순으로 봅니다.')
    template=template.replace('<a href="'+MD.name+'">AI/개발자용 MD</a>','<a href="'+MD.name+'">AI/개발자용 MD</a><a href="ACQUISITION_NPC_UI_FINAL_REVIEW_KO.html">규칙·제작법 검토</a>')
    template=template.replace('개발 전 검토','단계별 구현')
    template=template.replace('최종 질문 답변 반영·실행 설계 완료 → 구현 대기. 이 문서는 구현 계획이며 실제 게임 연결은 아직 시작하지 않았습니다.',
        '1단계 공용 획득과2단계 인벤토리·보상 UI/HUD 기본을 연결했습니다. 실제 월드 상자·NPC·화면 마감은 후속 단계입니다. 실제 완료 범위는 진행 기록을 확인하세요.')
    template=template.replace('<div class="buttons">','<div class="buttons"><a href="ACQUISITION_NPC_UI_IMPLEMENTATION_STATUS_KO.md">현재 구현·검증 기록</a>',1)
    template=template.replace('문서 작성·소스 읽기 검토 결과입니다. 브라우저 실제 조작·Unreal 빌드·PIE를 통과한 결과가 아닙니다. 실제 노드/파일은 구현 후 제작 가이드에 갱신합니다.',
        '실행 설계의 전체 완료 기준입니다. AR 자동115개와 실제 PIE112개 검사 및 남은 월드 상자/NPC 연결 범위는 현재 구현·검증 기록을 따릅니다.')
HTML.write_text(template.replace('__NAV__',nav).replace('__BODY__','\n'.join(out)),encoding='utf-8')

class Audit(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.links=[];self.checks=0;self.tables=0
    def handle_starttag(self,t,a):
        a=dict(a)
        if 'id'in a:self.ids.append(a['id'])
        if 'href'in a:self.links.append(a['href'])
        if t=='input' and a.get('type')=='checkbox':self.checks+=1
        if t=='table':self.tables+=1
(ROOT/'Saved/UIReview_20261102').mkdir(parents=True,exist_ok=True)
parser=Audit();parser.feed(HTML.read_text(encoding='utf-8'))
assert len(parser.ids)==len(set(parser.ids))
for ref in parser.links:
    if ref.startswith('#'):assert ref[1:] in parser.ids,ref
    elif not ref.startswith(('http:','https:')):
        target=(HTML.parent/unquote(ref)).resolve()
        if 'ArtSource' in target.parts and not target.exists():continue  # separately shared local review pack
        assert target.is_file(),ref
assert len(toc)==12 and (parser.checks>=60 if IS_EXECUTION else parser.checks==21),(len(toc),parser.checks)
assert '## 10.'in source
if not IS_EXECUTION:
    assert '아직 게임에 연결'in source or '실제 게임 기능은 아직 연결하지 않았다'in source
else:
    assert '현재 단계에서는 추가 질문이 없다'in source and ('최종 질문 답변 반영'in source or '사용자 구현 승인'in source)
result={'document':str(HTML.relative_to(ROOT)),'sections':len(toc),'tables':parser.tables,'review_checkboxes':parser.checks,'links_checked':len(parser.links),'all_local_links_exist':True,'all_anchor_links_exist':True,'browser_render_tested':False,'unreal_changed':False}
((ROOT/'Saved/UIReview_20261102')/('execution_plan_validation.json' if IS_EXECUTION else 'implementation_review_validation.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
