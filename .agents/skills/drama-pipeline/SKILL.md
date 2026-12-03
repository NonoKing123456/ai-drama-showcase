---
name: drama-pipeline
description: >-
  AI 短剧生产总控调度手册（v11.2 · 无预演/无首帧 · H3 原生音画同出短包版）。管理 Stage 0–5 全链路流转：
  砍掉 Stage 3 音频预演与 Stage 4 首帧抽图，采用 MiniMax H3 2–3 镜短包（5.17s–8.0s / 124–192f）原生音画同出（人声+环境拟音，零 BGM）、
  多朝向空镜与道具参考图入参、真片金丝雀滚审与后期加 BGM/剪辑交付。仅由顶层主会话按需加载。
---

# AI 短剧生产总控调度手册（v11.2 · 无预演/无首帧 · H3 原生音画短包版）

## 一、主调度 4 条铁律
1. **只调度、不代劳**：主会话严禁亲自写剧本、改分镜 JSON、写 H3 提示词或当成片终审；所有创作与盲审一律派隔离 Agent / 单文件微工作流，工程编译与云端跑图一律走确定性 CLI。
2. **两层解耦（通用母版 + 单项目风格卡）与双模式**：`standards/roles/` 为 100% 品类无关通用母版，所有新剧或个人短片只需在 `projects/<项目名>/project_style.md`（参考 `standards/templates/project_style_template.md`）填写 1 页载体、节奏、题材与防雷外挂，工作流自动加载；做个人精品短片时可先「热聊脑暴共创」，落盘 `series_bible.json + 01_文学剧本.md + epXX_shots.json` 后彻底断电切入本产线的确定性编译、门禁与零上下文盲审。
3. **上下文最小化**：派单只投喂当段白名单文件；所有子 Agent / 工作流任务首行必须带 `[ROLE: WORKER]` 或 `[ROLE: REVIEWER]`。
3. **先金丝雀，后批跑，跑完硬关机**：严禁全集 20+ 段盲烧云卡！先跑 **2–3 条金丝雀样片**看真片过关，再按幕分波批跑；本地校验全绿才开机，结束 `finally` 自动硬关机释放。
4. **统一 5 档分诊与熔断**：冷审严格输出 **`PASS` | `LOCAL_PATCH` | `LOCAL_REDO` | `UPSTREAM_BLOCK` | `DIRECTOR_CALL`** 及 `preserve_notes`；凡 `UPSTREAM_BLOCK` 立即中止原地重试并回退源头。
5. **模型分级与自动升舱（集中配置 `standards/model_routing.json`）**：确定性工作全交 Python（0 Token）；强推理主模型仅用于创作定调、全局戏剧/外部总导演盲审与大补丁；`flash` 专打资产草稿、机械自修、Stage 3 首轮并发写词/单段盲审与 Stage 4 真片盲看（单人 ≤4 条防超时），Stage 3 返修与 Stage 2 ≥5 处补丁自动升舱至强推理。

---

## 二、全链路 5 阶段总表（Stage 0–5）

