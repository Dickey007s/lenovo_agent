// Re-read only; a missing or changed Snapshot cannot attest to a historical run.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
async function main([before,after,target]){
  const out={versions:[]},taskIds=new Set();
  for(const dir of [before,after]){
    const protocol=read(path.join(dir,'protocol.json')),inputs=read(path.join(dir,'inputs.json'));
    if(!inputs.qs.every((q,i)=>sha(q)===inputs.hashes[i])) throw Error('input digest mismatch');
    const batches=[];
    for(const n of [1,2]){
      const b=read(path.join(dir,'batch-'+n+'.json'));
      if(b.error||b.posts.length!==3||b.posts.some(p=>p!=='/v1/harness/runs')||b.runs.length!==3)
        throw Error('incomplete start or unexpected control');
      for(const r of b.runs){
        const a=b.accepted.find(a=>a.id===r.id);
        if(!a?.readonly||a.http!==202||a.input!==inputs.hashes[Object.keys(protocol.checks).indexOf(r.case)]
           ||taskIds.has(a.task)) throw Error('unexpected Task identity or input');
        taskIds.add(a.task);
        const resp=await fetch(protocol.api+'/v1/harness/runs/'+encodeURIComponent(a.id),
          {headers:{'x-user-id':b.owner},signal:AbortSignal.timeout(15000)});
        if(!resp.ok)throw Error('snapshot HTTP '+resp.status);
        const s=await resp.json();
        if(s.task_id!==a.task||s.version!==r.version||s.status!==r.status||s.simulated!==false||
           !s.model_receipt?.called||!s.model_receipt.output_used) throw Error('not confirmed current model receipt');
        r.planner={model:s.model_receipt.model,called:true,used:true};
      }
      batches.push({rep:n,posts:b.posts,runs:b.runs});
    }
    out.versions.push({source:path.basename(dir),protocol,inputs,batches});
  }
  const [a,b]=out.versions;
  if(JSON.stringify(a.protocol)!==JSON.stringify(b.protocol)||a.inputs.hashes[1]!==b.inputs.hashes[1])
    throw Error('protocol or unchanged hiring task differs');
  fs.writeFileSync(target,JSON.stringify(out,null,2),{flag:'wx'});
}
main(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1;});
