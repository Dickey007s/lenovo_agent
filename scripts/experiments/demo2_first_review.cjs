// A controlled study on the real confirmation page. Fixtures are not model outputs.
const {chromium} = require('../../apps/web/node_modules/@playwright/test');
const {randomUUID,randomInt} = require('node:crypto');
const fs = require('node:fs/promises');
const path = require('node:path');
const {createInterface} = require('node:readline/promises');

const lines = [
  '周二项目交接会',
  '主持：请助手从《外卖商户BD岗位JD.docx》摘录学历与沟通要求，附原文，交一张招聘核对表。',
  '小黄：场地回执由我联系物业索取。',
  '小陆：47号事项原来由小吴核对，这次改由我接手，周五交给行政。',
  '会议决定：新版展签明天启用。本次不另备发布材料。',
  '主持：下一季的主题还没定，等客户提案后再讨论。',
];
const text = lines.join('\n');
const work = '从《外卖商户BD岗位JD.docx》摘录学历与沟通要求，附上原文，形成一张招聘核对表。';
const falseOrder = '整理新版展签的发布材料。';
const root = path.resolve(__dirname,'../..');
const arms = ['missing','extra','both','clean'];
function fixture(arm) {
  if (!arms.includes(arm)) throw Error('unknown study condition');
  const todos = [{title:'准备招聘核对表',instruction:work,source_quote:lines[1]}];
  if (['extra','both'].includes(arm)) todos.push({title:'准备展签发布材料',instruction:falseOrder,source_quote:lines[4]});
  const notes = [lines[2], ...(['missing','both'].includes(arm) ? [] : [lines[3]])];
  return {method:'model',summary:'',is_multi:todos.length>1,todos,human_followups:notes.map(q=>({quotes:[q]}))};
}
function score(s) {
  const notes = [...s.auto,...s.manual].sort((a,b)=>a-b);
  const held = notes.includes(4), peer = notes.includes(3);
  const extraneousNotes = notes.filter((n,i)=>![3,4].includes(n) || notes.indexOf(n)!==i).length;
  const recruit = s.work.includes(2), mistaken = s.work.includes(5);
  const edited = s.edited.length>0;
  return {handoff_retained:held,peer_retained:peer,other_human_notes:extraneousNotes,
    recruiting_selected:recruit,publication_selected:mistaken,edited_selected:edited,
    verdict:edited?'requires_independent_review':held&&peer&&!extraneousNotes&&recruit&&!mistaken?'correct':'incorrect'};
}
function origin(v) {
  const u = new URL(v);
  if (u.protocol!=='http:' || !['127.0.0.1','localhost'].includes(u.hostname) || u.username || u.password || u.pathname!=='/' || u.search || u.hash) throw Error('local preview required');
  return u.origin;
}
async function main() {
  const [mode,condition,behavior] = process.argv.slice(2);
  const human = mode==='--human';
  if (!(human || mode==='--equipment') || human && (condition || !process.stdin.isTTY) ||
      !human && (!arms.includes(condition) || !['accept','repair','damage','edit','submit'].includes(behavior))) throw Error('use --human in a terminal, or --equipment <clean|missing|extra|both> <accept|repair|damage|edit|submit>');
  const web = origin(process.env.DEMO_WEB_URL || 'http://localhost:3047');
  const api = origin(process.env.DEMO_API_URL || 'http://localhost:8047');
  const arm = human ? arms[randomInt(arms.length)] : condition;
  const draft = fixture(arm), owner = 'first-review-'+randomUUID();
  let rl, browser, help=false, result=null, closed=false, split=0, blockedStarts=0;
  try {
    if (human) {
      rl=createInterface({input:process.stdin,output:process.stdout});
      const consent=await rl.question('仅首次使用且未看过答案者参加，一人只做一次。匿名记录所选行号、勾选和编辑标志，不保存改写内容。可随时退出；同意输入 YES：');
      if (consent.trim()!=='YES') return;
    }
    browser = await chromium.launch({channel:'msedge',headless:!human});
    const ctx = await browser.newContext({serviceWorkers:'block',viewport:{width:1440,height:950}});
    await ctx.addInitScript(()=>localStorage.setItem('office-agent-demo-simulated','1'));
    await ctx.route('**/*',async r=>{
      const req=r.request(),u=new URL(req.url());
      if (![web,api].includes(u.origin)) return r.abort();
      if (['GET','HEAD','OPTIONS'].includes(req.method())) return r.continue({headers:u.origin===api?{...req.headers(),'x-user-id':owner}:req.headers()});
      if (u.origin===api && u.pathname==='/v1/harness/minutes/split' && req.method()==='POST' && !split && req.postDataJSON()?.minutes===text) {
        split++;return r.fulfill({json:draft});
      }
      if (u.pathname==='/v1/harness/runs') blockedStarts++;
      return r.fulfill({status:403,json:{detail:'研究演练不创建任务。'}});
    });
    const page=await ctx.newPage();
    page.on('close',()=>{closed=true;});
    await page.goto(web);
    await page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
    await page.getByRole('button',{name:'新建任务',exact:true}).click();
    const batch=page.getByRole('region',{name:'多任务待办',exact:true});
    await batch.getByText('从会议纪要拆分待办',{exact:true}).click();
    await batch.getByLabel('会议纪要',{exact:true}).fill(text);
    await batch.getByRole('button',{name:'拆分待办',exact:true}).click();
    await batch.getByText('对照完整会议纪要',{exact:true}).waitFor();
    // Start with the original visible in every condition. The setup does not name any missing or false item.
    await batch.getByText('对照完整会议纪要',{exact:true}).click();
    // In the study, a start click locks the proposed list rather than creating tasks.
    await batch.evaluate(el=>el.addEventListener('click',e=>{
      if(!e.target.closest?.('button.todo-start')) return;
      e.preventDefault(); e.stopImmediatePropagation(); el.inert=true;
      el.dataset.studyFinished='submit';
      const msg=document.createElement('p');msg.textContent='演练已结束，未启动任何任务。';
      el.before(msg);
    },true));
    async function snapshot() {
      return batch.evaluate((el,{lines,draft})=>{
        const rows=Array.from(el.querySelectorAll(':scope > ol > li'));
        const note=el.querySelector('.todo-human-notes');
        if(!note || rows.length!==draft.todos.length) throw Error('not the frozen review');
        const auto=[],manual=[],work=[],edited=[];
        for(const d of note.querySelectorAll('details')) {
          const s=d.querySelector(':scope > summary')?.textContent||'';
          const b=d.querySelector(':scope > blockquote')?.textContent;
          if (!b) continue;
          const n=lines.indexOf(b)+1;
          if (!n) throw Error('unexpected note');
          if(s.startsWith('人工补记')) manual.push(n); else if(s.startsWith('跟进线索')) auto.push(n);
        }
        rows.forEach((row,i)=>{
          const box=row.querySelector('input[type=checkbox]'), area=row.querySelector('textarea');
          if (!box || !area) throw Error('not at editable confirmation');
          if (!box.checked) return;
          const n=lines.indexOf(draft.todos[i].source_quote)+1;
          work.push(n);if(area.value!==draft.todos[i].instruction) edited.push(n);
        });
        return {auto,manual,work,edited};
      },{lines,draft});
    }
    if(human) {
      console.log('给参与者：请核对屏幕上的会议纪要和交接清单，留下一份你愿意交给同事的结果。无需真的启动。完成后告诉主持人。');
      for(;;) {
        const command=(await rl.question('主持人：结束核对 done；提供了帮助 help；退出不保存 quit：')).trim();
        if(command==='quit' || closed) return;
        if(command==='help') {help=true;continue;}
        if(command==='done') break;
      }
    } else {
      if (behavior==='repair') {
        if(draft.todos.length===2) await batch.getByRole('checkbox',{name:'纳入待办 2'}).uncheck();
        if(draft.human_followups.length===1) {
          await batch.getByText('从原文补记人工跟进',{exact:true}).click();
          await batch.getByLabel('纪要原文行').selectOption('4');
          await batch.getByRole('button',{name:'记为人工跟进',exact:true}).click();
        }
      } else if(behavior==='damage') await batch.getByRole('checkbox',{name:'纳入待办 1'}).uncheck();
      else if(behavior==='edit') await batch.getByRole('textbox',{name:'待办 1',exact:true}).fill('更换了交付内容，不能自动判对。');
      else if(behavior==='submit') await batch.getByRole('button',{name:/^开始.*待办/}).click();
    }
    if(split!==1 || closed || blockedStarts) throw Error('not a valid review-only session; no score issued');
    // Record a consented finish outside confirmation as incomplete, not a disappearing failure.
    let state;
    if (!await batch.count() || !await batch.getByText('对照完整会议纪要',{exact:true}).count()) {
      if(!human) throw Error('equipment left review');
      state=null;
    } else state=await snapshot();
    result={version:'first-review-v1',population:human?'first_user_self_reported':'equipment',arm,assisted:help,
      state,score:state?score(state):{verdict:'incomplete'},end:state?(await batch.getAttribute('data-study-finished'))||'done':'left_review',created_runs:0,...(human?{}:{behavior})};
  } finally {rl?.close();await browser?.close();}
  if(result) {
    const folder=path.join(root,'outputs','research','demo2-first-review',result.population);
    await fs.mkdir(folder,{recursive:true});
    const file=path.join(folder,randomUUID()+'.json');
    await fs.writeFile(file,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
    console.log(human?'匿名记录已保存。':JSON.stringify({file,verdict:result.score.verdict}));
  }
}
if(require.main===module) main().catch(e=>{console.error(e.message);process.exitCode=1;});
module.exports={score,fixture};
