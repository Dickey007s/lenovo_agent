// Verify the local review against the recorded run, and exercise every offline link in Edge.
const {chromium,expect}=require('../../apps/web/node_modules/@playwright/test');
const fs=require('node:fs'),p=require('node:path'),{pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
const vm=require('node:vm');
const twoStops=process.argv.includes('--two-stops');
const choice=process.argv.includes('--evidence-choices');
assert(!(twoStops&&choice),'Choose one kit');
const root=p.resolve(__dirname,'../..'),kit=p.join(root,'docs/设计方案/figma',choice?'demo2-evidence-choices':twoStops?'demo2-two-stops':'demo2-review');
const read=f=>JSON.parse(fs.readFileSync(f,'utf8')), source=read(p.join(kit,'boards.json'));
const html=fs.readFileSync(p.join(kit,'review.html'),'utf8');
const spec=JSON.parse(html.match(/<script type="application\/json" id="data">([^<]+)<\/script>/)[1]);
const foldable=source.boards.filter(b=>b.foldSummary);
assert.equal(spec.boards.length,source.boards.length+foldable.length);
for(const board of source.boards){
  const actual=spec.boards.find(b=>b.id===board.id);
  if(!board.foldSummary){assert.deepEqual(actual,board);continue}
  const id=board.id+'-folded', folded=spec.boards.find(b=>b.id===id);
  assert.deepEqual(actual,{...board,links:[['收起全部流程',id],...board.links]});
  assert.deepEqual(folded,{...board,id,folded:true,links:[['展开全部流程',board.id],...board.links]});
}
const capture='demo2-selected-minutes-2026-11-21T142951144Z';
function runPlugin(failAt){
  // Contract smoke, not a Figma renderer. Only append, overrides, links and rollback are simulated.
  let count=0,actions=0;const messages=[];
  class Node{
    constructor(type){this.type=type;this.id=String(++count);this.children=[];this.x=this.y=0;this.height=50;this.name='';this.removed=false;}
    appendChild(child){if(child.parent)child.parent.children=child.parent.children.filter(n=>n!==child);child.parent=this;this.children.push(child)}
    resize(w,h){this.width=w;this.height=h}
    createInstance(){const n=new Node('INSTANCE');for(const t of this.children){const copy=new Node(t.type);copy.name=t.name;copy.characters=t.characters;n.appendChild(copy)}return n}
    findOne(match){return this.children.find(match)}
    async setReactionsAsync(r){if(++actions===failAt)throw Error('forced link failure');this.reactions=r}
    remove(){this.parent.children=this.parent.children.filter(c=>c!==this);this.removed=true}
  }
  const page=new Node('PAGE');const prior=new Node('FRAME');prior.name='原画板';page.appendChild(prior);
  const make=t=>{const n=new Node(t);page.appendChild(n);return n};
  const figma={currentPage:page,createText:()=>make('TEXT'),createFrame:()=>make('FRAME'),createComponent:()=>make('COMPONENT'),
    listAvailableFontsAsync:async()=>[{fontName:{family:'Noto Sans SC',style:'Regular'}}],loadFontAsync:async()=>{},
    closePlugin:s=>messages.push(s),viewport:{scrollAndZoomIntoView(){}}};
  const code=fs.readFileSync(p.join(kit,'code.js'),'utf8');
  return (async()=>{
    await vm.runInNewContext(code,{figma});
    if(failAt){assert.deepEqual(page.children,[prior]);assert.match(messages[0],/中止/);return}
    const boards=page.children.filter(n=>n.type==='FRAME'&&n!==prior);
    assert.equal(boards.length,spec.boards.length);assert.equal(page.children[0],prior);
    const components=spec.boards.some(b=>b.lanes)?2:1;
    assert.equal(page.children.filter(n=>n.type==='COMPONENT').length,components);
    const targetId=id=>boards[spec.boards.findIndex(b=>b.id===id)].id;
    assert.equal(boards.flatMap(n=>n.children.filter(c=>c.type==='INSTANCE')).length,spec.boards.reduce((n,b)=>n+b.rows.length,0));
    for(const [i,n] of boards.entries()){
      const nav=n.children.find(x=>x.name==='页面导航');
      assert.deepEqual(nav.children.map(btn=>btn.name),spec.boards[i].links.map(([label])=>label));
      for(const [j,btn] of nav.children.entries())assert.equal(btn.reactions[0].actions[0].destinationId,targetId(spec.boards[i].links[j][1]));
      for(const [li,lane] of (spec.boards[i].lanes||[]).entries()){
        const row=n.children.find(c=>c.name===lane.title);
        assert.equal(row.reactions[0].actions[0].destinationId,targetId(lane.to));
        if(spec.boards[i].foldSummary)assert.equal(row.children.find(c=>c.name==='本项状态').characters,spec.boards[i].foldSummary[li]);
        const strip=row.children.find(c=>c.name==='流程');
        if(spec.boards[i].folded)assert.equal(strip,undefined);
        else assert.deepEqual(strip.children.map(c=>[c.type,...c.children.map(t=>t.characters)]),lane.steps.map(([l,s])=>['INSTANCE',l,s]));
      }
    }
    await vm.runInNewContext(code,{figma});
    assert.equal(page.children.length,boards.length+components+1);assert.match(messages[1],/未覆盖/);
  })();
}
async function main(){
  if(choice){
    const receipts=read(p.join(root,'docs/evidence/DEMO2-NEXT-EVIDENCE-20261122.json')).results;
    for(const [row,id] of [['R19','design'],['R17','ops']]){
      const {visits,fields}=receipts.individual.archived_rows[row];
      const last=spec.boards.find(b=>b.id===id+'-'+visits.length);
      assert(last.meta.includes('2 / 2 栏可确定'));
      assert.equal(last.lanes[1].steps[2][1],fields['独立工位']);
    }
    assert.equal(receipts.whole_row_allowed.archived_rows.R19.visits.length,1);
  }else if(twoStops){
    const records=read(p.join(root,'docs/evidence/DEMO2-HANDOFF-LIVE-RECEIPTS-20261122.json')).rows;
    const held=records.find(r=>r.eventNames.at(-1)==='automatic_scope_blocked');
    assert.equal(records.filter(r=>r.status==='completed').length,1);assert.equal(records.length,2);
    assert.match(source.boards.find(b=>b.id==='live').meta,/1 \/ 2 项已完成/);
    assert.equal(held.calls,1);assert.equal(held.findings.length,0);assert(!held.eventNames.includes('analysis_started'));
    assert(records.every(r=>r.delegated===0&&r.topology==='single_controller'));
    const anchor=records.find(r=>r.status==='completed').findings[0].anchors[0];
    assert(anchor.matchesPreview);assert.deepEqual(spec.boards.find(b=>b.id==='source').rows[1],
      ['第 '+anchor.start+' 行',anchor.file,anchor.excerpt]);
  }else{
  const receipt=read(p.join(root,'outputs/research',capture,'report.json'));
  assert.equal(receipt.run.id,spec.run);assert.equal(receipt.startsBeforeConfirm,0);assert.equal(receipt.starts.length,1);
  assert.equal(receipt.run.route,'single_controller');assert.equal(receipt.run.anchored,2);assert.equal(receipt.run.calls,3);
  if(process.argv.includes('--snapshot')){
    const res=await fetch((process.env.DEMO_API_URL||'http://127.0.0.1:8037')+'/v1/harness/runs/'+spec.run,
      {headers:{'x-user-id':'qa-selected-minutes-2026-11-21T142951144Z'},signal:AbortSignal.timeout(12000)});
    assert(res.ok);const r=await res.json();assert.equal(r.version,spec.version);
    const board=id=>spec.boards.find(b=>b.id===id);
    assert.deepEqual(board('route').rows.slice(0,2).map(x=>x[2]),r.topology_admission.reasons);
    assert.deepEqual(board('receipt').rows.map(x=>x[2]),r.result.findings.map(f=>f.fact_summary));
    assert.deepEqual(board('anchors').rows.map(x=>[x[0],x[2]]),r.result.findings.map(f=>[
      '第 '+f.evidence_anchors[0].start+' 行',f.evidence_anchors[0].excerpt]));
  }
  }
  await runPlugin();await runPlugin(4);
  const out=p.join(root,'outputs/research','demo2-review-kit-'+new Date().toISOString().replace(/[:.]/g,''));
  fs.mkdirSync(out);const browser=await chromium.launch({channel:'msedge'});const evidence=[];
  try{for(const width of [1440,390]){
    const page=await browser.newPage({viewport:{width,height:920}});const remote=[],errors=[];
    page.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});page.on('pageerror',e=>errors.push(e.message));
    const url=pathToFileURL(p.join(kit,'review.html')).href;
    for(const b of foldable){
      await page.goto(url+'#'+b.id);
      const facts=async()=>page.locator('nav,.meta,.lane h2,.lane p,.lane a,.foot').allTextContents();
      const before=await facts(), steps=await page.locator('.step').allTextContents();
      assert(steps.length>0);
      await page.getByRole('link',{name:'收起全部流程'}).click();
      await expect(page.locator('.step')).toHaveCount(0);assert.deepEqual(await facts(),before);
      await page.getByRole('link',{name:'展开全部流程'}).click();
      await expect(page.locator('.step')).toHaveCount(steps.length);
      assert.deepEqual(await facts(),before);assert.deepEqual(await page.locator('.step').allTextContents(),steps);
    }
    let links=0;
    for(const b of spec.boards){for(const [label,dest] of [...b.links,...(b.lanes||[]).map(l=>[l.cta,l.to])]){
      await page.goto(url+'#'+b.id);await expect(page.getByRole('heading',{level:1})).toHaveText(b.title);
      await page.getByRole('link',{name:label,exact:true}).click();
      await expect(page).toHaveURL(url+'#'+dest);
      await expect(page.getByRole('heading',{level:1})).toHaveText(spec.boards.find(x=>x.id===dest).title);links++;
    }
      await page.goto(url+'#'+b.id);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.screenshot({path:p.join(out,b.id+'-'+width+'.png'),fullPage:true});
    }
    assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);evidence.push({width,links,remote:remote.length,errors:errors.length});await page.close();
  }}finally{await browser.close()}
  fs.writeFileSync(p.join(out,'checks.json'),JSON.stringify({spec:spec.title,spec_version:spec.version,snapshot_checked:process.argv.includes('--snapshot'),
    browser:evidence,plugin_contract:'simulated; repeat and failure checked',native_figma:false},null,2),{flag:'wx'});
  console.log(out,evidence);
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
