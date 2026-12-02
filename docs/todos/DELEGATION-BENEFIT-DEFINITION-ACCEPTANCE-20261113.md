# 委派收益定义 Todo 与验收台账

日期：2026-11-13  
目标：为 Demo2 建立可量化、可回放、可验收的“何时委派子 Agent”定义。  
当前阶段：研究与验收设计，不改变现有运行时阈值。

## 使用规则

- 每条 Todo 都有唯一 ID、交付物和验收证据；没有证据不得标记完成。
- `Draft` 表示尚未完成；`Ready for review` 表示实现/材料齐全但待复核；`Limited Verified` 只表示列出的边界通过，不代表通用能力；`Accepted` 需要会议确认。
- 研究假设、源码事实、自动化结果、真实 Provider 结果、用户研究结果分开记录。
- 任何阈值变更必须先有同场对照和回归证据；不能先改阈值再反向解释收益。

## P0：定义和证据底座

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-001 | 冻结委派收益术语 | 术语表：委派、单主控、固定流程、受限协作、收益、成本、预测、观察结果 | 术语不混用；明确 Adaptive Swarm 是受限只读编排，不是分布式 Worker | 研究报告第 1、2、3 节；会议评审记录 | Ready for review |
| DB-002 | 建立来源分级 | 外部来源清单 + 仓库源码/Decision/Scenario/Evidence 对照表 | 每个关键结论标注来源类型和不能推出的结论；不把框架文档当收益实验 | 研究报告 S01-S12 | Ready for review |
| DB-003 | 定义三类收益 | `parallel_depth`、`context_isolation`、`review_separation` 的资格条件、反例和指标 | 每类收益都有结构前提、成本项、正例、负例；“分支数多”不能单独通过 | 研究报告第 2 节；反例用例 | Draft |
| DB-004 | 定义净收益模型 | `NetBenefit = value - coordination/resource/cognitive/failure cost` 的字段说明 | 每个项都能从运行记录或人工评审得到；不以单一总分隐藏退化 | 研究报告第 2 节；指标字典 | Draft |
| DB-005 | 找回“6 个维度”来源 | 会议引用来源核对单 | 找到原始文档/录音/发言上下文；不得自行补写为事实 | [七月 PPT 顺序第 20 张与讲稿 P18 对读](../evidence/DEMO2-SIX-DIMENSIONS-SOURCE-20261122.md) | Limited Verified：已核实原设计；会议指代待本人确认 |
| DB-006 | 明确安全硬门 | 委派准入前置门清单 | human gate、side effect、来源越权、owner/version/idempotency 风险不能被收益分抵消 | 现有 DR-0053/DR-0055 + 新负向测试 | Ready for review |

## P0：系统可观测性

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-007 | 将自由文本理由拆为原因码 | `TopologyAdmission` 内部 reason code 设计 | 每次单主控/固定/Worker 决策至少有一个稳定原因码；原文仍可审计但不能作为唯一依据 | 单元测试、Snapshot、回放日志 | Draft |
| DB-008 | 区分预测与观察 | `benefit_hypotheses` 与 observed outcome 字段草案 | UI/API 不把预测写成收益事实；能显示预测理由、实际结果、未验证项 | API/UI fact mapping、契约测试 | Draft |
| DB-009 | 记录协调成本 | 调用、token、join、replan、重复读取、冲突字段 | P0/P1/P2 都能记录同一套字段；没有 provider usage 时明确 unknown | 运行 Snapshot、日志 schema、缺失字段负向测试 | Draft |
| DB-010 | 记录采用与复核结果 | Contribution returned/output_used/adopted/rejected 对照表 | 能计算错误采用、正确误拒、复核增量；不以“返回成功”代替“采用成功” | 现有 Contribution ledger + 新回放 | Ready for review |
| DB-011 | 记录用户认知成本 | 界面事件与人工评测字段 | 至少记录确认次数、可见节点数、理解题正确率、误批/误拒、总完成时长 | 可访问事件日志、用户研究表 | Draft |

