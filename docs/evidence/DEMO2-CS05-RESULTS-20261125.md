# CS-05：独立外推验证结果

## 范围
按预注册 instruction + 文件格式筛选，排除 CS-01/02 的 089/097/099。四题表示有 XLSX 源 + 数据图表需求；并非全部明确要求原生 Excel 输出。主实验固定为 100；它历史上跑过，并非全新 OfficeVal 题，本次只验证 CS 图表绑定规则是否能迁移。本报告未读 rubric/评分器，不调用 API，不测作者，不生成官方得分。

## 候选清点
四个符合‘XLSX 源 + 数据图表需求’的题：086、094、098、100。086 明确要求在原工作簿 Sheet2 完成且可编辑；100 明确要求可编辑但没有指定输出容器；094/098 输出格式及可编辑未说明。066 虽有 XLSX 输入，但目标是 PPT 折线图；084 是宏按钮/打印预览；088 是图片嵌入；093 是可编辑图形而非数据图；096 仅 JPG。均按图表意图或输入条件排除。四题图型异质；100 按预登记规则作为唯一主样本，其余不并入分母。
原 CS-01 两个未改专项 verifier 对四题均在读文件前拒绝，既有零样本覆盖为 0/4。本轮为 100 新写局部绑定检查与受控测试，属于方法迁移后的实现适配，不是原检查器直接泛化；逐题 guard 回执见 `results.json`。

## 原件映射
题 100 的原始 XLSX 在 Sheet1 使用 H3:H7 类别、I3:I7 综管科、J3:J7 服务科、K3:K7 合计、L3:L7 核验数量。结合 instruction 示例，当前审计采用 I/J 堆叠与 L 并列、K 作 I+J 校验的条件映射；题意未明确输入 Sheet/列/输出容器，故这不是唯一官方解释。哈希和逐格原始内容见 `results.json` 与 `source-inventory.json`。

## 历史交件自然覆盖率
冻结历史池有 7 个交付路径：XLSX 5、PPTX 2；六个预设根无交付。路径分母判据计数：{"correct": 0, "wrong": 5, "unknown": 0, "missing": 0, "not_auditable": 2}。XLSX 唯一字节数=1，去重判据计数={"correct": 0, "wrong": 1, "unknown": 0, "missing": 0, "not_auditable": 0}。PPTX 路径/唯一字节=2/1，原生 chart parts=2，其中缓存与嵌入工作簿一致=2、嵌入值匹配原件=2、布局符合条件示例=0、直接源格链路=0。PPTX 是 OOXML/嵌入数据部分审计，不归入 XLSX 检查器判分。

逐路径、哈希、格式、是否可审、逐图引用和原因记录于 `results.json`。机械引用有效性、是否直接引用冻结源格、题意语义映射、布局和源区保护分别记录；合法单元格引用不等于源追溯，更不等于图表达正确。

## 逐件历史交付

| 历史路线 | 格式 / SHA256 前 12 位 | 原生图数 | 机械 / 直绑源格 / 语义 / 布局 | 可审计事实 |
|---|---|---:|---|---|
| `whole-single-v3` | PPTX / `4d114ed7416a` | 1 part | not scored by XLSX checker | native chart; embedded values=3/3; cache/embed=True; direct source trace=False; example layout=False |
| `whole-delegate-v3` | PPTX / `4d114ed7416a` | 1 part | not scored by XLSX checker | native chart; embedded values=3/3; cache/embed=True; direct source trace=False; example layout=False |
| `contract` | XLSX / `866c5b17295c` | 1 | correct / wrong / wrong / wrong | source intact=True; expected series values match=3/3; matching total series=1; labels=综管科,服务科,合计,核验数量 |
| `repair_proposal` | XLSX / `866c5b17295c` | 1 | correct / wrong / wrong / wrong | source intact=True; expected series values match=3/3; matching total series=1; labels=综管科,服务科,合计,核验数量 |
| `repair_proposal_carried` | XLSX / `866c5b17295c` | 1 | correct / wrong / wrong / wrong | source intact=True; expected series values match=3/3; matching total series=1; labels=综管科,服务科,合计,核验数量 |
| `repair_proposal_grounded` | XLSX / `866c5b17295c` | 1 | correct / wrong / wrong / wrong | source intact=True; expected series values match=3/3; matching total series=1; labels=综管科,服务科,合计,核验数量 |
| `self_contract` | XLSX / `866c5b17295c` | 1 | correct / wrong / wrong / wrong | source intact=True; expected series values match=3/3; matching total series=1; labels=综管科,服务科,合计,核验数量 |

五个 XLSX 历史路径哈希相同，代表 1 个唯一文件；其源表数据未变，三个预期数值系列和类别值均与原件相符，但图表连到同一交件中的辅助副本而非原件源格，并把‘合计’作为第四个堆叠系列。故“内容与源数值相同”与“有直接来源链”分开，按预注册条件布局不通过。两份 PPTX 哈希相同，包内各有标准 chart part 与嵌入工作簿；三个系列的缓存/嵌入数值与原件相符，但全放在一个 stacked 组、无原件直接引用。本轮能证实原生图表部件及嵌入数值，不判视觉渲染或官方任务成败。

## 受控对照

| 变体 | 预期 | 实测 |
|---|---|---|
| `positive.xlsx` | 全层通过 | overall=correct; syntax=correct; data=correct; source_bound=correct; semantic=correct; layout=correct; source_intact=True |
| `swapped-legal-series.xlsx` | 引用/源格机械有效但系列语义错误 | overall=wrong; syntax=correct; data=correct; source_bound=wrong; semantic=wrong; layout=correct; source_intact=True |
| `wrong-category.xlsx` | 引用/数据有效但类别不符 | overall=wrong; syntax=correct; data=correct; source_bound=wrong; semantic=wrong; layout=correct; source_intact=True |
| `wrong-value.xlsx` | 源区变异/源区保护失败 | overall=wrong; syntax=correct; data=correct; source_bound=correct; semantic=wrong; layout=correct; source_intact=False |
| `broken-reference.xlsx` | 引用语法可解析但数据为空，机械层拒绝 | overall=wrong; syntax=correct; data=wrong; source_bound=wrong; semantic=wrong; layout=correct; source_intact=True |
| `missing-sheet-reference.xlsx` | 工作表不存在，引用语法/解析未知 | overall=unknown; syntax=unknown; data=unknown; source_bound=unknown; semantic=unknown; layout=correct; source_intact=True |

正对照仅证明本地构造的三列绑定与结构合同能被读取；它不证明视觉布局质量或整题完成。若反例仍被判 `correct`，检测器即被证伪。逐例单元格引用见 `results.json`。

## 结论边界
本轮只覆盖题 100 的固定源矩阵与既存历史文件。PPTX package chart parts 与嵌入数据可读，数值与原件相符，但没有直连原件源格且图表分组不符合示例条件；未验证 PowerPoint 实际渲染。无 chart part 也不证明全由图片构成。检测通过也不表示图表美观、读者可理解、官方 rubric 得分、任务正确或可迁移到 086/094/098。无法解析项留在分母；不可审文件没有被算作成功。

复现：`python scripts/experiments/officeval_cs05_binding.py`；定向测试：`python -m pytest -q tests/test_officeval_cs05_binding.py`。
