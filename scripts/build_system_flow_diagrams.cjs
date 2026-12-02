// Source-grounded reporting diagrams. This script never calls the runtime or a model.
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve('docs/reports/system-flow-20261010');
fs.mkdirSync(root, { recursive: true });
const live = JSON.parse(fs.readFileSync('docs/reports/demo1-real-task-20261010/snapshot.json', 'utf8'));
const palette = { blue: ['#edf5ff', '#2363b2'], green: ['#edf8f3', '#237557'], amber: ['#fff6e8', '#a15a15'], red: ['#fff0ee', '#b54335'], gray: ['#f3f5f7', '#65727f'] };
const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const text = (x,y,content,size=22,color='#263746',weight=400,anchor='start') => `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}">${esc(content)}</text>`;
function lines(x,y,rows,size=22,color='#526170',gap=32) { return rows.map((row,i)=>text(x,y+i*gap,row,size,color)).join(''); }
function box(x,y,w,h,title,rows=[],tone='blue') {
  const [fill,stroke] = palette[tone];
  return `<g data-box="${x},${y},${w},${h}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${fill}" stroke="${stroke}" stroke-width="1.6"/>${text(x+22,y+40,title,26,stroke,700)}${lines(x+22,y+78,rows,21,'#374958',31)}</g>`;
}
function arrow(d,tone='gray',dash=false) {return `<path d="${d}" fill="none" stroke="${palette[tone][1]}" stroke-width="2.5" ${dash?'stroke-dasharray="7 5"':''} marker-end="url(#a-${tone})"/>`;}
function banner(y,title,body,tone='gray') {
  return `<rect x="60" y="${y}" width="1480" height="84" fill="${palette[tone][0]}"/><rect x="60" y="${y}" width="5" height="84" fill="${palette[tone][1]}"/>${text(82,y+32,title,23,palette[tone][1],700)}${text(82,y+64,body,21)}`;
}
function svg(id,title,subtitle,content,source) {
  const defs=Object.entries(palette).map(([key,[,stroke]])=>`<marker id="a-${key}" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0 0 L9 4.5 L0 9 Z" fill="${stroke}"/></marker>`).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" role="img" aria-labelledby="title desc"><title id="title">${esc(title)}</title><desc id="desc">${esc(subtitle)}</desc><defs>${defs}</defs><style>text{font-family:'Microsoft YaHei','Noto Sans CJK SC',sans-serif;letter-spacing:0}</style><rect width="1600" height="900" fill="white"/><rect x="60" y="52" width="42" height="5" fill="#2363b2"/>${text(118,60,`OFFICE AGENT / ${id} / 2026-10-10`,18,'#647384')}${text(60,116,title,42,'#142c3d',700)}${text(60,158,subtitle,23,'#566775')}${content}<line x1="60" y1="838" x2="1540" y2="838" stroke="#d4dde5"/>${text(60,866,source,16,'#63717e')}${text(1540,866,`${id} / 04`,17,'#63717e',400,'end')}</svg>`;
}
const charts=[];
function add(id,title,subtitle,body,source,talk) {
  const name=id+'-'+['overview','control-loop','swarm','real-task'][Number(id)-1];
  fs.writeFileSync(path.join(root,name+'.svg'),svg(id,title,subtitle,body,source));
  charts.push({id,name,title,subtitle,talk});
}

