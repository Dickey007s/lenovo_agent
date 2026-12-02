# Demo2 匿名修订盲评

本页是一次作答与两条分读路线的留出材料组。要检验相同调用次数下的返工，请用[等调用主验收包](../用户验收/Demo2-同调用盲评-v1/主持人说明.md)，不要混发或合并计分。

主持人把 [六份表单所在目录](../../../outputs/research/demo2-rework-forms-20261121T141524/) 内的 review-1.html 至 review-6.html 分给六位不同参与者，各一份，不重复。不要同时发包含本文结论、答案或路线名称的材料。对参与者只说：“请把这三份稿核对到你愿意交付的程度。原稿正确可以不改。完成后把下载的 JSON 给主持人。”无需登录，不会联网。中途刷新会丢失作答。

参与完全自愿。不收姓名、业务数据或评语，不要求录屏；参与者可以不交卷。仅使用本轮冻结的合成材料。后续如要测时间，另行取得同意并定义观察口径，本表不测秒数。

在项目根目录执行（PowerShell，将路径替换为实际收到的文件；不把模拟结果放入回收目录）：

```powershell
$returns = @(Get-ChildItem '回收目录' -Filter 'review-response-*.json' -File | ForEach-Object FullName)
uv run python -m scripts.experiments.demo2_rework_study score scripts/experiments/demo2_rework_holdout.json outputs/research/demo2-split-exception-20261121T141524008360Z.json 新的汇总文件.json @returns
```

每个表号只收一次。错调查版本、重复表号和缺题均不计入，须核对原件，不手工补题。未回收不是零返工。按路线展示人数、任务数和分母；同一材料的两个变体不是两个独立场景。本轮是六人可用性小试，不是总体效应估计。

first_pass / final_pass 对比原稿与最终稿。一个字段要值正确且引用合格才算改对；原本合格后来不合格另计。fields_changed 不包括单纯调整引用顺序，也不数改了又撤销的中间操作。source_opens 为实际展开事件，不代表完整阅读。isolated_minus_baseline_paired_sums 只在同一材料和变体配齐时求和，n 是实际可比较的对数；不能拿总和冒充平均差。
