"""Check translated paths, preservation rules and offline example controls without a browser."""
from pathlib import Path
import ast, hashlib, json, re, subprocess
P=Path(__file__).resolve().parents[1]
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:8]
G=P/'Docs/Guides'
mapping=json.loads((P/'Scripts/guide_paths_ko.json').read_text(encoding='utf-8'))
for old,new in mapping.items():
    src,dst=P/old,P/new
    assert dst.is_file(),new
    if src.suffix=='.md':assert src.name==dst.name,(old,new)
    if src!=dst:assert not src.exists(),old
htmls=list(G.rglob('*.html'))
assert len(htmls)==30,len(htmls)
assert all(re.search('[가-힣]',p.stem) and not re.search('[A-Za-z]',p.stem) for p in htmls)
assert {p.name for p in G.iterdir() if p.is_dir()}=={'공통','공통자료','맵환경','적제작','아이템제작','주의사항'}
assert all(not re.search('[A-Za-z]',p.name) for p in G.rglob('*') if p.is_dir())
for p in (P/'Scripts').rglob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'))
examples=G/'공통자료/문법예시'
rows=json.loads((examples/'표시예시.json').read_text(encoding='utf-8'))
assert len(rows)==3
for row in rows:
    image=G/'공통'/row['image']
    assert image.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'),image

# Exercise the shipped inline control logic with a minimal DOM model. This is a
# pure script test: it never opens a browser, accesses a URL, or renders a page.
js=r'''
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8');
const scripts=[...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]);
assert.equal(scripts.length,1);
const elements=new Map();
function element(id){if(!elements.has(id))elements.set(id,{value:id==='set-count'?'1':'',handlers:{},addEventListener(k,f){this.handlers[k]=f;}});return elements.get(id);}
const buttons=Array.from({length:3},(_,i)=>({dataset:{capture:String(i)},attrs:{},handlers:{},setAttribute(k,v){this.attrs[k]=v;},addEventListener(k,f){this.handlers[k]=f;}}));
const document={getElementById:element,querySelectorAll(){return buttons;}};
vm.runInNewContext(scripts[0],{document});
assert.ok(element('capture-image').src.endsWith('세트_한개_인게임.png'));
buttons[1].handlers.click();assert.ok(element('capture-image').src.endsWith('세트_네개_인게임.png'));
assert.equal(buttons[1].attrs['aria-pressed'],'true');assert.equal(buttons[0].attrs['aria-pressed'],'false');
buttons[2].handlers.click();assert.ok(element('capture-source').textContent.includes('<img id="골드"/>'));
for(const count of [0,1,2,3,4]){element('set-count').value=String(count);element('set-count').handlers.input();assert.equal(element('tier-two').className,count>=2?'active':'inactive');assert.equal(element('tier-four').className,count>=4?'active':'inactive');assert.equal(element('set-number').textContent,count);}
console.log('PASS: three actual-capture tabs and 0–4 set-condition preview logic.');
'''
temp=P/'Saved/GuideKoreanNames_20261107/test-controls.cjs'
temp.write_text(js,encoding='utf-8')
run=subprocess.run(['node',str(temp),str(G/'공통/아이템설명_대사_문법안내.html')],capture_output=True,text=True,encoding='utf-8')
print(run.stdout,end='')
assert run.returncode==0,run.stderr
print('PASS: Korean folders/30 HTML names, preserved MD filenames, PNG references and Python syntax.')
