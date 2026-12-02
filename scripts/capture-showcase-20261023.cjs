const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createRequire} = require('node:module');
const root = path.resolve(__dirname, '..');
const req = createRequire(path.join(root, 'apps/web/package.json'));
const {chromium, expect} = req('@playwright/test');
const ts = req('typescript');
const folder = path.join(root, 'docs/showcase/office-agent-20261023');
const cases = require(path.join(folder, 'cases.js'));
const baseURL = process.env.SHOWCASE_APP_URL || 'http://localhost:3000';
// Load only existing fixture declarations, never register or execute their test suites.
const fixtureFile = path.join(root, 'apps/web/e2e/harness-workbench.spec.ts');
const source = ts.createSourceFile(fixtureFile, fs.readFileSync(fixtureFile,'utf8'), ts.ScriptTarget.Latest,true);
const declarations = ts.factory.updateSourceFile(source, source.statements.filter(s => ts.isImportDeclaration(s)||ts.isVariableStatement(s)||ts.isFunctionDeclaration(s)||ts.isInterfaceDeclaration(s)||ts.isTypeAliasDeclaration(s)));
const compiled = ts.transpileModule(ts.createPrinter().printFile(declarations)+'\nexports.mockHarness=mockHarness;exports.demo2Snapshot=demo2Snapshot;exports.demo2PartialAmbiguousSnapshot=demo2PartialAmbiguousSnapshot;', {compilerOptions:{module:ts.ModuleKind.CommonJS,esModuleInterop:true,target:ts.ScriptTarget.ES2022}}).outputText;
const fixtures={};
new vm.Script('(function(require,exports){'+compiled+'\n})').runInThisContext()(createRequire(fixtureFile),fixtures);
async function run() {
  fs.mkdirSync(path.join(folder,'images'),{recursive:true});
  const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
  const manifest=[];
  try {
    for (const item of cases.filter(c=>!process.env.SHOWCASE_CASE || c.id===process.env.SHOWCASE_CASE)) {
      const context=await browser.newContext({viewport:{width:1600,height:1000},deviceScaleFactor:1,locale:'zh-CN',baseURL,serviceWorkers:'block'});
      const page=await context.newPage(); page.setDefaultTimeout(12000);
      const errors=[], facts=[], blocked=[];
      page.on('pageerror',e=>errors.push(e.message));
      const owner='showcase_20261023_'+item.id+'_'+Date.now();
      await page.route('**/v1/**',async route=>{
        const r=route.request(),u=new URL(r.url());
        const mutation=!['GET','HEAD','OPTIONS'].includes(r.method());
        const action=item.group===3 && ((u.pathname.endsWith('/runs')&&!!r.postDataJSON()?.action)||u.pathname.endsWith('/action-controls'));
        if(mutation&&!action){blocked.push(u.pathname);return route.abort('blockedbyclient');}
        return route.continue({headers:{...r.headers(),'x-user-id':owner}});
      });
      if(item.group===3) page.on('response',async r=>{
        if(r.request().method()==='POST' && r.url().includes('/v1/harness/')) {
          try{const b=await r.json();const a=b.run?.office_action;if(a)facts.push({runId:b.run.run_id,runVersion:b.run.version,status:a.status,revision:a.revision,model_called:a.model_called,external_action:a.external_action,receipt:a.receipt?.kind});}catch{}
        }
      });
      if(item.id==='finance')await fixtures.mockHarness(page,{verifiedFinanceArtifactAuditPending:true});
      if(item.id==='release')await fixtures.mockHarness(page,{releaseEffect:true});
      if(item.id==='evidence')await fixtures.mockHarness(page,{sourceRecovery:true});
      if(item.group===2){
        await fixtures.mockHarness(page);
        let wave=0,current;
        const body={workspace_id:'forte-public-office',instruction:item.instruction};
        await page.route('**/v1/harness/**',async route=>{
          const r=route.request(),p=new URL(r.url()).pathname;
          const reply=(value,status=200)=>route.fulfill({status,contentType:'application/json',body:JSON.stringify(value)});
          if(p.endsWith('/runs')&&r.method()==='POST'){current=fixtures.demo2Snapshot(body,0);return reply({run:current,replayed:false},202);}
          if(p.endsWith('/workers')&&r.method()==='POST'){wave++;current=item.id==='partial'?fixtures.demo2PartialAmbiguousSnapshot(body):fixtures.demo2Snapshot(body,wave);return reply(current,202);}
          if(current&&p.includes('/tasks/'))return reply({task_id:current.task_id,task_version:current.task_version??1,current_run_id:current.run_id,run_sequence:1,parent_run_id:null,lineage:[{run_id:current.run_id,run_sequence:1,parent_run_id:null,status:current.status}]});
          if(current&&p.includes('/runs/')&&r.method()==='GET'&&!p.endsWith('/events'))return reply(current);
          return route.fallback();
        });
      }
      let step=0;
      async function shot(focus){
        if(focus)await focus.scrollIntoViewIfNeeded();
        await page.evaluate(()=>document.fonts.ready);
        await page.screenshot({path:path.join(folder,'images',`${item.id}-${++step}.png`),animations:'disabled'});
        console.log(item.id,step);
      }
      await page.goto(item.group===2?'/agent-capabilities':'/');
      if(item.group<3){
        await page.getByRole('textbox',{name:'任务指令',exact:true}).fill(item.instruction);
        await shot();
        await page.getByRole('button',{name:'启动 Control Loop',exact:true}).click();
        if(item.group===2){
          await page.getByRole('button',{name:'查看协作计划',exact:true}).click();
          await expect(page.getByTestId('adaptive-workunit-dag')).toBeVisible();
          await shot();
          await page.getByRole('button',{name:'确认并开始协作',exact:true}).click();
          await expect(page.getByRole('button',{name:'继续下一批',exact:true})).toBeVisible();
          await shot();
          if(item.id==='swarm'){
            await page.getByRole('button',{name:'继续下一批',exact:true}).click();
            await expect(page.getByText('协作已完成',{exact:true})).toBeVisible();await shot();
          }
        }else if(item.id==='evidence'){
          const open=page.locator('.loop-gap').getByRole('button',{name:'选择原文位置'});
          await expect(open).toBeVisible();await shot();await open.click();
          const dialog=page.getByRole('dialog');
          await expect(dialog.getByRole('button',{name:'确认位置并继续',exact:true})).toBeDisabled();
          await shot();await dialog.getByRole('radio').first().check();
          await expect(dialog.getByRole('button',{name:'确认位置并继续',exact:true})).toBeEnabled();await shot();
        }else{
          await expect(page.locator('.workspace-artifacts')).toBeVisible();await shot();
          await page.getByRole('button',{name:/^成果与建议/}).click();
          await page.locator('.workspace-artifact-file').first().evaluate(el=>el.scrollIntoView({block:'start'}));
          await shot();
        }
      }else{
        await page.getByRole('button',{name:'新建任务',exact:true}).click();
        await page.getByRole('button',{name:'办理事项',exact:true}).click();
        const section=page.getByRole('region',{name:'单步事项'});
        await section.getByLabel('事项类型').selectOption({draft:'extract_excerpt',send:'send_message',judgment:'compare_materials'}[item.id]);
        await section.getByLabel('事项标题').fill(item.short);
        await section.getByLabel('事项内容',{exact:true}).fill(item.content);
        if(item.id==='judgment')await section.getByLabel('第二份材料').fill(item.alternative);
        if(item.id==='send')await section.getByLabel('办理对象').selectOption('client-review');
        await shot(section);await section.getByRole('button',{name:'开始办理',exact:true}).click();
        await expect(section.locator('.office-control-context')).toBeVisible();
        if(item.id==='send')await section.locator('.office-risk-lens > summary').click();
        await shot(item.id==='send'?section.locator('.office-action-review'):section);
        if(item.id==='draft'){
          await section.getByRole('button',{name:'编辑这份草稿'}).click();
          await section.getByLabel('编辑摘录草稿').fill('项目评审拟于周五进行。\n人工补充：交付日期尚未批准，须由项目负责人确认后再对外沟通。');
          await section.getByRole('button',{name:'保存草稿修改'}).click();
          await expect(section.locator('.office-control-context')).toContainText('第 2 版');await shot(section);
        }else if(item.id==='send'){
          for(const box of await section.getByRole('checkbox').all())await box.check();
          await section.getByRole('button',{name:'修改内容',exact:true}).click();
          await section.getByLabel('事项内容',{exact:true}).fill('项目评审材料已整理。补充：交付日期未获批准，请勿作为正式承诺。本次仅作测试记录。');
          await section.getByRole('button',{name:'更新内容并重新核对'}).click();
          const confirm=section.getByRole('button',{name:'确认登记测试发件'});
          await expect(confirm).toBeDisabled();
          for(const box of await section.getByRole('checkbox').all())await expect(box).not.toBeChecked();
          await section.locator('.office-version-changes > summary').click();
          if(await section.locator('.office-risk-lens').getAttribute('open')!==null)await section.locator('.office-risk-lens > summary').click();
          await shot(section.locator('.office-action-review'));
          for(const box of await section.getByRole('checkbox').all())await box.check();
          await confirm.click();await expect(section.locator('.office-action-receipt')).toContainText('未发送真实邮件');await shot(section.locator('.office-action-receipt'));
        }else{
          await expect(section.getByRole('radio',{name:'采用材料 A'})).not.toBeChecked();
          await section.getByRole('radio',{name:'采用材料 B'}).check();
          await expect(section.getByRole('button',{name:'记录这次判断'})).toBeDisabled();
          await section.getByLabel('判断理由').fill('本次草稿暂采用较新的会议记录，正式截止日期仍请负责人确认。');
          await section.getByRole('button',{name:'记录这次判断'}).click();
          await expect(section.locator('.office-decision-result')).toContainText('不是业务审批');await shot(section);
        }
      }
      expect(step).toBe(item.steps.length);expect(blocked).toEqual([]);expect(errors).toEqual([]);
      if(item.group===3){expect(facts.length).toBeGreaterThan(0);for(const f of facts){expect(f.model_called).toBe(false);expect(f.external_action).toBe('none');}}
      const entry={id:item.id,capturedAt:new Date().toISOString(),appUrl:baseURL,owner:item.group===3?owner:null,viewport:{width:1600,height:1000},source:item.group===3?'live-fixed-rule-api':'controlled-existing-fixture',steps:step,facts,pageErrors:errors,blockedRequests:blocked};
      fs.writeFileSync(path.join(folder,`capture-${item.id}.json`),JSON.stringify(entry,null,2));manifest.push(entry);
      await context.close();
    }
    console.log('Captured',manifest.length,'cases');
  }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
