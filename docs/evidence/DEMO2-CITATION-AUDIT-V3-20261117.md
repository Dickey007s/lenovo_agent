# Demo2 Citation Audit V3 Evidence

> 2026-11-19 更正：下文覆盖均值与 strong/medium 是词面启发式，不是证据精度或语义质量。unresolved 不表示事实无来源。本轮73条弱项的助手来源复核及方法限制见 `DEMO2-CITATION-ASSISTANT-REVIEW-20261119.md`；保留旧数字作历史诊断，不据此声称精度提升。

日期：2026-11-17  
状态：Limited Verified（服务端 context-window 引用定位的逐条审计）

## 1. 审计对象

为修正上一轮只引用字段名或单 token 的弱锚点，引用定位器改为优先选择事实中的高信息量 token，并返回其附近的有限来源窗口。随后按同一 Manifest 重跑 5 次并保存逐条 citation record。

输入：`outputs/research/demo2-manifest-paired-baseline-20261117-v3.json`  
审计结果：`outputs/research/demo2-citation-audit-20261117-v3.json`

## 2. 规则

- `exact_fact`：事实本身是来源中的连续片段；
- `context_window`：引用是来源中的连续窗口，覆盖高信息量 token；
- `unresolved`：没有可定位的事实 token；
- `evidence_fact_coverage`：引用窗口内可支持的事实数 / 该 item 事实总数；
- `anchor_strength`：根据引用模式、窗口长度和事实覆盖评为 strong、medium、weak 或 unresolved。

引用在来源中的定位成功，不等于事实语义正确。金额、日期、依赖关系仍需人工核对。

## 3. 结果

| 指标 | 结果 |
| --- | ---: |
| Provider 路由尝试 | 75 |
| Provider 路由完成 | 75 |
| Citation records | 259 |
| `exact_fact` | 44 |
| `context_window` | 208 |
| `unresolved` | 7 |
| context window 来源定位率 | 100% |
| context window 事实覆盖均值 | 0.6696 |
| strong/medium 比例 | 79.33% |
| weak anchor | 66 |
| unresolved 且有事实支持 | 0 |

相比旧定位器，引用从字段名/单 token 提升为有限来源窗口；但平均窗口只覆盖约 66.96% 的事实，仍不能直接视为充分证据。

## 4. 结论

这轮解决了引用过短、无法解释事实的问题的一部分，但没有完成业务证据校准。`branch_summary` 仍是主要风险族，后续需要对字段和值的联合覆盖增加人工标注样本。

## 5. 下一步

- 对 strong/medium 记录抽样做人工精度核对；
- 对 66 条 weak anchor 和 7 条 unresolved 建立失败分类；
- 将人工证据精度加入 paired baseline；
- 在证据精度过门前，不更新委派阈值。

