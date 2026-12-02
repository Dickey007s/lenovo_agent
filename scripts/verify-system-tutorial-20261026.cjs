const fs=require('node:fs'),path=require('node:path'),{execFileSync,spawnSync}=require('node:child_process');
const {pathToFileURL}=require('node:url');
const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const root=path.resolve(__dirname,'..'),dir=path.join(root,'docs/tutorials/system-walkthrough-20261026'),out=path.join(root,'outputs/system-tutorial-20261026');
const m=JSON.parse(fs.readFileSync(path.join(dir,'manifest.json'),'utf8'));
const file=path.join(dir,'office-agent-walkthrough.mp4');
const probe=p=>JSON.parse(execFileSync('ffprobe',['-v','error','-show_format','-show_streams','-show_chapters','-of','json',p],{encoding:'utf8'}));
const check=probe(file);
const v=check.streams.find(s=>s.codec_type==='video'),a=check.streams.find(s=>s.codec_type==='audio');
if(v.width!==1680||v.height!==1160||v.codec_name!=='h264'||a.codec_name!=='aac')throw Error('Media format mismatch');
if(Math.abs(Number(check.format.duration)-m.duration)>1)throw Error('Duration mismatch');
if(check.chapters.length!==m.scenes.length)throw Error('Chapter count mismatch');
const frames=[];
for(const s of m.scenes){
  const video=path.join(dir,s.file);
  const target=execFileSync('ffmpeg',['-v','error','-i',path.join(dir,'images',`${s.id}.png`),'-vf','scale=168:105','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);
  const frame=execFileSync('ffmpeg',['-v','error','-ss',String(s.duration-2),'-i',video,'-frames:v','1','-vf','crop=1680:1050:0:0,scale=168:105','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);
  if(frame.length!==target.length)throw Error(`Missing frame ${s.id}`);
  let delta=0;for(let i=0;i<target.length;i++)delta+=Math.abs(target[i]-frame[i]);delta/=target.length;
  frames.push({scene:s.id,error:delta});
  if(delta>5)throw Error(`Wrong held screen ${s.id}: ${delta}`);
  if(s.cues.some(c=>c.end>s.duration||c.start<0||c.end<=c.start))throw Error(`Invalid subtitle timing ${s.id}`);
}
const audioLog=spawnSync('ffmpeg',['-hide_banner','-i',file,'-vn','-af','volumedetect','-f','null','NUL'],{encoding:'utf8'});
const meanVolume=Number(audioLog.stderr.match(/mean_volume: ([-\d.]+)/)?.[1]);
const peakVolume=Number(audioLog.stderr.match(/max_volume: ([-\d.]+)/)?.[1]);
if(audioLog.status!==0||!Number.isFinite(meanVolume)||meanVolume<-30)throw Error('Silent or unreadable narration');
// Browser checks exercise the actual offline media, chapter controls and speed selector.
(async()=>{
  const browser=await chromium.launch({channel:'msedge'});
  try {
  const page=await browser.newPage({viewport:{width:1440,height:1100}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.join(dir,'index.html')).href);
  const player=page.locator('#walkthrough');await expect(player).toBeVisible();
  await expect.poll(()=>player.evaluate(v=>Number.isFinite(v.duration))).toBe(true);
  const actualDuration=await player.evaluate(v=>v.duration);if(Math.abs(actualDuration-m.duration)>1)throw Error('Browser media mismatch');
  await page.getByLabel('播放速度').selectOption('1.5');expect(await player.evaluate(v=>v.playbackRate)).toBe(1.5);
  await player.evaluate(v=>{v.muted=true;});
  const btn=page.locator('[data-seek]').nth(5);const target=Number(await btn.getAttribute('data-seek'));await btn.click();
  await expect.poll(()=>player.evaluate(v=>v.currentTime)).toBeGreaterThanOrEqual(target);
  await page.waitForTimeout(1500);const playing=await player.evaluate(v=>({paused:v.paused,width:v.videoWidth,height:v.videoHeight,current:v.currentTime}));
  if(playing.paused||playing.width!==1680)throw Error('Playback failed');await player.evaluate(v=>v.pause());
  await page.screenshot({path:path.join(out,'player-desktop.png')});
  const desktopOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);if(desktopOverflow)throw Error('Desktop overflow');
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(500);await page.screenshot({path:path.join(out,'player-mobile.png'),fullPage:true});
  const mobileOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);if(mobileOverflow)throw Error('Mobile overflow');
  const broken=await page.locator('img').evaluateAll(images=>images.filter(i=>!i.complete||!i.naturalWidth).length);if(broken)throw Error('Broken images');
  const links=await page.locator('a[href]').evaluateAll(a=>a.map(i=>i.getAttribute('href')).filter(h=>h&&!h.startsWith('#')&&!/^https?:|mailto:/.test(h)));
  for(const link of links){if(!fs.existsSync(path.resolve(dir,decodeURIComponent(link.split('#')[0]))))throw Error(`Missing linked file ${link}`);}
  if(errors.length)throw Error(errors.join('\n'));
  fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify({verifiedAt:new Date().toISOString(),duration:actualDuration,width:v.width,height:v.height,codec:v.codec_name,audio:a.codec_name,meanVolume,peakVolume,chapters:check.chapters.length,subtitleCues:m.scenes.reduce((n,s)=>n+s.cues.length,0),frameComparisons:frames,playing,desktopOverflow,mobileOverflow,brokenImages:broken,links:links.length,browserErrors:errors},null,2));
  console.log(JSON.stringify({verified:true,scenes:frames.length,duration:actualDuration}));
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