add('01','一个工作台，把办公目标变成可复核的交付','Demo1 / Demo2 是同一资料分析过程的两个视角；Demo3 当前是共用入口的单步事项路径。',
  arrow('M300 356 H350','blue')+arrow('M600 356 H642 V312 H690','blue')+arrow('M642 356 V583 H690','amber')+
  arrow('M1100 312 H1180','green')+arrow('M1100 583 H1180','amber')+
  box(60,265,240,182,'用户给出目标',['要做什么','依据哪些办公资料','希望得到什么结果'])+
  box(350,265,250,182,'原办公工作台',['统一新建任务','查看进展和成果','需要时处理待办'])+
  box(690,205,410,215,'分析资料 · Demo1 + Demo2',['Demo1：按轮推进，保留与续办','Demo2：按工作包依赖组织协作','模型建议 + 服务端范围与证据校验','需要时显式确认只读 Worker'])+
  box(1180,230,360,165,'分析与文件交付',['可追溯分析 / 逻辑成果版本','匹配固定能力时生成真实文件','业务结论仍与文件检查分开'],'green')+
  box(690,490,410,196,'办理事项 · Demo3',['整理 / 摘录 / 测试任务','测试发件 / 受限请求 / 材料判断','固定规则：确认、修改、暂缓、拒绝','不调用模型，不执行真实外部动作'],'amber')+
  box(1180,500,360,176,'事项记录与人工说明',['保存草稿、选择和版本回执','测试记录不是已发送邮件','人工说明不是审批或工具成果'],'amber')+
  lines(65,522,['不是三个独立产品','也不是三套新的入口'],25,'#263746',38)+
  banner(731,'共用底层：Task 任务 · Run 执行记录 · Snapshot 服务端状态 · 原工作台','已整合入口和记录；Demo3 材料判断 → Worker 恢复下游，尚未形成完整闭环。'),
  '依据：README、DR-0072、DR-0070/0071、UI-server fact matrix；当前实现概览，不是通用自治承诺。',
  '先讲用户只需要进入一个办公工作台。资料分析可以按轮推进，也可以组织只读工作包；单步事项共用入口，但使用独立的规则与控制合同。');

add('02','Demo1：推进任务，而不是只返回一段回答','Agent Control Loop 负责按轮执行、核对依据、保留成果；人工只处理确实需要介入的部分。',
  arrow('M310 308 H360','blue')+arrow('M610 308 H660','blue')+arrow('M910 308 H960','blue')+arrow('M1210 308 H1260','green')+
  arrow('M1085 388 V492','amber')+arrow('M850 566 H485 V388','blue')+
  box(60,218,250,170,'1  接收目标',['只提交业务要求','服务端冻结资料索引','不要求用户逐份选文件'])+
  box(360,218,250,170,'2  规划本轮',['模型选择本轮材料','校验来源、依赖与预算','服务端建立任务分支'])+
  box(660,218,250,170,'3  执行与核对',['调用模型形成候选分析','匹配已授权固定能力时','可生成隔离工作区文件'])+
  box(960,218,250,170,'4  证据门',['核对范围与原文位置','保留可采用的部分','判断继续、等待或结束'])+
  box(1260,218,280,170,'5  保存与交付',['按轮保留逻辑成果版本','成功结束时提交任务简报','文件检查不等于业务批准'],'green')+
  text(1220,290,'通过',18,'#237557')+text(1107,448,'仍有可恢复缺口',21,'#a15a15')+
  box(850,492,690,164,'需要人时：保留已有成果，再处理一项',['当前已有合法候选位置：人工明确选择后确认','只需重试：选择一个待处理分支，不要求改原文件','其他已完成分支保持保留，不把全部工作重新执行'],'amber')+
  text(497,546,'非终态：在同一 Run 继续下一轮',22,'#2363b2')+
  lines(65,640,['已经生成的文件，不因模型解释未采用而丢失。','人工等待不消耗 Agent 活跃执行时间。'],23,'#344b59',40)+
  banner(725,'若旧 Run 已停止：新建同一 Task 的后续 Run，只承接选定的未完成分支','父记录和旧成果不改写；本图不表示通用 Worker 歧义 → 人工确认 → 下游执行已闭合。'),
  '依据：DR-0026、0031、0032、0034、0035、0053；控制路径示意，预算与来源范围由服务端决定。',
  '正常情况下系统自行推进；遇到缺口先保留已经完成的工作，再让人确认一个明确事项。还在运行时继续下一轮，旧执行终止后则新建同任务的后续执行。');

