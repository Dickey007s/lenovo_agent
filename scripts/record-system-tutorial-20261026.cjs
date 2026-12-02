const fs = require('node:fs');
const path = require('node:path');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const ts = require('../apps/web/node_modules/typescript');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'outputs/system-tutorial-20261026');
const web = 'http://localhost:3027';
const api = 'http://localhost:8027/v1/harness';
fs.mkdirSync(path.join(out, 'stills'), { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
function declaration(file, name) {
  const source = ts.createSourceFile(file, fs.readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true);
  const statement = source.statements.find(s => ts.isVariableStatement(s) && s.declarationList.declarations.some(d => d.name.getText(source) === name));
  const code = ts.transpileModule(ts.createPrinter().printNode(ts.EmitHint.Unspecified, statement, source), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const target = {}; new Function('exports', code)(target); return target[name];
}
const examples = declaration(path.join(root, 'apps/web/app/task-journey.tsx'), 'OFFICE_EXAMPLES');
const chapter = process.argv[2] || 'demo1';
async function main() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const context = await browser.newContext({ viewport: { width: 1680, height: 1050 }, locale: 'zh-CN', recordVideo: { dir: path.join(out, 'raw'), size: { width: 1680, height: 1050 } } });
  await context.addInitScript(() => {
    const attach = () => {
      const cursor = document.createElement('div'); cursor.id = 'tutorial-cursor';
      cursor.style.cssText = 'position:fixed;left:820px;top:70px;pointer-events:none;z-index:2147483647;width:30px;height:38px;filter:drop-shadow(0 2px 3px #fff)';
      cursor.innerHTML = '<svg width="30" height="38" viewBox="0 0 30 38"><path d="M3 2 L3 29 L10 22 L16 35 L22 32 L16 20 L27 20 Z" fill="#111827" stroke="white" stroke-width="2"/></svg>';
      document.documentElement.append(cursor);
      window.addEventListener('mousemove', e => { cursor.style.left = e.clientX + 'px'; cursor.style.top = e.clientY + 'px'; });
      window.addEventListener('mousedown', e => { const ring = document.createElement('div'); ring.style.cssText = `position:fixed;left:${e.clientX-20}px;top:${e.clientY-20}px;width:40px;height:40px;border:3px solid #1674e8;border-radius:50%;pointer-events:none;z-index:2147483646;background:#1674e820`; document.documentElement.append(ring); setTimeout(() => ring.remove(), 650); });
    };
    document.addEventListener('DOMContentLoaded', attach, { once: true });
  });
  const page = await context.newPage();
  const origin = Date.now();
  page.setDefaultTimeout(25000);
  const scenes = [], runs = [], errors = [], mutations = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => { if (r.method() === 'POST') mutations.push({ at: (Date.now()-origin)/1000, url: r.url(), body: r.postDataJSON() }); });
  const now = () => (Date.now()-origin)/1000;
  async function click(locator) {
    await locator.scrollIntoViewIfNeeded();
    const b = await locator.boundingBox(); if (!b) throw Error('Invisible click target');
    await page.mouse.move(b.x+b.width/2, b.y+b.height/2, { steps: 35 });
    await page.waitForTimeout(450); await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up(); await page.waitForTimeout(800);
  }
  async function point(locator) { await locator.scrollIntoViewIfNeeded(); const b=await locator.boundingBox(); if(b) await page.mouse.move(b.x+Math.min(b.width/2,220), b.y+Math.min(b.height/2,55), {steps:35}); }
  const taskInput = () => page.getByRole('textbox',{name:'任务指令',exact:true});
  async function scene(id, title, narration, action) {
    await page.waitForTimeout(500); const start=now();
    if(action) await action();
    await page.waitForTimeout(2200);
    await page.screenshot({path:path.join(out,'stills',`${id}.png`)});
    const item={id,chapter,title,narration,start,end:now(),screen:await page.locator('body').innerText()};
    scenes.push(item); save(`${chapter}-scenes.json`,scenes); console.log(`SCENE ${id} ${title}`);
  }
  async function view(name) { await click(page.getByRole('navigation',{name:'工作区视图'}).getByRole('button',{name,exact:true})); }
  async function settle(id, label) {
    const deadline=Date.now()+660000; let previous=-1, changed=Date.now(), run;
    while(Date.now()<deadline) {
      const r=await fetch(`${api}/runs/${encodeURIComponent(id)}`); if(!r.ok) throw Error(`read ${r.status}`); run=await r.json();save(`${label}-run.json`,run);
      if(run.version!==previous){ previous=run.version;changed=Date.now();console.log(`${label}: ${run.status}, calls ${run.budget.model_calls_used}`); }
      if(['completed','failed','stopped'].includes(run.status)||(run.status==='waiting_input'&&Date.now()-changed>20000)) {runs.push(run);return run;}
      await page.waitForTimeout(1600);
    }
    throw Error(`Run still active after recording deadline: ${id}`);
  }
  async function prepare(index) {
    await click(page.locator('.unified-new'));
    await click(page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true}));
    await click(page.locator('.office-division-examples summary'));
    await click(page.locator('.office-division-examples').getByRole('button',{name:new RegExp(examples[index].title)}));
    await click(page.locator('.loop-contract-settings summary'));
    await page.getByRole('spinbutton',{name:'最大轮次',exact:true}).fill('2');
    await page.getByRole('spinbutton',{name:'模型调用',exact:true}).fill('6');
    await page.getByRole('spinbutton',{name:'Agent 执行时间',exact:true}).fill('600');
    await click(page.locator('.loop-contract-settings summary'));
  }
  async function start() {
    const promise=page.waitForResponse(r=>r.request().method()==='POST'&&r.url()===`${api}/runs`);
    await click(page.getByRole('button',{name:'启动 Control Loop',exact:true}));
    const response=await promise;if(!response.ok())throw Error(`Start ${response.status()}`);return(await response.json()).run;
  }
  try {
    await page.goto(web,{waitUntil:'domcontentloaded'});await page.waitForTimeout(1800);
    if(chapter==='navigation') {
      await click(page.locator('.unified-new'));await click(page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true}));
      await scene('02a','怎样选择一个演示任务','自己演示时，先点击新建任务，再选择第一种工作区。在任务输入区下方展开办公任务与人机分工示例，选择按明确例外整理权限。这个操作只填入要求，你还可以修改文字。它不会立刻调用模型，所以可以先给观众讲清任务，再决定什么时候开始。',async()=>{await click(page.locator('.office-division-examples summary'));await click(page.locator('.office-division-examples').getByRole('button',{name:/按明确例外整理权限/}));});
      await scene('02b','交付要求和运行设置怎么理解','交付要求决定本次主要做页面分析，还是请求系统支持的文件成果。运行设置则限制最多处理几轮、调用多少次模型和执行多久。本次录制用两轮、六次调用、十分钟的上限。上限不是一定会用满，也不是已经发生的次数。设置好以后，再提交任务。',async()=>{await click(page.locator('.loop-contract-settings summary'));await page.getByRole('spinbutton',{name:'最大轮次',exact:true}).fill('2');await page.getByRole('spinbutton',{name:'模型调用',exact:true}).fill('6');await page.getByRole('spinbutton',{name:'Agent 执行时间',exact:true}).fill('600');});
      for(const s of scenes){s.chapter='demo1';s.sourceChapter='navigation';}save('navigation-scenes.json',scenes);
    } else if(chapter==='demo1') {
      await click(page.locator('.unified-new'));
      await click(page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true}));
      await scene('01','先认识同一个工作台','这不是三个互不相干的产品。左侧的三个入口，是同一个办公系统的三种演示重点。第一种关注一个任务怎样持续推进，以及遇到证据不足时怎样交给人。第二种关注多个任务怎样组织执行。第三种集中展示确认、修改和拒绝等人机边界。本次重点带你操作前两种。',()=>point(page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true})));
      await scene('02','资料与任务不是一回事','左侧共享资料库是系统能够读取的办公材料。这里有表格、文档和其他文件。点击文件只是查看材料，不会立刻创建任务，也不会把整份资料库全部送给模型。真正开始工作，需要你先给出目标，再提交任务。原文件保持只读，任务分析结果保存在自己的执行记录里。',()=>click(page.getByText('3月20日-4月20日入职时间表.csv',{exact:true}).first()));
      await prepare(3);
      await scene('03','案例一：规则明确，直接整理','第一个例子是为吴嘉木整理软件权限清单。请先看要求：核对个人记录，再按照资料里已经写明的例外规则，列出保留和不开通的软件。这里没有让模型开通账号。演示时先把目标、输入材料和输出说清楚，观众就知道接下来要检查什么，而不是只看一个正在运行的动画。',()=>point(taskInput()));
      let initial;
      await scene('04','提交后，系统才真正开始','现在点击启动。这里的英文按钮指的是任务执行循环：系统先整理计划，再读取本轮相关资料，分析后核对引用，最后保留结果。它不是每次都要问人。规则明确、材料够用的部分，应该由系统直接处理。后面的纯模型等待时间会剪短，但操作顺序和真实结果不会替换。',async()=>{initial=await start();});
      const rule=await settle(initial.run_id,'rule');await page.waitForTimeout(1800);
      await scene('05','先看系统已经处理了什么','现在看任务页的实际结果。系统已处理这一栏，展示已经采用的分析。重点不是绿色标记的数量，而是有没有按个人例外整理清楚：哪些软件保留，哪些软件不应开通。明确规则不需要再交给人重复裁决。这里完成的是清单分析，并不是在外部系统里操作权限。',async()=>{await view('任务');await point(page.getByRole('region',{name:'本次人机分工'}));});
      await scene('06','回看首轮处理安排','展开首轮记录，可以看到用户要求、本轮文件和处理安排。计划处理和已送入分析要分开理解。前者表示选中了材料，后者表示分析阶段确实接收了材料。这些是可核对的执行记录，不是模型内部的完整思维过程。演示时用它说明系统读了什么、准备做什么就足够了。',()=>click(page.getByText('查看首轮目标、资料与安排',{exact:true})));
      await scene('07','原文依据在哪里','现在切到依据。这里把结果和原文位置连接起来。证据的意思不是模型说自己有信心，而是你能回到具体文件，找到支持或限制这条判断的文字。先看结论，再点开它的来源，是理解这个系统最重要的操作习惯。引用能定位，并不自动保证模型理解完全正确。',()=>view('依据'));
      const evidenceButtons=page.getByRole('button',{name:/核对原文|查看原文|查看依据/});
      if(await evidenceButtons.count()) await scene('08','打开原文，检查例外条件','打开原文以后，不只看被高亮的几个字，也看附近的条件和例外。比如个人备注是否覆盖通用配置，引用是不是同一个人的记录。人在这里进行的是有上下文的复核，不是面对一句结论盲目点同意。如果只是查看来源，并不会重新启动模型。',()=>click(evidenceButtons.first()));
      if(await page.getByRole('dialog').count()) {const close=page.getByRole('button',{name:/返回任务|关闭/});if(await close.count())await click(close.last());else await page.keyboard.press('Escape');}
      await prepare(4);
      await scene('09','案例二：账面余额不等于到账','第二个例子把任务明确写成两项。第一项从往来明细表整理账面金额，第二项找银行到账回单，判断是否真正收到款。为什么要这样设计？因为余额是账面记录，到账是另一个需要凭证支持的事实。不能让模型用看起来相关的表格，填补本来不存在的银行证明。',()=>point(taskInput()));
      await scene('10','提交缺证据的任务','现在提交这两项要求。我们要观察的不是任务最后是否显示一个完成字样，而是系统有没有保留第一项的有效分析，同时把第二项缺少的材料单列。缺材料和模型没有找到位置，是两种不同的问题。前者需要真实资料，后者可能是系统自身需要重新核对。',async()=>{initial=await start();});
      const missing=await settle(initial.run_id,'missing');await page.waitForTimeout(1800);
      await scene('11','看清自动处理与人工补充的边界','这里请同时看系统已处理、需要你参与，以及尚未完成的工作。能够从原表得到的金额应该保留；没有银行回单，就不能声称已经到账。需要人参与并不总是让人选一个答案。有时真正需要的是补充事实。当前演示没有把不存在的材料补出来，也没有自动发送催款。',async()=>{await view('任务');await point(page.getByRole('region',{name:'本次人机分工'}));});
      await scene('12','检查表格引用，而不是猜数字','接着回到依据，核对公司名称、科目和表格行。空白字段不能擅自解释成零，也不能把余额当作逾期金额。演示这个例子时，你可以总结为：有证据的部分先做，缺证据的部分明确留下。当前页面的业务待办和后台执行结束是两个层次，不要把它讲成整项业务已经办完。',()=>view('依据'));
      await prepare(5);
      await scene('13','案例三：改变规则需要人的选择','第三个例子仍然是入职清单，但增加了一个尚未批准的变更请求：希望开通 GitHub Enterprise。这里要区分整理现规则和改变现规则。系统可以先把现规则允许的部分整理出来；如果变更与个人备注冲突，就需要负责人决定。用户提出一个希望，不等于已经授权执行。',()=>point(taskInput()));
      await scene('14','让系统先完成能做的部分','现在启动这个任务。系统会核对个人备注和覆盖规则，而不是看到冲突就把全部工作丢给人。人机协作的设计重点，是把需要判断的那个问题单独拿出来，同时保留已经能完成的清单。这样人在接手时知道自己到底要决定什么，不需要重做前面的材料分析。',async()=>{initial=await start();});
      const handoff=await settle(initial.run_id,'handoff');await page.waitForTimeout(1800);
      await scene('15','定位真正需要人的问题','现在看实际返回的分工。先识别已经整理的内容，再找需要你参与的那一项。打开问题时，我们要看三件事：冲突是什么，原文在哪里，可以选择哪条后续路径。不是把所有不确定性统称为低置信度，而是把为什么需要人说具体。',async()=>{await view('任务');await point(page.getByRole('region',{name:'本次人机分工'}));});
      const choice=page.getByRole('button',{name:'查看问题与选项',exact:true}).first();
      if(await choice.count()) {
        await scene('16','先看依据，再做决定','现在打开问题与选项。这个界面把事实、影响、人工动作放在一起。请注意，选项不应该预先替你勾好。这里的人不是给模型的措辞点赞，而是在原文约束下决定继续按现规则，还是准备变更申请。两条路径仍然只是分析或草稿，不是直接开通账号。',()=>click(choice));
        const dialog=page.getByRole('dialog');
        await expect(dialog.getByRole('radio',{checked:true})).toHaveCount(0);
        await expect(dialog.getByRole('button',{name:'接受并交给 Agent',exact:true})).toBeDisabled();
        const maintain=dialog.getByRole('radio',{name:/维持|保持|遵循.*现|不开通/}).first();
        await scene('17','明确选择后才允许交接','这次演示选择维持现规则。点击选项之后，再核对下面显示的下一步。确认按钮现在才可用，意味着系统收到了人的明确选择。这个动作不代表管理员已经执行权限变更，它只是把明确的处理方向交回给智能体，继续完成同一个业务任务。',()=>click(maintain));
        let child;
        await scene('18','续办仍属于原任务','现在接受并交给智能体。系统不会在左侧另建一个无关的业务任务，而是在同一任务里生成后续处理分支。可以把任务理解成一个文件夹，把每段执行理解成文件夹里的一次处理记录。前一段的输入、结果和选择保留，后续执行也有自己的记录。',async()=>{const promise=page.waitForResponse(r=>r.request().method()==='POST'&&r.url().endsWith('/continue'));await click(dialog.getByRole('button',{name:'接受并交给 Agent',exact:true}));const r=await promise;if(!r.ok())throw Error('Continuation failed');child=(await r.json()).run;if(child.task_id!==handoff.task_id)throw Error('Task changed');});
        await settle(child.run_id,'child');await page.waitForTimeout(1800);
        await scene('19','切换原记录与后续分支','这里可以切换初始处理和后续分支。切回历史只是查看，不会重新执行，也不会覆盖旧结果。当前这条后续分支展示的是人的选择之后系统实际做了什么。演示时用这一步收尾：人作必要判断，系统接着处理，原有证据和历史不断开。',async()=>{await view('任务');await point(page.getByRole('navigation',{name:'切换任务分支'}));});
        await scene('20','成果和任务状态分别看','最后打开成果。页面上的分析、保留版本，以及可下载文件是不同东西。本次入职案例主要是带依据的页面分析，并没有实际开通权限，也不能把一个文本建议说成已经完成的业务动作。讲解时先说交付了什么，再说还需要谁来决定，观众就能理解系统的实际价值。',()=>view('成果'));
      } else {
        await scene('16','本次没有形成可提交的人工选择','这次真实运行没有形成可提交的人工选择，所以不能假装已经走完确认和续办。你应该检查当前待办和原文，而不是为了演示强行点一个不存在的按钮。前面的变更请求仍然不构成开通授权。后续录制会把这一结果与成功的历史交接记录分开说明。');
      }
      save('demo1-outcomes.json',runs.map(r=>({id:r.run_id,status:r.status,calls:r.budget.model_calls_used,findings:r.result?.findings.length,uncovered:r.plan?.uncovered_requirements,decision:r.result?.findings.filter(f=>f.review?.requires_human_decision).length})));
    } else if(chapter==='demo2') {
      await click(page.locator('.unified-new'));await click(page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}));
      await scene('21','多个待办，先看每项的目标','进入第二种演示，页面变成多任务待办。第一项整理跨部门办公摘要，第二项整理招聘要求，第三项核对一笔往来账。它们是三个独立目标，不是同一任务拆成三个步骤。每项都写清输入和输出，但没有预先规定必须几个人，也没有指定某个智能体扮演某个角色。',()=>point(page.getByRole('region',{name:'多任务待办'})));
      await scene('22','先约定执行范围','展开运行范围，可以看到每项任务的调用和时间上限，以及只读约束。这里允许系统在批准资料范围内自行组织分析，所以常规派发不再要求人逐个点击确认。这个自动处理权限不包含发邮件、改原件、开通账号或做录用决定。先约定范围，后面才能少打扰人。',()=>click(page.getByText('运行范围与用量',{exact:true})));
      const ids=[];const listener=async r=>{if(r.request().method()==='POST'&&r.url()===`${api}/runs`&&r.ok())ids.push((await r.json()).run.run_id);};page.on('response',listener);
      await scene('23','一键开始多个真实任务','现在开始全部待办。页面会分别向后端提交任务，前一个任务不需要等模型分析完，后一个就能开始。每项有自己的状态和结果。因此，一项失败不应该被其他两项的成功掩盖。左侧历史记录只是入口，不代表有一个已经实现的全局优先级调度系统。',()=>click(page.getByRole('button',{name:'开始全部待办',exact:true})));
      await expect(page.getByRole('button',{name:'查看任务',exact:true})).toHaveCount(3,{timeout:90000});save('batch-ids.json',ids);
      await scene('24','任务数量不等于执行人数','现在看到的是三个任务都已经受理。这里的单智能体或多智能体执行，是系统给每项任务确定的方式。不要把三个待办误说成三个工作者，更不要把规划和分析两次模型调用理解成两个工作者。我们接下来进入一项任务，看真实的分工和结果。');
      await scene('25','进入复杂任务看实际安排','打开第一项办公摘要。任务页里的分工图只显示当前后端已经形成的安排。规划还没返回时，它可以显示正在评估，但不能提前画出几个已经完成的工作者。这个例子涉及人事、招聘和财务的不同材料，是否值得委派，仍然要看这一次的实际判断。',()=>click(page.getByRole('button',{name:'查看任务',exact:true}).first()));
      const finals=[];for(const [i,id] of ids.entries())finals.push(await settle(id,`todo-${i+1}`));await page.waitForTimeout(2000);
      await view('任务');
      const first=finals[0];
      await scene('26','解释本次为什么这样分工',`本次第一项实际采用${first.topology_admission?.mode==='adaptive_readonly_workers'?'多个执行智能体协作':'主智能体自行处理'}，保留了${first.plan?.units.length||0}个工作项。工作项是要完成的事情，智能体是执行这些事情的角色，两者不必一一对应。先看分工依据，理解系统认为哪些内容可以放在一起处理，哪些有独立分析的收益，而不是只关注图里有几个框。`,async()=>{const b=page.getByText('查看分工依据',{exact:true}).first();if(await b.count())await click(b);else await point(page.getByRole('region',{name:'Agent 分工'}));});
      await scene('27','模型提出方案，代码控制边界','这里的执行方式不是单纯按文件数量切分。模型先提出自行处理还是委派的建议，再由服务端检查来源范围、依赖关系、剩余预算和风险。服务端可以拒绝不合适的计划。也就是说，模型负责理解任务和提出组织方案，代码负责把可执行的范围守住。分工理由不是经过校准的难度分数。',()=>point(page.getByRole('region',{name:'Agent 分工'})));
      const graph=page.getByRole('region',{name:'Agent 分工'});
      const detail=graph.getByText(/^(查看结果|任务与结果)$/).first();
      if(await detail.count())await scene('28','逐个看执行者真正返回的结果','展开一个执行者的结果，可以看到它负责的内容和实际返回的分析。返回结果不等于结果被采用；系统还要核对来源和引用。只有通过检查的贡献才能进入当前成果。一个节点完成，也不代表别的节点自动完成。演示时挑一个节点讲清楚，比一口气展开所有技术记录更容易理解。',()=>click(detail));
      await scene('29','什么时候才会新增工作',first.adaptive_reviews?.length?`本次共有${first.adaptive_reviews.length}次处理后的协调检查，实际新增工作决定为${first.adaptive_reviews.filter(r=>r.status==='expanded').length}次。所谓自适应，不是一定要越开越多人，而是根据已有结果判断是否还缺必要工作。没有必要时就不新增。新增建议还必须经过来源、依赖和预算检查，才能进入真实执行。`:'这次没有形成处理后的追加检查记录，所以不能把初始分工讲成执行中扩编。当前系统已经区分工作项和执行者，但多工作项由主智能体处理之后再扩编的路径，还没有接通。真正新增工作时，需要有后端记录和新增工作标识；不是在图上多画一个框就算实现。',async()=>{const text=graph.getByText(/检查结果|不新增|单 Agent 处理后/).first();if(await text.count())await point(text);});
      await scene('30','协作也要回到原文','现在切到依据。多个执行者并没有降低证据要求。每条采用结果仍然需要能回到批准的文件和原文位置。这个例子里，人事记录、招聘条件和财务行不能互相冒充依据。协作解决的是组织工作，不是让几段模型回答相互投票以后就自动变成事实。',()=>view('依据'));
      await scene('31','回到待办总览，分别交代结果','返回本次待办。这里可以快速看每项完成了什么，还有什么没完成。进入详情再返回，不需要重新提交这组任务。这个批次是当前页面组织起来的展示，刷新页面后应从历史找已经受理的任务，而不是误以为历史消失就重复启动。',async()=>{await click(page.getByRole('button',{name:'返回本次待办',exact:true}));const refresh=page.getByRole('button',{name:'刷新任务',exact:true});if(await refresh.count())await click(refresh);});
      await scene('32','简单任务，一个执行者就够','打开第二项招聘要求。它的目的很窄，只需要从指定文档里整理学历和沟通要求，并保留例外条件。这类任务通常不需要为了显示蜂群而额外组队。你要检查的是完整条件有没有保留，而不是智能体数量是否够多。一个执行者完成得清楚，比多个执行者重复摘录更有意义。',()=>click(page.getByRole('button',{name:'查看任务',exact:true}).nth(1)));
      await scene('33','处理方法不等于多开一个智能体','在分工依据里，有时会出现原文清单整理、规则与例外核对等处理方法。这些是系统按任务选用的固定分析指引，并不是安装了新软件，也不是又启动了一个智能体。主智能体可以用多个方法处理多个工作项。讲清这个区别，就不会把页面中的每一个名词都误当成一个执行角色。',async()=>{await view('任务');const b=page.getByText('查看分工依据',{exact:true}).first();if(await b.count())await click(b);});
      await click(page.getByRole('button',{name:'返回本次待办',exact:true}));
      await scene('34','每个任务的交付都要核对','再看第三项财务摘录。核对公司名称、科目、期初和期末余额，以及借贷方向。这里的交付是整理后的页面分析，不是银行到账证明，也不是修改后的财务账本。多任务演示最后要逐项交代成果，不能只说三个任务都亮绿灯，所以整个办公流程完成了。',()=>click(page.getByRole('button',{name:'查看任务',exact:true}).nth(2)));
      await scene('35','两个演示的区别与共同点','现在可以把前两种演示连起来理解。第一种重点是同一个任务里，哪些部分系统可以推进，哪些判断必须交给人，以及怎样保留历史继续处理。第二种重点是多个目标分别选择合适的执行方式。共同底线是有来源、有真实执行记录、有明确的权限范围。它们使用同一个系统，不是两套割裂的产品。',()=>view('成果'));
      save('demo2-outcomes.json',finals.map(r=>({id:r.run_id,status:r.status,approach:r.plan?.execution_approach,units:r.plan?.units.length,workers:r.worker_runs.length,calls:r.budget.model_calls_used,reviews:r.adaptive_reviews})));
      page.off('response',listener);
    } else if(chapter==='extras') {
      const rule=JSON.parse(fs.readFileSync(path.join(out,'rule-run.json'),'utf8'));
      await click(page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true}));
      await click(page.locator('.unified-task-items').getByRole('button').filter({hasText:'按明确例外整理权限'}).first());
      await view('依据');
      await scene('08','打开原文，检查例外条件','现在打开这一条依据。请看原文高亮，也看附近的条件和例外。比如个人备注是否覆盖通用配置，引用是不是同一个人的记录。人在这里进行的是有上下文的复核，不是面对一句结论盲目点同意。只是查看来源不会重新启动模型，也不会消耗一次新的分析调用。',()=>click(page.getByRole('button',{name:'核对这条依据',exact:true}).first()));
      scenes.at(-1).chapter='demo1';scenes.at(-1).sourceChapter='extras';save('extras-scenes.json',scenes);
      const instruction='为周会准备跨部门资料核对结果。\n1. 对《3月20日-4月20日入职时间表.csv》里的员工，结合《入职物资权限软件分配.pdf》，整理岗位配置与个人备注的对应关系，特别解释特殊备注覆盖默认规则的情况，引用两份来源。\n2. 分别整理《文本评测岗位JD.docx》和《外卖商户BD岗位JD.docx》的任职条件，区分必备、加分与可放宽条件，保留各自限定语，不把两个岗位的条件混合。\n3. 根据《2026往来明细.xlsx》整理绵阳长城发展融资担保有限公司的其他应收往来期初、本期变动、期末及方向，核对表内金额关系，明确空白字段与到账凭证的边界。\n本次只分析文件记载并保留原文证据。资料中已经明确的例外直接应用，不申请改变规则，不作业务审批、候选人评判或外部操作。分别交付三部分分析，不需要新的业务决策。';
      const response=await fetch(`${api}/runs`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({instruction,idempotency_key:'tutorial-complex-20261026-1',output_preference:'analysis_only',execution_policy:'automatic_readonly',loop:{max_rounds:3,max_files_per_round:8,max_model_calls:10,deadline_seconds:600}})});
      if(!response.ok)throw Error(`Complex start ${response.status}`);const initial=(await response.json()).run;save('complex-start.json',initial);
      const final=await settle(initial.run_id,'complex');
      await page.reload({waitUntil:'domcontentloaded'});await click(page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}));
      await click(page.locator('.unified-task-items').getByRole('button').filter({hasText:'为周会准备跨部门资料核对结果'}).first());await view('任务');
      const team=final.topology_admission?.mode==='adaptive_readonly_workers';
      await scene('29a','补充实跑：更复杂的资料核对',team?'为了比较真正需要协作的情况，我另外运行了一个更复杂的目标：核对入职名单与规则、区分两个岗位的要求，再核对财务行。本次系统选择了委派。指令没有指定智能体人数，也没有预先安排角色。这里看到的是这次真实执行形成的工作项和执行者，而不是为了让图更热闹补画的节点。':'我还另外实跑了一个更复杂的跨部门目标。请以本页实际状态为准：这次没有形成多智能体协作，不能为了演示强行称为蜂群。模型的委派建议必须通过服务端准入；任务复杂并不保证一定组队。我们把这个结果保留下来，方便你区分设计想达到的效果和当前真实执行的效果。',()=>point(page.getByRole('region',{name:'Agent 分工'})));
      scenes.at(-1).chapter='demo2';scenes.at(-1).sourceChapter='extras';
      await scene('29b','协作的价值要由结果说明',`本次实际保留${final.worker_runs.length}份执行者回执，使用${final.budget.model_calls_used}次模型调用。${team?'分工以后，查看每一份结果是否解决了自己的问题，再检查来源。':'即使没有组队，也应核对任务有没有真正交付。'}处理后的追加工作，还需要单独的协调记录。不要把最初的任务拆分说成执行中新增，也不要把多个模型调用说成多个智能体。这几个数字分开讲，才算真正讲明白自适应执行。`,async()=>{const graph=page.getByRole('region',{name:'Agent 分工'});const more=graph.getByText('查看分工依据',{exact:true});if(await more.count())await click(more);const result=graph.getByText(/^(查看结果|任务与结果)$/).first();if(await result.count())await click(result);});
      scenes.at(-1).chapter='demo2';scenes.at(-1).sourceChapter='extras';save('extras-scenes.json',scenes);
    } else if(chapter==='history') {
      await page.goto('http://localhost:3000',{waitUntil:'domcontentloaded'});
      await click(page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}));
      await click(page.locator('.unified-task-items').getByRole('button').filter({hasText:'准备今日办公摘要'}).first());await view('任务');
      const history=await(await fetch('http://localhost:8000/v1/harness/runs/harness:625e272735f547e788a79cfc8451346c')).json();save('historical-swarm-run.json',history);
      if(history.worker_runs.length!==3)throw Error('Historical ledger changed');
      await scene('29c','历史实跑回看：三个执行者协作','为了让你看懂多智能体协作的界面，现在打开另一条历史真实运行记录。请注意，这不是刚才任务中新出现的三个智能体。这条记录产生于主智能体优先策略调整之前，不能拿它保证当前同样指令仍会这样分工。我们只用这次历史记录解释：系统真的委派之后，页面应该怎么看。',()=>point(page.getByRole('region',{name:'Agent 分工'})));
      const graph=page.getByRole('region',{name:'Agent 分工'});
      await scene('29d','每个执行者有自己的工作与来源','这里三个执行者分别处理行政、招聘和财务内容。每个框代表一项真实执行安排，不是动画效果。工作者只能读取自己获准的资料，返回分析以后，再经过系统核对。协作的价值在于不同工作可以分别推进，而不是让三个模型围着同一个问题重复回答。',async()=>{const b=graph.getByText('查看分工依据',{exact:true});if(await b.count())await click(b);});
      await scene('29e','展开节点，核对实际贡献','现在展开一个执行者的结果。它处理了什么、返回了什么、哪些结果被采用，都要有实际记录。演示时先讲这一份贡献，再回到整个任务看成果如何汇合。即使某个工作者失败，其他已采用的结果也不应该被抹掉。不过这个画面本身不能证明所有失败恢复场景都已经跑通。',async()=>{const b=graph.getByText('查看结果',{exact:true}).first();await click(b);});
      await scene('29f','初始组队和执行中扩编要分开','这条历史记录显示了真实组队，但不能单凭三个节点就说发生了动态扩编。初始组队是计划阶段决定谁来做；执行中扩编则需要看到结果以后，又发现新的必要工作，并经过服务端批准。本次历史记录的协调检查没有新增工作。以后介绍自适应时，就按这两个时间点分别解释。',()=>point(graph));
      for(const s of scenes){s.chapter='demo2';s.sourceChapter='history';s.provenance='Historical real-provider run displayed in current UI; pre-primary-first strategy; no new workers launched during this recording.';}
      save('history-scenes.json',scenes);
    } else if(chapter==='demo3') {
      await click(page.locator('.unified-new'));await click(page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}));
      const section=page.getByRole('region',{name:'单步事项'});
      await scene('36','第三种演示：集中观察操作边界','最后简短看第三种演示，帮助你认识系统全貌。这里不是再跑一遍资料分析，而是集中演示自动整理、编辑草稿、补充信息、明确确认和人工判断等边界。当前这些事项由固定的服务端规则控制，不调用大模型。示例材料是为了演示准备的，不是真实客户业务。',()=>click(section.locator('.office-action-examples summary')));
      await section.getByLabel('选择演示案例').selectOption('recheck-change');
      await scene('37','选择示例不等于执行','这次选择内容改变以后重新核对的例子。选中案例只是把演示材料填进表单，你仍然可以检查标题、内容和办理对象。只有点击开始办理，服务端才会检查这份输入。这一点和前两个演示一样：填写、提交和最终确认是不同的动作，不能在用户选中示例时就偷偷执行。',()=>point(section.getByLabel('事项内容',{exact:true})));
      await scene('38','确认必须针对具体内容','开始办理之后，系统要求逐项核对。确认不是一个可以无限复用的通行证，它针对的是当前对象和当前内容。尤其在对外沟通场景，应该让人看得见要发什么、发给谁，再明确确认。本演示只会登记测试发件，不会发送真实邮件。',()=>click(section.getByRole('button',{name:'开始办理',exact:true})));
      await expect(section.getByRole('button',{name:'确认登记测试发件'})).toBeDisabled();
      await scene('39','修改后旧确认失效','这里先勾选核对项，再修改内容。保存后，旧核对会失效，确认按钮重新变为不可用。这就是把人的授权绑定到具体版本，而不是第一次同意以后系统想怎么改都可以。你演示时可以强调这一处变化：不是多加一个确认弹窗，而是保证确认的内容和准备执行的内容一致。',async()=>{for(const box of await section.getByRole('checkbox').all())await click(box);await click(section.getByRole('button',{name:'修改内容',exact:true}));await section.getByLabel('事项内容',{exact:true}).fill('您好，建议周五下午评审，具体时间待双方确认。');await click(section.getByRole('button',{name:'更新内容并重新核对'}));await expect(section.getByRole('button',{name:'确认登记测试发件'})).toBeDisabled();});
      await scene('40','形成测试回执，而不是冒充真实发件','重新检查修改后的对象和内容，再次确认。系统保留的是本次测试事项的回执。回执明确说明没有发送真实邮件。理解这一点，你就能准确介绍第三种演示的价值：它验证的是人机交接与权限控制的交互设计，而不是已经接通所有外部办公系统。',async()=>{for(const box of await section.getByRole('checkbox').all())await click(box);await click(section.getByRole('button',{name:'确认登记测试发件'}));await expect(section.locator('.office-action-receipt')).toContainText('未发送真实邮件');});
      await scene('41','你可以按这条线自己再演示一遍','你可以按这个顺序练习。先解释目标和资料，再启动任务；接着看系统已处理的部分，点开依据核对；遇到缺材料或改变规则，解释为什么需要人；最后展示后续处理和成果。多任务时再补充分工理由与实际结果。始终回答五个问题：输入是什么，系统做了什么，依据在哪里，哪里需要人，最后交付了什么。',()=>point(section.locator('.office-action-receipt')));
    }
  } finally {
    await page.screenshot({path:path.join(out,`${chapter}-last.png`)});
    fs.writeFileSync(path.join(out,`${chapter}-last.txt`),await page.locator('body').innerText());
    save(`${chapter}-receipt.json`,{web,api,recordedAt:new Date().toISOString(),errors,mutations,runs:runs.map(r=>({id:r.run_id,status:r.status,calls:r.budget.model_calls_used})),elapsed:now(),source:'Live app and configured real provider; cursor overlay follows actual Playwright mouse events; no response mocks.'});
    const video=page.video();await context.close();await video.saveAs(path.join(out,`${chapter}.webm`));await browser.close();
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
