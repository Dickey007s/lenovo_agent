// Build two offline artifacts from exactly the same reviewed transitions.
const fs=require('node:fs'),p=require('node:path');
const variant=process.argv[2]==='--variant';
const dir=variant?p.dirname(p.resolve(process.argv[3])):__dirname;
const read=n=>fs.readFileSync(p.join(__dirname,n),'utf8'),spec=JSON.parse(fs.readFileSync(variant?process.argv[3]:p.join(dir,'boards.json'),'utf8'));
// A folded overview is another view of the same record, never another example.
for(const board of [...spec.boards]){
  if(!board.foldSummary)continue;
  if(!board.lanes?.length||board.foldSummary.length!==board.lanes.length||board.foldSummary.some(s=>typeof s!=='string'||!s.trim()))throw Error('Missing persistent lane status: '+board.id);
  const id=board.id+'-folded';
  spec.boards.push({...board,id,folded:true,links:[['展开全部流程',board.id],...board.links]});
  board.links=[['收起全部流程',id],...board.links];
}
const ids=new Set(spec.boards.map(b=>b.id));
const start=spec.start||'candidates', targets=b=>[...b.links.map(l=>l[1]),...(b.lanes||[]).map(l=>l.to)];
if(ids.size!==spec.boards.length||!ids.has(start))throw Error('Invalid screens');
for(const b of spec.boards){if(!b.links.length||targets(b).some(d=>!ids.has(d))||b.links.some(l=>!l[0]))throw Error('Broken links: '+b.id)}
const seen=new Set(),stack=[start];while(stack.length){const id=stack.pop();if(!seen.has(id)){seen.add(id);stack.push(...targets(spec.boards.find(b=>b.id===id)))}}
if(seen.size!==ids.size)throw Error('Unreachable screens');
for(const [from,to] of [['review.template.html','review.html'],['plugin.template.js','code.js']]){
  const raw=read(from);if(raw.split('BOARD_DATA').length!==2)throw Error('Template marker');
  fs.writeFileSync(p.join(dir,to),raw.replace('BOARD_DATA',()=>JSON.stringify(spec).replace(/</g,'\\u003c')));
}
// Preserve the official desktop-issued ID; never replace the user's plugin or guess an ID.
const args=process.argv.slice(variant?4:2);
if(args.length){
  const [manifestPath,out]=args;
  if(!manifestPath||!out)throw Error('Usage: node build.cjs <issued manifest.json> <new output directory>');
  const id=JSON.parse(fs.readFileSync(manifestPath,'utf8')).id;
  if(typeof id!=='string'||!/^\d+$/.test(id))throw Error('Figma-issued plugin ID required');
  fs.mkdirSync(out,{recursive:false});
  fs.copyFileSync(p.join(dir,'code.js'),p.join(out,'code.js'),fs.constants.COPYFILE_EXCL);
  fs.writeFileSync(p.join(out,'manifest.json'),JSON.stringify({name:'Demo2 '+spec.title,id,api:'1.0.0',
    main:'code.js',editorType:['figma'],documentAccess:'dynamic-page',networkAccess:{allowedDomains:['none']}},null,2),{flag:'wx'});
}
console.log(ids.size+' editable screens; '+spec.boards.reduce((n,b)=>n+targets(b).length,0)+' navigation links');
