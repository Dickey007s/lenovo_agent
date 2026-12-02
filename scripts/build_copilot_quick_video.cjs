const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019/media');
const historical = path.resolve(__dirname, '../docs/reports/demo1-real-task-20261010');
const ffmpeg = 'G:/DevelopTools/ffmpeg-7.0.2-full_build/bin/ffmpeg.exe';
const ffprobe = path.join(path.dirname(ffmpeg), 'ffprobe.exe');
const probe = file => JSON.parse(execFileSync(ffprobe, ['-v', 'error', '-show_format', '-show_streams', '-of', 'json', file], { encoding: 'utf8' }));
const targetSeconds = Number(process.argv.find(arg => arg.startsWith('--duration='))?.split('=')[1] ?? 30);
if (![30, 45, 60].includes(targetSeconds)) throw new Error('Supported durations: 30, 45 or 60 seconds');
const timeScale = targetSeconds / 60;
const suffix = targetSeconds === 30 ? '' : `-${targetSeconds}s`;
const work = path.join(root, `quick-edit${suffix}`);
fs.mkdirSync(work, { recursive: true });
const scenes = [
  { title: '核查资料，交付报告', provenance: '2026-10-10 historical model run; not rerun today', clips: [
    ['task.webm', 2.6, 3], ['task.webm', 5.7, 5], ['task.webm', 53.2, 4], ['review.webm', 1, 8]] },
  { title: '协作汇总 · 演示数据', provenance: '2026-10-19 original UI with controlled Fixture; no model calls', clips: [
    ['03-collaboration.webm', 7.8, 4], ['03-collaboration.webm', 15, 4], ['03-collaboration.webm', 24, 4], ['03-collaboration.webm', 32, 4], ['03-collaboration.webm', 45, 4]] },
  { title: '材料有分歧，由人判断', provenance: '2026-10-19 real local fixed-rule API; synthetic materials; no model or external actions', clips: [
    ['04-judgment.webm', 9.5, 4], ['04-judgment.webm', 18.7, 4], ['04-judgment.webm', 29.5, 4], ['04-judgment.webm', 39.5, 4], ['04-judgment.webm', 44, 4]] },
];
let total = 0;
const files = [];
for (const [chapter, scene] of scenes.entries()) {
  fs.writeFileSync(path.join(work, `title-${chapter}.txt`), scene.title);
  for (const [i, [source, start, duration]] of scene.clips.entries()) {
    const input = path.join(chapter === 0 ? historical : path.join(root, 'raw'), source);
    const metadata = probe(input);
    if (Number(metadata.format.duration) < start + duration) throw new Error(`Source too short: ${source}`);
    const stream = metadata.streams.find(s => s.codec_type === 'video');
    if (stream.width !== 1920 || ![1080, 1200].includes(stream.height)) throw new Error(`Unexpected viewport: ${source}`);
    const output = `c${chapter}-${i}.mp4`;
    const vf = [`setpts=${timeScale}*(PTS-STARTPTS)`, 'fps=30', 'setsar=1'];
    if (stream.height === 1200) vf.push('scale=1728:1080', 'pad=1920:1080:(ow-iw)/2:0:color=white');
    if (i === 0) vf.push(`drawtext=fontfile='C\\:/Windows/Fonts/msyh.ttc':textfile=title-${chapter}.txt:fontsize=42:fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=18:x=(w-text_w)/2:y=(h-text_h)/2:enable='lt(t,${2.8 * timeScale})'`);
    execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(start), '-t', String(duration), '-i', input,
      '-vf', vf.join(','), '-an', '-t', String(duration * timeScale), '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', output], { cwd: work, stdio: 'inherit' });
    files.push(output); total += duration;
  }
}
if (total !== 60) throw new Error(`Expected 60 seconds of source, got ${total}`);
fs.writeFileSync(path.join(work, 'concat.txt'), files.map(file => `file '${file}'`).join('\n'));
const final = path.join(root, `videos/office-agent-${targetSeconds}s-silent.mp4`);
execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'concat.txt', '-c', 'copy', '-movflags', '+faststart', final], { cwd: work, stdio: 'inherit' });
const result = probe(final);
if (result.streams.some(s => s.codec_type === 'audio')) throw new Error('Audio stream must be absent');
if (Math.abs(Number(result.format.duration) - targetSeconds) > 0.1) throw new Error('Incorrect final duration');
const manifest = { createdAt: new Date().toISOString(), sourceSeconds: total, targetSeconds, speed: 1 / timeScale, scenes, result,
  editing: `Recut existing raw footage, no new recording. 1920x1080 output, no cropping/freeze frames or voice/audio. Historical review source is 1920x1200, fitted fully to 1728x1080 with side margins for ${8 * timeScale} output seconds; all other source screens preserved at native size. Three brief center labels only.` };
fs.writeFileSync(path.join(root, `quick-video${suffix}-manifest.json`), JSON.stringify(manifest, null, 2));
execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(8 * timeScale), '-i', final, '-frames:v', '1', path.join(root, `posters/quick${suffix}.png`)]);
console.log(JSON.stringify({ duration: result.format.duration, bytes: result.format.size, audio: false, final }));
