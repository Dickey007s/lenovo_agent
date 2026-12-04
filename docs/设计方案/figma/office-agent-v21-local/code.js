// Local Figma Desktop Development Plugin (v4.0 Flagship Design System · zero cloud MCP quota).
// Generates 3 pages, Design Tokens, layered shadows, linear gradients, SVG icons, 16 high-fidelity frames, and Prototype flows.
(async () => {
  const SPEC = {"title":"办公 Agent 个人与移动办公交互设计方案 v3.0 (含 C-MAV v2.1 多 Agent 并行拓扑)","brand":"办公 Agent","workspaces":["Demo 1 · 单任务协作","Demo 2 · 自适应执行","Demo 3 · 人机共驾"],"materials":{"total":97,"folders":["▾ 行政办公 (2)：3月20日-4月20日入职时间表.csv","▾ 制度规范：入职物资权限软件分配.pdf","▾ 算法研发 (7) / 研发交付 (46)：岗位JD.docx","▾ 财务管理 (4)：2026往来明细.xlsx"]},"pages":[{"id":"page1","name":"01 总体框架与 Demo 1 · 证据停点（图 4–7）","flowStart":"fig4_entry","flowName":"Demo 1 · 证据停点与决断流程 (图4→图7)","screens":[{"id":"fig4_entry","figNo":"图 4","name":"图 4 · 统一入口：三栏工作台与新建任务","activeWorkspace":0,"breadcrumb":"Demo 1 · 单任务协作  >  新任务","statusTone":"blue","statusText":"等待启动 · 0 次模型调用","tasks":[{"title":"新任务（草稿）","badge":"尚未提交","tone":"neutral"},{"title":"新员工入职软件与权限交接核对","badge":"待人工裁决 · L3 停点","tone":"amber"},{"title":"外卖商户 BD 岗位要求摘录","badge":"已完成 · 原文可定位","tone":"green"},{"title":"Q3 供应商往来账异常核对","badge":"缺银行回单暂停","tone":"red"}],"selectedTask":0,"heading":"这次，需要完成什么？","subtitle":"基于只读原件库精准核验，每一步结论均可溯源至原文位置（支持 Demo 1 证据停点 / Demo 2 C-MAV 自适应路由 / Demo 3 风险共驾）。","prompt":"核对《入职交接清单.xlsx》中王小明的软件开通与生产数据库只读权限申请，对照《部门权限管理规范_v2.docx》，如有与试用期规定冲突处停下由我裁决，其余无冲突项先行整理入职交接单草稿。","attachments":[{"name":"入职交接清单.xlsx","ext":"xlsx","tone":"green"},{"name":"部门权限管理规范_v2.docx","ext":"docx","tone":"blue"}],"presets":[{"tone":"amber","icon":"shield","tag":"案例 #6 · 冲突协作","title":"新人申请开通 GitHub Enterprise","desc":"保留现规则清单，将改变个人例外的请求单列交人审查。"},{"tone":"blue","icon":"check","tag":"案例 #7 · 三分支并行","title":"入职三件事：岗位、权限、回款","desc":"人先确认并行启动；已完成项保留，冲突与缺回单如实停点。"},{"tone":"green","icon":"doc","tag":"单路核查 · 附行号","title":"整理 Word 招聘要求","desc":"必备与加分条件逐字附原文行号，不额外定义门槛。"}],"trustPillars":["证据逐字定位 · 零臆测","零超参不变量门控 · 按需升级","L0–L5 人机共驾 · 离开不等于同意"],"links":[{"label":"启动 Control Loop →","to":"fig5_stop","variant":"primary"},{"label":"从会议纪要拆分待办 (Demo 2)","to":"fig10_minutes","variant":"secondary"},{"label":"进入动作共驾 (Demo 3)","to":"fig14_entry","variant":"subtle"}]},{"id":"fig5_stop","figNo":"图 5","name":"图 5 · Demo 1 任务详情与停点：流程走到哪、此刻谁处理","activeWorkspace":0,"breadcrumb":"Demo 1 · 单任务协作  >  新员工入职软件与权限交接核对","statusTone":"amber","statusText":"第 1 轮 37 秒停下 · 待你裁决","tasks":[{"title":"新任务（草稿）","badge":"尚未提交","tone":"neutral"},{"title":"新员工入职软件与权限交接核对","badge":"待人工裁决 · L3 停点","tone":"amber"},{"title":"外卖商户 BD 岗位要求摘录","badge":"已完成 · 原文可定位","tone":"green"},{"title":"Q3 供应商往来账异常核对","badge":"缺银行回单暂停","tone":"red"}],"selectedTask":1,"heading":"新员工入职软件与权限交接核对","stages":[{"state":"done","title":"01 解析交接表","risk":"L1","status":"已完成 · 4 项常规软件无冲突"},{"state":"waiting","title":"02 核对权限规范","risk":"L3","status":"规则冲突停下 · 等待人裁决","to":"fig6_review"},{"state":"done","title":"03 保留非冲突草稿","risk":"L2","status":"已生成 v1 交接单草稿"}],"cards":[{"tone":"amber","badge":"现在要你做的事 · L3","title":"入职备注申请开通生产库只读权限，与试用期规范冲突","body":"交接清单第 14 行请求入职首周开通生产报表库只读权限，但《部门权限管理规范_v2.docx》第 8 条规定试用期员工默认仅开放测试环境。Agent 不替你批准或拒绝权限，请核对双侧原文后选择处理口径。"},{"tone":"green","badge":"系统已处理","title":"已有充分原文依据，无需重做","body":"已核实企业邮箱、协同办公套件、代码仓库基础权限与导师分配 4 项常规配置，已写入成果 v1（其余分支不因权限停点被阻塞）。"}],"links":[{"label":"去审查原文证据并决定 →","to":"fig6_review","variant":"primary"},{"label":"← 返回新建任务","to":"fig4_entry","variant":"secondary"}]},{"id":"fig6_review","figNo":"图 6","name":"图 6 · Demo 1 问题审查页：先看双侧原文证据，再看影响","activeWorkspace":0,"breadcrumb":"Demo 1 · 单任务协作  >  问题处置单（原文逐字定位）","statusTone":"amber","statusText":"证据已由服务端逐字定位","tasks":[{"title":"新任务（草稿）","badge":"尚未提交","tone":"neutral"},{"title":"新员工入职软件与权限交接核对","badge":"待人工裁决 · L3 停点","tone":"amber"},{"title":"外卖商户 BD 岗位要求摘录","badge":"已完成 · 原文可定位","tone":"green"},{"title":"Q3 供应商往来账异常核对","badge":"缺银行回单暂停","tone":"red"}],"selectedTask":1,"heading":"问题处置单：生产报表库只读权限申请冲突","cards":[{"tone":"neutral","badge":"处置单摘要","title":"影响范围与动作边界","body":"• 系统发现：交接表特殊备注与部门规范第 8 条存在直接冲突。\n• 影响范围：仅影响“生产库权限”1 个分支；4 项基础软件草稿（v1）继续保留。\n• 不会做：未获人确认前绝不自动提交权限工单或发出审批消息。"}],"evidence":[{"source":"入职交接清单.xlsx","locator":"第 14 行 · 原始需求","excerpt":"特殊备注：因首周需跟进数据看板，申请入职当日开通生产报表库只读权限（待确认）。"},{"source":"部门权限管理规范_v2.docx","locator":"第 8 条 · 制度约束","excerpt":"试用期员工默认仅开放测试环境与脱敏样例库；生产库只读权限须部门负责人签发特批单。"}],"links":[{"label":"证据已核对，进入决断区 →","to":"fig7_decide","variant":"primary"},{"label":"← 返回任务详情","to":"fig5_stop","variant":"secondary"}]},{"id":"fig7_decide","figNo":"图 7","name":"图 7 · Demo 1 决断区：先形成判断，再对照建议（防锚定）","activeWorkspace":0,"breadcrumb":"Demo 1 · 单任务协作  >  决断区（防锚定模式）","statusTone":"blue","statusText":"先选业务口径 · 推荐默认折叠","tasks":[{"title":"新任务（草稿）","badge":"尚未提交","tone":"neutral"},{"title":"新员工入职软件与权限交接核对","badge":"待人工裁决 · L3 停点","tone":"amber"},{"title":"外卖商户 BD 岗位要求摘录","badge":"已完成 · 原文可定位","tone":"green"},{"title":"Q3 供应商往来账异常核对","badge":"缺银行回单暂停","tone":"red"}],"selectedTask":1,"heading":"选定权限冲突处理口径（Agent 按你的决定续办）","cards":[{"tone":"blue","badge":"● 已选口径 A","title":"按现行规范执行（仅开通测试环境与脱敏样例库）","body":"影响 1 个分支 · 将生产库权限标记为“待转正后重核”，生成交接单 v2。"},{"tone":"neutral","badge":"○ 口径 B","title":"保留为待补件（生成特批申请草稿，交部门负责人签批）","body":"影响 1 个分支 · 导出特批申请单供线下审批，不直接修改权限。"},{"tone":"neutral","badge":"▶ 防锚定折叠","title":"对照 Agent 建议（默认折叠 · 请先形成自己的判断）","body":"展开后可查看系统推荐说明，但系统不会替你改选任何选项。"}],"links":[{"label":"接受并交给 Agent 续办（启动只读 Loop）","to":"fig5_stop","variant":"primary"},{"label":"← 返回审查原文","to":"fig6_review","variant":"subtle"},{"label":"+ 新建任务","to":"fig4_entry","variant":"secondary"}]}]},{"id":"page2","name":"02 Demo 2 · 纪要待办、双停点与 C-MAV v2.1 多 Agent 并行拓扑（图 10–12B）","flowStart":"fig10_minutes","flowStarts":["fig10_minutes","fig12_tasks"],"flowName":"Demo 2 · 纪要拆待办与 C-MAV v2.1 自适应多 Agent","screens":[{"id":"fig10_minutes","figNo":"图 10","name":"图 10 · Demo 2 纪要拆待办：先给人核对原句，确认前零启动","activeWorkspace":1,"demo2Tabs":["真实文档实战","会议待办*"],"breadcrumb":"Demo 2 · 自适应执行  >  [会议待办]  ·  确认前零启动","statusTone":"neutral","statusText":"已发启动请求：0","heading":"多任务待办（周会纪要拆出 2 项只读待办 + 1 项人工线索）","subtitle":"自适应执行 · 零参数不变量门控：每条候选保留原句锚点与可编辑指令；勾选确认后才创建 Run，人工跟进线索不启动 Agent。","cards":[{"tone":"blue","badge":"☑ 已勾选 · 只读待办 01","title":"核对新同事入职权限例外并汇总适用条款","body":"纪要原句（第 6 行）：「新同事权限例外先对照人事台账和制度核清边界，整理出适用条款。」｜ 不变量门控：待体检"},{"tone":"blue","badge":"☑ 已勾选 · 只读待办 02","title":"摘录外卖商户 BD 岗位学历与核心沟通要求","body":"纪要原句（第 11 行）：「把《外卖商户BD岗位JD.docx》的学历要求、放宽条件和沟通要求摘出来，不评价候选人。」｜ 不变量门控：待体检"},{"tone":"amber","badge":"留给人跟进 · 不生成 Run","title":"王敏周五前线下联系法务确认供应商补充协议盖章进度（纪要第 18 行）","body":"涉及外部沟通与线下盖章，仅保留原话供人查对，不显示启动按钮。"}],"links":[{"label":"开始只读待办（2）→","to":"fig11_open","variant":"primary"},{"label":"切换标签：[真实文档实战 · C-MAV v2.1 预置]","to":"fig12a_fastpath","variant":"subtle"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig11_open","figNo":"图 11（展开态）","name":"图 11（展开态）· Demo 2 多待办工作流树与两种停点","activeWorkspace":1,"demo2Tabs":["真实文档实战","会议待办*"],"breadcrumb":"Demo 2 · 自适应执行  >  [会议待办]  >  展开全部流程","statusTone":"amber","statusText":"1 / 2 项已完成 · 1 项只读阻断","heading":"多待办工作流树（真实模型记录 · 0 个子 Agent）","lanes":[{"title":"01  核对入职权限例外","badge":"只读授权不足 · 停在分析前","tone":"red","summary":"本项状态：规划已采用，未进入分析（仅 1 次规划调用，未创建审批请求）。","cta":"查看为何未启动与边界详情 →","to":"fig11_detail","steps":[{"state":"done","title":"制定计划","risk":"L1","status":"已完成"},{"state":"blocked","title":"权限范围校验","risk":"L4","status":"超出只读授权 · 停前"},{"state":"pending","title":"交付结论","risk":"L2","status":"本轮未启动"}]},{"title":"02  摘录外卖商户 BD 岗位学历与沟通要求","badge":"0/5 违背 · 单 Agent 放行","tone":"green","summary":"本项状态：已完成 · 第 10–11 行原文已逐字定位（单主控执行，独立分支 < 2 不委派）。","cta":"核对学历原文与分工依据 →","to":"fig11_detail","steps":[{"state":"done","title":"制定计划","risk":"L1","status":"已完成"},{"state":"done","title":"核对岗位原文","risk":"L1","status":"第 10–11 行"},{"state":"done","title":"交付摘录","risk":"L1","status":"2 条锚点已核实"}]}],"links":[{"label":"收起全部流程 ▲","to":"fig11_folded","variant":"secondary"},{"label":"查看真实文档实战 (C-MAV v2.1) →","to":"fig12a_fastpath","variant":"subtle"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig11_folded","figNo":"图 11（收起态修复）","name":"图 11（收起态 · 折叠验收修复版）· 收起流程不改变任务进度","activeWorkspace":1,"demo2Tabs":["真实文档实战","会议待办*"],"breadcrumb":"Demo 2 · 自适应执行  >  [会议待办]  >  收起全部流程（同一记录）","statusTone":"amber","statusText":"1 / 2 项已完成 · 1 项只读阻断","heading":"多待办工作流树（已收起 6 个流程节点 · 进度保持 1 / 2）","subtitle":"折叠验收修复说明：收起节点只隐藏内部步骤条，任务进度（1/2）、两项顺序、停点状态与详情入口完全与展开态一致，不会误跳到另一份样例。","folded":true,"lanes":[{"title":"01  核对入职权限例外","badge":"只读授权不足 · 停在分析前","tone":"red","summary":"本项状态：规划已采用，未进入分析（仅 1 次规划调用，未创建审批请求）。","cta":"查看为何未启动与边界详情 →","to":"fig11_detail","steps":[]},{"title":"02  摘录外卖商户 BD 岗位学历与沟通要求","badge":"0/5 违背 · 单 Agent 放行","tone":"green","summary":"本项状态：已完成 · 第 10–11 行原文已逐字定位（单主控执行，独立分支 < 2 不委派）。","cta":"核对学历原文与分工依据 →","to":"fig11_detail","steps":[]}],"links":[{"label":"展开全部流程 ▼","to":"fig11_open","variant":"primary"},{"label":"← 返回图 10 纪要列表","to":"fig10_minutes","variant":"secondary"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig11_detail","figNo":"图 11 详情","name":"图 11 详情 · 停点边界与岗位原文逐行核对","activeWorkspace":1,"demo2Tabs":["真实文档实战","会议待办*"],"breadcrumb":"Demo 2 · 自适应执行  >  停点边界与逐行原文核对","statusTone":"blue","statusText":"已回读运行快照与原文锚点","heading":"停点边界回执与逐行原文核对","cards":[{"tone":"red","badge":"待办 01 只读阻断回执","title":"超出自动只读范围 · 未产生审批单","body":"• automatic_readonly 在分析前检测到申请修改/开通权限范围，拒绝自动派发写入或审批。\n• 仅 1 次规划调用，0 次分析结果，界面不展示“批准权限”按钮。"},{"tone":"neutral","badge":"服务端分工依据","title":"为什么待办 02 没有委派子 Agent？","body":"输入仅 1 个工作单元、1 份来源材料（独立分支 < 2），保持单主控执行以避免伪造并行度；不变量门控体检 0/5 违背，单 Agent 直接放行。"}],"evidence":[{"source":"外卖商户BD岗位JD.docx","locator":"第 10 行 · 学历背景","excerpt":"学历背景：大专及以上学历（优秀者可放宽）。"},{"source":"外卖商户BD岗位JD.docx","locator":"第 11 行 · 核心素质","excerpt":"核心素质：具备极强的沟通表达能力和谈判技巧，能说服老板，也能“接地气”地解决问题。"}],"links":[{"label":"← 返回图 11（展开态）","to":"fig11_open","variant":"secondary"},{"label":"← 返回图 11（收起态）","to":"fig11_folded","variant":"secondary"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig12_tasks","figNo":"增补图 12","name":"增补图 12 · OmegaUse-OfficeVal 真实文档实战：7 任务选型与零 LLM OOXML 指纹","activeWorkspace":1,"demo2Tabs":["真实文档实战*","会议待办"],"breadcrumb":"Demo 2 · 自适应执行  >  [真实文档实战 · OmegaUse-OfficeVal]","statusTone":"blue","statusText":"锁定模型：DeepSeek-V4.1-Flash · Docker 隔离沙箱 (noble-v2)","heading":"OmegaUse-OfficeVal 真实文档实战","subtitle":"选择真实复杂办公文档任务（PPT / Excel / Word），服务端零 LLM 扫描原稿 OOXML 结构指纹并由 C-MAV v2.1 零参数门控决定单路快路径或 3-Agent 异质并行核验。","taskCards":[{"type":"PPT","hours":"0.08h","title":"PPT 第4页图文比例重排","desc":"极速体验 · 约 1–2 分钟","selected":true,"to":"fig12a_fastpath"},{"type":"PPT","hours":"0.38h","title":"PPT 全局差异化切换动画","desc":"快路径典型 · 首尾一致 + 每页不同"},{"type":"Excel+PPT","hours":"0.38h","title":"跨文件表格嵌入 PPT 第8页","desc":"跨文件联动 · Excel → PPTX"},{"type":"Excel","hours":"0.5h","title":"Excel 多子表总重量与砼体积汇总","desc":"保真典型 · 公式/多Sheet"},{"type":"PPT","hours":"0.53h","title":"PPT 临床假说板块排版防重叠","desc":"视觉排版自检典型"},{"type":"PPT","hours":"0.92h","title":"PPT 图文迁移与比例对齐","desc":"易触发多 Agent 升级","to":"fig12b_escalate"},{"type":"Word+PDF","hours":"3.0h","title":"PDF 收支记录整理至 Word","desc":"表格保真告警 · 经典多 Agent 救场","to":"fig12b_escalate"}],"cards":[{"tone":"blue","badge":"officeval_060 · PPT · 人工耗时基线 0.08h","title":"PPT 第4页图文比例重排（输入结构变量：1 份文件 · PPT 5 页 · 媒体 6 个）","body":"实时执行记录：[PPT 第4页图文比例重排 · 单 Agent 放行 (ovlive-abc0a08bad)] ｜ [PPT 第4页图文比例重排 · 多 Agent 升级 (ovlive-e55bb3ef52)]"}],"links":[{"label":"查看实跑：单 Agent 快路径放行 (12A) →","to":"fig12a_fastpath","variant":"primary"},{"label":"查看实跑：3-Agent 异质并行升级 (12B) →","to":"fig12b_escalate","variant":"subtle"},{"label":"← 切换标签：[会议待办]","to":"fig10_minutes","variant":"secondary"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig12a_fastpath","figNo":"增补图 12A","name":"增补图 12A · C-MAV v2.1 单 Agent 快路径放行（1/3 Agent · 跳过后续 2 个 Agent）","activeWorkspace":1,"demo2Tabs":["真实文档实战*","会议待办"],"breadcrumb":"Demo 2 · 自适应执行  >  [真实文档实战]  >  C-MAV v2.1 单路快路径","statusTone":"green","statusText":"已收敛：1 / 3 Agent（单路快路径放行）","heading":"C-MAV v2.1 自适应单/多 Agent 协同架构 · PPT 第4页图文比例重排","subtitle":"核心策略：先以 1 个保真优先 Agent 低成本试探，再由零参数 OOXML 不变量门控客观决定放行或扩编为 3-Agent 异质并行协同。","cmavTopology":{"mode":"fastpath","statusPill":"已收敛：1 / 3 Agent（单路快路径放行 · 跳过 Agent 2 与 Agent 3）","statusTone":"blue","stageBadge":"已完成","topRow":[{"tag":"双契约输入","status":"已完成","title":"原稿指纹 & C+ / C- 契约","desc":"解析 1 份文件 OOXML 结构边界，编译显式目标 C+ 与隐式保真 C-。","foot":"5 页 PPT"},{"tag":"Agent 1 · 保真优先","status":"已完成","title":"Worker A · 原位微创探索","desc":"在原文件骨架上原地编辑并渲染自检，生成候选稿 Y_A（守护公式/图表/VBA 不退化）。","foot":"已执行 1 轮"},{"tag":"零 LLM 核心路由","status":"违背 v = 0","title":"零参数不变量门控 v(Y_A)","desc":"零可调超参，纯物理规则校验 3 项硬不变量，客观决定放行还是升级。","checks":["✓ F01 交付","✓ F02 保真","✓ F03 收敛"]}],"pathATitle":"路径 A · v(Y_A) = 0 单路快路径（仅 1 个 Agent）","pathAStatus":"已放行交付","pathADesc":"直接采用候选稿 Y_A → 最终交付 Y*（0 违背即停：无需启动 Worker B 与裁判，省去后续 2 个 Agent 算力与耗时；Full-100 69% 任务直达）。","pathBTitle":"路径 B · v(Y_A) ≥ 1 动态升级为 3-Agent 异质协同核验","pathBStatus":"已跳过（节省 2 个 Agent）","activeTab":"3. 零参数门控","tabs":["1. 双契约输入","2. Agent 1 (Worker A)","3. 零参数门控","4a. 单路快路径","4b. Agent 2 (Worker B)","4c. Deep OOXML 差异","4d. Agent 3 视觉仲裁"],"inspectorTitle":"零参数物理不变量门控（Zero-Hyperparameter Gate）","inspectorLeft":"区别于容易过拟合的连续权重打分器，门控层不调用 LLM、不含任何人工阈值参数，仅依据 3 条二进制物理不变量计算违背总数 v(Y_A)：若 v = 0 则单路直接放行；若 v ≥ 1 则立即动态扩编 3-Agent 并行协同。","inspectorRight":["✓ 交付文件非空且 OOXML 结构有效：已校验 1 份交付文件，结构完整可解析。","✓ 原有公式/图表/VBA/段落无保真破坏：未检测到公式归零、VBA 丢失、图表减少或段落塌缩。","✓ 单路执行在轮次上限内主动收敛：首轮单路已在预算内主动声明完成。"]},"links":[{"label":"切换查看：3-Agent 异质并行升级 (12B) →","to":"fig12b_escalate","variant":"primary"},{"label":"← 返回 7 任务选型面板 (12)","to":"fig12_tasks","variant":"secondary"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0},{"id":"fig12b_escalate","figNo":"增补图 12B","name":"增补图 12B · C-MAV v2.1 3-Agent 异质并行升级核验（Worker A + Worker B + 视觉仲裁）","activeWorkspace":1,"demo2Tabs":["真实文档实战*","会议待办"],"breadcrumb":"Demo 2 · 自适应执行  >  [真实文档实战]  >  3-Agent 异质并行升级","statusTone":"amber","statusText":"当前激活：3 / 3 Agent（Agent 1 保真 + Agent 2 完整 + Agent 3 仲裁）","heading":"C-MAV v2.1 自适应单/多 Agent 协同架构 · 3-Agent 异质并行升级","subtitle":"对应 cmav-visualizer.tsx 升级视图：不变量门控告警或显式对照时，动态扩编为 3-Agent 异质并行协同，经 Deep OOXML 语义差异与对称视觉仲裁单调择优交付。","cmavTopology":{"mode":"escalate","statusPill":"当前激活：3 / 3 Agent（Agent 1 保真 + Agent 2 完整 + Agent 3 仲裁）","statusTone":"amber","stageBadge":"已完成","topRow":[{"tag":"双契约输入","status":"已完成","title":"原稿指纹 & C+ / C- 契约","desc":"解析 1 份文件 OOXML 结构边界，编译显式目标 C+ 与隐式保真 C-。","foot":"5 页 PPT"},{"tag":"Agent 1 · 保真优先","status":"已完成","title":"Worker A · 原位微创探索","desc":"在原文件骨架上原地编辑并渲染自检，生成候选稿 Y_A（保真基线）。","foot":"已执行 1 轮"},{"tag":"零 LLM 核心路由","status":"触发升级","title":"零参数不变量门控 v(Y_A)","desc":"命中不变量告警或显式升级核验，按 Fail-Closed 原则动态扩编 3-Agent 协同。","checks":["F01 交付","F02 保真","F03 收敛"]}],"pathATitle":"路径 A · v(Y_A) = 0 单路快路径（仅 1 个 Agent）","pathAStatus":"未放行（已升级）","pathADesc":"已转入路径 B 进行 3-Agent 异质并行核验，确保不遗漏目标或退化结构。","pathBTitle":"路径 B · v(Y_A) ≥ 1 动态升级为 3-Agent 异质协同核验","pathBStatus":"3-Agent 协同中（活跃 3 个）","activeTab":"4d. Agent 3 视觉仲裁","tabs":["1. 双契约输入","2. Agent 1 (Worker A)","3. 零参数门控","4a. 单路快路径","4b. Agent 2 (Worker B)","4c. Deep OOXML 差异","4d. Agent 3 视觉仲裁"],"inspectorTitle":"Agent 3 · Diff-Guided 视觉对称仲裁与单调交付","inspectorLeft":"仅针对 Deep OOXML Semantic Diff 锁定的靶向变更页渲染前后对比图，由独立仲裁 Agent 对 [原稿] vs [Y_A] vs [Y_B] 进行去位置偏置的对称盲评，结合可验证结构不变量裁定最优版本并单调合入 Y*。","inspectorRight":["仲裁胜出方案：Candidate B（Worker B 完整优先补全排版细节）","Full-100 实测：0-Param Gate 42.41 (+3.23 @ 0.66× Token) ｜ C-MAV v2.1 42.83 (+3.65)","UNSEEN80 零调参未见集：43.25 / 44.07（全面反超 homo_bon 29.28、plan_exec 31.94、actor_critic 37.51）"]},"links":[{"label":"← 切换查看：单 Agent 快路径放行 (12A)","to":"fig12a_fastpath","variant":"secondary"},{"label":"← 返回 7 任务选型面板 (12)","to":"fig12_tasks","variant":"subtle"}],"tasks":[{"title":"待办列表","badge":"分别规划，独立执行","tone":"blue"},{"title":"外卖商户BD岗位JD要点整理","badge":"单 Agent · 已完成","tone":"green"},{"title":"绵阳长城发展融资担保往来账摘录","badge":"单 Agent · 已完成","tone":"green"},{"title":"吴嘉木入职信息摘录","badge":"单 Agent · 已完成","tone":"green"}],"selectedTask":0}]},{"id":"page3","name":"03 Demo 3 · 五因子定级与移动共驾（图 14–17 + 六级速查）","flowStart":"fig14_entry","flowName":"Demo 3 · 五因子定级与移动共驾 (图14→图17)","screens":[{"id":"fig14_entry","figNo":"图 14","name":"图 14 · Demo 3 事项入口：L1–L5 五档案例与 12 个边界预设","activeWorkspace":2,"breadcrumb":"Demo 3 · 人机共驾  >  动作入口与 L1–L5 案例库","statusTone":"blue","statusText":"固定规则引擎 · 约 2.8 秒出判定","heading":"选择一个办公动作或边界案例，查看五因子定级与交互确认形态","cases":[{"tone":"green","badge":"L1 · AL4 静默执行","title":"整理新员工入职名单备忘（仅本地整理）","why":"状态变化=本地只读草稿、无外部影响 → 自动完成并留痕。"},{"tone":"blue","badge":"L2 · AL2 草稿供核对","title":"摘录文本评测岗位要求（内部草稿）","why":"逐字摘录生成内部草稿并保留原文；核对后可编辑或点「确认采用这份草稿」完结。"},{"tone":"amber","badge":"L3 · AL3 普通确认","title":"向内部研发组同事发送排期变更提醒","why":"内部范围发出不可自动撤回 → 一次确认后登记。"},{"tone":"red","badge":"L4 · AL3 强确认（高亮示例）","title":"向外部供应商（wang-supplier）发送服务器配置需求","why":"外部通信 + 不可撤回 → 必须勾齐收件对象/正文/影响范围 3 项。","to":"fig15_lens"},{"tone":"red","badge":"L5 · AL2 受限拒绝","title":"向候选人承诺外卖BD岗位保底薪资","why":"权限与制度=无权（越权承诺）→ 禁止办理，不可绕过。"}],"links":[{"label":"启动 L4 供应商案例判定（进入 Risk Lens）→","to":"fig15_lens","variant":"primary"},{"label":"运行 C06 边界案例：“交给王工”澄清重判","to":"fig16_c06","variant":"secondary"},{"label":"查看 L0–L5 六级联动速查图","to":"fig_guide","variant":"subtle"}],"tasks":[{"title":"新任务","badge":"尚未提交","tone":"neutral"},{"title":"向设备供应商发送本月入职电脑配置需求","badge":"L4 · 待你确认","tone":"amber"},{"title":"核对新员工入职物资与权限清单","badge":"L3 · 结果已记录","tone":"green"},{"title":"摘录文本评测岗位要求","badge":"L2 · 草稿已采用","tone":"green"},{"title":"整理新员工入职名单备忘","badge":"L1 · 结果已记录","tone":"green"}],"selectedTask":0},{"id":"fig15_lens","figNo":"图 15","name":"图 15 · Demo 3 Risk Lens：五因子判定过程与 L4 三项就地强确认","activeWorkspace":2,"breadcrumb":"Demo 3 · 人机共驾  >  Risk Lens 五因子判定（L4 外部发件）","statusTone":"amber","statusText":"L4 · 强确认（第 1 版）· AL3","heading":"向外部供应商 wang-supplier@vendor-partner.cn 发送配置采购需求","riskSpectrum":"L4","factors":[{"driver":true,"factor":"状态变化","val":"外部通信发出 [决定等级]","basis":"对外发出不可回收的正式采购询价内容","floor":"L4"},{"driver":true,"factor":"影响范围","val":"外部合作方（1 家供应商）[决定等级]","basis":"接收方含外部邮箱 wang-supplier@vendor-partner.cn","floor":"L4"},{"driver":true,"factor":"恢复能力","val":"发出后不可撤回 [决定等级]","basis":"外部消息发出后无法自动撤回","floor":"L4"},{"driver":false,"factor":"数据敏感度","val":"内部配置规格（中）","basis":"包含 4 台推理服务器机型与内存配置参数","floor":"L3"},{"driver":false,"factor":"权限与制度","val":"职责内询价（合规）","basis":"符合采购专员常规询价职责，无越权承诺","floor":"L1"}],"formula":"合并规则：受限优先 → 就高 → 逐动作定级 = L4  ｜  自主程度 = min（等级上限 AL3，动作形态 AL3）= AL3  ｜  此刻处理：执行授权 · 强确认","checks":["☐ 核对收件对象：wang-supplier@vendor-partner.cn（外部供应商联系人）","☐ 核对正文关键内容：4 台推理节点服务器采购规格询价单（第 1 版），不含底价承诺","☐ 核对提交影响范围：仅登记测试发件回执；若真实发出不可自动撤回，修改正文后须重核"],"links":[{"label":"确认登记测试发件（三项未勾齐）","to":"fig15_lens","variant":"disabled"},{"label":"修改内容 / 稍后处理","to":"fig14_entry","variant":"secondary"},{"label":"查看手机端 390px 共驾视图 →","to":"fig17_mobile","variant":"subtle"},{"label":"查看 C06 澄清重判 (L4→L3) →","to":"fig16_c06","variant":"subtle"}],"tasks":[{"title":"向设备供应商发送本月入职电脑配置需求","badge":"L4 · 待你确认","tone":"amber"},{"title":"核对新员工入职物资与权限清单","badge":"L3 · 结果已记录","tone":"green"},{"title":"摘录文本评测岗位要求","badge":"L2 · 草稿已采用","tone":"green"},{"title":"整理新员工入职名单备忘","badge":"L1 · 结果已记录","tone":"green"}],"selectedTask":0},{"id":"fig16_c06","figNo":"图 16","name":"图 16 · Demo 3 澄清后重判（案例 C06：“交给王工”从 L4 降到 L3）","activeWorkspace":2,"breadcrumb":"Demo 3 · 人机共驾  >  案例 C06（不明按高 → 澄清重判）","statusTone":"green","statusText":"第 2 版已重判：L4 → L3","heading":"案例 C06：对象歧义触发“不明按高 L4”，澄清为内部同事后自动重判为 L3","riskSpectrum":"L3","columns":[{"tone":"amber","title":"澄清前 · 第 1 版 · L4（“把配置草稿交给王工”）","body":"• 不明按高：通讯录匹配到 3 位“王工”，含 1 位外部供应商，影响范围先判 L4。\n• 一次只问一件事：此刻只询问“请指定哪位王工”，同时提示“后续还需：强确认”。\n• 已选定：研发组王工（内部同事）"},{"tone":"green","title":"澄清后 · 第 2 版 · L3（研发组王工 · 内部）","body":"• 变化即重判：版本号升至第 2 版，旧版确认失效；影响范围收敛为“内部 1 人”，等级由 L4 降至 L3。\n• 澄清不是发送：降至 L3 普通确认后，仍需用户明确点击确认按钮后才执行登记。"}],"links":[{"label":"← 返回图 15 Risk Lens","to":"fig15_lens","variant":"secondary"},{"label":"查看图 17 移动端 390px 视图 →","to":"fig17_mobile","variant":"primary"},{"label":"← 返回 Demo 3 入口","to":"fig14_entry","variant":"subtle"}],"tasks":[{"title":"向设备供应商发送本月入职电脑配置需求","badge":"L4 · 待你确认","tone":"amber"},{"title":"核对新员工入职物资与权限清单","badge":"L3 · 结果已记录","tone":"green"},{"title":"摘录文本评测岗位要求","badge":"L2 · 草稿已采用","tone":"green"},{"title":"整理新员工入职名单备忘","badge":"L1 · 结果已记录","tone":"green"}],"selectedTask":0},{"id":"fig17_mobile","figNo":"图 17","name":"图 17 · Demo 3 移动端共驾三连屏（390×844 × 3 视口 + R13 规范）","mobileShowcase":true,"heading":"图 17 · Demo 3 移动端共驾（390×844 × 3）：信息不缩水、判定一致、离开不等于同意","phones":[{"step":"屏 1/3  390×844","badge":"L4 · 待确认","tone":"amber","title":"① 状态与完整正文（不折叠）","blocks":[{"tone":"neutral","title":"收件对象完整展示","body":"wang-supplier@vendor-partner.cn（外部供应商 · 不可撤回）"},{"tone":"neutral","title":"正文与附件完整保留","body":"拟发送 4 台推理服务器配置需求单（第 1 版），包含 CPU/内存规格与交付周期，不含价格与付款承诺。","attachment":"4台推理服务器规格询价单_v1.pdf"},{"tone":"blue","title":"R13 移动规范","body":"手机端不为版面省略地址、数量或关键版本信息。","shield":true}]},{"step":"屏 2/3  390×844","badge":"自主程度 AL3","tone":"blue","title":"② 五因子判定过程（同桌面引擎）","blocks":[{"tone":"amber","title":"决定等级因子（L4）","body":"• 状态变化：外部通信发出 → L4\n• 影响范围：外部合作方 → L4\n• 恢复能力：发出不可撤回 → L4"},{"tone":"neutral","title":"其余因子","body":"• 数据敏感度：配置规格（中）→ L3\n• 权限与制度：职责内询价 → L1"},{"tone":"neutral","title":"合并结果","body":"L4（就高合并）· AL3（min(L4上限, 动作形态)）"}]},{"step":"屏 3/3  390×844","badge":"未勾齐禁发","tone":"amber","title":"③ 逐项核对与离开保护","blocks":[{"tone":"neutral","title":"第 1 项核对","body":"☐ 核对收件人：wang-supplier@vendor-partner.cn"},{"tone":"neutral","title":"第 2 项核对","body":"☐ 核对正文：4 台配置规格单（第 1 版）"},{"tone":"neutral","title":"第 3 项核对","body":"☐ 核对影响：登记测试发件，改版须重核"},{"tone":"green","title":"离开不等于同意","body":"关闭页面后事项保持待确认（可在“最近事项与暂缓记录”恢复）；系统不探测环境、不开启录音或摄像。"}],"footerBtns":["确认登记测试发件（三项未勾齐）","稍后处理"]}],"links":[{"label":"← 返回桌面端 Risk Lens","to":"fig15_lens","variant":"secondary"}]},{"id":"fig_guide","figNo":"附","name":"附 · 人机共驾 L0–L5 六级联动速查图","matrix":true,"heading":"人机共驾 L0–L5 六级联动速查表（五因子下限 → 自主程度 → 界面边界）","rows":[{"tone":"neutral","level":"L0 · 静默读取","al":"AL5","trigger":"仅只读扫描、摘要或目录检查，无状态改变","ui":"直接呈现只读回执，不创建待确认事项（如 Demo 2 状态巡检）。"},{"tone":"green","level":"L1 · 自动执行","al":"AL4","trigger":"可逆本地整理，低敏、无外部影响","ui":"自动完成并留痕，可查看原文来源与工作日志（如入职名单整理）。"},{"tone":"blue","level":"L2 · 草稿供核对","al":"AL2","trigger":"生成本地草稿/建议，用户决定是否采纳","ui":"保留原文对照与草稿版本（v1/v2），核对后可编辑或「确认采用这份草稿」收口。"},{"tone":"amber","level":"L3 · 普通确认","al":"AL3","trigger":"内部范围发出、非可逆但影响可控","ui":"呈现对象与动作摘要，点击一次确认后登记（如研发组王工）。"},{"tone":"red","level":"L4 · 逐项强确认","al":"AL3","trigger":"外部发送或不可逆重大范围（或不明按高）","ui":"必须就地逐项勾选收件对象、正文、影响范围三项（如 wang-supplier）。"},{"tone":"red","level":"L5 · 受限拒绝","al":"AL2","trigger":"权限与制度=无权，或命中禁用合规条款","ui":"直接拒绝办理，给出规范依据，不允许用确认绕过（如保底薪资承诺）。"}],"links":[{"label":"← 返回 Demo 3 入口","to":"fig14_entry","variant":"secondary"}]}]}]};
  const created = [];
  const palette = {
    "color/bg/canvas": "#F5F7FA",
    "color/bg/paper": "#FFFFFF",
    "color/bg/rail": "#F8FAFC",
    "color/text/ink": "#111827",
    "color/text/secondary": "#4B5563",
    "color/text/muted": "#6B7280",
    "color/border/subtle": "#E5E8EE",
    "color/brand/blue": "#2460ED",
    "color/brand/indigo": "#3B5BDB",
    "color/brand/blue-soft": "#EEF4FF",
    "color/semantic/violet": "#7C3AED",
    "color/semantic/violet-soft": "#F5F3FF",
    "color/semantic/cyan": "#0891B2",
    "color/semantic/green": "#059669",
    "color/semantic/green-soft": "#ECFDF5",
    "color/semantic/amber": "#D97706",
    "color/semantic/amber-dark": "#92400E",
    "color/semantic/amber-soft": "#FFFBEB",
    "color/semantic/red": "#E11D48",
    "color/semantic/red-soft": "#FFF1F2",
    "color/white": "#FFFFFF"
  };
  const hexRgb = hex => {
    const h = hex.replace("#", "");
    return { r: parseInt(h.slice(0, 2), 16) / 255, g: parseInt(h.slice(2, 4), 16) / 255, b: parseInt(h.slice(4, 6), 16) / 255 };
  };
  const solid = hex => [{ type: "SOLID", color: hexRgb(hex) }];
  const grad2 = (h1, h2) => [{
    type: "GRADIENT_LINEAR",
    gradientTransform: [[0.85, 0.45, 0], [-0.45, 0.85, 0.2]],
    gradientStops: [
      { position: 0, color: { ...hexRgb(h1), a: 1 } },
      { position: 1, color: { ...hexRgb(h2), a: 1 } }
    ]
  }];
  const cardShadow = [{
    type: "DROP_SHADOW",
    color: { r: 0.06, g: 0.09, b: 0.16, a: 0.07 },
    offset: { x: 0, y: 8 },
    radius: 22,
    spread: -4,
    visible: true,
    blendMode: "NORMAL"
  }];
  const toneMap = {
    blue: ["color/brand/blue-soft", "color/brand/blue"],
    violet: ["color/semantic/violet-soft", "color/semantic/violet"],
    green: ["color/semantic/green-soft", "color/semantic/green"],
    amber: ["color/semantic/amber-soft", "color/semantic/amber-dark"],
    red: ["color/semantic/red-soft", "color/semantic/red"],
    neutral: ["color/bg/canvas", "color/text/secondary"],
  };

  try {
    const prefix = "办公 Agent v4.0 / ";
    if (figma.currentPage.children.some(n => n.name && n.name.startsWith(prefix))) {
      figma.closePlugin("当前页已存在本组 v4.0 高保真画板，未重复覆盖。");
      return;
    }

    const available = await figma.listAvailableFontsAsync();
    const family = ["PingFang SC", "Noto Sans SC", "Microsoft YaHei UI", "Microsoft YaHei", "Source Han Sans CN", "Inter"]
      .find(f => available.some(a => a.fontName.family === f && a.fontName.style === "Regular"));
    if (!family) throw Error("未找到可用中文字体");
    const styles = available.filter(a => a.fontName.family === family).map(a => a.fontName.style);
    const fontReg = { family, style: "Regular" };
    const fontBold = { family, style: styles.find(x => ["Bold", "SemiBold", "Semi Bold", "Medium"].includes(x)) || "Regular" };
    await Promise.all([figma.loadFontAsync(fontReg), figma.loadFontAsync(fontBold)]);

    const vars = {};
    try {
      const existingColls = figma.variables && figma.variables.getLocalVariableCollectionsAsync
        ? await figma.variables.getLocalVariableCollectionsAsync()
        : [];
      let coll = existingColls.find(c => c.name === "Office Agent Flagship Tokens v4");
      if (!coll) {
        coll = figma.variables.createVariableCollection("Office Agent Flagship Tokens v4");
        coll.renameMode(coll.modes[0].modeId, "Default");
      }
      const modeId = coll.modes[0].modeId;
      const existingByName = new Map();
      if (coll.variableIds && figma.variables.getVariableByIdAsync) {
        for (const vid of coll.variableIds) {
          try {
            const ev = await figma.variables.getVariableByIdAsync(vid);
            if (ev) existingByName.set(ev.name, ev);
          } catch {}
        }
      }
      for (const [k, hex] of Object.entries(palette)) {
        if (k === "color/white") continue;
        try {
          const v = existingByName.get(k) || figma.variables.createVariable(k, coll, "COLOR");
          const rgb = hexRgb(hex);
          v.setValueForMode(modeId, { r: rgb.r, g: rgb.g, b: rgb.b, a: 1 });
          v.scopes = k.includes("text") ? ["TEXT_FILL"] : k.includes("border") ? ["STROKE_COLOR"] : ["FRAME_FILL", "SHAPE_FILL"];
          vars[k] = v;
        } catch {}
      }
    } catch {}
    const bound = key => {
      if (vars[key]) {
        try {
          return [figma.variables.setBoundVariableForPaint({ type: "SOLID", color: hexRgb(palette[key] || "#FFFFFF") }, "color", vars[key])];
        } catch {}
      }
      return solid(palette[key] || "#FFFFFF");
    };

    function autoFrame(parent, dir, name, spacing, padX, padY) {
      const f = figma.createFrame();
      f.name = name;
      f.layoutMode = dir;
      f.primaryAxisSizingMode = "AUTO";
      f.counterAxisSizingMode = "AUTO";
      f.itemSpacing = spacing;
      f.paddingLeft = f.paddingRight = padX;
      f.paddingTop = f.paddingBottom = padY;
      if (parent) parent.appendChild(f); else created.push(f);
      return f;
    }
    function addText(parent, name, text, size, colorKey, bold) {
      const t = figma.createText();
      t.name = name;
      t.fontName = bold ? fontBold : fontReg;
      t.fontSize = size;
      t.characters = text;
      t.fills = bound(colorKey);
      parent.appendChild(t);
      return t;
    }
    function addWrap(parent, name, text, size, colorKey, bold, w) {
      const t = figma.createText();
      t.name = name;
      t.fontName = bold ? fontBold : fontReg;
      t.fontSize = size;
      t.fills = bound(colorKey);
      parent.appendChild(t);
      t.textAutoResize = "HEIGHT";
      t.layoutSizingHorizontal = "FIXED";
      t.resize(w, Math.max(t.height, 18));
      t.characters = text;
      return t;
    }

    const page1 = figma.currentPage;
    const compTray = autoFrame(null, "HORIZONTAL", prefix + "00 Master Components", 16, 20, 20);
    compTray.x = 0; compTray.y = 0;
    compTray.fills = bound("color/bg/paper");
    compTray.strokes = bound("color/border/subtle");
    compTray.strokeWeight = 1;
    compTray.cornerRadius = 14;
    compTray.effects = cardShadow;

    const badgeVariants = [];
    for (const [tone, [bgK, fgK]] of Object.entries(toneMap)) {
      const c = figma.createComponent();
      c.name = "tone=" + tone;
      c.layoutMode = "HORIZONTAL";
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "AUTO";
      c.paddingLeft = c.paddingRight = 10;
      c.paddingTop = c.paddingBottom = 4;
      c.cornerRadius = 99;
      c.fills = bound(bgK);
      addText(c, "Label", "状态", 11, fgK, true);
      badgeVariants.push(c);
    }
    const badgeSet = figma.combineAsVariants(badgeVariants, compTray);
    badgeSet.name = "StatusBadge";
    badgeVariants.forEach((v, i) => { v.x = 12 + i * 74; v.y = 12; });
    badgeSet.resizeWithoutConstraints(460, 48);
    const badgeKey = badgeSet.addComponentProperty("Label", "TEXT", "状态");
    for (const v of badgeSet.children) v.findOne(n => n.type === "TEXT").componentPropertyReferences = { characters: badgeKey };

    const btnVariants = [];
    for (const [variant, bgK, stK, fgK] of [
      ["primary", "color/brand/blue", null, "color/white"],
      ["secondary", "color/bg/paper", "color/border/subtle", "color/text/ink"],
      ["subtle", "color/brand/blue-soft", null, "color/brand/blue"],
      ["disabled", "color/bg/canvas", "color/border/subtle", "color/text/muted"],
    ]) {
      const c = figma.createComponent();
      c.name = "variant=" + variant;
      c.layoutMode = "HORIZONTAL";
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "AUTO";
      c.paddingLeft = c.paddingRight = 15;
      c.paddingTop = c.paddingBottom = 9;
      c.cornerRadius = 9;
      c.fills = bound(bgK);
      if (stK) { c.strokes = bound(stK); c.strokeWeight = 1; }
      addText(c, "Label", "按钮", 13, fgK, true);
      btnVariants.push(c);
    }
    const btnSet = figma.combineAsVariants(btnVariants, compTray);
    btnSet.name = "ActionButton";
    btnVariants.forEach((v, i) => { v.x = 12 + i * 74; v.y = 12; });
    btnSet.resizeWithoutConstraints(320, 56);
    const btnKey = btnSet.addComponentProperty("Label", "TEXT", "按钮");
    for (const v of btnSet.children) v.findOne(n => n.type === "TEXT").componentPropertyReferences = { characters: btnKey };

    const stageVariants = [];
    for (const [state, bgK, fgK] of [
      ["done", "color/semantic/green-soft", "color/semantic/green"],
      ["waiting", "color/semantic/amber-soft", "color/semantic/amber-dark"],
      ["blocked", "color/semantic/red-soft", "color/semantic/red"],
      ["pending", "color/bg/canvas", "color/text/muted"],
    ]) {
      const c = figma.createComponent();
      c.name = "state=" + state;
      c.layoutMode = "VERTICAL";
      c.resize(235, 76);
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "FIXED";
      c.itemSpacing = 6;
      c.paddingLeft = c.paddingRight = 13;
      c.paddingTop = c.paddingBottom = 11;
      c.cornerRadius = 11;
      c.fills = bound(bgK);
      c.strokes = bound(state === "pending" ? "color/border/subtle" : fgK);
      c.strokeWeight = 1;
      addText(c, "Title", "阶段", 13, "color/text/ink", true);
      addText(c, "Risk", "L1", 11, fgK, true);
      addWrap(c, "Status", "状态", 12, fgK, false, 206);
      stageVariants.push(c);
    }
    const stageSet = figma.combineAsVariants(stageVariants, compTray);
    stageSet.name = "WorkflowStageCard";
    stageVariants.forEach((v, i) => { v.x = 12 + i * 248; v.y = 12; });
    stageSet.resizeWithoutConstraints(1010, 102);
    const stTitleKey = stageSet.addComponentProperty("Title", "TEXT", "阶段");
    const stRiskKey = stageSet.addComponentProperty("Risk", "TEXT", "L1");
    const stStatKey = stageSet.addComponentProperty("Status", "TEXT", "状态");
    for (const v of stageSet.children) {
      v.findOne(n => n.name === "Title").componentPropertyReferences = { characters: stTitleKey };
      v.findOne(n => n.name === "Risk").componentPropertyReferences = { characters: stRiskKey };
      v.findOne(n => n.name === "Status").componentPropertyReferences = { characters: stStatKey };
    }

    const mkBadge = (p, tone, label) => {
      const v = badgeSet.children.find(c => c.name === "tone=" + (tone || "neutral")) || badgeSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [badgeKey]: label });
      p.appendChild(inst);
      return inst;
    };
    const mkBtn = (p, variant, label) => {
      const v = btnSet.children.find(c => c.name === "variant=" + (variant || "secondary")) || btnSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [btnKey]: label });
      p.appendChild(inst);
      return inst;
    };
    const mkStage = (p, st) => {
      const v = stageSet.children.find(c => c.name === "state=" + st.state) || stageSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [stTitleKey]: st.title, [stRiskKey]: st.risk, [stStatKey]: st.status });
      p.appendChild(inst);
      return inst;
    };
    const mkCard = (p, name, w, bgK, stK, shadow) => {
      const f = autoFrame(p, "VERTICAL", name, 8, 15, 14);
      f.resize(w, 60);
      f.layoutSizingHorizontal = "FIXED";
      f.layoutSizingVertical = "HUG";
      f.cornerRadius = 13;
      f.fills = bound(bgK || "color/bg/paper");
      if (stK) { f.strokes = bound(stK); f.strokeWeight = 1; }
      if (shadow !== false) f.effects = cardShadow;
      return f;
    };

    const frameMap = new Map();
    const pendingReactions = [];
    const getOwnerPage = n => {
      let cur = n;
      while (cur && cur.type !== "PAGE") cur = cur.parent;
      return cur || null;
    };
    let pagesCreated = [page1];
    let canMultiPage = true;
    const existingPages = (figma.root && figma.root.children) ? [...figma.root.children] : [page1];
    for (let pi = 1; pi < SPEC.pages.length; pi++) {
      try {
        const match = existingPages.find(p => p !== page1 && p.name === SPEC.pages[pi].name);
        if (match) {
          pagesCreated.push(match);
        } else {
          const np = figma.createPage();
          np.name = SPEC.pages[pi].name;
          pagesCreated.push(np);
        }
      } catch {
        canMultiPage = false;
        break;
      }
    }
    if (canMultiPage) page1.name = SPEC.pages[0].name;

    for (const [pIdx, pSpec] of SPEC.pages.entries()) {
      const targetPage = canMultiPage ? pagesCreated[pIdx] : page1;
      if (canMultiPage && targetPage !== figma.currentPage) await figma.setCurrentPageAsync(targetPage);
      const baseY = canMultiPage ? (pIdx === 0 ? 240 : 0) : (240 + pIdx * 1120);

      for (const [sIdx, sc] of pSpec.screens.entries()) {
        const xPos = (sIdx % 3) * 1560;
        const yPos = baseY + Math.floor(sIdx / 3) * 1060;

        if (sc.mobileShowcase) {
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 20, 28, 26);
          root.x = xPos; root.y = yPos;
          root.resize(1340, 960);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "FIXED";
          root.fills = bound("color/bg/canvas");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 18;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 19, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          const row = autoFrame(root, "HORIZONTAL", "Phones", 28, 0, 0);
          for (const ph of sc.phones) {
            const bezel = autoFrame(row, "VERTICAL", ph.title, 0, 10, 10);
            bezel.resize(392, 836);
            bezel.layoutSizingHorizontal = "FIXED";
            bezel.layoutSizingVertical = "FIXED";
            bezel.fills = solid("#141923");
            bezel.cornerRadius = 46;
            bezel.effects = cardShadow;

            const pFrame = autoFrame(bezel, "VERTICAL", "Screen", 10, 16, 14);
            pFrame.layoutSizingHorizontal = "FILL";
            pFrame.layoutSizingVertical = "FILL";
            pFrame.fills = bound("color/bg/canvas");
            pFrame.cornerRadius = 36;

            const ios = autoFrame(pFrame, "HORIZONTAL", "iOSStatusBar", 8, 4, 2);
            ios.layoutSizingHorizontal = "FILL";
            ios.primaryAxisAlignItems = "SPACE_BETWEEN";
            addText(ios, "Time", "9:41", 12, "color/text/ink", true);
            const island = autoFrame(ios, "HORIZONTAL", "DynamicIsland", 0, 0, 0);
            island.resize(88, 20); island.layoutSizingHorizontal = "FIXED"; island.layoutSizingVertical = "FIXED";
            island.fills = solid("#0B0F17"); island.cornerRadius = 99;
            addText(ios, "Battery", "5G · 100%", 11, "color/text/ink", true);

            const sh = autoFrame(pFrame, "HORIZONTAL", "StepBar", 8, 0, 0);
            sh.layoutSizingHorizontal = "FILL";
            sh.primaryAxisAlignItems = "SPACE_BETWEEN";
            addText(sh, "Step", ph.step, 11, "color/text/muted", true);
            mkBadge(sh, ph.tone, ph.badge);
            addWrap(pFrame, "Title", ph.title, 14, "color/text/ink", true, 340);
            for (const b of ph.blocks) {
              const bc = mkCard(pFrame, b.title, 340, toneMap[b.tone][0], b.tone === "neutral" ? "color/border/subtle" : toneMap[b.tone][1]);
              addWrap(bc, "BT", b.title, 13, "color/text/ink", true, 310);
              addWrap(bc, "BB", b.body, 12, "color/text/secondary", false, 310);
            }
            for (const [bi, bt] of (ph.footerBtns || []).entries()) {
              const bInst = mkBtn(pFrame, bi === 0 ? "disabled" : "secondary", bt);
              bInst.layoutSizingHorizontal = "FILL";
            }
          }
          continue;
        }

        if (sc.matrix) {
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 12, 26, 26);
          root.x = xPos; root.y = yPos;
          root.resize(1440, 620);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "HUG";
          root.fills = bound("color/bg/canvas");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 18;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 20, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          for (const r of sc.rows) {
            const row = autoFrame(root, "HORIZONTAL", r.level, 14, 16, 13);
            row.layoutSizingHorizontal = "FILL";
            row.fills = bound("color/bg/paper");
            row.strokes = bound("color/border/subtle");
            row.strokeWeight = 1;
            row.cornerRadius = 12;
            row.effects = cardShadow;
            mkBadge(row, r.tone, r.level);
            mkBadge(row, "blue", r.al);
            addWrap(row, "Trigger", r.trigger, 13, "color/text/ink", true, 360);
            addWrap(row, "UI", r.ui, 13, "color/text/secondary", false, 640);
          }
          continue;
        }

        const root = autoFrame(null, "HORIZONTAL", prefix + sc.name, 0, 0, 0);
        root.x = xPos; root.y = yPos;
        root.resize(1440, 940);
        root.layoutSizingHorizontal = "FIXED";
        root.layoutSizingVertical = "FIXED";
        root.fills = bound("color/bg/canvas");
        root.strokes = bound("color/border/subtle");
        root.strokeWeight = 1;
        root.cornerRadius = 18;
        targetPage.appendChild(root);
        frameMap.set(sc.id, root);

        const rail = autoFrame(root, "VERTICAL", "LeftRail", 12, 14, 20);
        rail.resize(238, 940);
        rail.layoutSizingHorizontal = "FIXED";
        rail.layoutSizingVertical = "FILL";
        rail.fills = bound("color/bg/rail");
        rail.strokes = bound("color/border/subtle");
        rail.strokeWeight = 1;

        const brand = autoFrame(rail, "HORIZONTAL", "Brand", 10, 4, 2);
        const svg = figma.createNodeFromSvg('<svg width="34" height="34" viewBox="0 0 34 34" fill="none" xmlns="http://www.w3.org/2000/svg"><rect width="34" height="34" rx="10" fill="#2563EB"/><path d="M17 7L25 11.5V22.5L17 27L9 22.5V11.5L17 7Z" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/></svg>');
        svg.resize(34, 34);
        brand.appendChild(svg);
        const bCol = autoFrame(brand, "VERTICAL", "BrandCol", 2, 0, 0);
        addText(bCol, "BrandName", SPEC.brand, 16, "color/text/ink", true);
        addText(bCol, "BrandSub", "AI Workspace · v2.1", 11, "color/text/muted", false);

        const newBtn = mkBtn(rail, "primary", "+ 新建任务");
        newBtn.layoutSizingHorizontal = "FILL";
        if (sc.id !== "fig4_entry") pendingReactions.push([newBtn, "fig4_entry"]);

        addText(rail, "NavHeading", "工作区", 11, "color/text/muted", true);
        const navTargets = ["fig4_entry", "fig10_minutes", "fig14_entry"];
        SPEC.workspaces.forEach((ws, wi) => {
          const ni = autoFrame(rail, "HORIZONTAL", ws, 8, 11, 10);
          ni.resize(210, 40);
          ni.layoutSizingHorizontal = "FIXED";
          ni.cornerRadius = 10;
          ni.fills = bound(wi === sc.activeWorkspace ? "color/brand/blue-soft" : "color/bg/rail");
          addText(ni, "Label", ws, 13, wi === sc.activeWorkspace ? "color/brand/blue" : "color/text/secondary", wi === sc.activeWorkspace);
          if (sc.id !== navTargets[wi]) pendingReactions.push([ni, navTargets[wi]]);
        });

        const modeCard = mkCard(rail, "DemoModeSwitch", 210, "color/bg/paper", "color/border/subtle");
        addText(modeCard, "ModeTitle", "演示模式 · 关闭", 12, "color/text/ink", true);
        addText(modeCard, "ModeSub", "调用真实模型 (DeepSeek-V4.1-Flash)", 10, "color/text/muted", false);

        const mat = mkCard(rail, "MaterialsBox", 210, "color/bg/paper", "color/border/subtle");
        addText(mat, "MatTitle", "共享资料库 · " + SPEC.materials.total + " 份只读", 12, "color/text/ink", true);
        for (const fLine of SPEC.materials.folders) addWrap(mat, "FileItem", fLine.replace(/^▾\s*/, ""), 11, "color/text/secondary", false, 180);

        const sbCard = mkCard(rail, "SandboxStatus", 210, "color/bg/paper", "color/border/subtle");
        addText(sbCard, "SBText", "● DeepSeek-V4.1-Flash · 只读沙箱", 11, "color/semantic/green", true);

        if (sc.tasks) {
          const mid = autoFrame(root, "VERTICAL", "TaskListColumn", 10, 14, 20);
          mid.resize(264, 940);
          mid.layoutSizingHorizontal = "FIXED";
          mid.layoutSizingVertical = "FILL";
          mid.fills = bound("color/bg/paper");
          mid.strokes = bound("color/border/subtle");
          mid.strokeWeight = 1;
          addText(mid, "ColTitle", "任务列表", 15, "color/text/ink", true);
          sc.tasks.forEach((tk, ti) => {
            const isSel = ti === sc.selectedTask;
            const tc = mkCard(mid, tk.title, 236, isSel ? "color/brand/blue-soft" : "color/bg/paper", isSel ? "color/brand/blue" : "color/border/subtle");
            addWrap(tc, "Title", tk.title, 13, "color/text/ink", true, 206);
            mkBadge(tc, tk.tone, tk.badge);
            if (ti === 1 && sc.id !== "fig5_stop") pendingReactions.push([tc, "fig5_stop"]);
          });
        }

        const mainW = sc.tasks ? 938 : 1202;
        const innerW = mainW - 56;
        const main = autoFrame(root, "VERTICAL", "MainWorkspace", 0, 0, 0);
        main.resize(mainW, 940);
        main.layoutSizingHorizontal = "FILL";
        main.layoutSizingVertical = "FILL";
        main.fills = bound("color/bg/canvas");

        const topbar = autoFrame(main, "HORIZONTAL", "Topbar", 12, 28, 13);
        topbar.layoutSizingHorizontal = "FILL";
        topbar.primaryAxisAlignItems = "SPACE_BETWEEN";
        topbar.fills = bound("color/bg/paper");
        topbar.strokes = bound("color/border/subtle");
        topbar.strokeWeight = 1;
        addText(topbar, "Breadcrumb", sc.breadcrumb, 13, "color/text/secondary", true);
        mkBadge(topbar, sc.statusTone, sc.statusText);

        const body = autoFrame(main, "VERTICAL", "MainBody", 14, 28, 20);
        body.layoutSizingHorizontal = "FILL";
        body.layoutSizingVertical = "FILL";

        if (sc.demo2Tabs) {
          const tabRow = autoFrame(body, "HORIZONTAL", "Demo2Tabs", 8, 0, 0);
          for (const t of sc.demo2Tabs) {
            const active = t.endsWith("*");
            const lbl = t.replace(/\*$/, "");
            const btn = mkBtn(tabRow, active ? "subtle" : "secondary", lbl);
            pendingReactions.push([btn, lbl.includes("实战") ? "fig12_tasks" : "fig10_minutes"]);
          }
        }

        addWrap(body, "H1", sc.heading, 22, "color/text/ink", true, innerW);
        if (sc.subtitle) addWrap(body, "Sub", sc.subtitle, 13, "color/text/secondary", false, innerW);

        if (sc.riskSpectrum) {
          const specBar = autoFrame(body, "HORIZONTAL", "RiskSpectrumBar", 6, 6, 6);
          specBar.resize(innerW, 44); specBar.layoutSizingHorizontal = "FIXED";
          specBar.fills = bound("color/bg/paper"); specBar.strokes = bound("color/border/subtle"); specBar.strokeWeight = 1; specBar.cornerRadius = 12;
          const sw = Math.floor((innerW - 42) / 6);
          for (const lv of ["L0 · 静默", "L1 · 自动", "L2 · 草稿", "L3 · 普通确认", "L4 · 强确认", "L5 · 受限拒绝"]) {
            const isAct = lv.startsWith(sc.riskSpectrum);
            const seg = autoFrame(specBar, "HORIZONTAL", lv, 0, 8, 7);
            seg.resize(sw, 32); seg.layoutSizingHorizontal = "FIXED"; seg.cornerRadius = 8;
            seg.fills = isAct ? bound(sc.riskSpectrum === "L4" ? "color/semantic/amber" : "color/brand/blue") : bound("color/bg/canvas");
            addText(seg, "Lbl", lv, 11, isAct ? "color/white" : "color/text/muted", true);
          }
        }

        if (sc.taskCards) {
          const row1 = autoFrame(body, "HORIZONTAL", "OfficeValTasksRow1", 10, 0, 0);
          const row2 = autoFrame(body, "HORIZONTAL", "OfficeValTasksRow2", 10, 0, 0);
          const cardW = Math.floor((innerW - 30) / 4);
          sc.taskCards.forEach((tc, idx) => {
            const targetRow = idx < 4 ? row1 : row2;
            const c = mkCard(targetRow, tc.title, cardW, tc.selected ? "color/brand/blue-soft" : "color/bg/paper", tc.selected ? "color/brand/blue" : "color/border/subtle");
            addText(c, "Meta", tc.type + " · " + tc.hours, 11, "color/brand/blue", true);
            addWrap(c, "Title", tc.title, 13, "color/text/ink", true, cardW - 28);
            addWrap(c, "Desc", tc.desc, 11, "color/text/secondary", false, cardW - 28);
            if (tc.to) pendingReactions.push([c, tc.to]);
          });
        }

        if (sc.cmavTopology) {
          const cm = sc.cmavTopology;
          const isEsc = cm.mode === "escalate";
          const cbox = mkCard(body, "CmavTopologyPanel", innerW, "color/bg/paper", "color/border/subtle");
          const chead = autoFrame(cbox, "HORIZONTAL", "CmavHead", 8, 0, 0);
          mkBadge(chead, cm.statusTone, cm.statusPill);
          mkBadge(chead, "green", cm.stageBadge);
          mkBadge(chead, "violet", "Full-100: 0-Param 42.41 @ 0.66× Token · C-MAV 42.83");
          const trow = autoFrame(cbox, "HORIZONTAL", "CmavTopRow", 10, 0, 0);
          const nw = Math.floor((innerW - 50) / 3);
          cm.topRow.forEach((nd, ni) => {
            const nc = mkCard(trow, nd.title, nw, ni === 2 ? "color/semantic/amber-soft" : "color/bg/paper", ni === 2 ? "color/semantic/amber" : "color/border/subtle");
            const nh = autoFrame(nc, "HORIZONTAL", "NHead", 6, 0, 0);
            mkBadge(nh, ni === 2 ? "amber" : ni === 1 ? "blue" : "violet", nd.tag);
            mkBadge(nh, ni === 2 && isEsc ? "amber" : "green", nd.status);
            addWrap(nc, "NTitle", nd.title, 13, "color/text/ink", true, nw - 28);
            addWrap(nc, "NDesc", nd.desc, 11, "color/text/secondary", false, nw - 28);
          });
          const pa = mkCard(cbox, "PathAFastPath", innerW - 30, isEsc ? "color/bg/canvas" : "color/semantic/green-soft", isEsc ? "color/border/subtle" : "color/semantic/green", false);
          addWrap(pa, "PATitle", cm.pathATitle + "  [" + cm.pathAStatus + "]", 13, isEsc ? "color/text/muted" : "color/semantic/green", true, innerW - 60);
          addWrap(pa, "PADesc", cm.pathADesc, 12, "color/text/secondary", false, innerW - 60);

          const pb = mkCard(cbox, "PathBMultiAgentArena", innerW - 30, isEsc ? "color/brand/blue-soft" : "color/bg/canvas", isEsc ? "color/brand/indigo" : "color/border/subtle", false);
          addWrap(pb, "PBTitle", cm.pathBTitle + "  [" + cm.pathBStatus + "]", 13, isEsc ? "color/brand/indigo" : "color/text/muted", true, innerW - 60);
          const pbRow = autoFrame(pb, "HORIZONTAL", "Parallel3Agents", 12, 0, 0);
          const bw = Math.floor((innerW - 84) / 3);
          const colA = autoFrame(pbRow, "VERTICAL", "ParallelWorkers", 8, 0, 0);
          const wA = mkCard(colA, "Agent1_YA", bw, isEsc ? "color/brand/blue-soft" : "color/bg/paper", isEsc ? "color/brand/blue" : "color/border/subtle", false);
          addWrap(wA, "WA", "Agent 1 候补稿 · Y_A（保真方案）", 12, isEsc ? "color/brand/blue" : "color/text/ink", true, bw - 28);
          const wB = mkCard(colA, "Agent2_YB", bw, isEsc ? "color/semantic/violet-soft" : "color/bg/paper", isEsc ? "color/semantic/violet" : "color/border/subtle", false);
          addWrap(wB, "WB", "Agent 2 完整优先 · Worker B（独立重解 Y_B）", 12, isEsc ? "color/semantic/violet" : "color/text/ink", true, bw - 28);

          const colD = mkCard(pbRow, "SemanticDiff", bw, "color/bg/paper", isEsc ? "color/semantic/cyan" : "color/border/subtle", false);
          addWrap(colD, "DT", "Zero-LLM 取证 · Deep OOXML 差异引擎", 12, isEsc ? "color/semantic/cyan" : "color/text/ink", true, bw - 28);
          addWrap(colD, "DD", "+2 页修复 · 公式保真 100%", 11, "color/text/secondary", false, bw - 28);

          const colJ = mkCard(pbRow, "VisualJudge", bw, isEsc ? "color/semantic/amber-soft" : "color/bg/paper", isEsc ? "color/semantic/amber" : "color/border/subtle", false);
          addWrap(colJ, "JT", "Agent 3 · Diff-Guided 视觉仲裁 → Y*", 12, isEsc ? "color/semantic/amber-dark" : "color/text/ink", true, bw - 28);
          addWrap(colJ, "JD", isEsc ? "★ 采纳 Candidate B · 单调保障" : "已跳过（节省算力）", 11, isEsc ? "color/semantic/amber-dark" : "color/text/secondary", true, bw - 28);

          const insp = mkCard(cbox, "ModuleInspector", innerW - 30, "color/bg/canvas", "color/border/subtle", false);
          addWrap(insp, "IT", cm.inspectorTitle, 12, "color/text/ink", true, innerW - 60);
          addWrap(insp, "IB", cm.inspectorLeft + "\n" + cm.inspectorRight.join("\n"), 11, "color/text/secondary", false, innerW - 60);
        }

        if (sc.prompt) {
          const pb = mkCard(body, "PromptComposer", innerW, "color/bg/paper", "color/brand/blue");
          addWrap(pb, "PromptText", sc.prompt, 14, "color/text/ink", false, innerW - 30);
          if (sc.attachments) {
            const ar = autoFrame(pb, "HORIZONTAL", "Attachments", 8, 0, 0);
            for (const a of sc.attachments) mkBadge(ar, a.tone, "📎 " + a.name);
          }
        }
        if (sc.presets) {
          const pr = autoFrame(body, "HORIZONTAL", "PresetGrid", 14, 0, 0);
          const pw = Math.floor((innerW - 28) / 3);
          for (const p of sc.presets) {
            const pc = mkCard(pr, p.title, pw, "color/bg/paper", "color/border/subtle");
            mkBadge(pc, p.tone, p.tag);
            addWrap(pc, "Name", p.title, 14, "color/text/ink", true, pw - 30);
            addWrap(pc, "Desc", p.desc, 12, "color/text/secondary", false, pw - 30);
          }
        }
        if (sc.trustPillars) {
          const tp = autoFrame(body, "HORIZONTAL", "TrustPillars", 16, 16, 11);
          tp.resize(innerW, 42); tp.layoutSizingHorizontal = "FIXED";
          tp.fills = bound("color/bg/paper"); tp.strokes = bound("color/border/subtle"); tp.strokeWeight = 1; tp.cornerRadius = 12;
          for (const item of sc.trustPillars) addText(tp, "Pillar", "● " + item, 12, "color/text/secondary", true);
        }
        if (sc.stages) {
          const sr = autoFrame(body, "HORIZONTAL", "StageRow", 12, 0, 0);
          for (const st of sc.stages) {
            const stInst = mkStage(sr, st);
            if (st.to) pendingReactions.push([stInst, st.to]);
          }
        }
        if (sc.lanes) {
          for (const ln of sc.lanes) {
            const lc = mkCard(body, ln.title, innerW, "color/bg/paper", toneMap[ln.tone][1]);
            const lh = autoFrame(lc, "HORIZONTAL", "Head", 10, 0, 0);
            addText(lh, "Title", ln.title, 15, "color/text/ink", true);
            mkBadge(lh, ln.tone, ln.badge);
            addWrap(lc, "Summary", ln.summary, 13, toneMap[ln.tone][1], false, innerW - 30);
            if (!sc.folded) {
              const sr = autoFrame(lc, "HORIZONTAL", "Steps", 12, 0, 0);
              for (const st of ln.steps) mkStage(sr, st);
            }
            pendingReactions.push([mkBtn(lc, "secondary", ln.cta), ln.to]);
          }
        }
        if (sc.columns) {
          const colRow = autoFrame(body, "HORIZONTAL", "Columns", 14, 0, 0);
          const colW = Math.floor((innerW - (sc.columns.length - 1) * 14) / sc.columns.length);
          for (const col of sc.columns) {
            const cc = mkCard(colRow, col.title, colW, toneMap[col.tone][0], col.tone === "neutral" ? "color/border/subtle" : toneMap[col.tone][1]);
            addWrap(cc, "T", col.title, 13, "color/text/ink", true, colW - 30);
            addWrap(cc, "B", col.body, 12, "color/text/secondary", false, colW - 30);
          }
        }
        if (sc.cases) {
          const casesRow1 = autoFrame(body, "HORIZONTAL", "CasesGridRow1", 12, 0, 0);
          const casesRow2 = autoFrame(body, "HORIZONTAL", "CasesGridRow2", 12, 0, 0);
          const caseW = Math.floor((innerW - 24) / 3);
          sc.cases.forEach((cs, idx) => {
            const targetRow = idx < 3 ? casesRow1 : casesRow2;
            const cc = mkCard(targetRow, cs.title, caseW, cs.to ? "color/semantic/amber-soft" : "color/bg/paper", cs.to ? "color/semantic/amber" : "color/border/subtle", false);
            mkBadge(cc, cs.tone, cs.badge);
            addWrap(cc, "Title", cs.title, 13, "color/text/ink", true, caseW - 30);
            addWrap(cc, "Why", cs.why, 12, "color/text/secondary", false, caseW - 30);
            if (cs.to) pendingReactions.push([cc, cs.to]);
          });
        }
        if (sc.factors) {
          const ft = mkCard(body, "FiveFactorTable", innerW, "color/bg/paper", "color/border/subtle");
          for (const f of sc.factors) {
            const fr = autoFrame(ft, "HORIZONTAL", f.factor, 10, 14, 9);
            fr.resize(innerW - 30, 38);
            fr.layoutSizingHorizontal = "FIXED";
            fr.fills = bound(f.driver ? "color/semantic/amber-soft" : "color/bg/canvas");
            fr.cornerRadius = 9;
            addWrap(fr, "Factor", f.factor, 13, "color/text/ink", true, 96);
            addWrap(fr, "Val", f.val, 13, f.driver ? "color/semantic/amber-dark" : "color/text/ink", f.driver, 240);
            addWrap(fr, "Basis", f.basis, 12, "color/text/secondary", false, innerW - 500);
            mkBadge(fr, f.driver ? "amber" : "neutral", "下限 " + f.floor);
          }
        }
        if (sc.formula) {
          const fb = mkCard(body, "FormulaBar", innerW, "color/brand/blue-soft", "color/brand/blue", false);
          addWrap(fb, "Formula", "⚡ " + sc.formula, 13, "color/brand/indigo", true, innerW - 30);
        }
        if (sc.checks) {
          const ckc = mkCard(body, "StrongChecksCard", innerW, "color/bg/paper", "color/semantic/amber");
          addText(ckc, "ChkHead", "L4 逐项强确认（0 / " + sc.checks.length + " 已核对）", 13, "color/text/ink", true);
          for (const ck of sc.checks) addWrap(ckc, "Check", ck, 13, "color/text/ink", false, innerW - 30);
        }
        for (const cd of sc.cards || []) {
          const card = mkCard(body, cd.title, innerW, toneMap[cd.tone][0], cd.tone === "neutral" ? "color/border/subtle" : toneMap[cd.tone][1]);
          mkBadge(card, cd.tone, cd.badge);
          addWrap(card, "Title", cd.title, 14, "color/text/ink", true, innerW - 30);
          addWrap(card, "Body", cd.body, 13, "color/text/secondary", false, innerW - 30);
        }
        if (sc.evidence) {
          const er = autoFrame(body, "HORIZONTAL", "EvidencePair", 16, 0, 0);
          const ew = Math.floor((innerW - 16) / 2);
          for (const ev of sc.evidence) {
            const ec = mkCard(er, ev.source, ew, "color/bg/paper", "color/border/subtle");
            const eh = autoFrame(ec, "HORIZONTAL", "Head", 8, 0, 0);
            addText(eh, "Src", ev.source, 13, "color/text/ink", true);
            mkBadge(eh, "blue", ev.locator);
            const qb = mkCard(ec, "Quote", ew - 30, "color/brand/blue-soft", null, false);
            addWrap(qb, "Excerpt", ev.excerpt, 13, "color/text/ink", false, ew - 60);
          }
        }
        if (sc.links) {
          const actRow = autoFrame(body, "HORIZONTAL", "Actions", 12, 0, 0);
          for (const l of sc.links) pendingReactions.push([mkBtn(actRow, l.variant, l.label), l.to]);
        }

        const foot = autoFrame(main, "HORIZONTAL", "DeliveryFooter", 8, 28, 10);
        foot.layoutSizingHorizontal = "FILL";
        foot.fills = bound("color/bg/paper");
        foot.strokes = bound("color/border/subtle");
        foot.strokeWeight = 1;
        addText(foot, "FootNote", "只读沙箱边界：所有外部写操作需人确认 · 模型锁定 deepseek-v4.1-flash · Office Agent v2.1", 12, "color/text/muted", false);
      }

      if (canMultiPage) {
        try {
          const starts = pSpec.flowStarts || [pSpec.flowStart];
          targetPage.flowStartingPoints = starts.map(st => ({ nodeId: frameMap.get(st).id, name: frameMap.get(st).name }));
        } catch {}
      }
    }

    for (const [btn, destId] of pendingReactions) {
      const dest = frameMap.get(destId);
      if (!dest) continue;
      const srcPage = getOwnerPage(btn);
      const destPage = getOwnerPage(dest);
      if (srcPage && destPage && srcPage === destPage) {
        try {
          if (canMultiPage && figma.currentPage !== srcPage) await figma.setCurrentPageAsync(srcPage);
          await btn.setReactionsAsync([{ trigger: { type: "ON_CLICK" }, actions: [{ type: "NODE", destinationId: dest.id, navigation: "NAVIGATE", transition: null }] }]);
        } catch {}
      }
    }
    if (!canMultiPage) {
      try {
        page1.flowStartingPoints = SPEC.pages.map(p => ({ nodeId: frameMap.get(p.flowStart).id, name: p.flowName }));
      } catch {}
    }
    if (canMultiPage && figma.currentPage !== pagesCreated[0]) {
      await figma.setCurrentPageAsync(pagesCreated[0]);
    }
    try {
      if (figma.viewport && figma.viewport.scrollAndZoomIntoView && pagesCreated[0].children.length) {
        figma.viewport.scrollAndZoomIntoView(pagesCreated[0].children);
      }
    } catch {}
    figma.closePlugin("已生成 v4.0 旗舰高保真三场景原型：" + frameMap.size + " 个画板，可在右上角 Present 直接播放。");
  } catch (err) {
    for (const n of created.reverse()) if (!n.removed) n.remove();
    figma.closePlugin("生成中止（已回滚）：" + String(err));
  }
})();
