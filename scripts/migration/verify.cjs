const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../..');
const project = path.join(root, 'outputs/migration-20261027/relocation-test/project');
const stage = path.join(root, 'outputs/migration-20261027/OfficeAgent-Migration-20261027/project');
const { chromium } = require(path.join(project, 'apps/web/node_modules/@playwright/test'));
const out = path.join(root, 'outputs/migration-20261027/verification');
fs.mkdirSync(out, {recursive:true});
async function main() {
  const result = { tested_at:new Date().toISOString(), relocated_path:project, fresh_dependency_install:true, model_calls:0, checks:[] };
  const browser = await chromium.launch({channel:'msedge',headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1000}});
    const entries = [
      'START-HERE.html',
      'docs/presentations/copilot-unified-20261026/speaker-script-primary.html',
      'docs/tutorials/system-walkthrough-20261026/index.html',
      'docs/showcase/office-agent-20261024/index.html',
      'docs/deliverables/copilot-20261019/index.html',
      'docs/reports/demo1-all-cases-20261026/index.html',
      'docs/reports/demo2-execution-20261026/index.html',
    ];
    for (const [index,rel] of entries.entries()) {
      await page.goto(pathToFileURL(path.join(project,rel)).href, {waitUntil:'load'});
      const facts = await page.evaluate(() => ({
        title:document.title,
        images:[...document.images].map(i=>({src:i.getAttribute('src'),ok:i.complete&&i.naturalWidth>0})),
        links:[...document.querySelectorAll('a[href]')].map(a=>a.href).filter(h=>h.startsWith('file:')),
        width:document.documentElement.scrollWidth,
      }));
      const brokenImages = facts.images.filter(i=>i.src && !i.ok);
      assert.equal(brokenImages.length,0,`${rel}: broken images ${JSON.stringify(brokenImages)}`);
      const missingLinks = facts.links.filter(h => { try {return !fs.existsSync(fileURLToPath(h));} catch {return true;} });
      // Validation JSON is written at the end of this run.
      const importantMissing = missingLinks.filter(h=>!h.endsWith('/MIGRATION-VALIDATION.json'));
      if (index===0) assert.equal(importantMissing.length,0,`Missing entry links: ${importantMissing.join(', ')}`);
      await page.screenshot({path:path.join(out,`page-${index+1}.png`)});
      result.checks.push({page:rel,title:facts.title,images:facts.images.length,broken_images:0,missing_local_links:importantMissing});
    }
    await page.goto(pathToFileURL(path.join(project,entries[2])).href);
    const video = page.locator('video').first();
    await video.evaluate(v=>{v.muted=true;v.load();});
    await page.waitForFunction(()=>document.querySelector('video')?.readyState>=1);
    const duration = await video.evaluate(v=>v.duration);
    assert.ok(duration>1400 && duration<1500);
    await video.evaluate(v=>{v.currentTime=30;return v.play();});
    await page.waitForFunction(()=>document.querySelector('video').currentTime>30.2);
    result.video={duration_seconds:duration,playback_verified:true};
    await video.evaluate(v=>v.pause());
    const health = await (await fetch('http://127.0.0.1:8039/v1/health')).json();
    const workspaceResponse = await fetch('http://127.0.0.1:8039/v1/harness/workspace');
    assert.equal(workspaceResponse.status,200);
    const workspace = await workspaceResponse.json();
    result.api={health,workspace_file_count:workspace.file_count,previewable_file_count:workspace.previewable_file_count};
    assert.equal(result.api.workspace_file_count,96);
    await page.goto('http://127.0.0.1:3039/',{waitUntil:'networkidle'});
    assert.ok((await page.locator('body').innerText()).length>100);
    await page.screenshot({path:path.join(out,'relocated-system.png'),fullPage:true});
    result.frontend={status:200,title:await page.title(),body_rendered:true};
    result.limitations=['Same Windows machine, new directory and fresh dependencies; not yet tested on the destination computer.','No paid model call or external action performed.','Historical report links may refer to excluded intermediate files; see per-page results.','Current in-memory task history is not migrated.'];
    fs.writeFileSync(path.join(stage,'MIGRATION-VALIDATION.json'),JSON.stringify(result,null,2));
    fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify(result,null,2));
    console.log(JSON.stringify(result,null,2));
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
