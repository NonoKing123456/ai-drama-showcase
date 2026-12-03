# Hat 3A · 制片预演与首帧抽图执行卡（v10.6 · Stage 3–4）

> **角色定位**：本卡专供 **Stage 3（分段编译与参考音挂载）与 Stage 4（首帧抽图与离线送审）** 执行使用。
> **v10.4 变更（2026-12-01 规范对齐）**：Stage 4 只按分段脚本输出的「待抽图清单」出图（段首首帧 + F 段尾帧）；角色半身定妆图及服装状态变体、场景空镜 A/B、角色固定参考音归 Stage 0 资产；Stage 3 只做分段编译与参考音挂载；依据 [分段与抽图规则_v1.md](../分段与抽图规则_v1.md) 与 [MiniMax H3 规范 v3.1](../MiniMax_H3_工业级执行规范_v1.md)。
> **v10.5 变更（2026-12-01 冷审修订）**：Gate 1.5 移到 Stage 4 `kf_prompt` 写完之后；Stage 3 末尾派段落表冷审（K12–K15）；Stage 4 高危清单收窄为 `contact`/`extreme_angle`/`prop_detail`；待抽图清单状态由 `hitl2_keyframes` 拍板置位。
> **v10.6 变更（2026-12-01 二轮冷审修订）**：段落表冷审项补 K15a；资产缺口归口统一为 `UPSTREAM_STAGE_0`；F 段尾帧按运镜落幅构图出图；HITL 增删抽图写镜级 `keyframe_override`；段首新增 `costume_change`（走 `qwen21`）与无首帧段（`first_frame_mode = env_plate`）；依据升至 [分段与抽图规则 v1.3](../分段与抽图规则_v1.md) 与 [MiniMax H3 规范 v3.3](../MiniMax_H3_工业级执行规范_v1.md)。

---

## 一、Stage 3 · 分段编译与参考音挂载（CLI 编译 + 段落表冷审）
本阶段把定稿分镜编译成段落表与待抽图清单，并把 Stage 0 选定的角色固定参考音挂到各段说话人上，0 外部 TTS 调用（用户拍板 2026-12-01）：
```bash
python shared_scripts/compile_episode.py projects/<剧名>/epXX_shots.json
python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 1
python shared_scripts/build_ref_audio_bank.py projects/<剧名>/storyboard.json
```
- **分段在此确定**：`compile_episode.py` 生成段落表 `segments[]`（段类型 R/F/S、段首镜、首帧来源 `first_frame_mode`、切点、R 段段头裁切帧数、每段出场角色（按分镜 `characters[]`）与说话人、所挂半身图与参考音）与**待抽图清单**（待脚本实现）；生成窗口、切点与实剪窗口按 H3 规范第二章第 4 节唯一算法计算（台词按字数估时，常数待实测；多镜段内长台词由编译器自动拆句、用 `<scenetrans>` 跨切延续；F 段实剪取尾部窗口）；段卡同时下发每镜 `sfx_events` 汇成的拟音清单与 `series_bible.json` 中角色的标准 `traits`、`voice_desc`；Stage 4 出图与 Stage 5 段卡均以此为准。`Gate 1` 的时长类检查读估算时长（待脚本实现）。
- **固定参考音挂载**：每个说话角色只有 1 条固定参考音 `voice_<角色key>.wav`（Stage 0 选角定音色，格式见 Hat0 第二章第 4 节）；`build_ref_audio_bank.py` 按「段 × 说话人」把它挂到该角色开口的 Ref2VA 段（按角色绑定为待脚本实现）；无人开口的 R 段不挂参考音。台词情绪由 Stage 5 提示词的语气描述承担。
- **Gate 1 报错**：由主调度派分镜修复子 Agent（Hat2 第五节 patch 流程）局部修 `epXX_shots.json` 后重编；轮次计入 Stage 2 的 Gate 1 自修上限。
- **段落表冷审**：编译与挂载通过后，派零上下文冷审按 [Reviewer_盲审卡.md](Reviewer_盲审卡.md) K12–K15、K15a 复核段落表与待抽图清单（≤2 轮）；HITL-2 增删抽图镜并重跑分段后再复核一次。归因 `UPSTREAM_COMPILER` 时登记回退，缺图 `UPSTREAM_STAGE_0` 时回 Stage 0 补抽。
- 冷审通过后进入 Stage 4；节奏核对放在 HITL-2 看段落表时一并完成。

---

## 二、Stage 4 · 专职首帧摄影写词与分流抽图执行

