const fs=require('node:fs');
const path=require('node:path');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const raw=path.join(root,'outputs/system-tutorial-20261026');
const dest=path.join(root,'docs/tutorials/system-walkthrough-20261026');
const ffmpeg='G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffmpeg.exe';
const ffprobe='G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffprobe.exe';
const probe=p=>JSON.parse(execFileSync(ffprobe,['-v','error','-show_format','-show_streams','-of','json',p],{encoding:'utf8'}));
for(const dir of ['audio','segments','images'])fs.mkdirSync(path.join(dest,dir),{recursive:true});
const scenes=['demo1','demo2','demo3','extras','history','navigation'].flatMap(name=>fs.existsSync(path.join(raw,`${name}-scenes.json`))?JSON.parse(fs.readFileSync(path.join(raw,`${name}-scenes.json`),'utf8')):[]).filter(s=>!['29a','29b'].includes(s.id)).sort((a,b)=>a.id.localeCompare(b.id));
const alignment=fs.existsSync(path.join(raw,'frame-alignment.json'))?JSON.parse(fs.readFileSync(path.join(raw,'frame-alignment.json'),'utf8')):{};
function phrases(text){
  return(text.match(/[^。！？]+[。！？]?/gu)||[]).flatMap(s=>s.length<=54?[s]:(s.match(/[^，；：]+[，；：]?/gu)||[])).flatMap(s=>s.length<=54?[s]:s.match(/.{1,48}/gu)).filter(Boolean);
}
if(process.argv.includes('--prepare')){
  const chunks=scenes.flatMap(s=>phrases(s.narration).map((text,i)=>({id:`${s.id}-${i}`,scene:s.id,text})));
  fs.writeFileSync(path.join(dest,'audio/script.json'),JSON.stringify(chunks,null,2));
  fs.writeFileSync(path.join(dest,'script.md'),'# 办公 Agent 慢速操作讲解\n\n中文合成旁白。当前系统真实录屏，模型纯等待时间剪短，讲解期间延长停留画面。\n\n'+scenes.map(s=>`## ${s.id} ${s.title}\n\n${s.narration}`).join('\n\n'));
  console.log(JSON.stringify({scenes:scenes.length,chunks:chunks.length,dest}));process.exit(0);
}
const selected=process.argv.find(v=>v.startsWith('--chapter='))?.split('=')[1];
const all=[];
const stamp=(sec,ass=false)=>{const ms=Math.round(sec*(ass?100:1000));const factor=ass?100:1000;return `${String(Math.floor(ms/factor/3600)).padStart(2,'0')}:${String(Math.floor(ms/factor/60)%60).padStart(2,'0')}:${String(Math.floor(ms/factor)%60).padStart(2,'0')}${ass?'.':','}${String(ms%factor).padStart(ass?2:3,'0')}`;};
const wrap=s=>s.length>28?s.slice(0,28)+'\\N'+s.slice(28):s;
const header=`[Script Info]\nScriptType: v4.00+\nPlayResX: 1680\nPlayResY: 1160\nWrapStyle: 2\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: Default,Microsoft YaHei,30,&H00FFFFFF,&H00FFFFFF,&H00121820,&H00121820,0,0,0,0,100,100,0,0,1,0,0,2,55,55,26,1\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n`;
let offset=0;const srt=[];
for(const s of scenes){
  const parts=phrases(s.narration).map((text,i)=>({text,file:`${s.id}-${i}.wav`,duration:Number(probe(path.join(dest,'audio',`${s.id}-${i}.wav`)).format.duration)}));
  let time=.6;const cues=parts.map(p=>{const item={start:time,end:time+p.duration,text:p.text};time=item.end;return item;});
  const duration=Math.max(s.end-s.start,time+1.3);
  const file=`segments/${s.id}.mp4`;
  if((!selected||s.chapter===selected)&&(!process.argv.includes('--resume')||!fs.existsSync(path.join(dest,file)))){
    fs.writeFileSync(path.join(dest,`audio/${s.id}-concat.txt`),parts.map(p=>`file '${p.file}'`).join('\n'));
    execFileSync(ffmpeg,['-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',`audio/${s.id}-concat.txt`,'-c:a','pcm_s16le',`audio/${s.id}.wav`],{cwd:dest});
    fs.writeFileSync(path.join(dest,`segments/${s.id}.ass`),header+cues.map(c=>`Dialogue: 0,${stamp(c.start,true)},${stamp(c.end,true)},Default,,0,0,0,,${wrap(c.text)}`).join('\n'));
    const clip=alignment[s.id]||s;
    execFileSync(ffmpeg,['-hide_banner','-loglevel','error','-y','-ss',String(Math.max(0,clip.start)),'-t',String(clip.end-clip.start),'-i',path.join(raw,`${s.sourceChapter||s.chapter}.webm`),'-i',`audio/${s.id}.wav`,
      '-vf',`fps=25,pad=1680:1160:0:0:color=0x121820,tpad=stop_mode=clone:stop_duration=${duration},ass=segments/${s.id}.ass,setsar=1`,
      '-af','loudnorm=I=-18:TP=-1.5:LRA=11,adelay=600:all=1,apad','-t',String(duration),'-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-ar','48000','-ac','2','-movflags','+faststart',file],{cwd:dest,stdio:'inherit'});
    fs.copyFileSync(path.join(raw,'stills',`${s.id}.png`),path.join(dest,'images',`${s.id}.png`));
    console.log(`RENDER ${s.id} ${duration.toFixed(1)}s`);
  }
  const actual=fs.existsSync(path.join(dest,file))?Number(probe(path.join(dest,file)).format.duration):duration;
  all.push({...s,screen:undefined,startInVideo:offset,duration:actual,file,cues});
  for(const c of cues)srt.push(`${srt.length+1}\n${stamp(offset+c.start)} --> ${stamp(offset+c.end)}\n${wrap(c.text).replace('\\N','\n')}\n`);
  offset+=actual;
}
function concat(items,name){
  fs.writeFileSync(path.join(dest,`${name}.txt`),items.map(s=>`file '${s.file}'`).join('\n'));
  const chapters=';FFMETADATA1\n'+items.map(s=>`[CHAPTER]\nTIMEBASE=1/1000\nSTART=${Math.round(s.startInVideo*1000)}\nEND=${Math.round((s.startInVideo+s.duration)*1000)}\ntitle=${s.title}\n`).join('');
  fs.writeFileSync(path.join(dest,`${name}.metadata`),chapters);
  execFileSync(ffmpeg,['-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',`${name}.txt`,'-i',`${name}.metadata`,'-map_metadata','1','-c','copy','-movflags','+faststart',`${name}.mp4`],{cwd:dest,stdio:'inherit'});
}
if(!selected||process.argv.includes('--final')){
  concat(all,'office-agent-walkthrough');
  for(const chapter of ['demo1','demo2','demo3']){let t=0;const subset=all.filter(s=>s.chapter===chapter).map(s=>{const result={...s,startInVideo:t};t+=s.duration;return result;});if(subset.length)concat(subset,chapter);}
  fs.writeFileSync(path.join(dest,'subtitles.srt'),srt.join('\n'));
  fs.writeFileSync(path.join(dest,'manifest.json'),JSON.stringify({createdAt:new Date().toISOString(),duration:offset,narration:'Microsoft Huihui Desktop, local Chinese synthetic voice, rate 0',video:'1680x1050 complete original viewport + 110px subtitle band; H264 AAC 25fps',editing:'Actual recorded browser actions; pure model waits omitted; last frame held for slow explanation; no model responses mocked; visible cursor follows actual mouse events.',scenes:all},null,2));
  console.log(`TOTAL ${offset.toFixed(1)} seconds`);
}