add('03','Demo2：按依赖分工，让有效结果逐步汇合','Adaptive Swarm 是一个目标下的受限工作包协作；下面是业务拓扑示意，不是本次真实上线任务的执行图。',
  arrow('M340 438 H399 V256 H460','blue')+arrow('M399 438 H460','blue')+arrow('M399 438 V620 H460','blue')+
  arrow('M740 256 H1200 V395 H1260','green')+arrow('M740 438 H880','green')+arrow('M1140 438 H1260','blue')+
  arrow('M740 620 H1200 V480 H1260','amber',true)+
  box(60,346,280,180,'拆分与确认',['服务端校验工作包依赖','用户显式确认本批执行','仅派发已就绪的工作包','每批至多 3 个，仅读取'])+
  box(460,196,280,120,'A  产品上线核对',['来源核对完成','贡献通过检查后采用'],'green')+
  box(460,378,280,120,'B  搜索运行风险',['来源核对完成','贡献通过检查后采用'],'green')+
  box(460,560,280,120,'C  用户体验评估',['引用位置有歧义','该工作包等待处理'],'amber')+
  box(880,378,260,120,'D  风险影响核对',['只依赖 B 的已采用结果','就绪后仍须确认派发'])+
  box(1260,358,280,160,'E  汇总分析',['依赖 A、C、D','缺少前置采用结果时等待','不能把待决贡献直接合入'],'gray')+
  text(464,184,'根工作包',19,'#63717e')+text(884,343,'依赖工作包',19,'#63717e')+
  text(890,239,'A 的已采用结果与来源',20,'#237557')+text(910,649,'C 未通过：汇总等待',20,'#a15a15')+
  lines(64,579,['A、B 的结果不丢失。','D 无须因 C 的问题重做。','但“返回了”不等于“采用了”。'],22,'#405562',36)+
  banner(732,'合入前必须过关：批准来源 → 原文位置 → 适用的数字与叙事核对 → Contribution 采用','当前是进程内只读 Worker，不是分布式蜂群；尚未证明比单 Agent 更快、更准。'),
  '依据：DR-0053、0055、0065、0066、0072；箭头表示依赖，不表示所有工作包同时运行。',
  '蜂群不是多开几个聊天框，而是带依赖的工作包和受检查的结果交接。一个包失败不抹掉兄弟成果，汇总必须等它依赖的贡献通过，不能用动画假装完成。');

const outcome=live.workspace_artifacts[0].business_gate_outcome;
const tableRows=outcome.records.length;
add('04','真实实例：核对上线资料，交付风险报告和台账',`2026-10-10 本机真实 Run：${live.budget.rounds_used} 轮 · ${live.budget.model_calls_used} 次模型调用 · ${live.budget.files_verified} 份来源 · ${live.workspace_artifacts.length} 份下载文件。`,
  arrow('M320 294 H365','blue')+arrow('M620 294 H665','blue')+arrow('M920 294 H965','blue')+arrow('M1220 294 H1265','green')+
  box(60,208,260,160,'输入业务目标',['判断能否上线','生成报告与逐项台账','不上线、不改配置'])+
  box(365,208,255,160,'规划模型 × 1',['选中产品管理资料','形成 1 个工作包','计划通过服务端检查'])+
  box(665,208,255,160,'固定办公工具',['按来源规则计算','生成 DOCX 与 CSV','不额外调用模型'],'green')+
  box(965,208,255,160,'分析模型 × 2',['首次引用定位未通过','受控重试一次','模型解释仅作补充'],'amber')+
  box(1265,208,275,160,'交付与复核',['2 份文件检查通过','Run 为 completed','业务结论：不得上线'],'green')+
  box(60,436,510,274,'输入：四份真实来源',['PRD_v2.5.md','上线配置清单.xlsx','功能测试报告.xlsx','线上兼容环境测试报告.xlsx','批准来源由本次 Snapshot 记录'])+
  text(640,466,'核对发现：4 条正式上线条件均未满足',27,'#b54335',700)+
  `<rect x="640" y="492" width="900" height="216" rx="8" fill="#fff7f5" stroke="#e8bcb6"/>`+
  text(664,528,'正式条件',21,'#6c5250',700)+text(1110,528,'实际',21,'#6c5250',700)+text(1320,528,'要求',21,'#6c5250',700)+
  ['P0 功能提测率','P0 已提测功能测试结论','P1 已提测功能完成率','严重问题清零'].map((label,i)=>text(664,566+i*36,label,22)+text(1110,566+i*36,['71.4%','80.0%','40.0%','4 项'][i],22,'#b54335',700)+text(1320,566+i*36,['100%','100%','至少 80%','0 项'][i],22)).join('')+
  banner(733,`交付物：上线合规与风险报告.docx ＋ 上线功能风险逐项台账.csv（${tableRows} 项功能）`,'已完成资料核对和文件交付；没有执行上线、修改原件或业务审批。单次样本不证明通用长任务能力。','green'),
  '依据：demo1-real-task-20261010/snapshot.json、receipt.json、download-audit.json；模型说明仍需复核。',
  '这次不是只输出一句“不能上线”：系统读取四份资料，生成可下载报告和18项台账。文件已经交付，但上线条件未满足；完成资料核对和批准上线是两件事。');

