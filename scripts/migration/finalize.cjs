const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const cp=require('node:child_process');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../..');
const out=path.join(root,'outputs/migration-20261027');
const stage=path.join(out,'OfficeAgent-Migration-20261027');
const project=path.join(stage,'project');
for(const name of fs.readdirSync(__dirname)) fs.copyFileSync(path.join(__dirname,name),path.join(project,'scripts/migration',name));
const files=[];
function walk(dir,prefix='') {for(const e of fs.readdirSync(dir,{withFileTypes:true})){const rel=prefix+e.name;if(e.isDirectory())walk(path.join(dir,e.name),rel+'/');else files.push(rel);}}
walk(project);
const sourceEnv=fs.readFileSync(path.join(root,'.env'),'utf8');
const secret=sourceEnv.match(/^LLM_API_KEY=(.*)$/m)?.[1].trim().replace(/^['"]|['"]$/g,'');
assert.ok(secret);
assert.equal(fs.readFileSync(path.join(out,'relocation-test/project/.env'),'utf8'),fs.readFileSync(path.join(out,'private-config/.env'),'utf8'));
for(const rel of files) {
  assert.ok(!/(^|\/)\.env(?:$|\.local$)/.test(rel),`Private file in main payload: ${rel}`);
  assert.ok(!fs.readFileSync(path.join(project,rel)).includes(Buffer.from(secret)),`Secret in public file: ${rel}`);
}
const tracked=cp.execFileSync('git',['ls-files','-z'],{cwd:root,encoding:'utf8'}).split('\0').filter(Boolean);
for(const rel of tracked) {
  assert.ok(fs.existsSync(path.join(project,rel)),`Missing tracked file: ${rel}`);
  if(!rel.startsWith('docs/')&&rel!=='.gitignore')assert.ok(fs.readFileSync(path.join(root,rel)).equals(fs.readFileSync(path.join(project,rel))),`Source differs: ${rel}`);
}
const basePath=path.join(project,'MIGRATION-BASE.json');
const base=JSON.parse(fs.readFileSync(basePath));
delete base.rewritten_links;
base.documents_rewritten=files.filter(r=>r.startsWith('docs/')&&/\.(md|html)$/.test(r)&&fs.existsSync(path.join(root,r))&&!fs.readFileSync(path.join(root,r)).equals(fs.readFileSync(path.join(project,r)))).length;
base.payload_files=files.length;
fs.writeFileSync(basePath,JSON.stringify(base,null,2));
const validationPath=path.join(project,'MIGRATION-VALIDATION.json');
const validation=JSON.parse(fs.readFileSync(validationPath));
validation.credential_restoration_verified=true;
validation.public_payload_key_scan='No project LLM API key found';
validation.tracked_files_present=tracked.length;
validation.non_document_tracked_files_byte_identical=true;
fs.writeFileSync(validationPath,JSON.stringify(validation,null,2));
const manifest=files.sort().map(rel=>({path:'project/'+rel,bytes:fs.statSync(path.join(project,rel)).size,sha256:crypto.createHash('sha256').update(fs.readFileSync(path.join(project,rel))).digest('hex')}));
fs.writeFileSync(path.join(stage,'FILE-MANIFEST.json'),JSON.stringify(manifest,null,2));
console.log(JSON.stringify({payload_files:files.length,bytes:manifest.reduce((n,f)=>n+f.bytes,0),tracked_files:tracked.length,private_restore_verified:true,public_key_scan_passed:true},null,2));
