const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'../outputs/system-tutorial-20261026');
const list=['demo1','demo2','demo3','extras','history','navigation'];
const result={};
for(const chapter of list){
  const file=path.join(root,`${chapter}-scenes.json`);if(!fs.existsSync(file))continue;
  for(const s of JSON.parse(fs.readFileSync(file,'utf8'))){
    const target=execFileSync('ffmpeg',['-v','error','-i',path.join(root,'stills',`${s.id}.png`),'-vf','scale=168:105','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);
    const start=Math.max(0,s.end-1);
    const frames=execFileSync('ffmpeg',['-v','error','-ss',String(start),'-t','7','-i',path.join(root,`${chapter}.webm`),'-vf','fps=5,scale=168:105','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],{maxBuffer:10000000});
    const candidates=[];
    for(let j=0;j<Math.floor(frames.length/target.length);j++){let diff=0;for(let k=0;k<target.length;k++)diff+=Math.abs(frames[j*target.length+k]-target[k]);candidates.push({time:start+j/5,error:diff/target.length});}
    const best=Math.min(...candidates.map(c=>c.error));
    const close=candidates.filter(c=>c.error<=best+.22);
    const match=close.sort((a,b)=>Math.abs(a.time-(s.end+1.4))-Math.abs(b.time-(s.end+1.4)))[0];
    result[s.id]={start:Math.max(0,match.time-(s.end-s.start)),end:match.time,error:match.error,source:chapter,offset:match.time-s.end};
    console.log(s.id,JSON.stringify(result[s.id]));
  }
}
fs.writeFileSync(path.join(root,'frame-alignment.json'),JSON.stringify(result,null,2));
