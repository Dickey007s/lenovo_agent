const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '../docs/reports/office-agent-recordings-20261008');
const ffmpeg = process.env.FFMPEG_PATH || 'G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffmpeg.exe';
const ffprobe = path.join(path.dirname(ffmpeg), 'ffprobe.exe');
const titles = {
  '01-workspace': '办公资料与任务输入',
  '02-continuation': 'Demo1：只续办未完成分支',
  '03-collaboration': 'Demo2：工作包协作与汇总',
  '04-judgment': 'Demo3：人工判断与留痕',
};
fs.mkdirSync(path.join(root, 'videos'), { recursive: true });
fs.mkdirSync(path.join(root, 'posters'), { recursive: true });
const videos = [];
for (const [id, title] of Object.entries(titles)) {
  const source = JSON.parse(fs.readFileSync(path.join(root, 'raw', `${id}.json`), 'utf8'));
  const trim = Math.max(0, source.steps[0].time - 0.25);
  const steps = source.steps.map(s => ({ ...s, time: Math.max(0, s.time - trim) }));
  const label = `录屏说明  |  ${title}  |  ${source.provenance}`;
  fs.writeFileSync(path.join(root, 'raw', `${id}-label.txt`), label);
  const font = "fontfile='C\\:/Windows/Fonts/msyh.ttc'";
  const filters = ['pad=iw:ih+128:0:128:color=0xf2f5f9',
    `drawtext=${font}:textfile=raw/${id}-label.txt:fontsize=26:fontcolor=0x174a83:x=36:y=20`];
  steps.forEach((s, i) => {
    const name = `${id}-caption-${i}.txt`;
    fs.writeFileSync(path.join(root, 'raw', name), `${String(i + 1).padStart(2, '0')}  ${s.title}：${s.caption}`);
    const end = steps[i + 1]?.time ?? 10000;
    filters.push(`drawtext=${font}:textfile=raw/${name}:fontsize=23:fontcolor=0x192537:x=36:y=74:enable='gte(t,${s.time.toFixed(2)})*lt(t,${end.toFixed(2)})'`);
  });
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', trim.toFixed(3),
    '-i', `raw/${id}.webm`, '-vf', filters.join(','), '-c:v', 'libx264', '-preset', 'fast',
    '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', `videos/${id}.mp4`],
    { cwd: root, stdio: 'inherit' });
  const probe = JSON.parse(execFileSync(ffprobe, ['-v', 'error', '-show_format', '-show_streams',
    '-of', 'json', `videos/${id}.mp4`], { cwd: root, encoding: 'utf8' }));
  const stream = probe.streams.find(s => s.codec_type === 'video');
  const posterTime = steps[Math.min(1, steps.length - 1)].time + 1;
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(posterTime),
    '-i', `videos/${id}.mp4`, '-frames:v', '1', '-q:v', '2', `posters/${id}.jpg`], { cwd: root, stdio: 'inherit' });
  const entry = { ...source, title, steps, trimSeconds: trim, video: `videos/${id}.mp4`,
    poster: `posters/${id}.jpg`, duration: Number(probe.format.duration),
    bytes: Number(probe.format.size), width: stream.width, height: stream.height,
    codec: stream.codec_name, audio: false };
  videos.push(entry);
  console.log(`${id}: ${entry.duration.toFixed(1)}s, ${entry.width}x${entry.height}, ${(entry.bytes / 1048576).toFixed(1)} MiB`);
}
const manifest = { generatedAt: new Date().toISOString(), recordingViewport: '1920x1080',
  presentation: 'Original complete browser viewport plus a separate 128px caption band above it; no speed-up, no synthesized frames, no audio.', videos };
fs.writeFileSync(path.join(root, 'recording-manifest.json'), JSON.stringify(manifest, null, 2));
// A local script avoids file:// fetch restrictions; the JSON remains independently inspectable.
fs.writeFileSync(path.join(root, 'recording-data.js'), `window.OFFICE_RECORDINGS = ${JSON.stringify(manifest).replaceAll('<', '\\u003c')};\n`);