## P1：同场对照实验

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-012 | 冻结三条路线 | P0 single_controller、P1 fixed_workflow、P2 bounded_delegate 的实验配置 | 同一任务、来源、Provider、预算、人工门和评分口径；配置可复现 | 实验 manifest、hash、seed | Draft |
| DB-013 | 建立任务家族 | 至少 8 类正反例任务 | 覆盖单根、独立根、同源伪并行、跨目录异质、强依赖、人工门、副作用、歧义/局部失败/来源变化 | 固定 fixture 与输入清单 | Draft |
| DB-014 | 定义质量评分 | 盲评 rubric | 包含要求覆盖、证据正确性、冲突处理、业务质量；不能只看 Artifact 存在 | rubric、评审者校准、结果表 | Draft |
| DB-015 | 定义关键路径指标 | wall-clock/critical path/join/wait 计算说明 | 只有真实关键路径缩短才计速度收益；并发动画不算证据 | telemetry、分析脚本 | Draft |
| DB-016 | 定义成本指标 | 调用/token/费用/峰值并发/协调 token | 报告绝对值和相对基线的增量；缺少 provider 计量时降级说明 | 运行记录、成本表 | Draft |
| DB-017 | 定义可靠性指标 | 失败、恢复、重复调用、旧成果保留 | 局部失败不污染已采用贡献；恢复只处理目标 Branch；父 Run 不被改写 | 负向测试、Evidence | Draft |
| DB-018 | 完成小样本试跑 | 第一轮可复现实验报告 | 先报告样本、任务族、模型、seed 和区间；不提前宣称阈值最优 | 实验报告、原始 JSON | Draft |

## P1：阈值校准与实现映射

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-019 | 校准独立分支阈值 | `independent_branch_count` 校准报告 | 不能只由“>=2”决定；给出不同任务族的收益/成本曲线和不确定区间 | 对照实验 + decision memo | Draft |
| DB-020 | 校准 Worker 波次上限 | 1-3 ready Branch 的边界说明 | 证明上限来自预算、失败半径、用户负担或实测，而非演示方便 | 实验/可靠性证据 | Draft |
| DB-021 | 校准时间门 | `remaining_time_seconds` 规则说明 | 说明 20 秒是否仅为保守 fallback；提供不同任务/Provider 的敏感性分析 | 时间敏感性实验 | Draft |
| DB-022 | 校准同源资料门 | source overlap/structure 负例集 | 能区分真正上下文隔离与同源伪并行；不因目录不同就误判独立 | 来源指纹测试 | Draft |
| DB-023 | 校准 review separation | 生成/复核独立性与采用门 | 复核收益必须超过新增调用与误拒成本；共享错误上下文不能算独立复核 | 复核对照实验 | Draft |
| DB-024 | 实现服务端映射 | `eligibility_facts`、`benefit_hypotheses`、`decision_record` 设计/实现 | 先内部或测试协议；公共 API 变更需同步 API、fact matrix、Decision、Scenario、Evidence | 代码、契约、回归 | Draft |

## P1：用户与前台验收

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-025 | 设计委派解释卡 | 单主控/固定/受限协作的业务语言文案 | 用户能知道为什么这次委派、为什么没委派、哪些事实仍待确认；不显示 CoT | 原型、可访问性检查、截图 | Draft |
| DB-026 | 验证多任务认知负荷 | 小规模用户研究方案和结果 | 测“已做什么/未做什么/下一步后果”；记录误批、误拒、阅读量和总用时 | 研究 protocol、匿名结果 | Draft |
| DB-027 | 验证恢复理解 | 局部失败、歧义、来源变更的任务 | 用户不会把 returned 当 adopted，不会把位置证据当语义正确 | 任务脚本、结果表 | Draft |
| DB-028 | 对齐流程树 | 任务缩略图/流程树与后端事实 | 节点状态、依赖方向、风险色、贡献/采用状态来自真实 Snapshot；不以图证明调用 | 浏览器回归、UI-server matrix | Draft |

## P2：汇报、论文与知识产权

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-029 | 统一对外表述 | Demo2 一页主张和禁用表述清单 | 使用“可证伪的受限委派收益定义”；不写“自动找到最优 Agent 数”或“已证明更快” | PRESENTATION_BRIEF 对照 | Draft |
| DB-030 | 形成竞品对标 | 编排模式/权限边界/成本/复核/人机控制矩阵 | 明确公开资料、源码事实、同场实测三类证据；不因对方未写某功能就宣称没有 | 对标表、来源链接 | Draft |
| DB-031 | 形成论文/专利候选 | claim -> evidence -> limitation 表 | 只有完成对照实验的部分进入强 claim；机制想法保持 proposal | claim audit、专利草案 | Draft |
| DB-032 | 会议验收 | DB-001 至 DB-031 的验收纪要 | 每条有 Accepted/返工/暂缓和责任人；未通过项保留原因，不静默关闭 | 会议纪要、签字/确认记录 | Draft |

