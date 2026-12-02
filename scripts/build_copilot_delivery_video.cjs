const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019/media');
const historical = path.resolve(__dirname, '../docs/reports/demo1-real-task-20261010');
const ffmpeg = 'G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffmpeg.exe';
const ffprobe = path.join(path.dirname(ffmpeg), 'ffprobe.exe');
const probe = file => JSON.parse(execFileSync(ffprobe, ['-v', 'error', '-show_format', '-show_streams', '-of', 'json', file], { encoding: 'utf8' }));
for (const name of ['narration', 'segments', 'videos', 'posters']) fs.mkdirSync(path.join(root, name), { recursive: true });
const scenes = [];
function add(chapter, source, start, end, title, caption, narration, provenance) {
  scenes.push({ id: `s${String(scenes.length + 1).padStart(2, '0')}`, chapter, source, start, end, title, caption, narration, provenance });
}
const old = '历史实跑录像 2026-10-10 · 本次未重新调用模型';
add(1, path.join(historical, 'task.webm'), 2.6, 5.5, '案例一  上线资料核查', '输入：PRD、上线配置、两份测试报告。目标：交付报告和台账，不执行上线。',
  '先看办公智能体到底做什么。这是十月十日保存的真实运行录像，本次没有重新调用模型。产品负责人要求核对四份上线资料，生成风险报告和逐功能台账，并明确不执行上线、不修改配置。', old);
add(1, path.join(historical, 'task.webm'), 5.7, 19, '案例一  系统处理过程', '系统选择批准资料、生成文件并检查，再核对分析引用；中段等待已剪短。',
  '系统先规划资料范围，固定文件工具生成报告和台账，分析结果还要核对原文位置。历史回执记录了一轮、三次模型调用，中间有一次定位重试。这里剪短了等待，不把进度动画当作完成证据。', old);
add(1, path.join(historical, 'task.webm'), 53.2, 58.1, '案例一  文件完成不等于业务批准', '输出两份文件；业务结论仍为不得上线。文件通过、任务终态、业务批准是三件事。',
  '结果页同时保留两类事实：两份文件已生成，但四项正式上线条件没有全部满足，页面仍然显示不得上线。文件检查通过不等于业务批准。人需要据此安排整改或正式审批，而不是直接点击上线。', old);
add(1, path.join(historical, 'review.webm'), 1, 15, '案例一  交付物与完成范围', '交付报告 DOCX 和十八项 CSV 台账。只证明文件与记录一致，不证明上线安全。',
  '最终交付是可下载的报告和十八项功能台账。已有下载审计核对了文件结构和运行记录的一致性。这里没有修改原资料，也没有实际发布产品。这个案例说明，智能体的产出要能交付，也要说清没有完成什么。', old);
for (const [file, chapter, chapterTitle] of [['03-collaboration', 2, '跨职能工作包协作'], ['04-judgment', 3, '材料分歧与人工判断']]) {
  const data = JSON.parse(fs.readFileSync(path.join(root, 'raw', `${file}.json`), 'utf8'));
  const source = path.join(root, 'raw', `${file}.webm`);
  const duration = Number(probe(source).format.duration);
  data.steps.forEach((step, i) => {
    const intro = i === 0 ? chapter === 2
      ? '第二个案例是一个目标的多工作包协作。以下使用原系统的受控验收数据，演示交互，不是本次真实模型运行。'
      : '第三个案例使用本次真实本地接口和合成材料，不调用模型，也不连接外部办公系统。' : '';
    add(chapter, source, Math.max(0, step.time - 0.15), Math.min(duration - 0.1, data.steps[i + 1]?.time - 0.15 || duration - 0.1),
      `案例${chapter === 2 ? '二' : '三'}  ${step.title}`, step.caption, intro + step.caption, data.provenance);
  });
}
if (process.argv.includes('--prepare')) {
  fs.writeFileSync(path.join(root, 'narration', 'script.json'), JSON.stringify(scenes, null, 2));
  fs.writeFileSync(path.join(root, 'narration', '讲解词.md'), scenes.map(s => `## ${s.title}\n\n${s.narration}\n`).join('\n'));
  console.log(`Prepared ${scenes.length} narration segments`);
  process.exit(0);
}
const font = "fontfile='C\\:/Windows/Fonts/msyh.ttc'";
const wrap = (text, length = 62) => Array.from(text).reduce((lines, c) => {
  if (lines.at(-1).length >= length) lines.push('');
  lines[lines.length - 1] += c;
  return lines;
}, ['']).join('\n');
const completed = [];
for (const scene of scenes) {
  const wav = path.join(root, 'narration', `${scene.id}.wav`);
  const voiceDuration = Number(probe(wav).format.duration);
  const clipDuration = scene.end - scene.start;
  const length = Math.max(clipDuration, voiceDuration + 0.65);
  for (const [key, value] of [['title', scene.title], ['source', scene.provenance], ['caption', wrap(scene.caption)]]) {
    fs.writeFileSync(path.join(root, 'narration', `${scene.id}-${key}.txt`), value);
  }
  const vf = [`fps=25`, 'pad=1920:1240:0:160:color=0xf4f7fb',
    `drawtext=${font}:textfile=narration/${scene.id}-title.txt:fontsize=29:fontcolor=0x163653:x=30:y=12`,
    `drawtext=${font}:textfile=narration/${scene.id}-source.txt:fontsize=21:fontcolor=0x586677:x=30:y=52`,
    `drawtext=${font}:textfile=narration/${scene.id}-caption.txt:fontsize=27:fontcolor=0x152a3a:x=30:y=88:line_spacing=7`,
    `tpad=stop_mode=clone:stop_duration=${length}`, 'setsar=1'].join(',');
  const out = `segments/${scene.id}.mp4`;
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(scene.start), '-t', String(clipDuration), '-i', scene.source,
    '-i', wav, '-vf', vf, '-af', 'apad', '-t', String(length), '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
    '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', out], { cwd: root, stdio: 'inherit' });
  const meta = probe(path.join(root, out));
  completed.push({ ...scene, voiceDuration, duration: Number(meta.format.duration), file: out });
  console.log(`${scene.id} ${Number(meta.format.duration).toFixed(1)} seconds`);
}
function concat(items, filename) {
  const list = `segments/${filename}.txt`;
  fs.writeFileSync(path.join(root, list), items.map(s => `file '${s.id}.mp4'`).join('\n'));
  const out = `videos/${filename}.mp4`;
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out], { cwd: root, stdio: 'inherit' });
  return { path: out, ...probe(path.join(root, out)) };
}
const chapters = [1, 2, 3].map(n => concat(completed.filter(s => s.chapter === n), `case-${n}`));
const combined = concat(completed, 'office-agent-three-cases');
const manifest = { createdAt: new Date().toISOString(), narration: 'Microsoft Huihui Desktop, local synthetic Chinese speech',
  viewport: '1920x1080 original screen preserved; extra 160px editorial caption band; no AI redraw',
  editing: 'Selected real screen-recording clips; long wait trimmed; last frames held when needed for narration. Original raw files retained.',
  chapters, combined, scenes: completed };
fs.writeFileSync(path.join(root, 'video-manifest.json'), JSON.stringify(manifest, null, 2));
for (let n = 1; n <= 3; n++) {
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', '4', '-i', `videos/case-${n}.mp4`, '-frames:v', '1', `posters/case-${n}.png`], { cwd: root, stdio: 'inherit' });
}
console.log(`Combined duration ${combined.format.duration}; bytes ${combined.format.size}`);
