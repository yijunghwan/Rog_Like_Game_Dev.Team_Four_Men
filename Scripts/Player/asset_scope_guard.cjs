'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const project=path.resolve(__dirname,'../..'),out=path.join(project,'Saved/PlayerPixel_20261018'),record=path.join(out,'protected_before.json');
const walk=p=>fs.readdirSync(p,{withFileTypes:true}).flatMap(e=>{assert(!e.isSymbolicLink(),'Unexpected link '+p);return e.isDirectory()?walk(path.join(p,e.name)):[path.join(p,e.name)];}),hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex'),rel=p=>path.relative(project,p).replaceAll('\\','/'),json=(p,v)=>fs.writeFileSync(p,JSON.stringify(v,null,2)+'\n');
fs.mkdirSync(out,{recursive:true});
if(process.argv[2]==='snapshot'){
 assert(!fs.existsSync(record),'Preserve original snapshot');const files=[...['Content','Source/Action_RogueLike','Config'].flatMap(p=>walk(path.join(project,p))),path.join(project,'VERSION'),path.join(project,'Action_RogueLike.uproject')];
 json(record,Object.fromEntries(files.map(p=>[rel(p),hash(p)])));console.log(JSON.stringify({success:true,protectedFiles:files.length}));
}else{
 const before=JSON.parse(fs.readFileSync(record)),changed=Object.entries(before).filter(([p,h])=>!fs.existsSync(path.join(project,p))||hash(path.join(project,p))!==h).map(([p])=>p);
 const created=walk(path.join(project,'Content')).map(rel).filter(p=>!(p in before)),outside=created.filter(p=>!p.startsWith('Content/Game/Objects/Characters/Player/')&&!p.startsWith('Content/Game/Art/Characters/Player/PixelV04/'));
 const result={success:changed.length===0&&outside.length===0,protectedFiles:Object.keys(before).length,changedExisting:changed,createdAssets:created.length,createdOutsideScope:outside};json(path.join(out,'protected_after.json'),result);console.log(JSON.stringify(result));assert(result.success,'Existing assets or out-of-scope paths changed');
}
