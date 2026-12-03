/**
 * Crop, frame to 1920x1080 (matching Demo 2 & Demo 3), re-voice with edge-tts (zh-CN-XiaoxiaoNeural),
 * and burn Chinese subtitles + .srt from the user's new Demo 1 recording.
 *
 * Usage:
 *   node scripts/design/build_demo1_from_upload.cjs
 */
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "../..");
const WORK = path.join(ROOT, "outputs/demo-videos-v3-20261202");
const OUT_DIR = path.join(ROOT, "docs/设计方案/演示视频");
const SRC =
  process.env.DEMO1_SRC ||
  "C:/Users/73811/.gemini/antigravity/brain/5287ac4b-cd6e-4518-8760-31aaa1a5450c/.user_uploaded/media_1796310095320_2231f3a9.mp4";
const FONT = "fontfile='C\\:/Windows/Fonts/msyh.ttc'";

const CFG = {
  outBase: "Demo1-单任务协作-高保真演示",
  cardTitle: "场景一 · 单任务协作（个人固定办公）",
  cardSub: "统一入口 · 原文行号证据门 · 防锚定决断 · 多分支人机协作",
  cardMeta: "CAAI-联想蓝天科研基金 · Office Agent v3.0 · 2026年12月",
  closingLine: "有依据才往下做，该停的地方果断停",
};

const SCENES = [
  {
    id: "d1_01",
    start: 0.0,
    end: 13.5,
    title: "统一入口与案例一：新人申请开通 GitHub Enterprise",
    subtitle: "展开办公任务与人机分工示例，选中案例六“新人申请开通 GitHub Enterprise”并启动 Control Loop。",
    narration:
      "欢迎观看场景一单任务与人机协作演示。进入统一工作台，展开办公任务与人机分工示例，先看案例六：新人吴嘉木申请开通 GitHub Enterprise。点击启动 Control Loop，系统开始核对入职备注与权限规则。",
    provenance: "实机录屏 · 人机协作全流程演示",
  },
  {
    id: "d1_02",
    start: 13.5,
    end: 32.5,
    title: "人机分工停点：核对原文行号与防锚定决断",
    subtitle: "冲突项停在人工决断区；核对第 16 行原文并按防锚定选项选定“整理变更申请”，交回 Agent 继续。",
    narration:
      "执行后，通用权限直接整理完毕，而与个人不开通备注冲突的变更申请主动停在人工决断区。点开问题审查页，可逐字核对入职时间表第 16 行原文；下方默认折叠 Agent 建议防止先入为主，我们选择整理变更申请并交回 Agent。",
    provenance: "实机录屏 · 原文行号证据门与防锚定",
  },
  {
    id: "d1_03",
    start: 32.5,
    end: 53.5,
    title: "同任务无缝续跑：保留原证据并完成变更草稿",
    subtitle: "同一任务自动续跑第 2 段并完成变更申请草稿，原有证据与通用权限清单完整保留、绝不越权开通。",
    narration:
      "可以看到，系统在同一任务下自动接续第二段处理，生成供负责人签批的变更申请草稿并顺利完成，同时完整保留第一段已核实的原文与通用权限清单，绝不擅自越权开通，也不覆盖历史留痕。",
    provenance: "实机录屏 · 同任务分段留痕",
  },
  {
    id: "d1_04",
    start: 53.5,
    end: 76.5,
    title: "案例二：入职三件事（人工确认并行 + 双停点协作）",
    subtitle: "拆分三项工作后先经人工确认并行启动；岗位 JD 照常完成，权限冲突与缺回单清晰停在待办区。",
    narration:
      "再看案例七综合任务：入职三件事，同时核对岗位要求、权限变更与回款凭证。系统拆分三项工作后先停下等待人工确认，点击确认并启动后，岗位 JD 摘录顺利完成进入已处理区，权限冲突与缺失回单则清晰停在人工待办区。",
    provenance: "实机录屏 · 多分支人机协作",
  },
  {
    id: "d1_05",
    start: 76.5,
    end: 89.0,
    title: "逐项协作处理：先拍板权限变更申请",
    subtitle: "先核对权限冲突分支原文并决定“整理变更申请”，Agent 即刻在原任务树上接续完成该分支。",
    narration:
      "我们先处理权限冲突分支：点开审查页核对原始行号后，选择整理变更申请并交回 Agent，系统随即在原任务树上补齐该分支成果。",
    provenance: "实机录屏 · 权限冲突分支闭环",
  },
  {
    id: "d1_06",
    start: 89.0,
    end: 111.0,
    title: "缺失来源补齐：补充资料并完成全部三项协作",
    subtitle: "绝不用账面余额冒充回单；点击“补充资料”指定来源后仅重跑该分支，三项协作全部闭环完成。",
    narration:
      "最后处理第三项缺少银行到账回单的分支：系统绝不用账面余额冒充收款凭证，而是支持点补充资料从资料库指定新来源。补充后 Agent 仅重跑受影响分支，三项工作全部闭环交付，真正做到有依据才往下做，该停的地方果断停。",
    provenance: "实机录屏 · 缺失来源补齐闭环",
  },
];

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
  const rate = process.env.TTS_RATE || "+8%";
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

