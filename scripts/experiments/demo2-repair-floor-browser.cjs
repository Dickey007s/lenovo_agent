// Replay only in an isolated browser. Never save downloaded forms as participant returns.
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const {chromium} = require('../../apps/web/node_modules/@playwright/test');

async function main(bundle, diagnostic, output) {
  const report = JSON.parse(await fs.readFile(diagnostic,'utf8'));
  assert.equal(report.kind,'organizer_only_oracle_distance_not_human_responses');
  const receipt = {kind:'automated_browser_witness_not_participant_data',study:report.study,forms:[]};
  const browser = await chromium.launch({channel:'msedge'});
  try {
    receipt.browser = browser.version();
    for (let form = 1; form <= 6; form++) {
      const context = await browser.newContext({offline:true,acceptDownloads:true});
      try {
        const page = await context.newPage();
        await page.goto(pathToFileURL(path.resolve(bundle,'participants','review-'+form+'.html')).href);
        const packet = JSON.parse(await page.locator('#packet').textContent());
        assert.equal(packet.study,report.study);
        assert.equal(packet.form,form);
        const checks = [];
        for (const [i,t] of packet.tasks.entries()) {
          const row = report.rows.find(r=>r.form===form && r.code===t.code);
          const modified = new Set();
          let valueEdits=0, added=0, removed=0;
          assert.equal(await page.locator('#counter').textContent(),t.code+' · '+(i+1)+' / 3');
          for (const [field,target] of Object.entries(row.passing_target)) {
            const group = page.getByRole('group',{name:field,exact:true});
            const picker = group.getByRole('combobox');
            assert.equal(await picker.inputValue(),t.draft[field].value);
            if (await picker.inputValue()!==target.value) {
              await picker.selectOption(target.value); modified.add(field); valueEdits++;
            }
            for (const ref of Object.keys(t.sources)) {
              const box=group.getByRole('checkbox',{name:ref,exact:true});
              const old=await box.isChecked(), next=target.refs.includes(ref);
              assert.equal(old,t.draft[field].refs.includes(ref));
              if(old!==next) {
                await box.setChecked(next); modified.add(field); if(next) added++; else removed++;
              }
            }
          }
          const actual = [modified.size,valueEdits,added,removed];
          assert.deepEqual(actual,[row.fields,row.change_value,row.add_ref,row.remove_ref]);
          checks.push({code:t.code,changed_fields:modified.size,value_edits:valueEdits,add_ref:added,remove_ref:removed});
          if (i<2) await page.getByRole('button',{name:'提交本题'}).click();
        }
        const ready = page.waitForEvent('download');
        await page.getByRole('button',{name:'完成核对'}).click();
        const download = await ready;
        const parts = [];
        for await (const chunk of await download.createReadStream()) parts.push(chunk);
        const saved=JSON.parse(Buffer.concat(parts).toString('utf8'));
        assert.equal(saved.study,report.study); assert.equal(saved.form,form);
        assert.deepEqual(saved.answers.map(a=>a.code),checks.map(c=>c.code));
        for(const answer of saved.answers) {
          const target=report.rows.find(r=>r.code===answer.code).passing_target;
          const canonical=Object.fromEntries(Object.entries(answer.final).map(([k,c])=>[k,{value:c.value,refs:c.refs.slice().sort()}]));
          assert.deepEqual(canonical,target); assert.deepEqual(answer.opens,[]);
        }
        await download.delete();
        receipt.forms.push({form,download_matches_target:true,checks});
      } finally { await context.close(); }
    }
  } finally { await browser.close(); }
  await fs.writeFile(output,JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});
  console.log('6 offline forms; 18 drafts; downloaded targets verified. No human submissions saved.');
}
main(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
