const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { execFileSync } = require('node:child_process');

async function main() {
  const root = path.resolve(__dirname, '../docs/reports/office-agent-recordings-20261008');
  const output = path.resolve(__dirname, '../outputs/office-recordings-20261008/report-check');
  fs.mkdirSync(output, { recursive: true });
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'recording-manifest.json'), 'utf8'));
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const results = [];
  try {
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 390, height: 844 }]) {
      const page = await browser.newPage({ viewport });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto(pathToFileURL(path.join(root, 'index.html')).href);
      for (let i = 0; i < manifest.videos.length; i++) {
        const recording = manifest.videos[i];
        await page.locator('.chapter').nth(i).click();
        await page.waitForFunction(() => document.querySelector('video').readyState >= 2);
        const initial = await page.locator('video').evaluate(v => ({ width: v.videoWidth, height: v.videoHeight, duration: v.duration }));
        if (initial.width !== 1920 || initial.height !== 1208 || initial.duration < 20) throw new Error(`Invalid video metadata: ${JSON.stringify(initial)}`);
        const target = recording.steps[Math.min(1, recording.steps.length - 1)].time;
        await page.locator('.step').nth(1).click();
        await page.waitForFunction(t => { const v=document.querySelector('video');return !v.paused && v.currentTime >= t; }, target);
        await page.waitForTimeout(550);
        await page.locator('video').evaluate(v => v.pause());
        await page.locator('#speed').selectOption('1.5');
        const playback = await page.locator('video').evaluate(v => ({ rate:v.playbackRate,time:v.currentTime }));
        // file:// videos taint canvas. Decode bytes independently without relaxing browser security.
        const bytes = execFileSync(process.env.FFMPEG_PATH || 'G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffmpeg.exe',
          ['-v','error','-ss',String(playback.time),'-i',path.join(root,recording.video),'-vf','scale=384:242',
            '-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1']);
        let dark=0,light=0;for(let n=0;n<bytes.length;n+=3){const l=(bytes[n]+bytes[n+1]+bytes[n+2])/3;if(l<130)dark++;if(l>200)light++;}
        const pixels = { ...playback,dark,light,decoder:'FFmpeg; browser playback tested separately' };
        if (pixels.dark < 100 || pixels.light < 1000 || pixels.rate !== 1.5) throw new Error(`Invalid decoded frame or playback rate: ${JSON.stringify(pixels)}`);
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth-document.documentElement.clientWidth);
        if (overflow > 0) throw new Error(`Horizontal overflow ${overflow}px at ${viewport.width}`);
        await page.screenshot({ path: path.join(output, `${recording.id}-${viewport.width}.png`), fullPage: true });
        const localFiles = await page.locator('a[href]').evaluateAll(nodes => nodes.map(n => n.getAttribute('href')).filter(h => h && !h.startsWith('http') && !h.startsWith('#')));
        for (const file of localFiles) if (file !== 'verification.json' && !fs.existsSync(path.resolve(root, file))) throw new Error(`Broken report link ${file}`);
        if (i === 1 || i === 2) {
          const provenance = await page.locator('#provenance').innerText();
          if (!provenance.includes('受控测试数据')) throw new Error('Missing fixture provenance');
        }
        results.push({ id:recording.id,viewport,metadata:initial,decodedFrame:pixels,overflow });
      }
      await page.locator('#previous').click();
      if (!await page.locator('#video-title').innerText().then(t => t.includes('Demo2'))) throw new Error('Previous clip failed');
      await page.locator('#next').click();
      if (!await page.locator('#next').isDisabled()) throw new Error('Last clip boundary failed');
      await page.locator('.chapter').first().click();
      await page.waitForFunction(() => document.querySelector('video').readyState >= 2);
      await page.locator('#continuous').check();
      await page.locator('video').evaluate(async v => { v.currentTime=v.duration-.25;await v.play(); });
      await page.waitForFunction(() => document.querySelector('#video-title').textContent.includes('Demo1'));
      await page.waitForFunction(() => !document.querySelector('video').paused);
      await page.locator('video').evaluate(v => v.pause());
      await page.locator('details').first().locator('summary').click();
      if (!await page.locator('#modules').isVisible()) throw new Error('Module details did not open');
      await page.locator('details').nth(1).locator('summary').click();
      await page.waitForFunction(() => [...document.querySelectorAll('.still img')].every(i => i.complete && i.naturalWidth === 1920));
      if (errors.length) throw new Error(errors.join('\n'));
      await page.close();
    }
  } finally {
    await browser.close();
  }
  fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify({ status:'passed', checkedAt:new Date().toISOString(),
    checks:['file:// playback','four local MP4s','step seeking','playback speed','previous/next boundaries','continuous playback',
      'module disclosure','full-resolution stills','local links','decoded nonblank frames','desktop/mobile horizontal overflow','page errors'],results },null,2));
  fs.copyFileSync(path.join(output, 'verification.json'), path.join(root, 'verification.json'));
  console.log(`PASS: ${results.length} video/viewport combinations; local playback, controls, frames and links verified.`);
}
main().catch(error => { console.error(error);process.exitCode=1; });
