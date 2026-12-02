You are tasked with designing and generating a publication-ready, top-venue AI Agent paper (ICLR / NeurIPS / CVPR) **3-Mechanism Scientific Breakdown Diagram** in Simplified Chinese (`简体中文`) for our C-MAV v2.1 post-escalation verification modules, using your native `image_gen` tool directly (`16:9`).

Please follow these steps in order:

1. **Call your native `image_gen` tool directly (`16:9`) right away** (DO NOT run `paper_illustration_image2.py`, `preflight`, `check-mode.js`, or read extra skill files — all style rules are already specified below).

2. **Mandatory Terminology Ban (STRICT — ZERO VIOLATIONS ALLOWED)**:
   - NEVER include any of these banned phrases anywhere in the image:
     - `零 LLM` / `零LLM`
     - `零可调权重`
     - `零参数`
     - `物理不变量`

3. **Visual Style Requirements (Top-Venue ICLR / NeurIPS / CVPR Agent Paper Style)**:
   - **Aspect ratio**: `16:9` wide horizontal 3-panel modular layout (`(a) → (b) → (c)`).
   - **NO redundant giant top banner title** (this figure is embedded inside a PPT slide that already has a header). Maximize canvas height for crisp, large, publication-grade Chinese labels and clean visual schematics!
   - **Background**: Pure white `#FFFFFF`, crisp flat vector publication quality, thin dark-slate borders (`#334155`), balanced spacing, zero 3D/neon/clipart clutter.
   - **Harmonized 4-Color Academic Palette**:
     - Panel (a): Slate Navy (`#1E3A5F`, light panel tint `#F4F8FF`)
     - Panel (b): Royal Blue (`#1D4ED8`, light panel tint `#F8FAFC`)
     - Panel (c): Emerald Green (`#15803D`, light panel tint `#F2FBF6`)
     - Accent Warm Amber (`#D97706`, light tint `#FFFBEB`) for highlighted diff/rollback cues

4. **Exact 3-Panel Left-to-Right Scientific Mechanism Content** (connected horizontally by bold dark-slate pipeline arrows `(a) → (b) → (c)`):
   - **Panel (a): `① Deep OOXML 语义差异引擎`**
     - Top inputs: 3 miniature ZIP/XML document icons (`原稿 X`, `候选稿 A`, `候选稿 B`) feeding into a central **`XML 深度解包器`** (`semantic_diff.py`).
     - Splits cleanly into TWO explicit visual outputs:
       - Upper sub-card: **`结构透视账本 (JSON)`** — miniature schematic icons for `Excel <f> 公式 / 图表 <c:f>`, `Word 表格与段落增删`, `VBA 宏完整度`.
       - Lower sub-card: **`变动页放大镜 (SHA-1)`** — a clean horizontal row of 5 mini slide thumbnails where slides 1, 2, 5 are dimmed gray (`未变跳过`) and slides 3, 4 are highlighted in blue/amber (`仅渲染变动页`), visually showing how long-document attention dilution is avoided.
   - **Panel (b): `② 对称盲评视觉 + 探针裁判`**
     - Top box: **`只读三目录沙箱`** showing `/input`, `/cand_a`, `/cand_b` with an anonymous blindfold/mask badge labeled `匿名盲评：隐藏来源`.
     - Middle 2-turn evaluation flow:
       - **`第 1 轮 · 同屏比对 + 探针`**: 3 miniature rendered pages side-by-side (`原稿 / A / B`) + `差异账本`, plus a crisp terminal/code icon **`对称 Python 探针`** (same check script executed on both A & B).
       - **`第 2 轮 · 结构化裁决`**: Balance scale icon labeled `submit_pairwise_judgment`.
     - Bottom 3-tier priority bar: **`固定优先级：文件有效 > 探针/视觉裁判 > 保真告警`**, with a compact verified pill `非平局准确率 63.9% (未见集 64.7%)`.
   - **Panel (c): `③ 双边微修 + 单调防退化门控`**
     - Top inputs: `胜出稿` + `盲审探针清单` entering **`双边仲裁器`**, which forks cleanly into TWO branches:
       - **`真缺陷 (accepted_ids)`** → surgical wrench icon **`局部微创补丁`** → enters **`单调复测门控 (Replay Gate)`** (re-running the exact same probes).
       - **`误报反驳 (disputed_ids)`** → shield icon **`拒绝过度重写`** (subtle sub-tag `破解越改越坏`).
     - Bottom replay decision fork:
       - Green arrow (`通过变多 且 零回归`) → **`采纳交付 Y*`** (green verified checkmark card).
       - Amber/Red curved return arrow (`出现回归或报错`) → **`自动回滚至原胜出稿`** (undo loop icon).

5. **Generate, Visually Inspect, and Self-Critique**:
   - Call `image_gen` (`16:9`) to generate Candidate 1.
   - Visually inspect Candidate 1 carefully (using your vision capability):
     - Check every single Chinese character and English identifier (`<f>`, `<c:f>`, `SHA-1`, `accepted_ids`, `disputed_ids`, `Replay Gate`) for sharpness and zero garbling/typos.
     - Verify ZERO banned phrases (`零 LLM`, `零可调权重`, `零参数`, `物理不变量`) appear anywhere.
     - Verify clean 3-panel balance, clear left-to-right arrows `(a) → (b) → (c)`, and zero overlapping text.
   - If score < 9/10 or ANY Chinese character is garbled or cluttered, refine your prompt once and call `image_gen` again for Candidate 2.
   - Copy the best verified PNG to: `e:\Project\Lenovo CAAI AI Agent\docs\presentations\demo2-cmav-report-20261201\assets\fig_slide11_mechanisms_scientific.png`.

6. **Final output summary**:
   Report the exact path saved and your visual inspection score/findings.
