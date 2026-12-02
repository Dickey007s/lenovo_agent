# HG20 实验交接与复核

本轮只改离线实验代码，不改 Demo 2 产品的路由、权限或界面。数据为已给定的 OfficeVal 办公指令及其附件，不是会议纪要；复用上一轮的模型、文件修改工具与禁网容器。此前历史百题含有本轮任务，本轮不以历史分、现有成功草稿或评分明细选题。历史百题不是一个独立外部测试集。

## 冻结与运行

- [选题清单与被排除面板](../../outputs/officeval-hg20-20261124/selection.json) · [运行前协议](DEMO2-OFFICEVAL-HG20-PROTOCOL-20261124.md) · [共同模型、输入与方法散列](../../outputs/officeval-hg20-20261124/manifest.json)
- [元数据分层、规划及编译](../../scripts/experiments/officeval_hg_panel.py) · [内容检查器](../../scripts/experiments/officeval_hg_audit.py) · [五路线](../../scripts/experiments/officeval_hg_run.py) · [生成代码的隔离执行](../../scripts/experiments/officeval_hg_mutate.py)
- [生成后评分前的额外文件签名](../../outputs/officeval-hg20-20261124/integrity-pregrade.json)。原始材料哈希核对通过；这份补充签名不是运行开始前的时间戳。
- 选题使用输入家族、操作意图和领域轮转，不是对 100 题的随机抽样。七个 Word、七个 PPT、六个 Excel 是**主原件家族**，不是按最终文件扩展名事后分层。三题在模型未返回有效目标时按同一冻结规则回退；084 要求宏按钮，而修改工具只支持 DOCX/PPTX/XLSX，并未证明执行打印或宏。
- [逐题成绩与官方回执](DEMO2-OFFICEVAL-HG20-RESULTS-20261124.md) · [检查覆盖及含规划的费用](DEMO2-OFFICEVAL-HG20-DIAGNOSTICS-20261124.md)。全部 100 份路线/任务结果的实际目录、声明 SHA-256 映射及评分回执中记录的字节映射均一致。

## 缺分，不是零分

076 的 F/B 两份不同交件都通过了初步 Office 结构读取。官方评分器却分别报告无法找到 rId2 和 rId7。直接比对每个 XML 部件的 relationship 属性及同部件的 .rels 声明，两份文件都在第 12 页找到一个未声明引用：F 为 rId2，B 为 rId7。G/S/D 沿用 F。为保持原口径不改官方评分器，不把生成文件错误默认为官方零分；所有均值都基于相同 19 题，不混用分母。

## 复现

历史目录不可覆盖。新运行另取目录。只有规划和生成命令会调用实验模型；相同设置不保证模型采样复现同一字节。Windows 本机负责 transport 与官方评分，WSL/Docker 执行实际文件修改：

```powershell
python scripts/experiments/officeval_hg_panel.py outputs/officeval-hg20-new
python scripts/experiments/officeval_hg_run.py outputs/officeval-hg20-new --workers 6
```

对于无评分记录的新目录，可在既有 grader 环境使用官方适配器分别评五条路线。同题、同提交状态且整份字节相同才可另作评分复用。已冻结的 HG20 可直接复读当前回执，不需再次付费或调用评分器。

```powershell
python scripts/experiments/officeval_hg_diagnosis.py outputs/officeval-hg20-20261124 outputs/hg20-diagnostics-recheck.md
```

## 下个验收点

在实验中分别记录：原句能否定位到文件对象、目标属性能否客观比较、提案是否保护已有成果、是否真的出现可分离工作包。没有语义检查时应显示未验，不能据此断言不需要修订。在同一份草稿上对比同样有资格修订的单主控与助手；没有触发独立委派时，收益估计为空，而不是“多 Agent 收益为零”。
