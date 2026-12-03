# 红果 AI 短剧工业生产手册（v9.2 · 主从硬隔离与熔断回退版）

> **核心升级（v9.2 工作流硬隔离与抗脆闭环）**：
> 在 v9.1 “物理隔离防注意力稀释”的基础上，彻底禁止顶层主 Agent 亲力亲为，升级为 **「薄总控（`AGENTS.md` + `SKILL.md`）+ 创意微工作流（Stage 1/2/5）+ 纯确定性工程/GPU CLI（Stage 3/4/6/7）+ 4 道人类导演拍板关口（HITL-1 / HITL-2B / HITL-2 / HITL-3）+ 熔断与跨阶段回退协议」**。

---

## 一、物理隔离七卡总控表（Stage 0–7 共 8 阶段，严禁跨阶段混喂文档！）

| 阶段 | 执行方式 | 唯一允许喂给执行器的白名单资料 | 过关硬卡口 / 熔断策略 |
| :--- | :--- | :--- | :--- |
| **Stage 0 · 资产母版设定与补抽** | 隔离 Worker 产出即梦（`Seedream 5.5`）纯正向提示词 + 画布草稿交导演抽卡 | [Hat0_美术资产设定卡.md](roles/Hat0_美术资产设定卡.md) + `series_bible.json` + 资产缺口清单 / `02a_视听节拍表.md` + 既有定稿参考图 | 角色 4 视图 / 场景 `ENV_0` 及多机位派生 / 复用道具标准卡纯草稿交付 → 导演抽卡定稿回流 `assets/` 并回写 `series_bible.json` → Stage 0 资产冷审（≤2 轮） |
| **Stage 1 · 写剧本** | 单文件 v10.2 轻量编剧室 `wf_stage1_script.py` | Phase 1：[Hat1_编剧卡.md](roles/Hat1_编剧卡.md) + 总纲(含喜剧游乐场) + 近 3 集账本 + 上集 + 4 行开机单 → Gate 0A（5 项二元硬门槛+选优）；Phase 2：轻装执笔 → [Hat1P_喜剧抛梗卡.md](roles/Hat1P_喜剧抛梗卡.md) → Gate 0B | Gate 0B 5 红牌全清（前 15 秒 / 三段心电图 / 口播·旁白·动作单段 25–40 字、核心说明 ≤70 字禁法务说明书 / 禁机械巧合与站桩 / 情绪因果匹配）+ 口癖计数；`LOCAL_PATCH` ≤1；`LOCAL_REDO` ≤1 → **HITL-1 锁稿** |
| **Stage 2 · 写分镜** | 单文件 v10.2 纯导演微工作流 `wf_stage2_storyboard.py` | [Hat2_分镜导演卡.md](roles/Hat2_分镜导演卡.md)（v10.2 电影动势版）+ 定稿剧本 + `series_bible.json`（**0 制片/H3 参数！**） | Step 0 出 1 页 `02a_视听节拍表.md`（缺新场景/跨镜道具直报）→ 动中切入 + 完整电影运镜菜单 → 编译器自动推导帧长（短动镜紧贴 73f）与三轨视频路由 + 纯物理 Gate 1 → 盲审（≤2 轮） |
| **Stage 3 · 黄金音库直绑与白板** | **纯确定性 CLI（0 Agent、0 外部 TTS）** | `storyboard.json` + 共享 `assets/ref_audio_bank/` | `build_ref_audio_bank.py` 直接把短剧黄金原声绑给全部 `h3_speak` + `inner_vo`（思考内心独白）镜 + `gate_check --gate 1.5` + `build_animatic.py --board-only` → **HITL-2B 白板锁分镜** |
| **Stage 4 · 首帧抽图** | 写词/漏斗冷审用隔离 Agent；抽图走外部 CLI | [Hat3A_制片与首帧卡.md](roles/Hat3A_制片与首帧卡.md) + `storyboard.json` + 全集 `triage_grid_*.jpg` + `sheet_<char>.jpg` | 静态起势 `start_state` 构图（去终态污染）+ `kf_anchor_shot` 同场锚点继承；`seedream55` 先行 + `qwen21` 整集一次上云即关机 → Gate 2 + 漏斗冷审 → 集中补抽 1 次 → **HITL-2 拍板** |
| **Stage 5 · H3 写词** | 单文件微工作流 `wf_stage5_h3_prompts.py` | [Hat3B_H3写词与出片卡.md](roles/Hat3B_H3写词与出片卡.md) + [MiniMax_H3_工业级执行规范_v1.md](MiniMax_H3_工业级执行规范_v1.md)（v2.1 正向动感版）+ **本幕首帧拼图（Vision-First）** + 活跃 `state_ledger` | Stage 4 过 Gate 2 锁图后、Stage 5 写词前为 `--pack-cuts` 唯一合法触发点；2-Beat 实时动作密度 + 完整电影运镜 + 双镜 `<scenetrans>`；串行按幕 `patch_episode.py` + `gate_check --gate 3`（自修 ≤3）→ 核图抽审 ≤2 轮；坏底图直标 `UPSTREAM_STAGE_4` |
| **Stage 6 · 云端出片** | **纯外部 CLI（严禁进 `run_workflow`）** | 全绿 `storyboard.json` + 首帧 + 音库（三轨混合：A 机 FL2VA / B 机 Ref2VA + 10% `seedance25_m2v` 逃生舱） | `beta` 调度器 + `--fl2v-shift 10.0`；3 镜金丝雀验货 → 双机全量跑完 `finally` 硬关机 → **0 元关机态离线** Gate 4.5（含 `motion_mad < 1.5` 反死片硬拦）+ 粗剪 → **HITL-3 圈废片** → 集中补抽 1 次 |
| **Stage 7 · 剪辑混音** | **纯确定性 CLI（0 Agent）** | 定稿 MP4 + VO 母带 + `audio_clean_rules.json` | `assemble_final_cut.py`（`-14 LUFS`）+ `build_jianying_draft.py`（0 BGM 精剪草稿，按需派 1 次离线盲听复核） |