## 本轮新增：论文图谱与综合方案

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-033 | 完成方法文献图谱 | 论文/官方资料按拓扑、上下文、权责、验证、成本五轴归类 | 至少覆盖固定 SOP、对话链、主控-Worker、DAG/map-reduce、动态路由、关键路径优化、局部可观测协作、失败分类 | `DELEGATION-BENEFIT-LITERATURE-REVIEW-20261113.md` 第 2 节 | Ready for review |
| DB-034 | 建立论文原图索引 | 每类方法记录论文原图入口、图号/图意和本项目重绘图 | 原图只作来源，不把论文图片或 benchmark 结果冒充本项目证据；每张图都有“能支持/不能支持”说明 | 研究报告图 1 至图 10、来源链接 | Ready for review |
| DB-035 | 统一比较坐标 | 方法比较矩阵 | 每种方法至少填写拓扑、上下文、验证、收益假设、成本/风险、可借用部分 | 研究报告第 3 节 | Ready for review |
| DB-036 | 形成综合方案草案 | EGNBD 六层流程、数据字段和决策门 | 方案明确事实冻结、硬门、收益候选、成本、不确定性、Evidence Gate、边际价值和用户投影 | 研究报告第 4、8 节；DR-0100 | Ready for review |
| DB-037 | 明确方案非主张 | 禁止过度外推清单 | 不把 EGNBD 写成已发表算法、已验证最优策略或当前已实现功能 | DR-0100；PRESENTATION_BRIEF 对照 | Ready for review |
| DB-038 | 将论文指标映射到本项目 | 质量/关键路径/通信/失败/用户负担指标表 | 论文指标与本项目字段逐项对应；不能测的指标明确标记为待补证 | 研究报告第 6、7 节；实验 manifest 草案 | Draft |
| DB-039 | 评审综合方案 | 研究评审记录 | 评审人逐项确认：保留、修改、暂缓；没有评审记录不能进入 Runtime 变更 | 会议纪要、review comments | Draft |

## 本轮新增：Demo2 纪要拆待办与路由选择

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-040 | 区分拆待办、执行组织和权责 | Demo2 三层概念图与术语表 | 明确“多条待办不等于多个 Agent”；不把任务拆分写成委派收益 | `DEMO2-MINUTES-TODOS-AND-AGENT-ROUTING-20261116.md` 第 0、3 节；评审记录 | Ready for review |
| DB-041 | 审计当前纪要入口 | 当前代码行为审计 | 记录模型拆分、原句校验、规则回退、单条/多条分流和 `TodoBatch` 的独立 Run 行为 | 研究报告第 1 节；源码行号；单元测试 | Ready for review |
| DB-042 | 定义待办对象合同 | `MinutesTodo` 扩展字段草案 | 每条待办保留原句、负责人/期限不编造、依赖可追溯、来源来自冻结索引、执行范围受服务端约束 | 研究报告第 5.2 节；API/UI 评审 | Draft |
| DB-043 | 定义三路由矩阵 | `single_controller` / `fixed_workflow` / `adaptive_readonly_workers` 决策表 | 依赖、来源重叠、风险、可验证性、预算和认知负担都有判断；待办数量不能单独触发多 Agent | 研究报告第 4 节；负例集 | Ready for review |
| DB-044 | 为 Demo2 增加反事实样例 | 单 Agent、固定流程、多 Agent 三类正反例 | 至少覆盖单待办、互斥来源、同源伪并行、强依赖、人工门、副作用、来源缺失、局部失败 | 研究报告第 6 节；固定 fixture | Draft |
| DB-045 | 设计执行安排预览 | 用户确认前的路线预览原型 | 用户看到“为什么单 Agent/为什么分波”而不是 Agent 数量；确认前不产生执行事实 | 原型、UI-server fact mapping、浏览器回归 | Draft |
| DB-046 | 记录预测与观察 | `eligibility_facts`、`benefit_hypotheses`、`observed_outcome` 内部字段 | 预测理由、实际关键路径、质量、采用、成本和恢复分开；不显示未经验证的收益分 | Snapshot schema、回放测试 | Draft |
| DB-047 | 完成会议纪要三路线对照 | P0/P1/P2 实验 manifest 与第一轮结果 | 同一纪要、资料、Provider、总预算下比较单主控、固定流程和受限委派 | 实验原始 JSON、分析报告 | Draft |
| DB-048 | 验证用户认知负担 | Demo2 任务理解测试 | 用户能说清待办来源、已做/未做、当前路线和下一步；记录误批、误拒、确认次数和阅读时间 | 研究 protocol、匿名结果 | Draft |
| DB-049 | 对齐设计方案 v2.0 | 更新 Demo2 流程图、原型和交付清单 | 图 9/10/11 的文案区分“拆待办”和“执行组织”；补充单 Agent 反例，不把并行耗时写成稳定 SLA | `docs/设计方案/`、交付清单、评审记录 | Draft |

