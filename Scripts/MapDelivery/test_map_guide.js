// Offline behavior test for the map guide's actual inline script.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const file=path.resolve(__dirname,'../../Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html');
const html=fs.readFileSync(file,'utf8');
function control(){return{value:'',textContent:'',handlers:{},addEventListener(k,fn){this.handlers[k]=fn;}};}
const sections=[...html.matchAll(/<article\s+id="([^"]+)"[^>]*>([\s\S]*?)<\/article>/g)].map(m=>({id:m[1],textContent:m[2].replace(/<[^>]+>/g,' '),hidden:false}));
const details=[...html.matchAll(/<details/g)].map(()=>({open:false}));
const toc=[...html.matchAll(/<a href="#/g)].map(control);
const controls=Object.fromEntries(['#search','#count','#expand','#print'].map(k=>[k,control()]));
let printed=0;const window={addEventListener(){},print(){printed++;}};
const document={querySelector:k=>controls[k],querySelectorAll:k=>({'article':sections,'details':details,'.toc a':toc}[k]||[])};
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(script,{document,window});
assert.equal(sections.length,12);
controls['#search'].value='예약된 적 생성';controls['#search'].handlers.input();
assert(sections.some(s=>!s.hidden)&&sections.some(s=>s.hidden));
assert(!sections.find(s=>s.id==='summon').hidden);
toc[0].handlers.click();assert(sections.every(s=>!s.hidden));
controls['#expand'].handlers.click();assert(details.every(d=>d.open));
controls['#print'].handlers.click();assert.equal(printed,1);
console.log('PASS: map guide search, navigation reset, expand and print; 12 sections.');