| 阶段 | 执行方式 | 白名单输入 | 门禁 / 熔断上限 | 必经关口 |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0 可复用资产** | 隔离 Worker 产出即梦（`Seedream 5.5`）纯正向词与画布草稿（默认 0 积分存稿）交导演抽卡 | [Hat0_美术资产设定卡.md](../../../standards/roles/Hat0_美术资产设定卡.md) + `series_bible.json` + 资产缺口清单 | 角色单人全身/半身图、多朝向空镜（`ENV_0`/`180`/`90`）、核心道具（`PROP_*.png`）+ 每位说话角色 1 条固定音色参考音 `voice_<角色key>.wav`（不作音频预演）；冷审 ≤2 轮 | **导演定稿资产与定音色** |
| **Stage 1 剧本** | `run_workflow` → `workflows/agent/wf_stage1_script.py` | `Hat1_编剧卡.md` + `Hat1P_喜剧抛梗卡.md` + 总纲 + 账本 + 上集 + 开机单 | Gate 0A/0B 刚性红牌全清（含**前 3 秒钩子/禁开场无声哑剧** + **单道具/可拍物理**）；`LOCAL_PATCH` ≤1，`LOCAL_REDO` ≤1 | **HITL-1 锁稿（`hitl1_script`）** |
| **Stage 2 视觉分镜** | `run_workflow` → `workflows/agent/wf_stage2_storyboard.py` | `Hat2_分镜导演卡.md` + `01_文学剧本.md` + `series_bible.json`（含 `env_zones`/`props`） | 视觉与节奏镜单（`characters`/`props`/`cam_view`/`edit_sec`/`emotion`/`pace`），零首帧抽图字段；`compile_v11.py`（DP 全局最优切块+三档情绪语速）+ `gate_check_v11.py --gate shots` 自修 ≤3 → 戏剧与物理可拍性盲审 ≤2 轮；**【可选手动关口】**用户点名时可加派零上下文外部总导演按 [Reviewer_外部总导演开机冷审卡.md](../../../standards/roles/Reviewer_外部总导演开机冷审卡.md) 给 `GO / CONDITIONAL GO / NO-GO` 开机终审 | **HITL-2 拍分镜与分段（`hitl2_storyboard`）** |
| **Stage 3 短包编译与 H3 写词** | `compile_v11.py`（确定性）→ `wf_stage3_h3_prompts.py`（按段写槽位）→ `assemble_h3_v11.py` + `gate_check_v11.py` | [Hat3B_H3写词与出片卡.md](../../../standards/roles/Hat3B_H3写词与出片卡.md) + [h3_prompt_exemplars.md](../../../standards/exemplars/h3_prompt_exemplars.md) + 当段段卡 | 每段严控 **2–3 镜 / 124–192f（5.17–8.0s）**；自动挂所涉全部 `ENV` 朝向 + 全身/半身角色图 + 道具图（总图 ≤7 甜区）+ 开口说话人固定参考音；**所有 `inner_vo`（内心独白）自动剥离 H3 `<Audio>`/`<d>` 纯干声出片（100% 闭嘴）并导出 `inner_vo_dub_manifest.json`**；拼装器锁死 `non_diegetic_music: N/A`（零 BGM），硬拦重复 `lips`/室内寒雾/景别穿帮/慢词堆积；冷审 ≤2 轮 + 跨段连轴审 | 无 |
| **Stage 4 云端出片与真片滚审** | 纯外部 CLI：`shared_scripts/run_h3_v11.py`（严禁进 `run_workflow`），`768×1344` + `--round r1/r2` + `--job-timeout` + `--auto-shutdown` | 全绿 `segments.json` + `seg_cards/` + `h3_assembled/` + `assets/` | **金丝雀 2–4 段先行** → 按幕分波跑；渲染后先跑 `assemble_v11_cut.py --prescan-only` 预检音画响度，再派隔离实片盲看官（单人 ≤4 条真 MP4）查 `V1–V6` 并输出 `clean_windows`；单段复抽走 `--round r2` 不覆盖 R1，至多 1 轮择优 | **HITL-3 滚审定稿（`hitl3_roughcut`）** |
| **Stage 5 心声配音、剪辑与 BGM 混音** | **心声轨**：即梦 `Seed Audio 1.0`（`omni-dubbing` + 角色参考音 `voice_<角色key>.wav` + 纯自然连贯独白 4 段式提示词：锁音色/纯人声微混响无 BGM/按序写情绪起落/引号内 `……` 隔开，严禁写工程切分指令；**黄金甜区每包 8–10 句 / ~16–20s 防后段坍缩**）按 `inner_vo_dub_manifest.json` 打包生成 → `assemble_v11_cut.py` 拼装母带+SRT → 剪映合流心声与 BGM | 定稿 MP4 + `inner_vo_dub_manifest.json` + `clean_windows.json` + `seg_cards/` | 按精确 `clean_windows` 拼装 `768×1344 @ 24fps` 音画母带并导出 SRT 字幕与 `cut_manifest_v11.json`，导入剪映叠心声轨与后期 BGM；**交付前核验云端 GPU 硬关机零计费** | 终版交付 |

---

## 三、标准 CLI 速查

```bash
# 1. 状态机与 HITL 拍板
python shared_scripts/pipeline_cli.py init projects/<剧名> --episode EP01
python shared_scripts/pipeline_cli.py status projects/<剧名>
python shared_scripts/pipeline_cli.py approve projects/<剧名> --gate hitl1_script --note "锁稿"
python shared_scripts/pipeline_cli.py approve projects/<剧名> --gate hitl2_storyboard --note "分镜与短包确认"

# 2. Stage 2/3 编译、拼装与门禁（全确定性，0 Agent）
python shared_scripts/compile_v11.py projects/<剧名>/ep01_shots.json --out-dir projects/<剧名>/v11_build
python shared_scripts/gate_check_v11.py projects/<剧名>/v11_build --gate shots
python shared_scripts/assemble_h3_v11.py projects/<剧名>/v11_build
python shared_scripts/gate_check_v11.py projects/<剧名>/v11_build --gate prompts

# 3. Stage 4 云端出片（先金丝雀，R2 复抽用 --round r2 防覆盖，必带 --auto-shutdown）
python shared_scripts/run_h3_v11.py --build-dir projects/<剧名>/v11_build --segments G01,G02 --round r1 --dry-run
python shared_scripts/run_h3_v11.py --build-dir projects/<剧名>/v11_build --segments G01,G02 --round r1 --host <H> --port <P> --pw <PW> --auto-shutdown

# 4. Stage 4 音画预检 & Stage 5 成片拼装与 SRT 导出
python shared_scripts/assemble_v11_cut.py projects/<剧名>/v11_build --round r1 --prescan-only
python shared_scripts/assemble_v11_cut.py projects/<剧名>/v11_build --round r1 --clean-windows projects/<剧名>/clean_windows.json
```
