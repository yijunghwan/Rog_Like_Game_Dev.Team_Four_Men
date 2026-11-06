"""Render the set/cursor authoring guide. Standard library only; no asset writes."""
from pathlib import Path
import html,re
P=Path(__file__).resolve().parents[2]
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
md=P/'Docs/Guides/맵환경/SET_DESCRIPTION_CURSOR_GUIDE_KO.md'
out=[];in_code=False;code=[];in_list=False;in_table=False
def inline(s):
    saved=[]
    def hold(v):saved.append(v);return '@@'+str(len(saved)-1)+'@@'
    s=re.sub(r'`([^`]+)`',lambda m:hold('<code>'+html.escape(m[1])+'</code>'),s)
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',lambda m:hold('<a href="'+html.escape(m[2],quote=True)+'">'+html.escape(m[1])+'</a>'),s)
    s=html.escape(s);s=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)
    for i,v in enumerate(saved):s=s.replace('@@'+str(i)+'@@',v)
    return s
def close():
    global in_list,in_table
    if in_list:out.append('</ul>');in_list=False
    if in_table:out.append('</tbody></table></div>');in_table=False
for line in md.read_text(encoding='utf-8').splitlines():
    if line.startswith('```'):
        close()
        if in_code:out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');code=[]
        in_code=not in_code;continue
    if in_code:code.append(line);continue
    if not line.strip():close();continue
    if line.startswith('#'):
        close();level=len(line)-len(line.lstrip('#'));out.append(f'<h{level}>'+inline(line[level:].strip())+f'</h{level}>');continue
    if line.startswith('|'):
        cells=[s.strip() for s in line.strip('|').split('|')]
        if all(re.fullmatch(r':?-{3,}:?',s) for s in cells):continue
        if not in_table:close();out.append('<div class="scroll"><table><thead><tr>'+''.join('<th>'+inline(c)+'</th>' for c in cells)+'</tr></thead><tbody>');in_table=True
        else:out.append('<tr>'+''.join('<td>'+inline(c)+'</td>' for c in cells)+'</tr>')
        continue
    if line.startswith('- '):
        if not in_list:close();out.append('<ul>');in_list=True
        out.append('<li>'+inline(line[2:])+'</li>');continue
    close();out.append('<p>'+inline(line)+'</p>')
close();assert not in_code
css='body{max-width:1000px;margin:35px auto;padding:25px;background:#f5f5ef;color:#22343d;font:16px/1.9 "Malgun Gothic",sans-serif}h1,h2{color:#735b32}h2{margin-top:38px;border-bottom:1px solid #b6a683}code{font:14px/1.7 Consolas,monospace;background:#e8ede8;padding:2px 5px;overflow-wrap:anywhere}pre{background:#e8ede8;padding:18px;overflow:auto}pre code{white-space:pre}table{border-collapse:collapse;width:100%}th,td{border:1px solid #c1cbc5;padding:12px;text-align:left}th{background:#e5eae2}.scroll{overflow:auto}a{color:#226253}'
target=md.with_name('유물세트_설명과_도트커서.html')
target.write_text('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>유물 세트 설명과 도트 커서 제작</title><style>'+css+'</style></head><body>'+''.join(out)+'</body></html>',encoding='utf-8')
print(target.relative_to(P))

import sys
sys.path.insert(0,str(P/"Scripts"))
from organize_development_guides import inject_portal
inject_portal("맵환경/유물세트_설명과_도트커서.html","environment")
