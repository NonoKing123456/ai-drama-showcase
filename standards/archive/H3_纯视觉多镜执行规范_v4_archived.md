# MiniMax H3 纯视觉多镜短包执行规范（v4.0）

> **定位**：全库唯一的分段、参考图挂载、H3 提示词格式与推理参数技术真理源（合并取代旧版 84KB H3 规范与 52KB 分段规则；面向「无音频线 + 暂不抽分镜首帧」的纯视觉 Ref2V 多镜连拍路线）。官方底层参考见 `standards/official_refs/minimax_h3/`。

---

## 一、核心工程边界（基于官方代码与 EP01 实证）

1. **短包多镜甜蜜区（严禁 4 镜 10 秒超载，也严禁单镜 5 秒干瞪眼）**：
   - H3 原生帧网格为 `17k + 5`（24fps），训练甜区下限为 `124f`（5.17s）。
   - **每段硬约束**：**1–3 镜**（常规强烈推荐 **2–3 镜**），帧数严格落在 **`124f–192f`（5.17s–8.00s）**（档位：`124f / 141f / 158f / 175f / 192f`），同段人物 **≤3 人**。
   - **为什么不用 4 镜 10 秒？** EP01 v15 实证 5 条 4 镜/243–260f 段 100% 出现后段忘道具、角色瞬变或冻结；而 2–3 镜 / 5.2–8.0s 既填满 H3 最小长度、切点精准至 1–3 帧，又能吃满时空注意力。
   - **无音频解耦**：不再用 `字数 ÷ 语速` 盲算帧数；段内每镜 `edit_sec` 常规为 `1.6s–3.0s`（若已先出外部配音干声，则直接按真实干声秒数填 `edit_sec`），段总长向上对齐到最近的 `17k + 5` 网格（`max(124, align(sum(edit_sec)*24))`）。

2. **多朝向空镜 + 角色 + 道具联合入参（彻底解放 H3 的 9 图上限）**：
   - `MiniMaxH3ReferenceToVideo` 原生支持最多 **9 张 `ref_images`**（`nodes_minimax_h3.py:289`），顺序映射到 `<Picture 1..K>`：
     1. **场景空镜（1–2 张）**：按段内实际用到的 `cam_view`（`0` / `180` / `90`）自动收集。若同段正反打跨 `0°` 与 `180°`，**两张空镜一并传入**（`<Picture 1>` 为 0°、`<Picture 2>` 为 180°），并在对应 `[Shot N]` 指明各自环境 `<Subject>`，严禁拿单张 0° 空镜硬逼模型脑补 180°！
     2. **角色定妆图（1–3 张）**：优先用全身干净单人图（`char_<key>_full.png`），暂缺则回退半身定妆图（`char_<key>_half.png`）；若角色发生可见换装则挂对应 `costume_state` 变体图。
     3. **核心道具图（0–3 张）**：根据段内镜头 `props[]` 自动挂载 `PROP_*.png`，彻底消灭跨镜道具变形（木盒三变、书本消失、铁牌变色）。
   - **可选跨段衔接参考**：同场续拍下一段时，可在 `--prev-ref` 模式下把上一段末尾 1 帧干净画面作为辅助环境参考（零抽图成本）。

3. **全链路纯视觉去音频化**：
   - ComfyUI 节点图**严禁连接 `LoadAudio` / `ref_audios` / `MiniMaxH3AddGuide` / Turbo LoRA**；
   - 提示词中**严禁出现 `<Audio N>`、`<d>`、`<scenetrans>`、`<cutoff>`、`voice_desc`、`(S1)` 或任何台词对白句**；
   - 后期配音（含心声轻混响、SFX 拟音、BGM、动态字幕）一律在 Stage 5 剪映/混音台完成，彻底根除截字、爆音、心声张嘴与静场喘息污染。

---

## 二、H3 纯视觉 6 段式提示词规范（严格对齐官方 `ref-en.txt`）

格式层由 `shared_scripts/assemble_h3_v11.py` 确定性拼装，写词 Agent 只填语义槽位 JSON：

1. **`subject_definitions:`**：逐一定义 `<Subject 1..M>` 并绑定 `<Picture 1..K>`（角色、道具、各朝向环境）。每个角色只在这里完整写一次 `traits`。
2. **`summary:`**：固定前缀 `[reference generation]` + 1 句凝练动作摘要（**不复读** `<Picture k> defines <Subject n>` 映射表，遵循 `ref-en:319`）。
3. **`retention_analysis:`**：只声明每个 `<Subject>` 在其实际出镜的 `[Shot ...]` 中 `fully_preserved`（0° 空镜只列 0° 镜头，180° 空镜只列 180° 镜头！）。
4. **`detailed_description:`**：
   - 首句固定画风与场级光照基线（来自 `series_bible.json`）；
   - `[Shot 1]` 不带时间戳；后续 `[Shot N]` 严格以 `At MM:SS.mmm, the camera cuts to ...` 起句，切点严格递增；
   - **严格遵守 `ref-en:246`（彻底去复读）**：Shot 2..N 提及已定义 `<Subject N>` 时，**直接用标签 + 位置 + 动作**，**严禁再抄写 25 词外貌 `traits`**！
   - **字数硬控**：全文目标 **240–420 英文词**（`detailed_description` **160–300 词**，上限 480 词）；彻底消灭 750 词注水八股文。
   - **严禁伪微秒与发呆句**：镜内用自然动作先后连接（`First / Then / As ...`），**严禁写 `at 0.2 seconds`、`In the first second... By the fourth second` 等伪微秒切片**；无首帧模式**严禁写 `holds the opening pose briefly`**；严禁高频刷屏 `lips pressed together`（CFG=1 反向刺激嘴部），正常自然描写神态即可。
   - **标准运镜词表**（对齐 `base-en.txt:98-115`）：`Static shot` / `Push in` / `Pull out` / `Pan left/right` / `Tilt up/down` / `Truck left/right` / `Pedestal up/down` / `Arc left/right` / `Track` / `Shake slightly`（禁自造 `handheld tremor` 或 `24mm` 等杂词）。
   - **高危误触发避坑**：朱砂印记写 `dry square vermilion stamp mark`（禁写 `wet crimson smudge` 诱发流血）；禁写诱发地面白雪的寒霜词；不写揉皱纸团（易熔化成石块）。
5. **`overall_soundscape:`**：1 句极简环境氛围词（如 `Quiet sunlit wooden corridor.`），绝不写喘息、叹气、对话词。
6. **`non_diegetic_music:`**：固定 `N/A`。

---

## 三、ComfyUI 云端推理基线（`run_h3_v11.py`）

- **画布分辨率**：默认 **`768 × 1344`**（严格对齐 `nodes_minimax_h3.py:33-34` 768 短边标准，较旧版 704×1248 提升 15% 空间 patch token，显著稳住人脸与发饰）。
- **核心参数**：`minimax_h3_ref2va_pruned_fp8_scaled` + `qwen3vl_32b_minimax_h3_nvfp4_awq` + `MiniMaxH3SigmaShift(12.0, 3.0)` + `BasicGuider` + `20 steps`；支持 `--ref-image-size match|max` 与 `--scheduler simple|normal|beta` 命令行一键金丝雀对比（默认 `simple` + `match`，2 条金丝雀验证最优组合后再全量批跑）。
- **算力止损**：严禁无金丝雀直接全集跑 20 段；所有远程任务强制带 `--auto-shutdown`（AutoDL 实例追加 `--autodl-uuid`），`finally` 保证硬关机零计费。
