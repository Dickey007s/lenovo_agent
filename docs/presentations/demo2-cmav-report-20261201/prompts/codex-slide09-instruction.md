You are tasked with designing and generating a publication-ready, top-venue AI Agent paper (ICLR / NeurIPS / CVPR) **Figure 1 Method Overview** in Simplified Chinese (`简体中文`) for our adaptive office document agent system (**C-MAV v2.1 + 结构规则门控**), using your native `image_gen` tool directly (`16:9`).

Please follow these steps in order:

1. **Call your native `image_gen` tool directly (`16:9`) right away** (DO NOT run `paper_illustration_image2.py`, `preflight`, `check-mode.js`, or read extra skill files — all style rules are already specified below).

2. **Mandatory Terminology Ban (STRICT — ZERO VIOLATIONS ALLOWED)**:
   - NEVER include any of these banned phrases anywhere in the image:
     - `零 LLM` / `零LLM`
     - `零可调权重`
     - `零参数`
     - `物理不变量`
   - Use **`结构规则门控`** and **`Deep OOXML 语义差异`** instead.

3. **Visual Style Requirements (Top-Venue ICLR / NeurIPS / CVPR Agent Paper Style)**:
   - **Aspect ratio**: `16:9` wide horizontal layout.
   - **NO redundant giant top banner title** (this figure is embedded inside a PPT slide that already has a header). Use the full canvas generously for crisp, large, ultra-legible diagram nodes!
   - **Background**: Pure white `#FFFFFF`, crisp flat vector publication look, anti-aliased thin dark-slate borders (`#334155`), generous whitespace, zero 3D/neon/heavy gradients/clipart clutter.
   - **Harmonized 4-Color Academic Palette**:
     - Slate Navy (`#0F2B5B` / `#1E3A5F`, light fill `#EFF4FA`) for Input, Dual Contract, and Gate/Architecture structure
     - Royal Blue (`#2563EB`, light fill `#EFF6FF`) for Worker A (`保真优先`)
     - Emerald Green (`#15803D`, light fill `#ECFDF5`) for Fast Path `v=0` and Verified Delivery `Y*`
     - Warm Amber (`#D97706`, light fill `#FFFBEB`) for Escalation `v>=1` and Worker B (`完整优先`)
   - **Typography & Visual Metaphors**: Clean bold Simplified Chinese (`简体中文`, Helvetica / Noto Sans SC style), concise short labels (≤ 8–10 Chinese characters per short tag — no long prose paragraphs). Show miniature schematic icons inside nodes (mini Excel/PPT/Word docs, green `fx` formula/table checkmarks, gate switch pills, magnifying glass diff cell, balance scale, replay check loop).

4. **Exact Technical Architecture & Unmistakable Data Flow**:
   - **Left Stage (`输入与双契约`)**:
     - Mini icons for `原稿 X` (Excel / PPT / Word icons) and `编辑指令 I` feeding into **`双契约解析`** card containing two clean pills: `显式目标 C+` (green target icon) and `隐式保真 C-` (blue shield icon), with subtle tag `结构预扫描`.
   - **Middle-Top Stage (`Worker A · 保真优先`)**:
     - Blue rounded card labeled `Worker A · 保真优先`, sub-tag `原位微创编辑`, miniature doc icon showing preserved green `fx` formula & table checkmarks → outputs **`候选稿 Y_A`**.
   - **Center-Right Switch (`结构规则门控`)**:
     - Slate-navy gate card labeled **`结构规则门控`** with 3 compact horizontal rule pills: `F01 文件有效`, `F02 结构保真`, `F04 有效改动`.
     - Splits cleanly into TWO branches:
       - **Upper Green Branch (`v(Y_A) = 0 · 65%–69% 任务`)**: Thick emerald green arrow directly right to **`单 Agent 快路径直出`** → **`最终交付 Y* = Y_A`** (green verified document card with compact badge `省 31%–34% 算力`).
       - **Lower Warm Amber Panel (`v(Y_A) ≥ 1 · 31%–35% 高危任务 · 按需扩编 3-Agent 异质核验`)**: Clean rounded amber-tinted container holding a 4-stage left-to-right pipeline:
         1. **`Worker B · 完整优先`**: `独立沙箱全面重解` (mini doc icon rebuilding missing table/section) → outputs **`候选稿 Y_B`**.
         2. **`Deep OOXML 语义差异`**: MUST show **THREE crystal-clear, non-crossing input arrows**: `原稿 X` (routed cleanly along the bottom/left), **`候选稿 Y_A`** (clear downward branch arrow from `Y_A`!), and **`候选稿 Y_B`** → magnifying glass / highlighted XML cell & slide diff icon → outputs `差异账本 + 变动页清单`.
         3. **`对称盲评视觉裁判`**: Balance scale icon + 3-way visual comparison (`X / Y_A / Y_B`) + optional symmetric Python probe icon → outputs `胜出稿`.
         4. **`防退化微修门控`**: Surgical patch + monotonic replay check icon → thick emerald green arrow routing cleanly upward into **`最终交付 Y*`**.
   - **Bottom Compact Legend Bar**: 3 small color pills (`蓝 = 保真优先`, `绿 = 快路径 / 交付`, `橙 = 按需升级多 Agent`) + concise takeaway (`低风险单路直出；高风险按需核验`).

5. **Generate, Visually Inspect, and Self-Critique**:
   - Call `image_gen` (`16:9`) to generate Candidate 1.
   - Visually inspect Candidate 1 carefully (using your vision capability):
     - Check every single Chinese character for sharpness, accuracy, and zero garbling/typos.
     - Verify ZERO banned strings (`零 LLM`, `零可调权重`, `零参数`, `物理不变量`) appear anywhere.
     - Verify `候选稿 Y_A` clearly flows BOTH right into `结构规则门控` AND downward into `Deep OOXML 语义差异`.
     - Verify clean, non-overlapping arrows and balanced whitespace.
   - If score < 9/10 or ANY Chinese character is garbled or any arrow is broken, refine your prompt once and call `image_gen` again for Candidate 2.
   - Copy the best verified PNG to: `e:\Project\Lenovo CAAI AI Agent\docs\presentations\demo2-cmav-report-20261201\assets\fig_slide09_cmav_scientific.png`.

6. **Final output summary**:
   Report the exact path saved and your visual inspection score/findings.
