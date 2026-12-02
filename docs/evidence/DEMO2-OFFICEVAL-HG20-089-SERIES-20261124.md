# 089：图在，数据链却有断点

这是冻结交件后的文件核对，不是新一轮评分，也没有按检查结果挑候选。题干要求用工作簿中的相应数据画财务指标图，横轴为时间。B 的交件在第二张表“图表”中确实有 6 个可达原生图表：2 张柱形、4 张折线。同题 F/G/S/D 有工作簿，但原生图表盘点为 0。分别见[盘点](HG20-CHART-INVENTORY.md)与[B 的实际交件目录](../../outputs/officeval-hg20-20261124/B/officeval_089/delivery)。

**同一份 B 文件的两层证据不同：**

|核对层|文件内事实|可以怎样判断|
|---|---|---|
|对象和指标绑定|第一张折线图的两个数值系列实际指向 `'图表'!$B$2:$B$10`、`'图表'!$C$2:$C$10`。B1/C1 分别是“毛利率”“净利率”。|图和命名序列存在，不是占位截图。|
|首个数据点的来源|B2 是 `=IFERROR(U4/S4,0)`，C2 是 `=IFERROR(V4/S4,0)`。两式都没有工作表限定符；同一张“图表”表中的 S4/U4/V4 实际均为空。|这些公式没有连到另一张表中的真实输入格。IFERROR 的回退零不证明源指标为零。|

因此不能因为看到 6 张图就标记“财务图表任务完成”，也不能因为缺少全任务验收器，就说“本次修订没有创造任何可用对象”。前者需要源数据正确，后者可以在仅验证对象存在时作为中间进展保留。这里检查了首张图、首行两个指标；没有验证全部数值、横轴或 Excel 实际重算效果。

复现：在仓库根目录用 openpyxl 只读检查副本，不触发宏、重算或打印：

```python
from pathlib import Path
from openpyxl import load_workbook
folder = Path("outputs/officeval-hg20-20261124/B/officeval_089/delivery")
wb = load_workbook(next(folder.glob("*.xlsx")), data_only=False, keep_links=False)
ws = wb.worksheets[1]
print([s.val.numRef.f for s in ws._charts[0].series])
print({k: ws[k].value for k in ("B1", "C1", "B2", "C2", "S4", "U4", "V4")})
```