### 出图范围（按 [分段与抽图规则_v1.md](../分段与抽图规则_v1.md) + [MiniMax H3 规范 v3.3](../MiniMax_H3_工业级执行规范_v1.md)）
- H3 以「段」为生成单元（同场同侧相邻多镜打包成一条生成，目标 6–10s、最长 15s），段内只有 Shot 1 用首帧像素锁定，后续镜头靠文字与角色半身定妆图。
- **出图清单唯一来源 = 待抽图清单**：逐行处理 `source ≠ reuse_last` 且 `status = pending` 的行：
  1. **段首首帧**（`slot = first`）：R 段与 F 段的 Shot 1。画幅 704×1248，与视频画布同比例（AddGuide 按 center 裁切，比例一致才能与提示词描述对齐）。段内 Shot 2 及以后的镜头由文字承接。
  2. **F 段尾帧**（`slot = last`）：无台词大幅动作单镜的落幅画面，与首帧同场景、同光照、同机位高度与景别；落幅构图与该镜运镜的终点一致——`static` 时与首帧同构图，`track_side`/`truck`/`pan`/`arc` 等运镜时画面按运镜终点重新取景，背景地标随之移位；姿态对应该镜 `end_state`（用户拍板 2026-12-01 决定 10）。F 段成片保留尾部窗口，尾帧姿态即成片落幅，也是下一段可复用的首帧。
- **复用尾帧行**（`source = reuse_last`）：大动作段的下一镜承接结束姿态、机位不变时，分段脚本直接把 F 段尾帧图登记为新段首帧（用户拍板 2026-12-01），本行跳过出图，HITL-2 时一并核看衔接。
- **Stage 0 资产核对**：本集每个出场角色的单人半身定妆图（及 `state_ledger.costume_state` 对应的服装状态变体）、无首帧段所需的 `env_<场景>_<day|night>_<A|B>.png` 空镜，按段落表 `assets` 逐项核对齐备；缺失时登记 Stage 0 补抽（`UPSTREAM_STAGE_0`）。
- **段首首帧构图**：交代 Shot 1 中所有出场角色的左右站位、朝向、视线与场景固定地标，作为段内后续纯文字镜头的空间参照；起势姿态对应 Shot 1 的 `start_state`；机位侧别与该段 `axis_side` 一致。
- **高危清单**（用户拍板 2026-12-01）：`keyframe_reason` 为 `contact`（多人肢体接触）、`extreme_angle`（极端机位）、`prop_detail`（带字/具体关系道具）的段首首帧走 `seedream55`；`scene_open`、`axis_flip`、`char_debut`、`length_split`、`costume_change`、`big_action` 等段首与 F 段尾帧走常规引擎 `qwen21`（`kf_qc.py` 引擎路由按此同步，待脚本实现）。
- **生图端与视频端分工**：`kf_anchor_shot` 同场锚点只用于生图端继承光影与透视；视频端参考槽只挂本段首帧/尾帧与 Stage 0 资产图。
- **HITL 增删抽图**：导演在 HITL-2 增删抽图镜时，由主调度在 `epXX_shots.json` 对应镜写 `keyframe_override`（增 `"add"` 并同时改 `keyframe`/`keyframe_reason`；删 `"remove"`，分镜原判保持不动），再重跑 `compile_episode.py`；编译器回读该字段重建待抽图清单（增图行 `source = director`，删图行 `status = removed`），删图镜能并入前段即并入，仍须断段时成为无首帧段（`first_frame_mode = env_plate`，挂场景空镜、段头裁切 0 帧）（分段规则第三节第 8 小节）。Stage 4 改动了段首镜内容后，同样重跑 `compile_episode.py` 刷新段落表与段卡。

### 0. 专职首帧摄影写词（对标 Stage 5 · 彻底解耦分镜叙事与生图指令）
- 进入抽图前，先运行隔离写词工作流 **`workflows/agent/wf_stage4_kf_prompts.py`**，由 `Hat 3A-KF` 摄影写词执行器直读唯一真理源 [Stage4_首帧摄影提示词规范_v1.md](../Stage4_首帧摄影提示词规范_v1.md) 与 `scene_axes` / `series_bible.json`，将**待抽图清单中每个需出图的行**（段首首帧与 F 段尾帧）的导演分镜翻译为电影剧照级静态摄影指令 `kf_prompt`（落盘至 `epXX_state.json`）。
- `kf_prompt` 写完后编译入 `storyboard.json` 并跑 Gate 1.5，检查生图词差异率 `≥38%`、室内场景用室内光源词、`<imageN>` 与参考图逐一对齐：
  ```bash
  python shared_scripts/compile_episode.py projects/<剧名>/epXX_shots.json
  python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 1.5
  ```
  Gate 1.5 报错时把报错行退回 `Hat 3A-KF` 定向重写 `kf_prompt`；Gate 1.5 全绿并经零上下文冷审放行后方可抽图。
