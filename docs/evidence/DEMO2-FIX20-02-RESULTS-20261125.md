# FIX20-02：同一 20 题、同一批候选，只换采用规则

[选择冻结回执（先于本轮评分）](../../outputs/officeval-fix20-02-20261125/policy-decisions.json) · [生成清单](../../outputs/officeval-fix20-02-20261125/manifest.json) · [生成协议](DEMO2-FIX20-02-GENERATION-PROTOCOL.md)

|路线|自身有分/20|共同有分|等权分|工时加权|价格加权|
|---|---:|---:|---:|---:|---:|
|B 冻结起点|19/20|19|11.08|6.52|6.39|
|P 有新件便采用|19/20|19|7.96|5.17|5.13|
|V 验收后采用|19/20|19|11.08|6.52|6.39|

|配对|均分差（百分点）|胜 / 平 / 负（题）|
|---|---:|---|
|P − B|-3.13|0 / 16 / 3|
|V − B|+0.00|0 / 19 / 0|
|V − P|+3.13|3 / 16 / 0|

事后诊断：假设知道官方分，逐题取已有两件的较高分，均分为 11.08。实际 V 距此值 0.00 分。这是同一批候选的选择上限，不是可部署策略，也不参与选择。

## 逐题结果

点击分数可打开对应交件的官方评分回执。未采取新件时，沿用同题同字节的 B 分。未返回候选与官方零分是两回事。

|固定题号|起点|有不同字节的新件|验收决策|B /100|P /100|V /100|V−B|
|---|---|---|---|---:|---:|---:|---:|
|001|有文件|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_001.json)|0.00|
|008|空|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_008.json)|0.00|
|010|空|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_010.json)|0.00|
|023|空|是|采用|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_023.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_023.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_023.json)|0.00|
|026|有文件|是|拒绝/弃权|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_026.json)|[23.28](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_026.json)|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_026.json)|0.00|
|028|有文件|否|保留起点|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_028.json)|0.00|
|039|空|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_039.json)|0.00|
|044|空|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_044.json)|0.00|
|047|有文件|是|拒绝/弃权|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_047.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_047.json)|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_047.json)|0.00|
|067|有文件|是|拒绝/弃权|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_067.json)|[26.32](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_067.json)|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_067.json)|0.00|
|069|有文件|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_069.json)|0.00|
|072|有文件|否|保留起点|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_072.json)|0.00|
|073|空|是|采用|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_073.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_073.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_073.json)|0.00|
|076|有文件|是|拒绝/弃权|[NA](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_076.json)|[NA](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_076.json)|[NA](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_076.json)|NA|
|084|有文件|是|拒绝/弃权|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_084.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_084.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_084.json)|0.00|
|089|有文件|是|拒绝/弃权|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_089.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_089.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_089.json)|0.00|
|091|空|是|采用|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_091.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_091.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_091.json)|0.00|
|092|空|是|采用|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_092.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_092.json)|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_092.json)|0.00|
|097|有文件|否|保留起点|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_097.json)|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_097.json)|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_097.json)|0.00|
|099|有文件|是|拒绝/弃权|[42.47](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_099.json)|[20.55](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_099.json)|[42.47](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_099.json)|0.00|

## 筛选错误

仅分析共同有分且产生不同字节的候选，不把未生成的候选当作筛选正确。

|筛选器|候选优于起点|候选同分|候选劣于起点|
|---|---:|---:|---:|
|采用|0|4|0|
|拒绝/弃权|0|3|3|

## 覆盖与新增用量

|分层|固定题 / 共同有分|P 采用新件|V 采用新件|B / P / V 共同均分|
|---|---:|---:|---:|---|
|有初稿|12 / 11|7|0|19.15/13.74/19.15|
|无初稿|8 / 8|4|4|0.00/0.00/0.00|
|.docx|7 / 7|2|1|12.36/12.36/12.36|
|.pptx|7 / 6|4|1|10.64/4.39/10.64|
|.xlsx|6 / 6|5|2|10.03/6.38/10.03|

请求尝试：20/20；HTTP 200 回执：16；工具调用返回：16；有授权文件字节：11；不同字节且状态可发布：11。同一候选池只计一次：16 份完整用量回执，缓存命中/未命中/输出 token=[0, 18288, 21957]。沿用历史每百万估价 0.15/4.5/13.5 元，已知部分 0.3787 元；缺明细 4 次，不按零费用处理。不是账单，不含历史与协作成本。

工时/价格加权只是敏感性分析，不代表真实节约。各共同题只计一次。评分异常保留在逐题表内；重复开发同一面板的结果不能证明在新任务上也会提高。该对照衡量生成与选择，不是多助手相对主控的净收益。

## W：同一候选，再加明确的内容检查

采用不同字节候选 4/20；共同 19 题均分 11.08，相对 B +0.00，相对 V +0.00。

|题号|W 采用新件|W 官方分|
|---|---|---:|
|001|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_001.json)|
|008|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_008.json)|
|010|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_010.json)|
|023|是|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_023.json)|
|026|否|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_026.json)|
|028|否|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_028.json)|
|039|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_039.json)|
|044|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_044.json)|
|047|否|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_047.json)|
|067|否|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_067.json)|
|069|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_069.json)|
|072|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_072.json)|
|073|是|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_073.json)|
|076|否|[NA](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_076.json)|
|084|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_084.json)|
|089|否|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_089.json)|
|091|是|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_091.json)|
|092|是|[0.00](../../outputs/officeval-fix20-02-20261125/candidate-grader/officeval_092.json)|
|097|否|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_097.json)|
|099|否|[42.47](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_099.json)|

## 不动原件的对照

[预先记录的对照定义](DEMO2-FIX20-02-COPY-CONTROL.md)

|空起点题号|按合同仅复制源文件|P 实际发布|P 减复制|
|---|---:|---:|---:|
|008|[34.65](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_008/grade.json)|0.00|-34.65|
|010|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_010/grade.json)|0.00|0.00|
|023|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_023/grade.json)|0.00|0.00|
|039|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_039/grade.json)|0.00|0.00|
|044|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_044/grade.json)|0.00|0.00|
|073|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_073/grade.json)|0.00|0.00|
|091|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_091/grade.json)|0.00|0.00|
|092|[0.00](../../outputs/officeval-fix20-02-20261125/copy-control/officeval_092/grade.json)|0.00|0.00|

原无交件组，有 8 对分数；P 减仅复制的均分差为 -4.33 分。未产生候选时 P 按实际流程保留 B，不冒充交过复制件。
