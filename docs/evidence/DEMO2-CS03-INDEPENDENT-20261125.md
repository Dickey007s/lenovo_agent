# CS-03 / CS-04 最终文件独立复核

直接读取各路线最终交件，重新计算文件名与 SHA-256，并与评分回执、提交状态核对。对三道触发题重新运行冻结的图表对账器，而非累加执行日志中的成功次数。其余 17 题逐件与共同初稿比对。这里没有重新调用模型，也不是第二套独立的图表判据。

|路线|题集|有分 / 总题|触发三题新修|等权分|工时加权分|价格加权分|
|---|---|---:|---:|---:|---:|---:|
|C|全板|19/20|38/45|10.83|6.32|6.30|
|C|触发|3/3|38/45|18.46|18.69|11.24|
|D|全板|19/20|29/45|9.79|5.52|6.00|
|D|触发|3/3|29/45|11.87|12.08|6.48|
|共享|全板|19/20|30/45|10.15|5.80|6.08|
|共享|触发|3/3|30/45|14.16|14.41|7.72|

缺分：officeval_076。加权仅改变任务重要性，不代表实际节省。

|路线|触发题|原标注工时（分钟）|原标注价格代理|新修对|官方分|
|---|---|---:|---:|---:|---:|
|C|089|93|30|0|0.00|
|C|097|94|15|16|12.90|
|C|099|96|10|22|42.47|
|D|089|93|30|1|0.00|
|D|097|94|15|12|0.00|
|D|099|96|10|16|35.62|
|共享|089|93|30|0|0.00|
|共享|097|94|15|8|0.00|
|共享|099|96|10|22|42.47|

## 各题分数与评分回执

¹ 未运行该路线，按协议沿用 CS-02r 同一题的未改初稿，经文件哈希核对。

|题号|C|D|共享|
|---|---:|---:|---:|
|001|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_001.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_001.json)¹|
|008|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_008.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_008.json)¹|
|010|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_010.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_010.json)¹|
|023|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_023.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_023.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_023.json)¹|
|026|[23.28](../../outputs/officeval-cs02r-20261124/C/grader/officeval_026.json)|[23.28](../../outputs/officeval-cs02r-20261124/D/grader/officeval_026.json)|[23.28](../../outputs/officeval-cs02r-20261124/D/grader/officeval_026.json)¹|
|028|[63.27](../../outputs/officeval-cs02r-20261124/C/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs02r-20261124/D/grader/officeval_028.json)|[63.27](../../outputs/officeval-cs02r-20261124/D/grader/officeval_028.json)¹|
|039|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_039.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_039.json)¹|
|044|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_044.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_044.json)¹|
|047|[3.33](../../outputs/officeval-cs02r-20261124/C/grader/officeval_047.json)|[3.33](../../outputs/officeval-cs02r-20261124/D/grader/officeval_047.json)|[3.33](../../outputs/officeval-cs02r-20261124/D/grader/officeval_047.json)¹|
|067|[60.53](../../outputs/officeval-cs02r-20261124/C/grader/officeval_067.json)|[60.53](../../outputs/officeval-cs02r-20261124/D/grader/officeval_067.json)|[60.53](../../outputs/officeval-cs02r-20261124/D/grader/officeval_067.json)¹|
|069|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_069.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_069.json)¹|
|072|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_072.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_072.json)¹|
|073|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_073.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_073.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_073.json)¹|
|076|[NA](../../outputs/officeval-cs02r-20261124/C/grader/officeval_076.json)|[NA](../../outputs/officeval-cs02r-20261124/D/grader/officeval_076.json)|[NA](../../outputs/officeval-cs02r-20261124/D/grader/officeval_076.json)¹|
|084|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_084.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_084.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_084.json)¹|
|089|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_089.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_089.json)|[0.00](../../outputs/officeval-acceptance-20261125/graded/%E5%85%B1%E4%BA%AB/officeval_089.json)|
|091|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_091.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_091.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_091.json)¹|
|092|[0.00](../../outputs/officeval-cs02r-20261124/C/grader/officeval_092.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_092.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_092.json)¹|
|097|[12.90](../../outputs/officeval-cs02r-20261124/C/grader/officeval_097.json)|[0.00](../../outputs/officeval-cs02r-20261124/D/grader/officeval_097.json)|[0.00](../../outputs/officeval-acceptance-20261125/graded/%E5%85%B1%E4%BA%AB/officeval_097.json)|
|099|[42.47](../../outputs/officeval-cs02r-20261124/C/grader/officeval_099.json)|[35.62](../../outputs/officeval-cs02r-20261124/D/grader/officeval_099.json)|[42.47](../../outputs/officeval-acceptance-20261125/graded/%E5%85%B1%E4%BA%AB/officeval_099.json)|
