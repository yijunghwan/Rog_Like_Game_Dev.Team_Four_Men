"""Build the Korean text-syntax reference with real in-game captures and a labeled web demo."""
from pathlib import Path
import html, json, re, sys
P=Path(__file__).resolve().parents[2]
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:8]
sys.path.insert(0,str(P/'Scripts'))
import organize_development_guides as portal
MD=P/'Docs/Guides/공통/TEXT_MARKUP_AND_DIALOGUE_GUIDE_KO.md'
TARGET=MD.with_name('아이템설명_대사_문법안내.html')
ASSETS=P/'Docs/Guides/공통자료/문법예시'

def inline(value):
    value=html.escape(value)
    value=re.sub(r'`([^`]+)`',r'<code>\1</code>',value)
    value=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',value)
    return re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'<a href="\2">\1</a>',value)

def body_markdown(text):
    lines=text.splitlines();out=[];i=0;section=0
    while i<len(lines):
        line=lines[i]
        if line.startswith('```'):
            code=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
            out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                cells=[c.strip() for c in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+',c) for c in cells):rows.append(cells)
                i+=1
            out.append('<div class="table-scroll"><table>'+''.join('<tr>'+''.join(('<th>' if n==0 else '<td>')+inline(c)+('</th>' if n==0 else '</td>') for c in row)+'</tr>' for n,row in enumerate(rows))+'</table></div>');continue
        if line.startswith('# '):i+=1;continue
        if line.startswith('## '):
            section+=1;out.append(f'<h2 id="manual-{section}">'+inline(line[3:])+'</h2>')
        elif line.strip():out.append('<p>'+inline(line)+'</p>')
        i+=1
    return ''.join(out)

def main():
    examples=json.loads((ASSETS/'표시예시.json').read_text(encoding='utf-8'))
    native='''<section id="actual-game"><h2>입력 문법 → 실제 인게임 화면</h2>
<p>아래 사진은 현재 0.6.1의 인벤토리와 NPC 화면을 실제로 실행해 촬영했습니다. 시연 문구와 장착 상태만 임시로 바꿨고, 원래 아이템 설명·무기·맵은 저장하지 않았습니다. 효과 설명의 수치는 밸런스 확정 예시가 아닙니다.</p>
<div class="capture-tabs" role="group" aria-label="인게임 표시 예시 선택">
<button type="button" data-capture="0" aria-pressed="true">세트 1개 · 미활성</button><button type="button" data-capture="1" aria-pressed="false">세트 4개 · 활성</button><button type="button" data-capture="2" aria-pressed="false">NPC 대사·아이콘</button></div>
<p id="capture-note" aria-live="polite"></p><div class="native-grid"><div><h3>입력한 원문</h3><pre id="capture-source"></pre></div>
<figure><a id="capture-original" href="../공통자료/문법예시/세트_한개_인게임.png" target="_blank" rel="noopener"><img id="capture-image" src="../공통자료/문법예시/세트_한개_인게임.png" alt="세트 한 개 장착 시 실제 인게임 문법 표시"></a><figcaption>사진을 누르면 원본 크기로 열립니다. 활성 문장은 금빛, 미활성 문장은 회색입니다.</figcaption></figure></div></section>'''
    demo='''<section id="web-demo"><h2>개수에 따른 색상 빠르게 확인</h2><p>이 부분은 문서용 웹 재현입니다. 실제 게임의 도트 글꼴·아이콘·배치는 위 인게임 캡처를 기준으로 확인하세요.</p>
<div class="web-example"><label for="set-count">장착 개수 <output id="set-output">1</output> / 4</label><input id="set-count" type="range" min="0" max="4" value="1" step="1">
<div class="game-text"><p class="color-emphasis">공성 세트 · <span id="set-number">1</span>/4</p><p id="tier-two">2개 효과: 조건을 채우면 금빛으로 표시</p><p id="tier-four">4개 효과: 조건을 채우면 금빛으로 표시</p>
<p><span class="color-physical">물리 피해</span> · <span class="color-fire">화염 피해</span> · <span class="color-magic">마법 피해</span> · <span class="color-heal">체력 회복</span></p></div></div></section>'''
    css='''main.syntax{max-width:1220px;margin:auto;padding:24px 26px 64px}h2{scroll-margin-top:90px;margin-top:40px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#14222b;border:1px solid #46535b;padding:16px;color:#e2cb9b;line-height:1.7}pre code{padding:0;background:none}code{overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;margin:20px 0}th,td{border:1px solid #46535b;padding:12px;text-align:left;vertical-align:top}.table-scroll{overflow:auto}.capture-tabs{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}.capture-tabs button[aria-pressed=true]{background:#d5be8c;color:#142028}.native-grid{display:grid;grid-template-columns:minmax(280px,.8fr) minmax(0,1.6fr);gap:22px}.native-grid pre{font-size:13px}.native-grid figure{margin:0;align-self:center}.native-grid img{width:100%;height:auto;border:1px solid #8a7d60;image-rendering:pixelated}.native-grid figcaption{font-size:13px;color:#b9c2be;margin-top:8px}.game-text{background:#101d25;border:1px solid #a78b56;padding:18px;margin-top:16px}.game-text p{margin:6px 0}.web-example{max-width:800px}.web-example input{display:block;width:100%;margin-top:16px}.inactive{color:#8e999c}.active,.color-emphasis{color:#e5c787}.color-physical{color:#e8e3d0}.color-fire{color:#fbaa84}.color-magic{color:#addff6}.color-heal{color:#aaddc8}#capture-note{color:#c4cfcb}@media(max-width:850px){.native-grid{grid-template-columns:1fr}main.syntax{padding:18px}.capture-tabs button{flex:1}}'''
    script='''const captures=__DATA__;const buttons=[...document.querySelectorAll('[data-capture]')];function showCapture(index){const x=captures[index];document.getElementById('capture-source').textContent=x.source;document.getElementById('capture-image').src=x.image;document.getElementById('capture-image').alt=x.label;document.getElementById('capture-original').href=x.image;document.getElementById('capture-note').textContent=x.label;buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));}buttons.forEach(b=>b.addEventListener('click',()=>showCapture(Number(b.dataset.capture))));function updateCount(){const n=Number(document.getElementById('set-count').value);document.getElementById('set-output').value=n;document.getElementById('set-number').textContent=n;for(const [id,tier] of [['tier-two',2],['tier-four',4]])document.getElementById(id).className=n>=tier?'active':'inactive';}document.getElementById('set-count').addEventListener('input',updateCount);showCapture(0);updateCount();'''.replace('__DATA__',json.dumps(examples,ensure_ascii=False).replace('</','<\\/'))
    page='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>아이템 설명·NPC 대사 문법 안내</title><link rel="stylesheet" href="../공통자료/guide.css"><style>'''+css+'</style></head><body>'+portal.navigation(TARGET,'common')+'''<header><div class="wrap"><h1>아이템 설명·NPC 대사 문법 안내</h1><p class="lead">무엇을 입력하는지, 게임에서 어떻게 보이는지 함께 확인하세요.</p><p><a href="#actual-game">실제 인게임 예시</a> · <a href="#web-demo">개수·색상 확인</a> · <a href="#manual-3">문법 빠른 표</a></p></div></header><main class="syntax">'''+native+demo+body_markdown(MD.read_text(encoding='utf-8'))+'</main><script>'+script+'</script></body></html>'
    page=page.replace('<pre id="capture-source"></pre>', '<pre id="capture-source">'+html.escape(examples[0]['source'])+'</pre>')
    TARGET.write_text(page,encoding='utf-8')
    print(TARGET.relative_to(P))

if __name__=='__main__':main()