## 本轮新增：量化算法与真实 Provider 试验

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-050 | 选择量化算法路线 | CBDR 算法说明 | 明确硬门、收益向量、后验模型和 constrained contextual bandit 的分阶段职责；不把总分写成已校准事实 | `DEMO2-DELEGATION-ROUTER-ALGORITHM-AND-PILOT-20261116.md` 第 3 节；DR-0102 | Ready for review |
| DB-051 | 建立 API 路由特征试验 | 7 个 Demo2 案例 × 2 次 Provider 调用 | 不保存 raw provider text；记录结构特征、模型路线、确定性路由、重复一致性和失败原因 | `scripts/experiments/demo2_delegation_router_pilot.py`；pilot JSON | Ready for review |
| DB-052 | 评估多 Agent 候选分类 | 多/非多分类分析 | precision、recall、accuracy 分开报告；模型自报路线与服务端路由分开 | `scripts/experiments/evaluate_demo2_pilot.py`；analysis JSON | Ready for review |
| DB-053 | 完成小型输出质量对照 | 3 个真实 Demo2 安全 Preview × 单/多路线 × 2 次 | 质量检查、调用数、Worker 并发阶段和汇总耗时分开记录；不把小样本写成通用收益 | `scripts/experiments/demo2_route_quality_pilot.py`；quality JSON；研究报告第 5.5 节 | Ready for review |
| DB-054 | 完成 P0/P1/P2 真实对照 | 同一任务族三路线实验 | 质量、关键路径、调用成本、失败恢复和用户理解全部有记录；没有单次 Demo 外推 | 实验 manifest、原始结果、分析报告 | Draft |
| DB-055 | 校准后验与安全 margin | Bayesian route posterior / quality floor | 只有后验下置信界通过质量和净收益门才选多 Agent；不确定时回退单 Agent/固定流程 | 离线回放、bootstrap/后验区间 | Draft |
| DB-056 | 评估算法漂移与回退 | Provider/任务族分层监控 | 模型版本、任务族或来源结构变化后能发现路由退化；保留旧策略和人工回退 | 监控报表、回放测试 | Draft |

## 本轮新增：顶会论文补充与方法对齐

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-057 | 补充正式顶会论文图谱 | MasRouter、AFlow、AgentDropout、AgentNet、CAMEL、AgentBench、MAST、Multiagent Debate、Failure Attribution 等方法卡 | 每篇核对正式 venue；区分直接委派、机制借鉴、评测/失败归因；记录能支持和不能支持的结论 | `DELEGATION-BENEFIT-LITERATURE-REVIEW-20261113.md` 第 2.11 节；`SOURCE_REGISTER.md` | Ready for review |
| DB-058 | 将顶会方法映射到 Demo2 实验 | 论文机制 -> CBDR 字段/对照路线映射表 | MasRouter 对应模式/角色路由，AFlow 对应拓扑候选，AgentDropout 对应边际贡献，Debate 对应复核分离，MAST/Failure Attribution 对应失败成本；不能直接迁移 benchmark 数字 | 论文补充节、DR-0102、P0/P1/P2 实验 manifest | Draft |
| DB-059 | 形成顶会论文阅读优先级 | 1 页阅读顺序与复现实验清单 | 先复现 MasRouter/AFlow/AgentDropout 的路由或拓扑思想，再做办公资料场景同场对照；未复现前不改生产阈值 | 研究计划、实验记录 | Draft |
| DB-060 | 完成三路线小样本对照 | 单主控、固定流程、受限多 Agent 各 3 次 | 同一资料、Provider 和质量检查下，分开报告质量、调用数、并发阶段和端到端耗时；只作为 pilot，不升级为通用收益 | `docs/evidence/DEMO2-THREE-ROUTE-PILOT-20261116.md`；`scripts/experiments/demo2_three_route_pilot.py`；`outputs/research/demo2-three-route-pilot-20261116.json`；算法报告第 5.6 节 | Ready for review |

