/**
 * Assemble the 3 recorded high-fidelity 1080p MP4 videos with:
 * - Crisp Chinese TTS voiceover (Windows System.Speech Microsoft Huihui Desktop)
 * - Clean 3s opening title card + 2s closing summary card
 * - Top editorial navy bar (chapter + provenance) + bottom dark subtitle strip (Microsoft YaHei)
 * - Clean 1600x900 desktop framing & centered phone bezel for 390x844 mobile view
 * - Matching .srt files & 6-frame visual QA contact sheets
 *
 * Usage:
 *   node scripts/design/assemble_three_demos_v3.cjs [demo1|demo2|demo3|all]
 */
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "../..");
const WORK = path.join(ROOT, "outputs/demo-videos-v3-20261202");
const OUT_DIR = path.join(ROOT, "docs/设计方案/演示视频");
const FONT = "fontfile='C\\:/Windows/Fonts/msyh.ttc'";

const DEMOS = {
  demo1: {
    key: "demo1",
    outBase: "Demo1-单任务协作-高保真演示",
    cardTitle: "场景一 · 单任务协作（个人固定办公）",
    cardSub: "统一入口 · 只读资料库 · 原文行号证据门 · 防锚定决断",
    cardMeta: "CAAI-联想蓝天科研基金 · Office Agent v3.0 · DeepSeek-V4.1-Flash · 2026年12月",
    closingLine: "有依据才往下做，该停的地方果断停",
  },
  demo2: {
    key: "demo2",
    outBase: "Demo2-自适应执行与CMAV-高保真演示",
    cardTitle: "场景二 · 自适应执行与 C-MAV v2.1 核心算法",
    cardSub: "零参数不变量升级门控 · 异构双路协同 · Diff-Guided 视觉仲裁",
    cardMeta: "Full-100 实测 42.41 (+3.23 @ 0.66× Token) / C-MAV 42.83 (+3.65) · 2026年12月",
    closingLine: "默认单路快路径，客观不变量违背才动态升级",
  },
  demo3: {
    key: "demo3",
    outBase: "Demo3-人机共驾与移动端-高保真演示",
    cardTitle: "场景三 · 人机共驾与五因子风险治理（含移动端）",
    cardSub: "L1–L5 分级协作 · Risk Lens 透明判定 · 改版防误签 · 390px 移动适配",
    cardMeta: "CAAI-联想蓝天科研基金 · Office Agent v3.0 · 本地五因子确定性引擎 · 2026年12月",
    closingLine: "Agent 越能干，越知道边界在哪",
  },
};

function probe(file) {
  const raw = execFileSync(
    "ffprobe",
    ["-v", "error", "-show_format", "-show_streams", "-of", "json", file],
    { encoding: "utf8" }
  );
  return JSON.parse(raw);
}

function synthWav(text, wavPath) {
  const txtPath = wavPath.replace(/\.wav$/, ".tts.txt");
  const mp3Path = wavPath.replace(/\.wav$/, ".mp3");
  const voice = process.env.TTS_VOICE || "zh-CN-XiaoxiaoNeural";
  const rate = process.env.TTS_RATE || "+4%";
  fs.writeFileSync(txtPath, text, "utf8");
  execFileSync(
    "uv",
    ["run", "--with", "edge-tts", "edge-tts", "--voice", voice, "--rate", rate, "--file", txtPath, "--write-media", mp3Path],
    { stdio: "pipe" }
  );
  execFileSync(
    "ffmpeg",
    ["-hide_banner", "-loglevel", "error", "-y", "-i", mp3Path, "-ar", "48000", "-ac", "2", wavPath],
    { stdio: "pipe" }
  );
}

function wrapText(text, maxChars = 46) {
  const chars = Array.from(text);
  const lines = [""];
  for (const ch of chars) {
    if (lines[lines.length - 1].length >= maxChars) lines.push("");
    lines[lines.length - 1] += ch;
  }
  return lines.join("\n");
}

