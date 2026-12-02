# CS-03 / CS-04 最终文件独立复核

直接读取各路线最终交件，重新计算文件名与 SHA-256，并与评分回执、提交状态核对。对三道触发题重新运行冻结的图表对账器，而非累加执行日志中的成功次数。其余 17 题逐件与共同初稿比对。这里没有重新调用模型，也不是第二套独立的图表判据。

|路线|题集|有分 / 总题|触发三题新修|等权分|工时加权分|价格加权分|
|---|---|---:|---:|---:|---:|---:|
|C整包|全板|19/20|38/45|10.83|6.32|6.30|
|C整包|触发|3/3|38/45|18.46|18.69|11.24|
|D整包|全板|19/20|29/45|9.79|5.52|6.00|
|D整包|触发|3/3|29/45|11.87|12.08|6.48|
|C分项|全板|19/20|38/45|11.08|6.52|6.39|
|C分项|触发|3/3|38/45|20.07|20.30|12.56|
|D分项|全板|19/20|33/45|10.72|6.23|6.31|
|D分项|触发|3/3|33/45|17.79|17.97|11.31|

缺分：officeval_076。加权仅改变任务重要性，不代表实际节省。

|路线|触发题|原标注工时（分钟）|原标注价格代理|新修对|官方分|
|---|---|---:|---:|---:|---:|
|C整包|089|93|30|0|0.00|
|C整包|097|94|15|16|12.90|
|C整包|099|96|10|22|42.47|
|D整包|089|93|30|1|0.00|
|D整包|097|94|15|12|0.00|
|D整包|099|96|10|16|35.62|
|C分项|089|93|30|0|0.00|
|C分项|097|94|15|16|17.74|
|C分项|099|96|10|22|42.47|
|D分项|089|93|30|1|0.00|
|D分项|097|94|15|16|17.74|
|D分项|099|96|10|16|35.62|

## 各题分数与评分回执

¹ 未运行该路线，按协议沿用 CS-02r 同一题的未改初稿，经文件哈希核对。

|题号|C整包|D整包|C分项|D分项|
|---|---:|---:|---:|---:|
|001|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_001.json)|
|008|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_008.json)|
|010|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_010.json)|
|023|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_023.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_023.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_023.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_023.json)|
|026|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_026.json)|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_026.json)|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_026.json)|[23.28](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_026.json)|
|028|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_028.json)|
|039|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_039.json)|
|044|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_044.json)|
|047|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_047.json)|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_047.json)|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_047.json)|[3.33](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_047.json)|
|067|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_067.json)|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_067.json)|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_067.json)|[60.53](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_067.json)|
|069|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_069.json)|
|072|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_072.json)|
|073|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_073.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_073.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_073.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_073.json)|
|076|[NA](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_076.json)|[NA](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_076.json)|[NA](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_076.json)|[NA](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_076.json)|
|084|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_084.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_084.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_084.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_084.json)|
|089|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_089.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_089.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_089.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_089.json)|
|091|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_091.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_091.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_091.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_091.json)|
|092|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_092.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_092.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_092.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_092.json)|
|097|[12.90](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_097.json)|[0.00](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_097.json)|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_097.json)|[17.74](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_097.json)|
|099|[42.47](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/grader/officeval_099.json)|[35.62](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/grader/officeval_099.json)|[42.47](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/grader/officeval_099.json)|[35.62](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/grader/officeval_099.json)|
