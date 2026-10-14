// Bulk mechanical display-name correction, with byte-for-byte before copies.
const fs=require('fs'),path=require('path');const base=path.resolve(__dirname,'../../..');
const backup=path.join(base,'Action_RogueLike/Saved/ExcaliburRhythm_20261014/NameBackup');
const roots=['Weapon_Design_Gallery','dist','Action_RogueLike/Docs','Excalibur_Production_Tools','Action_RogueLike/ArtSource'];
const replacements=[['호수가의 여인의 축복','호숫가의 여인의 축복'],['호수의 여인의 축복','호숫가의 여인의 축복'],['호수가의 여인','호숫가의 여인'],['호수가의','호숫가의']];
const changes=[];
function walk(folder){if(!fs.existsSync(folder))return;for(const e of fs.readdirSync(folder,{withFileTypes:true})){
 if(['.git','node_modules','Saved','NameBackup','Backup','__pycache__'].includes(e.name))continue;
 const p=path.join(folder,e.name);if(e.isDirectory())walk(p);else if(e.isFile()&&/\.(html|js|json|md|py|cjs)$/i.test(e.name)){
  const bytes=fs.readFileSync(p);let s=bytes.toString('utf8'),n=s;for(const[a,b]of replacements)n=n.split(a).join(b);if(n===s)continue;
  const rel=path.relative(base,p),b=path.join(backup,rel);fs.mkdirSync(path.dirname(b),{recursive:true});if(!fs.existsSync(b))fs.writeFileSync(b,bytes);
  fs.writeFileSync(p,n,'utf8');changes.push({file:rel,html:/\.html$/i.test(p)});
 }}}
roots.forEach(r=>walk(path.join(base,r)));
const log=path.join(backup,'changes.json'),prior=fs.existsSync(log)?JSON.parse(fs.readFileSync(log,'utf8')):[];fs.writeFileSync(log,JSON.stringify([...prior,...changes],null,2));console.log(JSON.stringify({changed:changes.length,html:changes.filter(x=>x.html).length,backup}));