function main() {
  const segDir = path.join(WORK, "seg-demo1-upload");
  const txtDir = path.join(WORK, "txt-demo1-upload");
  const wavDir = path.join(WORK, "wav-demo1-upload");
  fs.mkdirSync(segDir, { recursive: true });
  fs.mkdirSync(txtDir, { recursive: true });
  fs.mkdirSync(wavDir, { recursive: true });
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const parts = [];
  const srtEntries = [];
  let cursorSec = 0;

  // 1. Opening card (3.0s)
  const introMp4 = path.join(segDir, "00-intro.mp4");
  makeTitleCard(introMp4, 3.0, CFG.cardTitle, CFG.cardSub, CFG.cardMeta, txtDir, "intro");
  parts.push(introMp4);
  cursorSec += 3.0;

  // 2. Each cropped chapter
  for (const s of SCENES) {
    const wavPath = path.join(wavDir, `${s.id}.wav`);
    synthWav(s.narration, wavPath);
    const voiceDur = Number(probe(wavPath).format.duration);
    const clipDur = Math.max(1.5, s.end - s.start);
    const segDur = Math.max(clipDur, voiceDur + 0.45);

    const titleFile = path.join(txtDir, `${s.id}-title.txt`);
    const provFile = path.join(txtDir, `${s.id}-prov.txt`);
    const subFile = path.join(txtDir, `${s.id}-sub.txt`);
    fs.writeFileSync(titleFile, s.title, "utf8");
    fs.writeFileSync(provFile, s.provenance, "utf8");
    fs.writeFileSync(subFile, wrapText(s.subtitle, 48), "utf8");

    const outSeg = path.join(segDir, `${s.id}.mp4`);
    // Exact crop of 1280x784 -> 1188x621 (removes dark macOS frame + Chrome tab/address bar),
    // cleanly scaled inside 1600x900 viewport and framed in identical 1920x1080 shell as Demo 2 & Demo 3.
    const vfParts = [
      "fps=30",
      "crop=1188:621:46:102",
      "scale=1600:900:force_original_aspect_ratio=decrease:flags=lanczos",
      "pad=1600:900:(ow-iw)/2:(oh-ih)/2:color=0xEEF3F9",
      "pad=1920:1080:160:88:color=0xEEF3F9",
      `drawbox=x=0:y=0:w=1920:h=88:color=0x0F2744:t=fill`,
      `drawbox=x=0:y=988:w=1920:h=92:color=0x0B1829:t=fill`,
      `drawtext=${FONT}:textfile=${relForFilter(titleFile)}:fontsize=30:fontcolor=0xFFFFFF:x=44:y=26`,
      `drawtext=${FONT}:textfile=${relForFilter(provFile)}:fontsize=20:fontcolor=0xB8D4F4:x=w-tw-44:y=32`,
      `drawtext=${FONT}:textfile=${relForFilter(subFile)}:fontsize=25:fontcolor=0xFFFFFF:x=(w-tw)/2:y=1004:line_spacing=6`,
      `tpad=stop_mode=clone:stop_duration=${(segDur + 0.5).toFixed(2)}`,
      "setsar=1",
    ];

    execFileSync(
      "ffmpeg",
      [
        "-hide_banner", "-loglevel", "error", "-y",
        "-ss", s.start.toFixed(3), "-t", clipDur.toFixed(3), "-i", SRC,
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
    console.log(`  [demo1-upload] ${s.id}: ${realDur.toFixed(1)}s (clip=${clipDur.toFixed(1)}s, voice=${voiceDur.toFixed(1)}s)`);
  }

  // 3. Closing card (2.5s)
  const outroMp4 = path.join(segDir, "99-outro.mp4");
  makeTitleCard(outroMp4, 2.5, CFG.closingLine, CFG.cardTitle, "Office Agent v3.0 · 华南理工大学 · 2026年12月", txtDir, "outro");
  parts.push(outroMp4);

  // 4. Concat
  const concatList = path.join(segDir, "concat.txt");
  fs.writeFileSync(concatList, parts.map((p) => `file '${p.replace(/\\/g, "/")}'`).join("\n"), "utf8");
  const finalMp4 = path.join(OUT_DIR, `${CFG.outBase}.mp4`);
  execFileSync(
    "ffmpeg",
    ["-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", concatList, "-c", "copy", "-movflags", "+faststart", finalMp4],
    { cwd: WORK, stdio: "inherit" }
  );

  // 5. Write SRT
  const srtPath = path.join(OUT_DIR, `${CFG.outBase}.srt`);
  const srtBody = srtEntries
    .map((e) => `${e.idx}\n${fmtSrtTime(e.start)} --> ${fmtSrtTime(e.end)}\n${e.text}\n`)
    .join("\n");
  fs.writeFileSync(srtPath, srtBody, "utf8");

  // 6. Generate 6-frame contact sheet
  const meta = probe(finalMp4);
  const totalDur = Number(meta.format.duration);
  const vStream = meta.streams.find((st) => st.codec_type === "video");
  const contactPath = path.join(WORK, "contact-demo1.jpg");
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

  console.log(
    `==> DONE ${CFG.outBase}.mp4 | ${vStream.width}x${vStream.height} | duration=${totalDur.toFixed(1)}s | size=${(Number(meta.format.size) / 1048576).toFixed(2)} MB`
  );
}

main();