## 本轮新增：P0/P1/P2 实验 Manifest 冻结

| ID | Todo | 交付物 | 验收条件 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DB-061 | 冻结九类任务族与统一 Manifest | 机器可读清单、任务族说明、结构校验脚本 | 九类任务有稳定 ID、来源、指令、预期路线和质量 profile；三条路线、重复次数、Provider、温度和副作用边界固定；后续实验不得临时改口径 | `scripts/experiments/demo2_three_route_manifest-20261116.json`；`docs/research/DEMO2-THREE-ROUTE-EXPERIMENT-MANIFEST-20261116.md`；`scripts/experiments/validate_demo2_three_route_manifest.py` | Ready for review |
| DB-062 | 执行 Manifest 第一轮小规模试跑 | 结构回放 + 5 个安全任务族三路线 Provider pilot + 4 个确定性准入/恢复路径 | 记录每个任务族各路线的质量检查、结构化失败、调用/耗时和准入结果；不保存 Provider 原文，不把 1 次重复写成通用收益 | `docs/evidence/DEMO2-MANIFEST-PILOT-20261116.md`；`scripts/experiments/run_demo2_manifest_pilot.py`；`outputs/research/demo2-manifest-structure-replay-20261116.json`；`outputs/research/demo2-manifest-provider-pilot-20261116.json` | Ready for review |
| DB-063 | 增加结构化输出受控修复并重跑 | 一次修复调用、修复成本记录、同 Manifest 重跑结果 | 修复复用同一输入；成功/失败和修复调用分开记录；不能把独立两轮的失败数差异写成修复收益 | `docs/evidence/DEMO2-MANIFEST-REPAIRED-PILOT-20261116.md`；`scripts/experiments/run_demo2_manifest_pilot.py --repair`；`outputs/research/demo2-manifest-provider-pilot-repaired-20261116.json` | Ready for review |
| DB-064 | 补齐严格结构化输出并完成 5 次重复 | `items`、来源引用、依赖字段的严格校验；同一 Manifest 每类 5 次 Provider 重跑 | 75 条 Provider 路由尝试全部有成功/失败事实；修复次数单独记录；结构失败不能用均值填补；不把本轮写成路线收益证明 | `docs/evidence/DEMO2-MANIFEST-STRICT-5X-PILOT-20261116.md`；`scripts/experiments/run_demo2_manifest_pilot.py`；`outputs/research/demo2-manifest-provider-pilot-strict-5x-20261116.json` | Ready for review |
| DB-065 | 优化复杂任务输出并完成 paired baseline | Provider 紧凑事实输出、服务端引用定位、单主控与两条委派路线的同任务配对 | 复杂任务结构化完成率稳定；同一任务族、同一重复编号配对；报告质量、端到端耗时、调用数和失败分母；不把首轮差值写成通用收益 | `docs/evidence/DEMO2-MANIFEST-PAIRED-BASELINE-V3-20261117.md`；`scripts/experiments/run_demo2_manifest_pilot.py`；`outputs/research/demo2-manifest-paired-baseline-20261117-v3.json` | Ready for review |
| DB-066 | 完成 Citation Audit | 逐条审计服务端生成的引用定位、事实覆盖和 unresolved 项 | 所有 citation record 有任务族、重复编号、路线、source_ref、引用模式和事实支持明细；区分定位成功与证据充分；不把 token 命中写成业务正确 | `docs/evidence/DEMO2-CITATION-AUDIT-V3-20261117.md`；`scripts/experiments/audit_demo2_citations.py`；`outputs/research/demo2-citation-audit-20261117-v3.json` | Ready for review |
| DB-067 | 建立 Citation Review Queue | 66 条 weak anchor、7 条 unresolved 的逐条人工核对清单 | 每条记录保留任务族、重复、路线、source_ref、事实、引用和推荐核对动作；初始状态为 `needs_human`；未核对前不计算 evidence_precision | `docs/evidence/DEMO2-CITATION-REVIEW-QUEUE-20261117.md`；`scripts/experiments/build_demo2_citation_review_queue.py`；`outputs/research/demo2-citation-review-queue-20261117.json` | Ready for review |

