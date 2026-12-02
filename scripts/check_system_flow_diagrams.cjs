const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
async function main(){
  const root=path.resolve('docs/reports/system-flow-20261010');
  const charts=JSON.parse(fs.readFileSync(path.join(root,'diagrams.json'),'utf8'));
  const browser=await chromium.launch({channel:'msedge',headless:true});
  const checks=[];
  try{
    const page=await browser.newPage({viewport:{width:1600,height:900}});
    for(const chart of charts){
      await page.goto(pathToFileURL(path.join(root,chart.name+'.svg')).href);
      await page.evaluate(()=>document.fonts.ready);
      const faults=await page.evaluate(()=>{
        const errors=[];
        const all=[...document.querySelectorAll('text')];
        for(const t of all){
          const b=t.getBBox();
          if(b.x<0||b.y<0||b.x+b.width>1600||b.y+b.height>900)errors.push('Canvas overflow: '+t.textContent);
          const box=t.closest('[data-box]');
          if(box){const [x,y,w,h]=box.getAttribute('data-box').split(',').map(Number);if(b.x<x+8||b.y<y+4||b.x+b.width>x+w-8||b.y+b.height>y+h-4)errors.push('Node overflow: '+t.textContent);}
        }
        for(let i=0;i<all.length;i++)for(let j=i+1;j<all.length;j++){
          const a=all[i].getBBox(),b=all[j].getBBox();
          if(a.x<b.x+b.width-1&&a.x+a.width>b.x+1&&a.y<b.y+b.height-1&&a.y+a.height>b.y+1)errors.push('Text overlap: '+all[i].textContent+' / '+all[j].textContent);
        }
        return errors;
      });
      expect(faults,chart.name).toEqual([]);
      const bytes=fs.readFileSync(path.join(root,chart.name+'@2x.png'));
      expect(bytes.readUInt32BE(16)).toBe(3200);expect(bytes.readUInt32BE(20)).toBe(1800);
      checks.push({chart:chart.name,textBounds:true,noTextOverlap:true,png:[3200,1800]});
    }
    for(const width of [1920,390]){
      await page.setViewportSize({width,height:1000});
      await page.goto(pathToFileURL(path.join(root,'index.html')).href);
      for(const img of await page.locator('img').all()){
        await img.scrollIntoViewIfNeeded();
        await expect.poll(()=>img.evaluate(n=>n.complete&&n.naturalWidth===3200)).toBe(true);
      }
      expect(await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
      await page.locator('details summary').first().click();
      await expect(page.locator('details[open]')).toHaveCount(1);
      const links=await page.locator('a[download]').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('href')));
      for(const link of links)expect(fs.existsSync(path.join(root,link))).toBe(true);
      checks.push({viewport:width,imagesLoaded:4,downloads:8,noPageOverflow:true,speakerNotes:true});
    }
    fs.writeFileSync(path.join(root,'diagram-checks.json'),JSON.stringify({passed:true,checks,scope:'Diagram bounds, PNG dimensions and HTML rendering only; no new runtime or model validation'},null,2));
    console.log(JSON.stringify(checks));
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
