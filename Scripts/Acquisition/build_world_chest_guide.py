"""Render the checked-in chest MD as an offline guide; no gameplay asset edits."""
from pathlib import Path
import html,re
P=Path(__file__).resolve().parents[2]
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
md=P/'Docs/Guides/environment/WORLD_REWARD_CHEST_GUIDE_KO.md'
out=[];toc=[];kind=None;table=False
def inline(text):
    values=[]
    def keep(value):values.append(value);return '@@'+str(len(values)-1)+'@@'
    text=re.sub(r'`([^`]+)`',lambda m:keep('<code>'+html.escape(m[1])+'</code>'),text)
    text=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',lambda m:keep('<a href="'+html.escape(m[2],quote=True)+'">'+html.escape(m[1])+'</a>'),text)
    text=html.escape(text);text=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',text)
    for i,v in enumerate(values):text=text.replace('@@'+str(i)+'@@',v)
    return text
def close():
    global kind,table
    if kind:out.append('</'+kind+'>');kind=None
    if table:out.append('</tbody></table></div>');table=False
for line in md.read_text(encoding='utf-8').splitlines():
    if not line.strip():close();continue
    if line.startswith('# '):continue
    if line.startswith('## '):
        close();title=line[3:];name='section-'+str(len(toc)+1);toc.append((name,title))
        out.append('<h2 id="'+name+'">'+inline(title)+'</h2>');continue
    if line.startswith('|'):
        cells=[c.strip() for c in line.strip('|').split('|')]
        if all(re.fullmatch(r':?-{3,}:?',c) for c in cells):continue
        if not table:
            close();out.append('<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+inline(c)+'</th>' for c in cells)+'</tr></thead><tbody>');table=True
        else:out.append('<tr>'+''.join('<td>'+inline(c)+'</td>' for c in cells)+'</tr>')
        continue
    li=re.match(r'^(-|\d+\.) (.*)',line)
    if li:
        newkind='ul' if li[1]=='-' else 'ol'
        if kind!=newkind:close();kind=newkind;out.append('<'+kind+'>')
        out.append('<li>'+inline(li[2])+'</li>');continue
    close();out.append('<p>'+inline(line)+'</p>')
close()
nav=''.join('<a href="#'+sid+'">'+html.escape(title)+'</a>' for sid,title in toc)
template='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>월드 보상 상자 제작 안내</title>
<style>
:root{color-scheme:light;--ink:#22343d;--line:#ced8d3;--gold:#8d6f3f}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:24px}body{margin:0;color:var(--ink);background:#f4f5ef;font:15px/1.9 "Malgun Gothic",sans-serif}a{color:#226253;text-underline-offset:4px}a:focus-visible{outline:3px solid #a27d39;outline-offset:4px}.guide-nav{padding:12px 24px;background:#152d35;display:flex;gap:24px;flex-wrap:wrap}.guide-nav a{color:#eee7d4;text-decoration:none}header{max-width:1200px;margin:32px auto 0;padding:26px;background:#fffdf6;border-top:5px solid var(--gold)}h1{font-size:28px;margin:8px 0}.eyebrow{color:var(--gold);font-size:13px;letter-spacing:.06em}.layout{max-width:1200px;margin:22px auto 60px;display:grid;grid-template-columns:225px minmax(0,1fr);gap:24px}aside{align-self:start;position:sticky;top:20px;padding:18px;background:#e8eee8}aside a{display:block;padding:5px;font-size:13px;text-decoration:none}main{background:white;padding:28px;border:1px solid var(--line);min-width:0}h2{font-size:21px;margin:36px 0 16px;border-bottom:2px solid #b09a70;padding-bottom:8px}h2:first-child{margin-top:0}p{margin:14px 0}li{margin:9px 0}code{font:13px/1.7 Consolas,monospace;background:#edf0ea;padding:2px 5px;overflow-wrap:anywhere}strong{color:#654b25}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:560px;font-size:14px}th,td{padding:12px;border:1px solid var(--line);text-align:left;vertical-align:top}th{background:#e6ede7}tr:nth-child(even){background:#f8f9f5}footer{padding:16px;background:#e8eee8;font-size:13px;margin-top:30px}@media(max-width:850px){header{margin:12px}.layout{display:block;margin:12px}aside{position:static;margin-bottom:12px}aside a{display:inline-block;margin-right:10px}main{padding:20px}}@media print{body{background:white}.guide-nav,aside{display:none}.layout{display:block}main{border:0;padding:0}h2{break-after:avoid}header{margin:0}a{color:inherit}}
</style></head><body><nav class="guide-nav" aria-label="전체 가이드"><a href="../가이드 메인 페이지.html">전체 제작 가이드</a><a href="MAP_CONTENT_CREATION_GUIDE_KO.html">층·방 제작</a><a href="RUN_UI_AUTHORING_GUIDE_KO.md">UI 편집</a><a href="WORLD_REWARD_CHEST_GUIDE_KO.md">AI·개발자용 MD</a></nav><header><div class="eyebrow">ACTION ROGUELIKE / REWARD CHEST</div><h1>월드 보상 상자 제작 안내</h1><p>상자 종류 선택 → 실제 상자 → F → 선택·리롤·넘기기 → 재방문 보존</p></header><div class="layout"><aside aria-label="목차">__NAV__</aside><main>__BODY__<footer>기존 사용자 맵·층/방 설정은 보존합니다. 예제 수치는 제작 확인용입니다. 실제 검증 결과와 남은 작업은 구현 진행 기록을 확인하세요.</footer></main></div></body></html>'''
target=md.with_suffix('.html');target.write_text(template.replace('__NAV__',nav).replace('__BODY__','\n'.join(out)),encoding='utf-8')
print(target.relative_to(P))