## 当前建议的里程碑

DB-031 交付增补：[论文候选与已知反例](../research/DEMO2-CLAIM-REVIEW-20261122.md)及[内部技术交底初稿](../research/DEMO2-SCOPE-BINDING-DISCLOSURE-DRAFT-20261122.md)。文稿已备，不等于完成新颖性审查、专利提交、真人验证或 DB-032 会议签收。

补充验收提案：[不靠速度的委派收益](../research/DEMO2-DELEGATION-VALUE-GATE-20261122.md)。一次交付净增益与人的核查负担分开；对同一待办分别比较主控与固定串行。现有六题不支持默认隔离委派。新材料、真人返工与业务阈值待验证，DB-031 / DB-032 不据此签收。

DB-054/055：[逐题择优的覆盖上限](../evidence/DEMO2-ROUTE-HEADROOM-20261121.md)区分了只有隔离才能答对，与只有隔离能在给定成本内交稿。样本内找不到前者；后者仅为实测成本的事后区间，不据此校准上线阈值。

DB-054：[等调用人工返工主验收](../evidence/DEMO2-EQUAL-REWORK-HANDOFF-20261121.md)具备可分发的六份表、独立主持钥和两组同题比较。材料已知，尚无真实回收。原一次作答对照继续留作另一批研究，不合并计算。

DB-054/057/058：[原论文读图与非速度验收](../research/DEMO2-WHAT-DELEGATION-BUYS-20261121.md)。以强单主控和等调用串行为两个对照，分列被救回与被改坏的份数，区分故障隔离和人的实际返工。保留原状态，未标定上线阈值。

DB-054/055：[等调用次数的质量与局部停止实验](../evidence/DEMO2-EQUAL-CALLS-20261121.md)。D 为 F 的第一稿；F/S/I 各 18 次调用。同题 I 对 F 净少两份，对 S 净少一份，无须靠秒级差异解释。新增可回放的研究判定和去一组敏感性检查，不把它当已拟合的后验或生产阈值。DB-055 继续 Draft。

DB-054 新增[三组留出材料和匿名修订表](../evidence/DEMO2-REWORK-HOLDOUT-20261121.md)。相对同样分步的串行检查，隔离分读的一次可交付净增为 0/6。已具备回收真实修订稿和配对判分的工具，未回收六位独立参与者的结果，不调整生产阈值。

DB-054 的同故障受控恢复子项已有[原始记录和验收](../evidence/DEMO2-RECOVERY-ISOLATION-20261121.md)，取代下文该子项的“待完成”。串行隔离也能节省重复输入；支持分支恢复的单主控同样保留成功项。总项维持 Draft：独立人工验收未完成，不能据此放宽委派门槛。

DB-014、054：[同稿字段复核](../evidence/DEMO2-FIELD-REVIEW-20261121.md)已完成。隔离路线比直接核对多拦 1 稿，但严格诊断均为 5/8；已绑定表格行列时有零调用取列候选。不得把拦截率当修复率，仍需人测实际返工及验证行列绑定。

DB-014、054：完成[跨材料例外对照](../evidence/DEMO2-SPLIT-EXCEPTION-20261121.md)。6 题 × 3 路线，一次可交付为 3/6、1/6、1/6；独立分读对单主控 0 胜 2 负，对串行核对 0 胜 0 负。原始记录 `outputs/research/demo2-split-exception-20261121T130037556059Z.json`。复核用 `python -m scripts.experiments.demo2_split_exception --summary <记录路径>`。6 张人工核对表位于 `outputs/research/demo2-split-blind-20261121T130037556059Z`，未发放、未回收。下一个验收点是实际返工，不是再跑相同小样本。