fs.writeFileSync(path.join(root,'diagrams.json'),JSON.stringify(charts,null,2));
fs.writeFileSync(path.join(root,'index.html'),`<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Office Agent · 四张图讲清系统流程</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f7fa;color:#203344;font:16px/1.75 'Microsoft YaHei',sans-serif;letter-spacing:0}main{max-width:1720px;margin:auto;padding:28px 36px}header{border-bottom:1px solid #d7dfe7;padding-bottom:20px}small{color:#61717e}h1{margin:4px 0 10px;font-size:30px}h2{font-size:21px;margin:0}p{margin:8px 0}nav,.assets{display:flex;gap:20px;flex-wrap:wrap}a{color:#1c60ac;text-underline-offset:4px}section{padding:26px 0;border-bottom:1px solid #d7dfe7}figure{margin:14px 0}img{width:100%;height:auto;display:block;background:white}summary{cursor:pointer;color:#1c60ac}details{padding:12px 0}details p{max-width:1050px}.note{border-left:3px solid #a15a15;padding:8px 16px;background:#fff6e8}.assets{font-size:14px}footer{padding:22px 0;font-size:14px;color:#61717e}@media(max-width:700px){main{padding:20px 16px}h1{font-size:24px}nav,.assets{gap:10px 16px}}@media print{@page{size:landscape;margin:8mm}body{background:white}main{padding:0}header,footer,section>h2,section>.assets,details,.note{display:none}section{padding:0;border:0;break-after:page}figure{margin:0}img{width:100%;max-height:180mm;object-fit:contain}}
</style></head><body><main><header><small>OFFICE AGENT / 2026-10-10 / 流程汇报</small><h1>四张图讲清系统流程</h1><p>从用户目标到实际交付，再分别展开按轮推进、工作包协作与真实任务。原系统没有被替换。</p><nav>${charts.map(c=>`<a href="#chart-${c.id}">${c.id} ${esc(['总流程','Demo1 循环','Demo2 协作','真实任务'][Number(c.id)-1])}</a>`).join('')}<a href="../demo1-real-task-20261010/index.html">真实录屏与成果</a></nav></header>
${charts.map(c=>`<section id="chart-${c.id}"><h2>${c.id} / ${esc(c.title)}</h2><figure><a href="${c.name}@2x.png" target="_blank" rel="noopener"><img src="${c.name}@2x.png" width="3200" height="1800" alt="${esc(c.subtitle)}" ${c.id==='01'?'':'loading="lazy"'}></a></figure><div class="assets"><a href="${c.name}@2x.png" download>下载高清 PNG · 3200 × 1800</a><a href="${c.name}.svg" download>下载可编辑 SVG</a><a href="${c.name}@2x.png" target="_blank" rel="noopener">查看原图</a></div><details><summary>这张图怎么讲</summary><p>${esc(c.talk)}</p></details></section>`).join('')}
<footer><p class="note">图 1–3 是当前合同支持的概念流程，不代表一次真实执行全部发生。图 4 对应 2026-10-10 的单次真实 Run。Demo3 单步事项不调用模型、不执行外部动作；人工材料判断到 Worker 下游恢复尚未闭合。</p><p><a href="README.md">来源、字段映射与验证范围</a> · <a href="diagram-checks.json">导出与布局检查</a> · <a href="http://localhost:3000/">原工作台</a></p></footer></main></body></html>`);
console.log(JSON.stringify(charts.map(({name,title})=>({name,title}))));