function fmtSrtTime(sec) {
  const ms = Math.max(0, Math.round(sec * 1000));
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = Math.floor((ms % 60000) / 1000);
  const r = ms % 1000;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(r).padStart(3, "0")}`;
}

function relForFilter(absPath) {
  return path.relative(WORK, absPath).replace(/\\/g, "/");
}

function makeTitleCard(outMp4, duration, line1, line2, line3, txtDir, tag) {
  const f1 = path.join(txtDir, `${tag}-1.txt`);
  const f2 = path.join(txtDir, `${tag}-2.txt`);
  const f3 = path.join(txtDir, `${tag}-3.txt`);
  fs.writeFileSync(f1, line1, "utf8");
  fs.writeFileSync(f2, line2, "utf8");
  fs.writeFileSync(f3, line3, "utf8");
  const vf = [
    `drawbox=x=140:y=350:w=1640:h=360:color=0x163A66@0.92:t=fill`,
    `drawbox=x=140:y=350:w=10:h=360:color=0x3B82C4:t=fill`,
    `drawtext=${FONT}:textfile=${relForFilter(f1)}:fontsize=48:fontcolor=0xFFFFFF:x=200:y=415`,
    `drawtext=${FONT}:textfile=${relForFilter(f2)}:fontsize=28:fontcolor=0xB8D4F4:x=200:y=505`,
    `drawtext=${FONT}:textfile=${relForFilter(f3)}:fontsize=22:fontcolor=0x8FAFD4:x=200:y=620`,
  ].join(",");
  execFileSync(
    "ffmpeg",
    [
      "-hide_banner", "-loglevel", "error", "-y",
      "-f", "lavfi", "-i", `color=c=0x0F2744:s=1920x1080:r=30:d=${duration}`,
      "-f", "lavfi", "-i", `anullsrc=r=48000:cl=stereo:d=${duration}`,
      "-vf", vf,
      "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
      "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
      "-shortest", "-movflags", "+faststart", outMp4,
    ],
    { cwd: WORK, stdio: "inherit" }
  );
}

function assembleOne(cfg) {
  const metaPath = path.join(WORK, `${cfg.key}-scenes.json`);
  if (!fs.existsSync(metaPath)) {
    throw new Error(`Missing scenes metadata: ${metaPath}`);
  }
  const data = JSON.parse(fs.readFileSync(metaPath, "utf8"));
  const segDir = path.join(WORK, `seg-${cfg.key}`);
  const txtDir = path.join(WORK, `txt-${cfg.key}`);
  const wavDir = path.join(WORK, `wav-${cfg.key}`);
  fs.mkdirSync(segDir, { recursive: true });
  fs.mkdirSync(txtDir, { recursive: true });
  fs.mkdirSync(wavDir, { recursive: true });
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const parts = [];
  const srtEntries = [];
  let cursorSec = 0;

  // 1. Opening title card (3.0s)
  const introMp4 = path.join(segDir, "00-intro.mp4");
  makeTitleCard(introMp4, 3.0, cfg.cardTitle, cfg.cardSub, cfg.cardMeta, txtDir, "intro");
  parts.push(introMp4);
  cursorSec += 3.0;

  // 2. Each recorded scene
  for (const s of data.scenes) {
    const wavPath = path.join(wavDir, `${s.id}.wav`);
    synthWav(s.narration, wavPath);
    const voiceDur = Number(probe(wavPath).format.duration);
    const clipDur = Math.max(1.5, s.end - s.start);
    const segDur = Math.max(clipDur, voiceDur + 0.7);

    const titleFile = path.join(txtDir, `${s.id}-title.txt`);
    const provFile = path.join(txtDir, `${s.id}-prov.txt`);
    const subFile = path.join(txtDir, `${s.id}-sub.txt`);
    fs.writeFileSync(titleFile, s.title, "utf8");
    fs.writeFileSync(provFile, s.provenance, "utf8");
    fs.writeFileSync(subFile, wrapText(s.subtitle, 48), "utf8");

    const outSeg = path.join(segDir, `${s.id}.mp4`);
    let vfParts;
    if (s.isMobile) {
      // Scale mobile 390x844 to fit nicely inside center height (860px) and pad to 1920x1080 with dark bezel
      vfParts = [
        "fps=30",
        "scale=398:860:flags=lanczos",
        "pad=418:880:10:10:color=0x1E293B",
        "pad=1920:1080:751:96:color=0xEEF3F9",
      ];
    } else {
      // 1600x900 centered cleanly between 88px top bar and 92px bottom subtitle strip -> 1600x900 fits EXACTLY!
      vfParts = [
        "fps=30",
        "scale=1600:900:flags=lanczos",
        "pad=1920:1080:160:88:color=0xEEF3F9",
      ];
    }

    vfParts.push(
      `drawbox=x=0:y=0:w=1920:h=88:color=0x0F2744:t=fill`,
      `drawbox=x=0:y=988:w=1920:h=92:color=0x0B1829:t=fill`,
      `drawtext=${FONT}:textfile=${relForFilter(titleFile)}:fontsize=30:fontcolor=0xFFFFFF:x=44:y=26`,
      `drawtext=${FONT}:textfile=${relForFilter(provFile)}:fontsize=20:fontcolor=0xB8D4F4:x=w-tw-44:y=32`,
      `drawtext=${FONT}:textfile=${relForFilter(subFile)}:fontsize=25:fontcolor=0xFFFFFF:x=(w-tw)/2:y=1004:line_spacing=6`,
      `tpad=stop_mode=clone:stop_duration=${(segDur + 0.5).toFixed(2)}`,
      "setsar=1"
    );

    execFileSync(
      "ffmpeg",
      [
        "-hide_banner", "-loglevel", "error", "-y",
        "-ss", s.start.toFixed(3), "-t", clipDur.toFixed(3), "-i", s.source,
        "-i", wavPath,
        "-vf", vfParts.join(","),
        "-af", "apad",
        "-t", segDur.toFixed(3),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", outSeg,
      ],
      { cwd: WORK, stdio: "inherit" }
    );

    const realDur = Number(probe(outSeg).format.duration);
    srtEntries.push({ idx: srtEntries.length + 1, start: cursorSec, end: cursorSec + realDur, text: s.subtitle });
    cursorSec += realDur;
    parts.push(outSeg);
    console.log(`  [${cfg.key}] assembled ${s.id}: ${realDur.toFixed(1)}s (clip=${clipDur.toFixed(1)}s, voice=${voiceDur.toFixed(1)}s)`);
  }

  // 3. Closing summary card (2.5s)
  const outroMp4 = path.join(segDir, "99-outro.mp4");
  makeTitleCard(outroMp4, 2.5, cfg.closingLine, cfg.cardTitle, "Office Agent v3.0 · 华南理工大学 · 2026年12月", txtDir, "outro");
  parts.push(outroMp4);

  // 4. Concat
  const concatList = path.join(segDir, "concat.txt");
  fs.writeFileSync(concatList, parts.map((p) => `file '${p.replace(/\\/g, "/")}'`).join("\n"), "utf8");
  const finalMp4 = path.join(OUT_DIR, `${cfg.outBase}.mp4`);
  execFileSync(
    "ffmpeg",
    ["-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", concatList, "-c", "copy", "-movflags", "+faststart", finalMp4],
    { cwd: WORK, stdio: "inherit" }
  );

  // 5. Write SRT
  const srtPath = path.join(OUT_DIR, `${cfg.outBase}.srt`);
  const srtBody = srtEntries
    .map((e) => `${e.idx}\n${fmtSrtTime(e.start)} --> ${fmtSrtTime(e.end)}\n${e.text}\n`)
    .join("\n");
  fs.writeFileSync(srtPath, srtBody, "utf8");

  // 6. Generate 6-frame contact sheet for visual QA
  const meta = probe(finalMp4);
  const totalDur = Number(meta.format.duration);
  const contactPath = path.join(WORK, `contact-${cfg.key}.jpg`);
  const stepFps = (6 / Math.max(6, totalDur)).toFixed(4);
  execFileSync(
    "ffmpeg",
    [
      "-hide_banner", "-loglevel", "error", "-y",
      "-i", finalMp4,
      "-vf", `fps=${stepFps},scale=640:360,tile=3x2`,
      "-frames:v", "1", "-q:v", "3", contactPath,
    ],
    { cwd: WORK, stdio: "inherit" }
  );

  console.log(`==> DONE ${cfg.outBase}.mp4 | duration=${totalDur.toFixed(1)}s | size=${(Number(meta.format.size) / 1048576).toFixed(2)} MB`);
}

function main() {
  const target = (process.argv[2] || "all").toLowerCase();
  const list = target === "all" ? Object.values(DEMOS) : [DEMOS[target]];
  for (const cfg of list) {
    if (!cfg) throw new Error(`Unknown target: ${target}`);
    assembleOne(cfg);
  }
}

main();