DB-054 后续验收见[非速度收益口径](../research/DEMO2-DELEGATION-ACCEPTANCE-NOT-LATENCY-20261121.md)。主指标为同一条已确认待办的一次可交付率配对净增量；人工实际返工和同故障局部恢复分别验收。现有小样本不支持通用质量增益，人测和受控恢复对照仍待完成。无明确时限时不以秒级差异放行委派。

2026-11-21 / DB-054：另用两套新资料、轮换顺序复测三轮（36 次路线运行）。独立条件各路线均 6/6；依赖条件 P0/P1/P2 分别 1/6、2/6、1/6。见[质量优先复盘](../research/DEMO2-DELEGATION-QUALITY-FIRST-20261121.md)。随后完成[同稿复核对照](../evidence/DEMO2-REVIEW-QUALITY-20261121.md)：八份真实模型初稿，主控自查 6/8，新上下文复核 4/8，固定规则重算 8/8。仍欠非结构化任务与人工返工实测。

2026-11-21 / DB-014、054：岗位例外、会议撤回和权限变更的六个短文条件已实测。普通复核两轮均无净增量；交叉对照中，两种上下文由普通检查切到变更回查后均由 5/6 提升至 6/6。见[语义质量对照](../evidence/DEMO2-SEMANTIC-REVIEW-20261121.md)。随后冻结提示，在三组新材料的六题上复验：每条路线均为决定 6/6、含规定引用 5/6，未复现增量。见[阶段验收](../evidence/DEMO2-HOLDOUT-AND-PAGE-ACCEPTANCE-20261121.md)。

2026-11-21 / DB-014、047、054、069：四题数值已用 SQL 交叉核对；v2 三路线首轮 12 次真实运行完成，严格校验 10/12。材料扩充、重复测量及业务质量独立评估仍开放。见 [阶段结果](../evidence/DEMO2-PER-TODO-ROUTE-20261121.md)。

2026-11-19 / DB-069：v2 离线合同可验收，4 个任务条件 × 三路线回放 12/12，门槛反事实及负例均通过。见 [v2 Evidence](../evidence/DEMO2-MANIFEST-V2-OFFLINE-20261119.md)。剩余验收：独立复核候选标签，补不同规模的任务样本，再按 P2/P1 与 P2/P0 分别测调度增量和路线净收益。不把离线结果视为 Provider 执行或运行时收益。

2026-11-19 / DB-068：73 条弱项逐条助手复核完成，独立人工验收待办。70 条旧引用不充分、3 条歧义；9 条学历限定条件需补齐；7 条 unresolved 为定位漏检。交付见 `docs/evidence/DEMO2-CITATION-ASSISTANT-REVIEW-20261119.md` 和 `outputs/research/demo2-citation-assistant-review-20261119.json`。状态：Assistant reviewed，非 Human verified；不得计算总体 evidence_precision。

1. **M0（本周）**：完成 DB-001 至 DB-011、DB-033 至 DB-045、DB-050 至 DB-053，冻结定义、文献图谱、Demo2 路由矩阵和第一轮 Provider 试验。
2. **M1（下一轮研究）**：完成 DB-012 至 DB-018，跑出第一份不带阈值结论的同场对照。
3. **M2（实现前评审）**：完成 DB-019 至 DB-024，才讨论是否调整准入阈值或公共结构。
4. **M3（产品验收）**：完成 DB-025 至 DB-028、DB-045、DB-048，证明用户能理解委派和恢复，而不是只看见更复杂的流程树。
5. **M4（对外材料）**：完成 DB-029 至 DB-032，统一演示、手册、论文和专利口径。

## 本台账的第一条验收结论

截至 2026-11-16，仓库已有委派机制和受控执行证据；九类任务族与统一实验 Manifest 已冻结并通过结构校验，路由资格试验与小型输出质量对照已完成，但还没有 P0/P1/P2 的完整同场收益证明。因此当前正确状态是：**机制 Limited Verified，Manifest 与路由资格试验 Ready for review，收益定义与通用收益实证仍为 Draft。**

