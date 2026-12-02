# Demo2 Citation Audit Evidence

> 历史审计记录。后续改用 context-window 定位器，当前结果以 `DEMO2-CITATION-AUDIT-V3-20261117.md` 为准。

日期：2026-11-17  
状态：Limited Verified（仅审计服务端生成的引用定位，不证明业务正确性）

## 1. 审计对象

用户要求核对上一轮记录中的 220 条 `token_window` 和 5 条 `unresolved`。为保留逐条记录，先按当前紧凑事实协议重跑了同一份 Manifest。最新结果生成 229 条 `token_window` 和 7 条 `unresolved`，本 Evidence 审计这份最新 canonical 结果；旧一轮没有保存逐条 citation record，不能事后伪造回填。

输入：`outputs/research/demo2-manifest-paired-baseline-20261117-v2.json`  
审计结果：`outputs/research/demo2-citation-audit-20261117.json`

## 2. 审计规则

每条引用逐条检查：

- `quote_in_source`：引用是否是冻结资料中的真实子串；
- `facts_exact_or_normalized`：事实是否能在资料中 exact 或归一化定位；
- `facts_supported`：事实是否至少命中一个来源 token；
- `fact_coverage`：事实支持数 / 事实总数；
- `anchor_strength`：`strong`、`medium`、`weak` 或 `unresolved`。

`token_window` 只证明定位器找到了一个 token，不等于引用覆盖整条事实。业务正确性、数值关系和语义蕴含仍需人工核对。

## 3. 总体结果

| 指标 | 结果 |
| --- | ---: |
| 审计记录 | 293 |
| `exact_fact` | 57 |
| `token_window` | 229 |
| `unresolved` | 7 |
| `token_window` 在来源中可定位 | 100% |
| `token_window` fact coverage 均值 | 0.9035 |
| `token_window` 达到 strong/medium | 43.67% |
| weak anchor | 130 |
| unresolved 且有事实支持 | 0 |

逐条清单已经写入 JSON，包含任务族、重复编号、路线、item、source_ref、事实、引用、定位模式和每条事实的支持明细。

## 4. 主要发现

1. 定位层没有丢失：229 条 `token_window` 都能在来源中找到。
2. 证据强度不足：130 条为 weak anchor，主要是只引用“姓名”“科目名称”“4”等短 token。
3. `branch_summary` 风险最高：包含 7 条 unresolved，且大量 token window 只覆盖一部分事实。
4. 事实支持率不能替代引用精度：一个字段名命中，并不证明同一 item 的金额、日期或状态都被引用支持。

## 5. 对量化方法的影响

当前 paired baseline 的质量分数不能直接作为业务质量分数。下一版评分必须加入：

```text
evidence_precision = strong_or_medium_anchors / adopted_items
fact_coverage = supported_facts / total_facts
unresolved_rate = unresolved_items / adopted_items
```

在 `evidence_precision` 达到校准门槛前，三路线的质量差值只能称为结构化输出差值，不能称为委派收益差值。

## 6. 下一步

- 优先修正 `branch_summary` 的引用组织；
- 让服务端引用尽量覆盖“字段 + 值”，避免只返回字段名或单字符；
- 对金额、日期、状态和依赖关系增加人工核对样本；
- 将证据精度加入 paired baseline，再决定是否进入净收益判断。