- `cloud_batch_qwen21.py` 与 `build_seedream_kf_canvas.py` 退回**纯粹执行器**，优先直接消费已过审的 `kf_prompt` 并做 `<imageN>` / `{{node:<nodeId>}}` 参考图映射，保持写词质量完全可控。

### 1. 按引擎分流（高危定调 + 常规整集拉满）
- **先跑 `seedream55` 定调（高危清单行，即梦 Seedream 5.5 2K）**：
  - 覆盖段首 `keyframe_reason` 为 `contact`、`extreme_angle`、`prop_detail` 的行；比例由本集分镜自然决定（用户拍板 2026-12-01）。
  - 参考图配额最高支持 **10 张**，通过 `build_seedream_kf_canvas.py create` 将 `kf_prompt` 中的 `<imageN>` 自动无损映射为 `{{node:<nodeId>}}` 并建好 **0 积分纯草稿画布**（不带 `--run`，参数固定 `--mode i2i --model seedream_5.5 --ratio 9:16 --resolution 2K --count 1`），定稿后再用 `pull` 拉回本地 `keyframes/{shot}.png`：
    ```bash
    python shared_scripts/build_seedream_kf_canvas.py create projects/<剧名>/storyboard.json --dry-run
    python shared_scripts/build_seedream_kf_canvas.py create projects/<剧名>/storyboard.json --name "<剧名>_EPXX高危首帧"
    python shared_scripts/build_seedream_kf_canvas.py pull projects/<剧名>
    ```
- **再整集一次性上云跑 `qwen21`（其余全部待抽行，含 F 段尾帧，云端 GPU）**：
  - 严格按 **≤3 张参考图** 封顶执行精炼电影短句 `kf_prompt`（OTS 镜只传焦点角色与场景/锚点，前景角色以纯背影文字定格），由编译器自动为同场常规镜绑定已定调锚点图 `kf_anchor_shot` 作为 `<image1>` 继承光影与透视（批跑自动按锚点拓扑优先出图并同步至 `/root/ComfyUI/input/`）。
  - `qwen21` 内部按 `kf_qc.py` 难度分档：`T1` 常规构图单抽；`T2` 双人/OTS/侧影/微距、`ECU` 或风险关键词镜多候选抽取；`T3` 极端物理交互镜更多候选。`T2/T3` 默认 `std`（25 步），配合 `--res-budget 1280` 提稳画质；CV 硬检未通过的镜自动隔离写入 `keyframes/_failed_cv/` 并登记 `keyframes/_escalate_seedream.json` 供升级 Seedream 5.5，保持成品目录 `keyframes/` 纯净。
  - 一次性拉满整集常规镜，跑完立即自动关机/释放（`--auto-shutdown` / `--autodl-uuid`），确保 GPU 热机期纯脚本批跑零等待：
  ```bash
  python shared_scripts/run_remote_qwen.py --config projects/<剧名>/storyboard.json --host <H> --port <P> --pw <PW> --skip-existing --auto-shutdown
  ```
- **全剧画风统一制片目标**：角色、场景与复用道具统一继承 `series_bible.json` 顶层 `kf_style_lock` / `style_lock`（如 `UE5国漫3D影视光追质感`），同场景由 `ENV_0` 定调后 I2I 派生全套，保证跨镜人物与环境处于同一写实光影世界观。

### 2. 零 Token 硬检 + 离线漏斗送审
云端 3090 关机后，在 **0 元离线状态** 下执行确定性硬检与预演拼图：
```bash
python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 2
python shared_scripts/build_animatic.py projects/<剧名>/storyboard.json
```
产物交付零上下文冷审官，严格按 [Reviewer_盲审卡.md](Reviewer_盲审卡.md) 执行**两阶段漏斗冷审**（Pass 1 全集 `triage_grid_*.jpg` + `sheet_<char>.jpg` + `qc_summary.md` 宏观扫描 → Pass 2 放大复检 5–12 张可疑原图；全部首帧冷审红线与分诊判决统一归口冷审卡）。

### 3. 集中补抽与 HITL-2 人类拍板
- 将冷审输出的不合格镜汇总为 **1 份补抽清单**（顽固高危镜直接升格为 `seedream55`，常规崩图集中 1 次补抽，最多 2 轮；2 轮仍崩则熔断上报人工拍板或排查上游模板）。
- 补抽合格后，提交拼图（段首首帧 + F 段尾帧 + 本集半身定妆图汇总）连同**待抽图清单与段落表**给人类导演完成 **HITL-2 拍板**（导演可在清单上增删抽图镜，按上文「HITL 增删抽图」写 `keyframe_override` 后重跑分段），执行 `pipeline_cli.py approve projects/<剧名> --gate hitl2_keyframes` 锁图；该命令同时把待抽图清单中的 `pending` 行置为 `approved`（待脚本实现），之后进入 Stage 5。