> **统一冷审归因协议**：[roles/Reviewer_盲审卡.md](roles/Reviewer_盲审卡.md)（所有冷审必须输出 `PASS` / `LOCAL_PATCH` / `LOCAL_REDO` / `UPSTREAM_BLOCK` / `DIRECTOR_CALL` 统一 5 档判决与 `preserve_notes`，严禁原地空耗）。  
> **角色画风母版唯一真理源**：[4视图角色母版提示词模板.md](4视图角色母版提示词模板.md)  
> **Stage 5–6 MiniMax H3 唯一真理源**：[MiniMax_H3_工业级执行规范_v1.md](MiniMax_H3_工业级执行规范_v1.md)（严禁另抄精简副本）。

---

## 二、四层 SSOT 零单集代码铁律（全季 EP.01–EP.80 通用）

| 层级 | 文件 | 职责 |
| :--- | :--- | :--- |
| **Layer 0 · 剧作总纲与记忆** | `00_项目大剧本总纲.md` + `00_前情提要与伏笔账本.md` | 全剧走向、基调、人物底色、已播事件、伏笔与信息差账本（Stage 1 防吃书、防狂开新坑唯一真理源）。 |
| **Layer 1 · 全季设定圣经** | `series_bible.json` | 共享视觉资产路径、角色音色/防串色词、环境区、道具、状态视觉锚点。 |
| **Layer 2 · 单集静态镜单** | `epXX_shots.json` | 导演静态镜单（纯 JSON，0 行单集 Python；大文件通过 `patch_episode.py` 按幕增量合并防 6KB/62s 超时）。 |
| **Layer 3 · 单集动态运行态** | `epXX_state.json` + `pipeline_state.json` | `epXX_state.json` 存镜头级实测数据（`tts_dur/scratch_audio/ref_audios/prompt`）；`pipeline_state.json` 仅存阶段锁、哈希校验、HITL 签字戳与熔断/回退队列，二者职责严禁重叠。 |
| **只读编译产物** | `storyboard.json` + `02_导演分镜表.md` | `compile_episode.py` 无损编译，自动标注 `kf_tier / kf_engine / video_engine`。 |

---

## 三、全链 7 轮卡口与熔断铁律
1. **Gate 0（剧作盲审）**：废除过期百分制，执行红牌清零 + 统一 5 档 `verdict` + 强保护 `preserve_notes`（`LOCAL_PATCH` / `LOCAL_REDO` 各 ≤1 轮，严禁安全削平，未过熔断交人工）。
2. **Gate 1 / 1.5 / 2 / 3 / 4.5（确定性硬门禁）**：脚本级报错允许执行器内部自修 ≤3 次，不浪费冷审额度；过门禁后再进零上下文冷审。
3. **2 轮冷审熔断与上游回退**：Stage 2 / 4 / 5 / 6 冷审打回最多 2 轮；凡标记 `UPSTREAM_STAGE_X` 立即中止本镜原地返工并记入 `rollback_queue`；达轮次上限仍未通过即触发 `CIRCUIT_BREAKER`，输出 `escalations/*.md` 事故单暂停等待人工修生产线。
4. **GPU 热机期零 LLM 铁律**：所有云端 3090/4090 必须本地冷准备全绿后开机、纯机器批跑、`finally` 硬关机释放；所有冷审与返工归因一律在 0 元关机态离线完成。
