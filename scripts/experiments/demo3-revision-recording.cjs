// Record the current L4 workbench; keep only allowlisted receipt fields in the evidence.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const stamp = new Date().toISOString().replace(/[:.]/g, '');
const out = path.resolve('outputs/research/demo3-revision-film-' + stamp);
const web = process.env.DEMO_WEB_URL || 'http://localhost:3047';
const content = '交付范围只含本次评审材料。\n请核对清单后回复。';

async function capture() {
  fs.mkdirSync(out);
  const browser = await chromium.launch({ channel: 'msedge' });
  const size = { width: 1280, height: 900 };
  const ctx = await browser.newContext({ viewport: size, recordVideo: { dir: out, size } });
  const page = await ctx.newPage(), video = page.video(), start = performance.now();
  const marks = {}, posts = [], states = [], errors = [];
  const hold = ms => page.waitForTimeout(ms);
  const center = el => el.evaluate(e => e.scrollIntoView({ block: 'center', behavior: 'instant' }));
  const mark = name => { marks[name] = (performance.now() - start) / 1000; };
  try {
    await page.route('**/v1/harness/**', r => {
      if (!['localhost','127.0.0.1'].includes(new URL(r.request().url()).hostname)) return r.abort();
      return r.continue({ headers: { ...r.request().headers(), 'x-user-id': 'qa-revision-' + stamp } });
    });
    page.on('pageerror', e => errors.push(e.name));
    page.on('request', r => {
      if (r.method() === 'POST') posts.push(r.url().endsWith('/action-controls') ? r.postDataJSON().command : new URL(r.url()).pathname);
    });
    async function clickAndRead(button, suffix) {
      const [r] = await Promise.all([page.waitForResponse(x => x.request().method()==='POST' && x.url().endsWith(suffix)), button.click()]);
      expect(r.ok()).toBe(true);
      const a = (await r.json()).run.office_action;
      expect(a.model_called).toBe(false); expect(a.external_action).toBe('none'); expect(a.risk_level).toBe('L4');
      states.push({ revision:a.revision, target:a.target_label, preview:a.preview, status:a.status,
        model_called:a.model_called, external_action:a.external_action,
        receipt:a.receipt ? {target:a.receipt.target, content:a.receipt.content} : null });
      return a;
    }
    await page.goto(web);
    await page.getByRole('button',{name:'新建任务',exact:true}).click();
    await page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}).click();
    const s=page.locator('.unified-workbench'), button=name=>s.getByRole('button',{name,exact:true});
    await s.getByRole('button',{name:/^L4/}).click();
    const a1=await clickAndRead(button('启动 Control Loop'),'/runs');
    expect(a1.revision).toBe(1);
    const facts=s.locator('.office-check-facts'), boxes=facts.getByRole('checkbox'), confirm=button('确认登记测试发件');
    await expect(boxes).toHaveCount(3);
    await center(facts); mark('v1'); await hold(2800);
    for(const b of await boxes.all()) { await b.check(); await hold(450); }
    await expect(confirm).toBeEnabled(); await center(facts); mark('checked'); await hold(2200);
    await button('修改内容').click();
    await s.getByLabel('办理对象').selectOption('client-review');
    await s.getByLabel('事项内容').fill(content);
    await center(s.getByLabel('事项内容')); mark('edit'); await hold(3200);
    const a2=await clickAndRead(button('更新内容并重新核对'),'/action-controls');
    expect(a2.revision).toBe(2); expect(a2.target_label).not.toBe(a1.target_label);
    expect(a2.preview).toBe(content); await expect(s.getByText('逐项核对 · 第 2 版')).toBeVisible();
    await center(facts);
    for(const b of await boxes.all()) await expect(b).not.toBeChecked();
    await expect(confirm).toBeDisabled(); mark('invalidated'); await hold(4000);
    for(const b of await boxes.all()) { await expect(confirm).toBeDisabled(); await b.check(); await hold(700); }
    await expect(confirm).toBeEnabled(); await center(confirm); mark('ready'); await hold(2000);
    const final=await clickAndRead(confirm,'/action-controls');
    expect(final.receipt.target).toBe(a2.target_label); expect(final.receipt.content).toBe(content);
    const receipt=s.locator('.office-action-receipt'); await expect(receipt).toContainText('未发送真实邮件');
    await center(receipt); mark('receipt'); await hold(4200);
    expect(posts).toEqual(['/v1/harness/runs','revise','confirm']); expect(errors).toEqual([]);
    mark('end');
    fs.writeFileSync(path.join(out,'report.json'),JSON.stringify({web,states,posts,marks,errors},null,2),{flag:'wx'});
  } finally {
    await ctx.close(); await video.saveAs(path.join(out,'session.webm')); await video.delete(); await browser.close();
  }
  console.log(out);
}
capture().catch(e => {console.error(e);process.exitCode=1;});
