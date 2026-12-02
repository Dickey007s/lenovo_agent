const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const folder=path.join(root,'docs/tutorials/system-walkthrough-20261026');
const m=JSON.parse(fs.readFileSync(path.join(folder,'manifest.json'),'utf8'));
const mm=s=>`${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,'0')}`;
const find=id=>m.scenes.find(s=>s.id===id);
const groups=[['01','认识统一工作台'],['03','Demo1：明确规则，直接处理'],['09','Demo1：账面金额与缺失凭证'],['13','Demo1：人工选择与同任务续办'],['21','Demo2：多个任务与主 Agent'],['29c','Demo2：历史真实协作记录'],['30','Demo2：核对依据与逐项成果'],['36','Demo3：确认与内容版本']];
const player=`<video id="walkthrough" controls playsinline preload="metadata" poster="images/05.png" style="width:100%;height:auto;display:block;background:#121820" src="office-agent-walkthrough.mp4"></video>
<p><button type="button" id="fullscreen">全屏观看</button> <label>播放速度 <select id="speed" aria-label="播放速度"><option value="0.75">0.75 倍</option><option value="1" selected>1 倍</option><option value="1.25">1.25 倍</option><option value="1.5">1.5 倍</option><option value="2">2 倍</option></select></label> <button type="button" id="back">后退 10 秒</button> <button type="button" id="forward">前进 10 秒</button></p>
<p>${groups.map(([id,label])=>`<button type="button" data-seek="${find(id).startInVideo.toFixed(2)}">${mm(find(id).startInVideo)} ${label}</button>`).join(' ')}</p>
<p id="current" aria-live="polite">尚未开始</p>
<script>
(()=>{const v=document.getElementById('walkthrough');const scenes=${JSON.stringify(m.scenes.map(s=>({start:s.startInVideo,title:s.title})))};
document.getElementById('speed').addEventListener('change',e=>v.playbackRate=Number(e.target.value));
document.getElementById('fullscreen').onclick=()=>{if(v.requestFullscreen)v.requestFullscreen().catch(()=>{});else if(v.webkitEnterFullscreen)v.webkitEnterFullscreen();};
document.getElementById('back').onclick=()=>v.currentTime=Math.max(0,v.currentTime-10);
document.getElementById('forward').onclick=()=>v.currentTime=Math.min(v.duration||0,v.currentTime+10);
document.querySelectorAll('[data-seek]').forEach(b=>b.onclick=()=>{v.currentTime=Number(b.dataset.seek);v.scrollIntoView({behavior:'smooth',block:'center'});v.play().catch(()=>{});});
v.addEventListener('timeupdate',()=>{const scene=scenes.filter(s=>s.start<=v.currentTime).at(-1);document.getElementById('current').textContent=scene?scene.title:'';});})();
</script>`;
const text=`---
title: 办公 Agent · 慢速操作讲解
subtitle: ${mm(m.duration)} · 中文旁白 · 同步字幕 · 可见光标 · 47 个讲解片段
template: sheet
cols: 1
theme: shadcn
mode: light
lang: zh
style: off
---
这是一份熟悉系统的操作教程，不是宣传快剪。先看完整视频，再按章节回看。画面保留完整工作区，字幕放在画面下方，不挡按钮和原文。

## A 观看与跳转
\`\`\`html
${player}
\`\`\`

录制的是当前系统的真实操作。旁白为本地中文合成语音；纯模型等待时间已剪短。讲解期间延长了画面停留，不代表模型一直在运行。

[下载完整视频](office-agent-walkthrough.mp4) · [只看 Demo1](demo1.mp4) · [只看 Demo2](demo2.mp4) · [只看 Demo3](demo3.mp4) · [逐句字幕](subtitles.srt) · [完整讲解词](script.md)

## B 这次要学会什么
| 片段 | 你要看懂的操作 | 人机分工 |
| --- | --- | --- |
| Demo1：规则明确 | 选案例、看要求、启动、核对原文 | 系统直接应用资料里明确的例外，不重复找人裁决 |
| Demo1：缺到账回单 | 区分已有金额与缺失凭证 | 系统保留账面分析；人要补事实，不是猜答案 |
| Demo1：变更权限 | 看问题和原文、明确选择、同任务续办 | 人决定处理方向；系统接续分析，原结果保留 |
| Demo2：一组待办 | 启动三个目标、逐项查看结果 | 范围内自动组织执行，不逐个要求人工派发 |
| Demo2：执行方式 | 看分工理由、工作项、实际结果 | 主 Agent 不等于只做一项工作；委派需要明确收益 |
| Demo3：修改后重核 | 检查内容、修改、重新确认 | 确认绑定当前内容版本，不是永久授权 |

**几个名词先说清楚**

- Agent：这里指围绕任务调用模型、读取批准资料并形成结果的执行角色。
- 工作项：一个任务中需要处理的一部分，不等于一个 Agent。
- 任务与执行记录：同一业务目标可以有多段处理；后续续办不另建无关任务。
- 依据：具体文件里的原文或表格行。能定位不等于解释必然正确。
- 处理方法：系统按需选择的固定分析指引，不是新安装的工具或新增 Agent。
- 自适应执行：按目标选择自行处理或委派；适用路径在结果返回后再检查是否需要补核。

## C 真实结果与历史回看
本次新录制使用真实模型。Demo1 三个案例，加一次同任务续办，共使用 8 次调用。Demo2 三个待办使用 8 次调用：三主题摘要由一个主 Agent 处理三个工作项；两个简单任务在处理后检查中均未新增工作。

${mm(find('29c').startInVideo)} 开始的三 Agent 协作，是先前真实运行记录的回看。它来自主 Agent 优先策略调整之前，旁白已明确说明。没有把历史组队冒充本次动态扩编。此次额外复杂目标复测仍选择主 Agent，2 次调用，存档保留，未放入主视频重复讲解。

Demo1 的缺资料和待判断案例，后台分析记录可以结束，但业务问题仍未解决。视频没有把这说成暂停中的循环，也没有把分析完成说成实际开通权限。Demo3 使用固定规则和演示材料，不调用模型、不发送真实邮件。

[录制与检查说明](README.md) · [章节与时间清单](manifest.json)

检查结果：47 段停留画面均与该步骤的真实截图核对一致，216 段字幕按各自语音时长对齐。桌面与手机网页无横向溢出，章节跳转、视频播放和倍速切换已实测。

## D 自己演示前的检查
1. 不看讲稿，能说清这个任务的输入、目标和输出。
2. 找到一条结果的原文，解释它支持什么、不支持什么。
3. 分清缺材料、来源定位问题和需要人作决定。
4. 指出同任务续办在哪里，以及怎样回看旧结果。
5. 解释三个待办为什么不等于三个执行 Agent。
6. 看分工理由和真实回执，分清初始组队与执行中新增。
7. 最后逐项说明交付了什么，不只指着状态说“完成了”。

**推荐复习顺序：** 第一遍正常速度完整看；第二遍只看 Demo1 人工交接和 Demo2 分工；第三遍暂停视频，自己在系统里操作相同案例。
`;
fs.writeFileSync(path.join(folder,'guide.md'),text);
fs.writeFileSync(path.join(folder,'README.md'),`# 办公 Agent 操作教程\n\n录制日期：2026-10-26。源码基线：dcb708aeb5cafe76f63949199d3d10b06ea33fbd，未修改产品行为。\n\n- 完整片：office-agent-walkthrough.mp4，${mm(m.duration)}，H.264 / AAC，25 fps。\n- 原系统画面：1680 x 1050，完整保留；下方增加110像素字幕带，输出1680 x 1160。\n- 中文本地合成语音：Microsoft Huihui Desktop，rate 0。每个字幕片段按对应音频实际时长对齐，音量归一化。\n- 鼠标光标和点击环跟随真实浏览器鼠标事件，不是模型绘制界面。\n- 长模型等待省略，讲解期间保持该步真实画面。纯查看、选择示例不调用模型。\n- Demo1/2 新录运行位于3027/8027；Demo3为相同系统固定规则接口。原用户3000服务未停止。\n- 历史协作回看来自3000/8000：harness:625e272735f547e788a79cfc8451346c，3份执行者回执、5次模型调用，协调检查未新增工作；不是本次新启动。\n- 新运行8次、18次模型调用：Demo1三案及一次续办8次调用，Demo2三项待办8次调用，额外复杂目标复测2次调用。额外目标未放入主片。\n- 原始录屏、各步截图、公共快照、请求记录与自动检查：outputs/system-tutorial-20261026。\n- 不伪造暂停：缺材料与人工判断的父执行记录均completed，界面业务待办仍未解决。\n- 未做新的模型质量评测、业务审批、外部操作或通用自适应扩编验收。\n\n## 可复现脚本\n\nrecord-system-tutorial-20261026.cjs、align-tutorial-frames-20261026.cjs、build-system-tutorial-20261026.cjs、speak-system-tutorial-20261026.ps1、build-tutorial-guide-20261026.cjs、verify-system-tutorial-20261026.cjs。\n\n网页与视频须放在同一目录。单独分享时直接发送MP4；HTML不是内嵌视频的单文件。\n`);
execFileSync(process.execPath,['C:/Users/73811/.codex/skills/answer-me-with-html/scripts/am.mjs','render',path.join(folder,'guide.md'),'-o',path.join(folder,'index.html'),'--no-open'],{stdio:'inherit'});
