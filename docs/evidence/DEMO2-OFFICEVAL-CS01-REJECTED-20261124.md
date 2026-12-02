# CS-01：被拒候选的独立官方复评

26 个包均未发布。19 个改变文件字节；其中 19 个有成对官方分。候选相对当时源件 11 升、8 平、0 降，0 个 NA。这里只解释拒收的代价，不按事后分数选择新政策。

逐包核对源文件清单等于父实验同题 seed 的完整 SHA-256 清单，逐一重算候选文件名及 SHA-256。只在同题同提交状态且整份交件相同时复用；不同字节交给 Windows 官方逐题评分器，不重跑提案，不修改主实验的发布与评分。分数为归一化值乘 100。

|路线（分母为包）|模型返回提案/有用量|修改回执 saved/unchanged/failed|字节变化|通过范围门|至少一项目标新修好|
|---|---|---|---:|---:|---:|
|C（13）|13/13|8/4/1|12|9|0|
|D（13）|13/13|7/0/6|7|5|0|

模型回执、修改代码执行、字节变化、局部规则认定修好，以及官方得分是不同证据。以下为修改程序写出的异常类型（不是模型服务失败）：AttributeError 3 次；TypeError 1 次；IndexError 1 次；KeyError 1 次；ModuleNotFoundError 1 次。

|题－路线－步（原始事件）|代码回执|字节改变|范围门|新增修好数|源分|候选分|差|评分来源|
|---|---|---|---|---:|---:|---:|---:|---|
|[089-C-1](../../outputs/officeval-cs01-20261124/traces/officeval_089/C/event-1.json)|saved|是|ValueError: unassigned financial series or referenced data changed|0|0.00|0.00|0.00|独立评分|
|[089-C-2](../../outputs/officeval-cs01-20261124/traces/officeval_089/C/event-2.json)|saved|是|ValueError: unassigned financial series or referenced data changed|0|0.00|0.00|0.00|独立评分|
|[089-C-3](../../outputs/officeval-cs01-20261124/traces/officeval_089/C/event-3.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[089-D-1](../../outputs/officeval-cs01-20261124/traces/officeval_089/D/event-1.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[089-D-2](../../outputs/officeval-cs01-20261124/traces/officeval_089/D/event-2.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[089-D-3](../../outputs/officeval-cs01-20261124/traces/officeval_089/D/event-3.json)|saved|是|通过|0|0.00|0.00|0.00|独立评分|
|[097-C-1](../../outputs/officeval-cs01-20261124/traces/officeval_097/C/event-1.json)|unchanged|是|通过|0|0.00|0.00|0.00|独立评分|
|[097-C-2](../../outputs/officeval-cs01-20261124/traces/officeval_097/C/event-2.json)|unchanged|是|通过|0|0.00|0.00|0.00|独立评分|
|[097-C-3](../../outputs/officeval-cs01-20261124/traces/officeval_097/C/event-3.json)|unchanged|是|通过|0|0.00|0.00|0.00|独立评分|
|[097-C-4](../../outputs/officeval-cs01-20261124/traces/officeval_097/C/event-4.json)|unchanged|是|通过|0|0.00|0.00|0.00|独立评分|
|[097-D-1](../../outputs/officeval-cs01-20261124/traces/officeval_097/D/event-1.json)|saved|是|ValueError: unassigned survey drawing or referenced data changed|0|0.00|0.00|0.00|独立评分|
|[097-D-2](../../outputs/officeval-cs01-20261124/traces/officeval_097/D/event-2.json)|saved|是|通过|0|0.00|1.61|1.61|独立评分|
|[097-D-3](../../outputs/officeval-cs01-20261124/traces/officeval_097/D/event-3.json)|saved|是|ValueError: unassigned survey drawing or referenced data changed|0|0.00|9.68|9.68|独立评分|
|[097-D-4](../../outputs/officeval-cs01-20261124/traces/officeval_097/D/event-4.json)|saved|是|通过|0|0.00|1.61|1.61|独立评分|
|[099-C-1](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-1.json)|saved|是|ValueError: unassigned survey drawing or referenced data changed|0|0.00|27.40|27.40|独立评分|
|[099-C-2](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-2.json)|saved|是|通过|0|0.00|27.40|27.40|独立评分|
|[099-C-3](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-3.json)|saved|是|通过|0|0.00|27.40|27.40|独立评分|
|[099-C-4](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-4.json)|saved|是|通过|0|0.00|27.40|27.40|独立评分|
|[099-C-5](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-5.json)|saved|是|通过|0|0.00|27.40|27.40|独立评分|
|[099-C-6](../../outputs/officeval-cs01-20261124/traces/officeval_099/C/event-6.json)|saved|是|通过|0|0.00|27.40|27.40|独立评分|
|[099-D-1](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-1.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[099-D-2](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-2.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[099-D-3](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-3.json)|saved|是|通过|0|0.00|19.18|19.18|独立评分|
|[099-D-4](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-4.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|
|[099-D-5](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-5.json)|saved|是|通过|0|0.00|32.88|32.88|独立评分|
|[099-D-6](../../outputs/officeval-cs01-20261124/traces/officeval_099/D/event-6.json)|failed|否|no saved modification|0|0.00|0.00|0.00|同题同字节|

基于冻结规则，新增修好只计从不正确变为正确的受管目标，不是对所有可能进展的语义判决。范围门的原因与是否产生新增正确目标可重叠，不能相加成独立样本。

[逐包哈希、执行、门控与官方原始评分账本](../../outputs/officeval-cs01-20261124/rejected-official-v1.json)
