'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),cp=require('child_process');
const root=path.resolve(__dirname,'../..'),out=path.join(root,'Saved/Excalibur_FinalFixes_20261023');
const read=p=>JSON.parse(fs.readFileSync(path.join(out,p),'utf8'));
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const checks=[];function check(name,value,detail){checks.push({name,success:!!value,detail});if(!value)throw Error(name);}
const report={checks};
try{
 const before=read('before.json'),patch=read('patch.json'),allowed=new Set(Object.keys(patch.hashes));
 const changed=Object.entries(before.files).filter(([p,h])=>!fs.existsSync(path.join(root,p))||sha(path.join(root,p))!==h).map(([p])=>p);
 check('Only four approved existing game assets changed',changed.length===4&&changed.every(p=>allowed.has(p)),changed);
 check('Saved patched asset hashes remain identical',Object.entries(patch.hashes).every(([p,h])=>sha(path.join(root,p))===h));
 let added=[];for(const base of ['Content','Source','Config']){
  function walk(dir){for(const d of fs.readdirSync(dir,{withFileTypes:true})){const p=path.join(dir,d.name);if(d.isDirectory())walk(p);else if(!Object.hasOwn(before.files,path.relative(root,p)))added.push(path.relative(root,p));}}
  walk(path.join(root,base));
 }
 check('No unexpected new game/source/config files',added.length===0,added);check('Version unchanged',fs.readFileSync(path.join(root,'VERSION'),'utf8').trim()==='0.3.3');
 for(const file of ['gameplay.json','BalanceRegression/gameplay.json','HTML/browser.json']){const d=read(file);check(file,d.success&&!d.error&&!d.failure,{checks:d.checks.length});}
 for(const mode of ['A','A1S','AA1S','1S']){
  const d=read('GPU_'+mode+'/report.json');check('GPU read-only run '+mode,d.success&&d.filesUnchanged);
  const mats=d.rows.flatMap(r=>r.visual.filter(v=>['Trail','SecondTrail'].includes(v.name)).map(v=>v.material));
  check('Actual runtime wind overrides '+mode,mats.length===d.rows.length*2&&mats.every(m=>m===patch.material));
 }
 const python='C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe';
 const code="from pathlib import Path;from PIL import Image;import json;root=Path("+JSON.stringify(out.replaceAll('\\','/'))+");rows=[]\nfor p in root.glob('GPU_*/*_wind.png'):\n im=Image.open(p).convert('RGB');px=list(im.get_flattened_data());bg=px[0];rows.append(dict(file=str(p.relative_to(root)),black=sum(max(rgb)<35 for rgb in px),nonBackground=sum(rgb!=bg for rgb in px)))\nprint(json.dumps(rows))";
 report.pixels=JSON.parse(cp.execFileSync(python,['-c',code],{encoding:'utf8'}));
 check('26 wind-only frames contain no black artifact',report.pixels.length===26&&report.pixels.every(p=>p.black===0));
 for(const mode of ['A','A1S','AA1S','1S'])check('Nonempty wind captured '+mode,report.pixels.some(p=>p.file.startsWith('GPU_'+mode+path.sep)&&p.nonBackground>50));
 report.success=true;report.protectedFiles=Object.keys(before.files).length-4;report.unchangedGraphs=patch.unchangedGraphs;
}catch(e){report.success=false;report.error=e.stack;process.exitCode=1;}
fs.writeFileSync(path.join(out,'validation.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
