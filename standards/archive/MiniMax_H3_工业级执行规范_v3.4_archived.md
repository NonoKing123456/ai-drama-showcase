# MiniMax H3 工业级执行规范（v3.4 · 段生成 + 官方语法版）

> **定位**：本仓库 Stage 4–6 使用 MiniMax H3 的**完整依据文档**，读者是人类导演、主调度、冷审官与门禁/编译脚本维护者。
> **投喂边界**：**本文件不投喂写词 Agent。** 写词 Agent 只读 [Hat3B_H3写词与出片卡.md](roles/Hat3B_H3写词与出片卡.md) + [exemplars/h3_prompt_exemplars.md](exemplars/h3_prompt_exemplars.md) + 当段段卡与图片。官方存档 `standards/official_refs/minimax_h3/` 同样不投喂写词 Agent，只作查证与冷审依据。
> **来源标注约定**：每条硬规则后标「官方存档 `<文件>:<行号>`」或「本地实证 `<文件>`」。路径前缀省略：`base-en` = `repo/skills/h3-prompt-writing/references/base-en.txt`；`ref-en` = `.../references/ref-en.txt`；`h3-skill` = `repo/skills/h3-prompt-writing/SKILL.md`；`nodes` = `comfyui/nodes_minimax_h3.py`；`README` = `repo/README.md`；`3d-references/` = `repo/skills/3d-animation-short-generator/references/`；`reproducible-768p-*` = `repo/scripts/readme/` 下同名脚本；`经验库` = `standards/archive/AI漫剧生图与视频避坑经验库.md`。找不到依据的规则已删除或列入第九章「待实测假设」。
> **v3 相对 v2.1 的核心变化**：① 生成单元从「单镜」改为「段」（同场景多镜头打包，124–362f）；② 图像输入改为混合方案 D（段首首帧像素锁 + 单人半身母版图）；③ 心声改用官方 off-screen voiceover 原句；④ 篇幅回到官方 350–500 词；⑤ 格式层交给确定性脚本，写词 Agent 只填创作槽位。
> **v3.1（2026-12-01 规范对齐）**：按用户拍板 9 条决定（第十一章）与 [分段与抽图规则_v1.md](分段与抽图规则_v1.md) 对齐：断段判定表三处一致（本章第二章第 3 节 = 分段规则第二节 = Hat2 第四节）；无人开口段走 Ref2VA 不挂参考音并裁段头；带台词大幅动作走 Ref2VA 单镜段、无台词走 FL2VA 首尾帧单镜段；段长目标 6–10s、合并上限 243f；新增 `axis_side`、`char_debut`；大动作段尾帧复用；服装状态变体半身图；取消 Stage 3 配音预演，台词时长按字数估算，每角色 1 条固定参考音（Stage 0 选定）。来源标注新增「用户拍板 2026-12-01」。
> **v3.2（2026-12-01 冷审修订）**：生成窗口统一为唯一算法（第二章第 4 节，与分段规则第三节第 2 小节、Hat2 估时说明一致）；F 段实剪取尾部窗口；复用尾帧的段首镜由编译器改写为 `keyframe=first` + `keyframe_source=reuse_last`；分镜新增 `sfx_events`；角色 `voice_desc` 与按服装状态的 `traits` 改由 `series_bible` 标准文本经编译器下发；无首帧段模板（第四章第 2 节）；F 段正文改官方 FL2VA 写法；Stage 4 高危清单收窄；修正 `model-selection.md` 引用行号。新增决定见第十一章第 10–14 条。
> **v3.3（2026-12-01 二轮冷审修订）**：① 无首帧段统一规则：段字段 `first_frame_mode`（`extract`/`reuse_last`/`env_plate`），`head_trim` 只对带 AddGuide 首帧锁的 R 段取正值；HITL 删图写镜级 `keyframe_override` 并由编译器回读（第二章第 3 节）；② 分镜每镜新增 `characters[]`，编译器据此统计角色数、挂半身图、生成 retention 镜表、判定画内/画外发声；③ 拆句算法补 `carry` 偏移、末句终结标点不作拆点、试并段末判定，并改为一条台词最多跨 3 镜（决定 15）；④ `big_action` 纳入不可逆状态突变、排除普通起身/走动/跪移/退场（决定 16）；⑤ 非大动作的服装状态变化由脚本以 `costume_change` 断段（决定 17）；⑥ 拼装模板补角色代词 `pronoun`、画外开口/画外心声首次发声、跨切首/中/末段句式、`{env_name_en}` 产出方与 F 段落幅句主语；⑦ 停顿标点口径、听者闭唇引用口径修正。
> **v3.4（2026-12-01 EP.01 干跑+冷审修订）**：① 台词超窗硬拦截与 `keep_to_frame` 护栏（第二章第 4 节）；② 跨切拆点条件 `a` 无后续自有台词时计收口余量，严禁把自有画内 `h3_speak` 整条顶飞到下镜（第二章第 4 节）；③ 全段画外说话人保留 `<Audio k>`、句首大写与句号，`<d>` 句尾 `……`/裸逗号规范为 `。`（§4.4）；④ `axis_side`（戏剧轴线）与新增 `cam_view`（`0|180|90` 物理空镜朝向）解耦（第二/三/四章）；⑤ F 段落幅句主谓一致（`They settle` / `He/She/It settles`）及 `face_visible=false` 无脸微距省略闭唇从句（§4.3–4.4）；⑥ 合并上限增 `<6s` 孤岛吸收软弹性（244–260f）、收紧 `prop_detail` 口径、段卡下发 `lighting_baseline` 并禁向 `keyframe=none` 下发旧 `kf_prompt_ref`；⑦ 同步 Hat3B 五条写词硬规与冷审依据。
> **v3.4.1 校准（2026-12-01，来源：本地即梦成品画布与连拍分镜对标校准）**：估时常数校准为对白 `h3_speak` `4.8 字/s`、心声 `inner_vo` `5.4 字/s`、停顿 `0.10s/句中标点`（句末终结标点 `。！？` 不计停顿）、起势 `0.15s`、收口 `0.25s`（`carry_i` 同步 `0.25s`）；Gate 11 补全 R 段 Shot 1 扣 `head_trim` 对齐 `edit_i` 与 `lcut_tail_sec <= next_edit_sec` 口径（第二章第 4 节、第十章）。

---

## 一、证据基线

### 1. 官方存档（commit `199b7d0e` + ComfyUI `a286ac2f`，见 `SOURCES.md`）
| 事实 | 出处 |
|---|---|
| 帧数自动对齐到 `17k+5`；24 fps | 官方存档 nodes:51-54、nodes:36 |
| 训练帧区间约 124–362，更长未测 | 官方存档 nodes:122、nodes:148、nodes:283 |
| 时长 4–15s，描述总时长须匹配 | 官方存档 h3-skill:37 |
| 具体视听细节优先于 "cinematic""beautiful" 等抽象词 | 官方存档 h3-skill:39 |
| Ref2VA 参考图 ≤9、参考音 ≤3（每条 2–15s，总长 ≤15s）、混合输入 ≤12 个文件 | 官方存档 README:85；nodes:286-301 |
| 参考素材按「图→视频→独立音频」顺序编号为 `<Picture i>/<Video k>/<Audio j>` | 官方存档 nodes:261-266、nodes:314-375 |
| `MiniMaxH3AddGuide` 可把图像锚定到任意像素帧（`frame_idx`），图像按 center 裁切到画布 | 官方存档 nodes:183-257（裁切见 nodes:239） |
| `MiniMaxH3ImageToVideo` 首帧为拉伸贴合画布（不裁切），尾帧为 center 裁切 | 官方存档 nodes:162-171 |
| `MiniMaxH3ImageToVideo` 只有 `first_frame`/`last_frame` 图像输入，无参考图、无参考音口 | 官方存档 nodes:149-150 |
| `SigmaShift` 默认 `shift_video=12.0 / shift_audio=3.0` | 官方存档 nodes:430-431 |
| I2VA/FL2VA/L2VA 首行对齐句与空行规则 | 官方存档 base-en:16-34 |
| FL2VA 偏好单镜连续插值，多镜头只在明确指定时使用 | 官方存档 base-en:62 |
| `[Shot 1]` 无时间戳；后续 `[Shot N] At MM:SS.mmm, the camera cuts to ...` 严格递增且在时长内 | 官方存档 base-en:86-90；ref-en:218 |
| 切镜须带来主体/空间/状态/视角/时间的新信息；仅景别或小角度变化优先用运镜 | 官方存档 base-en:92 |
| 运镜 = 类型 + 幅度 + 速度；中等幅度、正常速度通常省略；写成自然动作句 | 官方存档 base-en:94-123 |
| 说话人稳定编号 `(S1)`；首次发声交代角色类型/年龄/性别/是否在画/音高/音色/语速/口音；`<d>` 内只放语言标签与逐字原文 | 官方存档 base-en:127-133 |
| 画外音固定短语 `says in an off-screen voiceover`，`</d>` 后紧跟画内对应人物闭唇声明 | 官方存档 base-en:136-140 |
| 跨切台词两端用 `<scenetrans>` 并明写音频跨切延续；被片尾截断用 `<cutoff>` | 官方存档 base-en:142 |
| 画内文字用英文双引号原样保留 | 官方存档 base-en:146-150 |
| `overall_soundscape` 1–4 句，写环境/动作/非语言人声，不重复对白；`non_diegetic_music` 无配乐写 `N/A` | 官方存档 base-en:154、base-en:162 |
| Ref2VA 六段顺序与标签一致性 | 官方存档 ref-en:13-35 |
| 仅用于定义角色/场景/服装的图不单列 `<Picture N>` 条目，在 `<Subject N>` 定义里引用 | 官方存档 ref-en:62-68 |
| `<Audio N>` 绑定说话人写 `<Subject N> (Sx)` | 官方存档 ref-en:100-104 |
| summary 方括号任务前缀与类型选择（keyframe completion / reference generation / audio reference） | 官方存档 ref-en:121-147 |
| retention 标记 `fully_preserved/partially_preserved/...`；音频 `reference` 不复制信号 | 官方存档 ref-en:155-207 |
| Ref2VA 风格句写在 `[Shot 1]` 之前 | 官方存档 ref-en:225-240 |
| 生成任务 `detailed_description` 通常 350–500 英文词；对白密集以完整覆盖台词时间线优先；单镜不因此变短 | 官方存档 ref-en:242 |
| 主体首次清晰出现时写参考特征、画面位置与当前动作；首帧锚定句 `the shot begins from <Picture 1>` | 官方存档 ref-en:246-254 |
| 画外说话保持 `<Subject N> (Sx)` 形式并标 off-screen；`(Sx)` 按真实发声顺序分配，不写进 retention | 官方存档 ref-en:260-278 |
| `<d>` 标点规范化为基本标点，句末以 `. ? !` 收尾 | 官方存档 ref-en:274 |
| 3D 动画短片：逐秒指令五要素（动作/姿态/表情、运镜、空间位置、声音提示、交接） | 官方存档 3d-references/shot-table-spec.md:23-28、:65 |
| 3D 动画短片：单镜 ≤15s；单镜重要角色 ≤3；画外旁白时记录闭嘴；每秒记录说话人嘴部开合 | 官方存档 3d-references/shot-table-spec.md:33、:44、:62-63 |
| 3D 动画短片：参考锚点（固定地标位置、角色画面位置与朝向、离场角色状态、光照基线） | 官方存档 3d-references/shot-table-spec.md:16-21 |
| H3 可近乎原样接收逐秒指令；表演型高难镜可回退 Seedance | 官方存档 3d-references/model-selection.md:45（逐秒指令）、:12（Seedance 回退） |
| FL2VA 正文以 `begins in the position and framing established by Picture 1` 起、以 `settles into the pose, spacing, and composition established by Picture 2` 收，正文用裸 `Picture N` | 官方存档 base-en:201-203 |
| 仅定义角色/场景的图在 `<Subject N>` 定义里引用；`reference generation` 指图只作指导、不充当具体帧 | 官方存档 ref-en:37、ref-en:68、ref-en:135 |
| 官方完整提示词实例：FL2VA 8s 正文约 530 词、T2VA 10s 双镜约 250 词 | 官方存档 repo/scripts/readme/reproducible-768p-fl2va-request.sh:13、reproducible-768p-t2va-request.sh:13 |
| 单首帧 FL2VA 任务使用 I2VA 首行对齐句 | 官方存档 reproducible-768p-fl2va-request.sh:12-20 |

### 2. 本地实证
| 事实 | 出处 |
|---|---|
| 4 步 turbo LoRA + 12s 内塞 3–4 张**不同构图分镜图**硬切 → 毒光与双曝光鬼影；关 LoRA、1 图 + 1 音后 4/4 正常（变量混杂，见第九章 H4） | 本地实证 经验库:166-170 |
| 参考音情绪须与台词情绪同频，否则语气跑偏（与第 9 条「每角色 1 条固定参考音」存在张力，见 H20） | 本地实证 经验库:172-174 |
| 字数超出帧长 / 弱气声词（breathless、sobbing、gasps）→ 无语音哑卡 | 本地实证 经验库:176-185 |
| CFG=1 下正文写否定句（no one speaks、NOT calm）反向触发 | 本地实证 经验库:187-188、经验库:205-207 |
| 删掉画风词或写 short-drama → 渲染成真人古装 | 本地实证 经验库:199-203 |
| 上镜尾帧里没有下镜主体/机位时做尾帧接力必断片 | 本地实证 经验库:213-215 |
| Autogrow 平铺点号键、A/B 裸 PCM 验音、AddGuide 第 0 帧锁的接线 | 本地实证 shared_scripts/cloud_batch_minimax_h3_r2v.py:153-237 |

---

## 二、生成单元：段（Segment）

### 1. 定义与类型
**段** = 同一场景、同一轴线侧（`axis_side`）内相邻的 1–N 个分镜打包成的一条 H3 生成任务，总长 4–15s（官方存档 h3-skill:37），帧数取 `17k+5` 且落在 124–362f（官方存档 nodes:51-54、nodes:122）。完整分段规则见 [分段与抽图规则_v1.md](分段与抽图规则_v1.md)，本章与之一致。

| 段类型 | 引擎 / 节点 | 适用 | 提示词结构 |
|---|---|---|---|
| **R 段**（主力） | Ref2VA：`MiniMaxH3ReferenceToVideo` + `MiniMaxH3AddGuide(frame_idx=0)` | 对白、心声段挂参考音；**无人开口的反应、垫镜段同样走 R 段但不挂参考音**，以便挂半身定妆图（用户拍板 2026-12-01）；带台词的大幅动作走 **R 段单镜**（用户拍板 2026-12-01）；1–N 镜 | 六段式（官方存档 ref-en:13-22） |
| **F 段** | FL2VA：`MiniMaxH3ImageToVideo`（first_frame + last_frame） | 无台词的大幅物理动作；**单镜**（官方存档 base-en:62；用户拍板 2026-12-01） | 首行对齐句 + 三段式（官方存档 base-en:16-48） |
| **S 段** | Seedance 逃生舱 `seedance25_m2v` | H3 能力外的极限动作/特效；单镜 | 不适用本规范（概念依据：官方存档 3d-references/model-selection.md:12） |

- I2VA（`MiniMaxH3ImageToVideo` 仅 first_frame）不作常规路由：该节点只有 `first_frame`/`last_frame` 输入，挂不上半身定妆图与参考音（官方存档 nodes:149-150；用户拍板 2026-12-01）。

### 2. 帧长
- 合法帧数：`124, 141, 158, 175, 192, 209, 226, 243, 260, 277, 294, 311, 328, 345, 362`（官方存档 nodes:51-54、nodes:122）。
- **目标段长 6–10s；常规合并上限 `MERGE_CAP_FRAMES = 243f`（10.125s），孤岛吸收软弹性至 260f（≤10.83s）；硬上限 15s / 362f**（用户拍板 2026-12-01）。
- 段总帧数 = 满足「段内全部生成窗口之和」的最小合法网格值；下限 124f（最短 124f 的算力成本已接受，用户拍板 2026-12-01 决定 14）。**实剪短于生成的部分后期裁掉**，生成窗口与实剪窗口分别记录在段卡里（算法见第 4 节）。
- 合并时并入后超过 243f 即断段（`length_split`），**但新增孤岛吸收软弹性**：若并入候选镜后落在 **`244–260f`（≤10.83s）**，且该镜若被切出将沦为 **`<6s`（124f）单镜孤岛**（即集末最后一镜，或下一镜必然断段），同时开口人数/重要角色/总图数未超限，允许并入本段至 260f（记轻微 info/warn `island_absorb_260f`，仍远低于 362f 硬上限）；单镜自身超过 243f 时段落在 260–362f，编译告警；单镜超过 362f 回退 Stage 2 拆镜。

### 3. 确定性分段算法（`compile_episode.py` 执行，写词 Agent 不参与）
按分镜顺序扫描：本镜**有效抽图值** `kf_eff ≠ none`（命中下表 1–9 条；`kf_eff` = 本镜 `keyframe`，但带 `keyframe_override = remove` 的镜取 `none`）即开新段并成为新段 Shot 1，否则试并入当前段（试并按第 4 节「试并与段末判定」）。另有脚本规则：`env_zone`/`scene_axes` 区间/`axis_side` 与当前段不同 → 必开新段，此时 `kf_eff = none` 且本镜带 `keyframe_override = remove` → 该段为**无首帧段**（`first_frame_mode = env_plate`，第三章第 1 节），未带 → 门禁报错（分镜漏判）；`big_action` 镜单镜成段、其下一镜必开新段——分镜填 `none` 的下一镜由脚本改写为 `keyframe=first`、`keyframe_reason=length_split`，并写 `keyframe_source=reuse_last`（F 段之后且满足尾帧复用条件，见第三章第 3 节）或 `script_after_big_action`（其余情况，正常抽首帧）；`video_engine=seedance25_m2v` 单镜成 S 段。脚本需把某镜改写为 `first`（第 8、9 条或大动作下一镜的 `script_after_big_action`）而该镜带 `keyframe_override = remove` 时，不补抽首帧，该段改为无首帧段。

**断段判定表**（与分段规则第二节、Hat2 第四节逐条一致；每镜自上而下，命中第一条即停）：
| 序 | 条件 | keyframe | reason | 来源 |
|---|---|---|---|---|
| 1 | 大幅动作：大位移（冲刺、扑出、破门冲出）、姿态翻转、倒地，或**不可逆的状态突变**（断物、泼墨、碎裂等）（单镜成段）；普通起身、走动、跪移、退场不算，按第 2–10 条判断 | 无台词 `first_last`（F 段）；有台词/心声 `first`（R 段单镜） | `big_action` | 官方存档 base-en:62、nodes:149-150；用户拍板 2026-12-01（决定 2、16） |
| 2 | 本场第一镜，或时间跳跃、光照基线改变 | `first` | `scene_open` | 官方存档 3d-references/shot-table-spec.md:20、:66 |
| 3 | 机位跨过轴线：本镜 `axis_side` 与同场上一镜不同（越轴/重建轴线）；同侧正反打不算 | `first` | `axis_flip` | 用户拍板 2026-12-01；守约率待实测 H6 |
| 4 | 角色在本集首次入画 | `first` | `char_debut` | 用户拍板 2026-12-01 |
| 5 | 多人肢体接触，或三人以上同框且站位有戏 | `first` | `contact` | 官方存档 3d-references/shot-table-spec.md:16-21 |
| 6 | 极端机位：`bird_eye`、`ground_level`、`dutch_15`、`composition_type=pov` | `first` | `extreme_angle` | 用户拍板 2026-12-01 |
| 7 | **带清晰文字道具**，或**特写级（`CU`/`ECU`/`insert_macro`）手物关键交互**（藏进衣襟、指间捏牌）；中全景顺手轻触腰佩/抱册及普通道具特写（`insert_macro`/`subject=prop_*` 无字、无关键手物交互）不断段（改 `none`） | `first` | `prop_detail` | 用户拍板 2026-12-01 |
| 8 | 【脚本写】并入后超 243f（不满足孤岛吸收条件；满足则超 260f），或开口人数 >3（官方存档 README:85）、出场重要角色 >3（段内各镜 `characters[]` 并集计数；官方存档 3d-references/shot-table-spec.md:63） | `first` | `length_split` | 用户拍板 2026-12-01 |
| 9 | 【脚本写，分镜可预填】本镜 `characters[]` 中某角色的服装状态（按 `state_ledger.costume_state` 覆盖范围）与当前段该角色已挂半身图的状态不同，且本镜未命中 1–7 | `first` | `costume_change` | 用户拍板 2026-12-01（决定 17） |
| 10 | 都不命中 | `none` | `none` | 并入当前段 |

- `axis_side` 与 `cam_view` 解耦：
  - `axis_side`（`A` | `B`）：**只负责 180° 戏剧轴线防越轴断段**（`A` = 主轴正打侧，`B` = 越轴/换边后的反打侧），不再绑定物理空镜朝向。
  - `cam_view`（`0` | `180` | `90`，默认 `0`）：**专管物理空镜机位朝向**（分别对应 `ENV_0` / `ENV_180` / `ENV_90`），决定 Stage 4 抽图底图与无首帧段 `env_plate` 选 `0/180/90` 哪张空镜（例如人物左右换边判 `axis_side = B` 但机位物理仍朝长廊 `0°` 时，`cam_view` 仍为 `0`）。
- `characters[]`：每镜画内出现的角色 key 列表（含不说话者、背影、前景人物；只列 `series_bible.json` 注册角色；本镜 `subject` 为角色时排首位，其余按画面从左到右）（Hat2 第三节）。编译器据此：统计第 8 条「出场重要角色」（段内并集）；挂 `char_half[]`（段内并集，按首次入画顺序）并分配 `<Subject N>`；生成 retention 的 `appears in {shot list}`；判定说话人在本镜画内/画外以选发声句式（第四章第 4 节）；判定第 4 条 `char_debut` 与第 9 条 `costume_change`（官方存档 3d-references/shot-table-spec.md:63、ref-en:155-207、ref-en:266；字段为本规范约定）。
- `costume_change`：按镜所处的 `state_ledger.costume_state` 取每个画内角色的服装状态（无覆盖为 `base`）；段内某角色的服装状态以其在本段首次入画镜为准，之后该角色以不同状态入画即触发第 9 条；同段每角色只挂 1 张半身图（用户拍板 2026-12-01 决定 17）。
- 旧字段 `segment_break` 退役：导演手动增删抽图改写镜级 `keyframe_override`（`add` | `remove`），编译器每次重编按此字段回读并重建待抽图清单（分段规则第三节第 8 小节；用户拍板 2026-12-01 HITL 增删，字段为本规范约定）。HITL 删图不改分镜的 `keyframe`/`keyframe_reason`，Stage 2 门禁照常核对分镜判定。
- 并入后段内总图数 ≤4（首帧/尾帧 + 半身图，见第三章）。

**段内切镜的信息量要求**：同段相邻两镜若主体、空间、状态、视角、时间均未变化、仅景别或小角度不同，编译器告警并回退 Stage 2 改为运镜（官方存档 base-en:92）。

### 4. 段内生成窗口与切点（确定性，全库唯一算法）
本节算法与 [分段与抽图规则_v1.md](分段与抽图规则_v1.md) 第三节第 2、4、5 小节及 Hat2 第三节估时说明同义；三处如有出入以本节为准（用户拍板 2026-12-01 决定 1、9、10、15）。

**记号**：`edit_i` = 分镜实剪时长 `edit_sec`；`lead_i` = 段头裁切秒数：仅**带 AddGuide 首帧锁的 R 段**（`first_frame_mode ∈ {extract, reuse_last}`）的 Shot 1 取 `head_trim / 24`（默认 6 帧 = 0.25s，待实测 H3/H16）；无首帧段（`env_plate`）、F/S 段与其余镜为 0；`base_i = edit_i + lead_i` = 本镜基础窗口。

**① 台词估时**（用户拍板 2026-12-01，不做 TTS 实测；常数来源：本地即梦成品画布与连拍分镜对标校准 2026-12-01，待实测 H8 / 分段规则 T11）：
- 片段文本时长 `t(片段) = 汉字数 ÷ 语速常数 + 句中停顿标点数 × 停顿常数`。汉字数计汉字与数字；停顿标点只计 `<d>` 规范化后的句中非末位停顿标点 `，、；：。！？`（非 `<scenetrans>` / `<cutoff>` 收尾的完整台词，句尾 `……` 或遗留裸逗号 `，` 自动规范为 `。`，官方存档 ref-en:274），**句末终结标点（句尾的 `。！？`）不计入停顿**（避免与收口余量重复计费），引号 `“”‘’`、书名号、括号不计（本地约定）；语速常数对白 `h3_speak` 4.8 字/s、心声 `inner_vo` 5.4 字/s（来源：本地即梦成品画布与连拍分镜对标校准 2026-12-01）；停顿常数 0.10s/句中标点。
- 一条台词 = 分镜的一个 `dialogue`（一个台词 ID），可含多句。
- 带入文字 `R_i`：上一镜拆句后顺延到本镜的文字（可能来自不止一条台词）；`carry_i = t(R_i) + 收口余量 0.25s`，从本镜切点起立即接续，不计起势余量；无带入时为 0。
- 本镜自有台词 `own_i = 起势余量 0.15s + Σ t(本镜各条台词) + 收口余量 0.25s`；本镜无自有台词时 `own_i = 0`。
- `speech_i = carry_i + own_i`；本镜语音序列 = `R_i` 在前、自有台词在后。
- 标点估算时刻 `τ(p)`（从本镜起点计）：`R_i` 内的标点 `τ = t(R_i 开头至该标点，含该标点)`；自有台词内的标点 `τ = carry_i + 0.15 + t(本镜自有台词开头至该标点，含此前各条台词与该标点)`。

**② 生成窗口 `gen_i`**（段内逐镜，按序取第一条命中）：
1. `speech_i ≤ edit_i`（实剪可用窗口；R 段 Shot 1 判语音能否在实剪窗口内说完时须扣除段头裁切 `head_trim`，即拿 `speech_i` 对齐 `edit_i` 而非 `edit_i + lead_i`，避免段首裁头后微截断尾字；其余镜 `lead_i = 0` 故 `edit_i = base_i`）→ `gen_i = base_i`。
2. `speech_i > edit_i`，本镜不是段末镜，且本镜语音序列中存在**可拆标点** → `gen_i = base_i`（本镜窗口不拉长）；在**最后一个**可拆标点处拆开，其后全部文字成为 `R_{i+1}`，拆点两侧各放一个 `<scenetrans>`（官方存档 base-en:142；放置位置见第九章 H1）。可拆标点须同时满足：
   - a. `τ(p) ≤ edit_i`；若拆点之后已无后续自有台词（本镜 `own_i = 0`），或拆在 `R_i` 句末使 `R_i` 整段留在本镜，则须计入收口余量 `0.25s`（`τ(p) + 0.25 ≤ edit_i`），确保 `carry_i` 本身不超实剪窗；
   - b. 其后本镜语音序列仍有文字（本镜最后一条台词的句末终结标点不作拆点）；
   - c. 拆点之后紧接的那条台词，计入下一镜后所落镜数 ≤3（一条台词最多跨 3 镜，含开口镜；用户拍板 2026-12-01 决定 15）；
   - d. **硬禁令（禁止顶飞自有画内 `h3_speak`）**：严禁拆点落在两条台词之间（或 `R_i` 与自有台词之间、及前句内部）而将本镜任何一条**说话人在画内（`speaker ∈ characters[]`）的自有 `h3_speak` 开口对白**整条顺延到下一镜（尤其下一镜不含该说话人时）；遇此情况禁止在此拆句，转入第 3 条直接拉长本镜 `gen_i = lead_i + speech_i`（触发 Gate 11 检查/回退 Stage 2），绝不把当面开口对白挤成下镜画外音。
3. 其余情况（本镜是段末镜；或无可拆标点——含因禁止顶飞自有画内 `h3_speak` 而不可拆；或顺延文字所属台词已落满 3 镜）→ `gen_i = lead_i + speech_i`（拉长本镜，R 段 Shot 1 保留段头裁切 `lead_1` 后接完整 `speech_1`）：
   - **仅当下一镜为纯静场（`audio_mode ∈ {sfx, lcut_cover}`）且满足 `lcut_tail_sec <= next_edit_sec`** 时，允许剪辑层 L-cut 顺延：在镜级记录 `lcut_tail_sec = round(speech_i - edit_i, 3)`，本镜画面按 `edit_i` 实剪，后期把 `lcut_tail_sec` 音频尾巴铺到下一镜画面下；
   - **若下一镜本身有台词/心声（`h3_speak` / `inner_vo`）、已无下一镜（无法 L-cut），或 `lcut_tail_sec > next_edit_sec`（超出下一静场镜长度，防声尾撞进再下一镜台词）**：**Gate 11 直接报 FAIL（不再静默告警放行）**，强制回退 Stage 2 调大 `edit_sec` 或拆镜/拆台词；且非 L-cut 有声镜的实剪窗 `keep_to_frame` 必须覆盖 `speech_i` 完成点（见本节④）。
- 仅当拆点使本镜某条自有 `inner_vo`（或本镜原本即画外台词）整条顺延到下一镜时，保留编译告警；自有画内 `h3_speak` 顺延已由条件 `d` 硬禁止。
- 跨切由编译器按估时自动判定，分镜不设专门字段：长台词完整写在开口那一镜的 `dialogue` 里即可（Hat2 第三节）。心声持续时画面切给听者反应是本剧的喜剧引擎，跨 3 镜即为此设计（决定 15）。
- R 段 Shot 1：台词起点必落在裁切区 `head_trim` 之后；判语音能否在实剪窗口内说完时须扣除段头裁切 `head_trim`（即拿 `speech_1` 对齐 `edit_1` 而非 `edit_1 + lead_1`，避免段首裁头后微截断尾字）；Shot 1 不接收带入文字（台词不跨段）。
- F 段为无台词单镜：`gen_1 = edit_1`。
- **试并与段末判定**：分段扫描（第 3 节）试并候选镜 k 时，以 k 为段末，从 Shot 1 起整段重算本节 ①–③；若并入后超 `MERGE_CAP_FRAMES`（243f，且不满足第 3 节孤岛吸收条件，或超 260f）或命中第 3 节任一断段条件，段落回到上一次被接受的结果——那次正是以 k−1 为段末算出、已满足上限，因此无需二遍试并；k 开新段，不接收带入文字。

**③ 帧与切点**：
- 每镜生成帧 `gf_i = ceil(gen_i × 24)`；切点帧 `cut_frame_i = Σ_{j<i} gf_j`（`cut_frame_1 = 0`，`[Shot 1]` 不写时间戳）；时间戳 `cut_ts_i = cut_frame_i ÷ 24`，格式化为 `MM:SS.mmm`（官方存档 base-en:86-89）。
- 段帧数 `length_frames` = ≥ `Σ gf_i` 的最小合法网格值（≥124）；差额全部加给最后一镜（尾部留白，后期裁掉）；段时长 `T = length_frames ÷ 24`。

**④ 实剪窗口**（后期取画面；段卡写入 `keep_from_frame`、`keep_to_frame` 与可读区 `keep_window`）：
- R 段 Shot 1：`keep_from_frame = head_trim`（无首帧段 `0`），裁掉段头第 0→1 帧明暗跳变（用户拍板 2026-12-01）；R 段 Shot 2..N：`keep_from_frame = cut_frame_i`。
- **非 L-cut 有声镜 `keep_to_frame` 护栏**：常规且 `speech_i ≤ edit_i` 时取 `keep_from_frame + ceil(edit_i × 24)`；**非 L-cut 的有声镜必须能覆盖本镜实际所含台词的完成点**（未拆镜超窗时即 `keep_to_frame ≥ keep_from_frame + ceil(speech_i × 24)`，R 段 Shot 1 已扣除 `head_trim` 即 `keep_from_frame = head_trim`，绝不允许编译出「`gen_sec` 拉长了但 `keep_to_frame` 照旧一刀切掉半句台词」的截断产物；且不可拆超窗非 L-cut 镜同时触发 Gate 11 硬报错回退 Stage 2）。
- **L-cut 顺延镜**（仅当 `speech_i > edit_i`、下一镜为 `sfx` / `lcut_cover` 且满足 `lcut_tail_sec <= next_edit_sec`）：画面窗口保持 `[keep_from_frame, keep_from_frame + ceil(edit_i × 24)]`，镜级记录 `lcut_tail_sec = round(speech_i - edit_i, 3)`，后期将音频尾巴铺入下一镜画面下。
- F 段：**尾部窗口** `[T − edit_1, T]`，保留落幅姿态，使下一段复用尾帧作首帧时衔接连续，同时裁掉起势偏慢的头部（用户拍板 2026-12-01 决定 10）。F 段不裁段头。

**其他台词规则**：
- 台词跨**段**边界：整句在前一段内生成完（若 `speech_i > edit_i` 仅在下一镜为 `sfx`/`lcut_cover` 且满足 `lcut_tail_sec <= next_edit_sec` 时走 L-cut `lcut_tail_sec` 顺延，否则 Gate 11 硬报 FAIL），后一段只演听者。
- `<cutoff>` 只用于剧本里被打断、在段尾截断的台词（官方存档 base-en:142）。

### 5. 段内切镜与运镜的分工
- 切镜必须带来新信息；景别或小角度微变用运镜完成（官方存档 base-en:92）。
- 段首镜宜选能建立空间关系的景别（中景/中全景双人），后续镜的站位与视线都以它为参照（参考锚点思想：官方存档 3d-references/shot-table-spec.md:16-21）。段首镜不是建立镜时，**允许但不强制**分镜放宽其景别以交代站位（用户拍板 2026-12-01 决定 13），不改剧情顺序。

---

## 三、图像与音频输入（混合方案 D）

### 1. R 段
| 槽位 | 内容 | 接线 | 提示词中的写法 |
|---|---|---|---|
| `ref_image_0` = `<Picture 1>` | 段首（Shot 1）首帧，704×1248（新抽，或复用上一大动作段尾帧，见第 3 节） | 同时接 `ref_images.ref_image_0` 与 `MiniMaxH3AddGuide(frame_idx=0)` | 独立条目 `<Picture 1> is the first frame of [Shot 1], showing ...`（官方存档 ref-en:62-66）；正文 `[Shot 1] The shot begins from <Picture 1>, ...`（官方存档 ref-en:251） |
| `ref_image_1..3` = `<Picture 2..4>` | 本段出场角色（段内各镜 `characters[]` 并集）的**单人半身定妆图**（按服装状态选图，按首次入画顺序）；4 视图母版只用于生图，不进视频参考槽 | `ref_images.ref_image_1..3` | **不单列 Picture 条目**，只在 `<Subject N>` 定义里引用（官方存档 ref-en:68）；retention 写 `fully_preserved`（官方存档 ref-en:165） |
| `ref_audio_0..2` = `<Audio 1..3>` | 每位说话人挂其唯一固定参考音 `voice_<角色key>.wav`（Stage 0 选角定音色，用户拍板 2026-12-01）；情绪由 `«delivery»` 描述承担；**无人开口的 R 段不挂**（用户拍板 2026-12-01） | `ref_audios.ref_audio_k` | `<Audio k> is the voice-timbre reference for <Subject N> (Sx).`（官方存档 ref-en:103）；retention `reference`（官方存档 ref-en:204） |

- 每段总图数 ≤4（拍板值，低于官方 9 张上限，官方存档 README:85）。
- 段内后续镜头（Shot 2..N）**只靠文字**：每镜首次提到某角色时重述其关键外观与画面位置（官方存档 ref-en:246）。
- **按服装状态选半身图**（用户拍板 2026-12-01）：外观有肉眼可见变化（如墨染外袍、敞襟）时，Stage 0 出单人半身定妆变体图 `char_<key>_half_<costume_state>.png`（命名见 Hat0）；分段脚本按 `state_ledger.costume_state` 覆盖范围选图，无变化挂基础图 `char_<key>_half.png`；同段每角色只挂 1 张，段内服装状态变化由脚本以 `costume_change` 断段（第二章第 3 节第 9 条；决定 17）。变体缺失登记 Stage 0 补抽（`UPSTREAM_STAGE_0`）；retention 维持 `fully_preserved`（官方存档 ref-en:165）。
- **角色与场景标准文本**（用户拍板 2026-12-01 决定 12）：每个角色的 `voice_desc`（声音身份）、按服装状态的 `traits`（外观）与代词 `pronoun`（`he` | `she`），以及每个场景的英文名 `env_zones.<key>.name_en`（填 `{env_name_en}`）与场级光效基线 `lighting_baseline`，由 Stage 0 Hat0 写进 `series_bible.json`，编译器按本段服装状态与场次取用并拼进段卡与格式层，写词 Agent 原样使用，跨段措辞/光效一致；冷审归 Reviewer Stage 0 第 7 项。
- **无首帧段**（导演 HITL 删图后，`first_frame_mode = env_plate`；判定见第二章第 3 节）：`<Picture 1>` 改为按 `cam_view`（`0|180|90`，与 `axis_side` 解耦）选的场景空镜 `env_<场景>_<day|night>_<0|180|90>.png`（分别对应 `ENV_0`/`ENV_180`/`ENV_90`），只作 `reference generation`（图只提供环境指导、不充当具体帧，官方存档 ref-en:135），在环境 `<Subject N>` 定义里引用、不单列 Picture 条目（官方存档 ref-en:37、ref-en:68）；不接 AddGuide、`head_trim_frames = 0`（`lead_1 = 0`）；summary 前缀去掉 `keyframe completion`（官方存档 ref-en:134-141）。完整模板见第四章第 2 节。段字段 `first_frame_mode`：`extract`（新抽首帧）| `reuse_last`（复用 F 段尾帧，第 3 节）| `env_plate`（无首帧段）；前两种带 AddGuide 首帧锁并裁段头（本规范约定）。
- 首帧必须与画布同比例出图：AddGuide 对图像做 center 裁切（官方存档 nodes:239），比例不一致会导致第 0 帧构图与提示词描述错位。

### 2. F 段
- `first_frame + last_frame`（FL2VA 首行）（官方存档 base-en:16-26、nodes:162-171）。单首帧 I2VA 不作常规路由（用户拍板 2026-12-01）。
- F 段只用于无台词的大幅动作，因此不写台词；喊叫、喘息等非语言人声写在拟音里（官方存档 base-en:154）。带台词的大幅动作走 R 段单镜。
- 角色外观靠首尾帧 + 文字，不挂半身定妆图（`MiniMaxH3ImageToVideo` 只有 first/last 图像口，官方存档 nodes:149-150）。
- 实剪取尾部窗口 `[T − edit_1, T]`（第二章第 4 节④；用户拍板 2026-12-01 决定 10）：关键动作与落幅都落在尾部 `edit_1` 秒内，段卡标出保留窗口起点。

### 3. 大动作段之后的首帧复用（用户拍板 2026-12-01）
- 大动作段的下一镜必开新段。**仅当上一段为 F 段**（无台词大动作，有尾帧图），且下一镜承接结束姿态、机位与物理朝向不变（`subject`、`env_zone`、`shot_size`、`camera_height_angle`、`composition_type`、`axis_side`、`cam_view` 与大动作镜一致，分镜填 `keyframe: none`）→ 直接复用 F 段尾帧图作新段 `<Picture 1>`，不新抽图。编译器把该镜改写为 `keyframe=first`、`keyframe_reason=length_split`、`keyframe_source=reuse_last`，段落表记 `first_frame_from = "<大动作镜号>:last"`、`first_frame_reuse = true`（`first_frame_mode = reuse_last`）；待抽图清单登记 `source = reuse_last`。F 段实剪取尾部窗口，保留的末帧正是复用的尾帧姿态。
- 其余情况（机位或主体变化；或上一段为 R 段大动作单镜，无尾帧图）→ 编译器改写为 `keyframe=first`、`keyframe_reason=length_split`、`keyframe_source=script_after_big_action`，正常抽首帧。
- 这与经验库「尾帧接力必断片」（本地实证 经验库:213-215）不冲突：该案例的问题是上镜尾帧里没有下镜主体/机位；复用条件正是主体与机位一致。

---

## 四、提示词结构（格式层，由脚本拼装）

下文 `{...}` 为脚本字段，`«...»` 为写词 Agent 槽位（槽位定义见第五章）。

### 1. R 段六段式模板
```text
subject_definitions:
<Picture 1> is the first frame of [Shot 1], showing «picture1».
<Subject 1> is «who», as shown in <Picture 2>, with {traits}.
<Subject 2> is «who», as shown in <Picture 3>, with {traits}.
<Subject 3> is the {env_name_en} environment in <Picture 1>, featuring «environment».
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).
<Audio 2> is the voice-timbre reference for <Subject 2> (S2).

summary:
[keyframe completion + reference generation + audio reference] «summary» <Picture 1> anchors the first frame of [Shot 1], {half-body pictures} define the appearance of {subjects}, and {audios} provide the voice timbres of {speakers}.

retention_analysis:
<Picture 1> ([Shot 1] first frame): fully_preserved - the opening composition, character positions, lighting, and layout of [Shot 1] match <Picture 1>.
<Subject 1> (appears in {shot list}): fully_preserved - the identity, {traits} are retained.
<Subject 3> (appears in {shot list}): fully_preserved - «environment» are retained.
<Audio 1>: reference - the speech of <Subject 1> follows <Audio 1>'s voice timbre without copying the original signal.

detailed_description:
The target video is in {style_lock} style. «look»
[Shot 1] The shot begins from <Picture 1>, «framing». «camera» «beats»
[Shot 2] At {MM:SS.mmm}, the camera cuts to «framing». «camera» «beats»

overall_soundscape:
«soundscape»

non_diegetic_music:
N/A
```
要点与出处：
- 六段顺序与段名固定（官方存档 ref-en:13-22）；段名独占一行、段间空行（官方存档 ref-en:311-338；reproducible-768p-ref2va-request.sh:13）。
- 主体编号：角色按段内首次入画顺序（逐镜读 `characters[]`，镜内按列表顺序）；环境主体排在角色之后（一个参考素材可提供多个主体，官方存档 ref-en:48）。全段画外的说话人（段内任何镜的 `characters[]` 都不含他）不建 `<Subject N>`、不挂半身图，按第 4 节「全段画外说话人」处理（官方存档 ref-en:41、ref-en:100、ref-en:266）。
- retention 中角色行的 `{shot list}` = `characters[]` 含该角色的镜（按段内 `[Shot N]` 编号）；环境主体行列段内全部镜（官方存档 ref-en:155-207）。
- 说话人编号 `(Sx)` 按段内真实发声顺序分配（官方存档 ref-en:278），可与 `<Subject N>` 序号不同。
- summary 前缀：有台词时 `[keyframe completion + reference generation + audio reference]`；无人开口的 R 段（不挂参考音）去掉 `+ audio reference`，`subject_definitions` 与 retention 中不出现 `<Audio>` 条目；无首帧段去掉 `keyframe completion +`（官方存档 ref-en:134-141）。summary 不引入新标签（官方存档 ref-en:147）。
- retention 不写 `(Sx)`（官方存档 ref-en:278）。
- 风格句在 `[Shot 1]` 之前（官方存档 ref-en:236-240）；画风只写 `style_lock`，不附加 `cinematic`（官方存档 h3-skill:39；画风词必须在场：本地实证 经验库:199-203）。
- `non_diegetic_music: N/A`：生成阶段不出配乐，配乐在 Stage 7 统一铺（官方存档 base-en:162 的 N/A 用法）。
- `{traits}` 与说话人首次发声的 `{voice_desc}` 由编译器从 `series_bible.json` 标准文本取用（按本段服装状态选 `traits`），写词 Agent 不填这两项（用户拍板 2026-12-01 决定 12）。`{env_name_en}` 取 `series_bible.json` 的 `env_zones.<key>.name_en`（Hat0 产出，英文场景名词，如 `bedchamber`；冷审归 Reviewer Stage 0 第 7 项）。

### 2. R 段无首帧模板（挂场景空镜）
导演 HITL 删图后形成的无首帧段，`<Picture 1>` 是按 `cam_view`（`0|180|90`，与 `axis_side` 解耦）选的场景空镜，只作环境参考，不充当任何具体帧（官方存档 ref-en:135）。与第 1 节模板相比：删除 `<Picture 1> is the first frame ...` 条目，空镜改在环境 `<Subject N>` 定义里引用（官方存档 ref-en:37、ref-en:68）；summary 去掉 `keyframe completion +` 与首帧锚定句（官方存档 ref-en:134-141）；retention 删除 `<Picture 1>` 首帧行；`[Shot 1]` 删除 `The shot begins from <Picture 1>,`，由 «framing» 直接给出完整开场画面（景别、机位、每个角色的左右位置与朝向、地标）。
```text
subject_definitions:
<Subject 1> is «who», as shown in <Picture 2>, with {traits}.
<Subject 2> is «who», as shown in <Picture 3>, with {traits}.
<Subject 3> is the {env_name_en} environment shown in <Picture 1>, featuring «environment».
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
[reference generation + audio reference] «summary» <Picture 1> defines the environment of <Subject 3>, {half-body pictures} define the appearance of {subjects}, and {audios} provide the voice timbres of {speakers}.

retention_analysis:
<Subject 1> (appears in {shot list}): fully_preserved - the identity, {traits} are retained.
<Subject 3> (appears in {shot list}): fully_preserved - «environment» are retained.
<Audio 1>: reference - the speech of <Subject 1> follows <Audio 1>'s voice timbre without copying the original signal.

detailed_description:
The target video is in {style_lock} style. «look»
[Shot 1] «framing». «camera» «beats»
[Shot 2] At {MM:SS.mmm}, the camera cuts to «framing». «camera» «beats»

overall_soundscape:
«soundscape»

non_diegetic_music:
N/A
```
- 无人开口的无首帧段再去掉 `+ audio reference` 与全部 `<Audio>` 条目，summary 前缀为 `[reference generation]`。
- 槽位 `picture1` 留空字符串；`[Shot 1]` 后的 «framing» 由脚本把首字母改大写；Shot 1 的站位以 `scene_axes.facing_lock` 为准（官方存档 3d-references/shot-table-spec.md:16-21）。正例见正例集正例 4。
- 风险：空镜被当首帧锁死或诱发分身，见分段规则 T2。

### 3. F 段模板
```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the {S.SS}-second mark of the target video.

integrated_multimodal_description: [Shot 1] {style_lock}, «framing» begins in the position and framing established by Picture 1. «camera» «beats» {settle clause}

overall_soundscape: «soundscape»

non_diegetic_music: N/A
```
- 首尾双帧首行：官方存档 base-en:25（此句标签不带尖括号）；`{S.SS}` 取段时长秒数 `T`（官方实例 8s 段写 8.00，官方存档 base-en:201）；空行规则官方存档 base-en:34。
- 正文开场句按官方 FL2VA 实例：`[Shot 1] <风格>, <主体> begins in the position and framing established by Picture 1`（官方存档 base-en:203），F 段 «framing» 因此写成**以主体开头**的名词短语（谁、在画面哪里、景别与机位）；正文引用首尾帧一律用裸 `Picture 1` / `Picture 2`，与首行一致（官方存档 base-en:201-203）。
- `{settle clause}` 主谓一致由脚本控制（官方存档 base-en:203）：
  - 复数主体（F 镜 `characters[]` ≥2 人）：`They settle into the pose, spacing, and composition established by Picture 2 at the end of the shot.`
  - 单数主体：`{Settle_subject} settles into the pose, spacing, and composition established by Picture 2 at the end of the shot.`，其中 `{Settle_subject}` 按 F 镜 `characters[]` 与主体类型取：恰 1 人 → 该角色 `pronoun` 首字母大写（`He` / `She`）；0 人（单件道具/局部主体）→ `It`，环境/群景主体 → `The shot`（严禁出现 `They settles`）。
- 单首帧首行 `For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.`（官方存档 base-en:16-19；reproducible-768p-fl2va-request.sh:12-13）只在 F 段尾帧缺失的例外情况下使用，常规 F 段一律首尾双帧（用户拍板 2026-12-01）。
- 风格与初始构图写在 `[Shot 1]` 开头（官方存档 base-en:78）。

### 4. 发声句式（脚本按段卡展开 `{{Lk}}` 占位符）
记号：「在画内」= 说话人在本镜 `characters[]` 中（第二章第 3 节）；「人脸入画」= `face_visible != false`（默认 `true`；纯局部/手部微距如 `insert_macro` 人脸未入画时为 `false`）；▲ = 首次发声插入语 `{voice_desc} whose timbre follows <Audio k>,`，只在该说话人本段首次发声处出现，脚本补齐前后逗号与空格；`{Voice_desc}` = `voice_desc` 句首字母大写（`A/An ...`）；`{pron}` = 说话人 `pronoun` 的所有格（`he` → `his`，`she` → `her`，取自 `series_bible.json`）。

| 场景 | 脚本输出句式 | 出处 |
|---|---|---|
| 画内开口 | `<Subject N> (Sx)▲ «delivery», <d>[Chinese] 原文</d>` | 官方存档 base-en:129-132、ref-en:263、ref-en:330 |
| 画外开口（说话人是本段主体，本镜不在画内） | `<Subject N> (Sx), off-screen,▲ «delivery», <d>[Chinese] 原文</d>` | 官方存档 ref-en:266、base-en:129 |
| **心声**，说话人在画内且人脸入画（`face_visible = true`） | `<Subject N> (Sx),▲ «delivery», says in an off-screen voiceover: <d>[Chinese] 原文</d> while {pron} lips remain completely closed.` | 官方存档 base-en:136-139、ref-en:266 |
| 心声，说话人不在画内 或 纯局部/手部微距无脸镜（`face_visible = false`） | `<Subject N> (Sx),▲ «delivery», says in an off-screen voiceover: <d>[Chinese] 原文</d>`（**省略闭唇从句**：微距无脸镜防幻生人脸；画内另有他人人脸时，其嘴唇闭合状态由 beats 交代，见第九章 H9） | 官方存档 base-en:136 |
| 跨切首段 | 按上面四行之一起句，`<d>` 内以 `<scenetrans>` 收尾，`</d>` 后接：台词 `and {pron} line continues seamlessly across the cut.`；心声在画内且人脸入画 `while {pron} lips remain completely closed, and the voiceover continues seamlessly across the cut.`；心声不在画内或 `face_visible = false` `and the voiceover continues seamlessly across the cut.` | 官方存档 base-en:136-142 |
| 跨切中段（一条台词跨 3 镜时的第 2 镜） | 起句：台词 `<Subject N> (Sx) continues,`（不在画内写 `continues off-screen,`）；心声 `<Subject N> (Sx) says in an off-screen voiceover:`。`<d>[Chinese] <scenetrans>中段，<scenetrans></d>`，其后心声在画内且人脸入画先接 `while {pron} lips remain completely closed,`，再接 `carrying over from the previous shot and continuing seamlessly across the next cut.` | 官方存档 base-en:142；用户拍板 2026-12-01 决定 15；H1、H21 |
| 跨切末段 | 起句同中段；`<d>[Chinese] <scenetrans>末段。</d>`，其后心声在画内且人脸入画先接 `while {pron} lips remain completely closed,`，再接 `carrying over from the previous shot.` | 官方存档 base-en:136-142 |
| 段尾截断 | `... <d>[Chinese] 被打断的半句<cutoff></d>` | 官方存档 base-en:142 |
| 全段画外说话人（段内任何镜的 `characters[]` 都不含他，无 `<Subject N>`） | `<Audio k> is the voice-timbre reference for {voice_desc} (Sx).`；首次发声：**心声**写 `{Voice_desc} (Sx), whose timbre follows <Audio k>, «delivery», says in an off-screen voiceover: <d>[Chinese] 原文</d>.`（句首大写、保留 `whose timbre follows <Audio k>`、去除重复 `, off-screen,`、补结尾句号）；**`h3_speak` 非心声画外**写 `{Voice_desc} (Sx), off-screen, whose timbre follows <Audio k>, «delivery», <d>[Chinese] 原文</d>.`；后续发声/跨切以 `{Voice_desc} (Sx)` 替代 `<Subject N> (Sx)` | 官方存档 ref-en:100、ref-en:266、ref-en:256 |

- 首次发声的 `{voice_desc}` 取自 `series_bible.json`，必含年龄、性别、音高、音色、语速，以 `voice` 收尾以便接 `whose timbre follows <Audio k>`（Stage 0 由 Hat0 产出登记，用户拍板 2026-12-01 决定 12）；`«delivery»` 写本句语气与语速：对白以 `says in … tone` 句式交代，心声只写语气形容词短语（脚本已接 `says in an off-screen voiceover`）（官方存档 base-en:129）。
- `<d>` 内：汉字逐字照抄分镜台词；装饰标点（`……`、`——`、`～`、`？！`）规范为基本标点；**非 `<scenetrans>` / `<cutoff>` 收尾的完整台词，句尾 `……` 或遗留裸逗号 `，` 自动规范为 `。`**（确保以 `。！？` 收尾，严格遵循官方存档 ref-en:274）。表演、气口写在 `<d>` 之外（官方存档 base-en:129）。
- 心声：删除 v2.1 的 `intimate inner-monologue voiceover` 自造句式，统一用上表官方原句。

### 5. 篇幅
- R 段 `detailed_description`：350–500 英文词（官方存档 ref-en:242）；对白密集时以完整覆盖台词时间线为准；格式层约占 80–120 词，创作槽位约 250–400 词。本地计数口径：不计 `<...>` 标签、`(Sx)`、`[Chinese]`、`[Shot N]`，`<d>` 内每段连续中文计 1 词（官方未定义口径，此为本地约定）。正例见 `standards/exemplars/h3_prompt_exemplars.md`（v3.3 按本地口径复算：正例 1 约 494 词、正例 2 约 493 词）。
- F 段：不设人为上限，以逐秒覆盖全时长为准；参照官方 FL2VA 8s 实例正文约 530 词（官方存档 reproducible-768p-fl2va-request.sh:13）。
- 删除 v2.1/门禁的「450/260 词上限」与经验库「≤100 词」：与官方存档 ref-en:242 及官方实例冲突。

---

## 五、职责切分：脚本 vs 写词 Agent

### 1. 分工表
| 内容 | 负责方 | 依据 |
|---|---|---|
| 分段、帧数、切点、`[Shot N] At MM:SS.mmm` 时间戳 | 脚本（compile） | 第二章 |
| F 段首行对齐句、段名、空行、段落顺序 | 脚本 | 官方存档 base-en:16-48、ref-en:13-22 |
| `<Picture>/<Subject>/<Audio>` 编号与绑定、`(Sx)` 分配 | 脚本 | 官方存档 ref-en:35、ref-en:278 |
| summary 任务前缀与参考关系句、retention_analysis 全段 | 脚本 | 官方存档 ref-en:121-207 |
| 风格句 `The target video is in {style_lock} style.` | 脚本 | 官方存档 ref-en:236 |
| `[Shot 1] The shot begins from <Picture 1>,` 与 `the camera cuts to` | 脚本 | 官方存档 ref-en:251、base-en:92 |
| `<d>` 内逐字原台词、`<scenetrans>/<cutoff>`、心声固定句式、跨切延续短语 | 脚本 | 官方存档 base-en:129-142 |
| `non_diegetic_music: N/A` | 脚本 | 官方存档 base-en:162 |
| 角色标准外观 `traits`（按服装状态）、声音身份 `voice_desc`、代词 `pronoun`；场景英文名 `env_zones.<key>.name_en` | `series_bible.json` 标准文本（Hat0 产出）→ 脚本下发 | 官方存档 ref-en:246、base-en:129；用户拍板 2026-12-01 决定 12 |
| 画内/画外判定、`<Subject N>` 挂图与 retention 镜表 | 脚本按分镜 `characters[]` | 官方存档 ref-en:155-207、ref-en:266 |
| 主体身份短语（who）、环境特征、首帧画面描述 | Agent | 官方存档 ref-en:37、ref-en:246 |
| 每句语气语速（delivery） | Agent | 官方存档 base-en:129 |
| 逐镜表演时间线（beats）、景别构图（framing）、运镜句（camera） | Agent | 官方存档 3d-references/shot-table-spec.md:23-28、base-en:94-123 |
| 光线色彩句（look）、声场（soundscape）、summary 剧情句 | Agent | 官方存档 base-en:154、ref-en:123 |

### 2. 槽位清单（Agent 输出 JSON，每段一份）
```json
{
  "segment": "EP02_G03",
  "look": "一句：光源、时段、主色与材质",
  "picture1": "名词短语：段首首帧里有什么、谁在哪（无首帧段留空字符串）",
  "environment": "名词短语：环境固定地标与材质",
  "subjects": {"<char_id>": {"who": "名词短语"}},
  "lines": {"L1": "对白：says in … tone 句式；心声：语气形容词短语"},
  "summary": "一句：段内发生了什么（可用段卡给定的 <Subject N> 标签）",
  "shots": [
    {"shot": "S07", "framing": "景别 + 机位 + 主体位置 + 背景地标", "camera": "一句运镜", "beats": ["逐秒表演句，台词处放 {{L1}}"]}
  ],
  "soundscape": "1–4 句",
  "upstream_flags": [{"shot": "S07", "issue": "一句原因"}]
}
```
- 段卡由编译器提供：段类型（R 有声 / R 无声 / R 无首帧 / F）、镜号、切点、生成/实剪时长与实剪窗口 `keep_window`（R 段 Shot 1 已含 `head_trim`，无首帧段为 0；F 段为尾部窗口）、场级光效基线 `lighting_baseline`、每镜画内角色（`characters[]`）、出场角色及其 `<Subject N>` 标签与所挂半身定妆图（含服装状态变体）、每个角色的标准 `traits` 与说话人的标准 `voice_desc`（取自 `series_bible.json`）、说话人 `(Sx)` 及其在各镜画内/画外、台词 ID 与原文（含编译器拆出的跨切各段）、上一段结束状态、首帧来源（新抽 / 复用尾帧 / 无首帧空镜，`cam_view` 朝向）、`camera_move`、拟音清单（逐镜汇总分镜 `sfx_events`，标明所属镜号）。无人开口段 `lines` 为空对象。**严禁向段中 `keyframe=none` 镜下发旧 `kf_prompt_ref`**（防旧静态首帧提示词误导写词 Agent）。
- `lines` 只为每条台词（含跨切台词的首段）建条目；跨切中段、末段沿用首段的说话方式，不单独建条目。
- `upstream_flags`：每项 `{"shot": 镜号, "issue": 一句原因}`，记首帧/段卡与本段动作相矛盾之处；无则 `[]`。主调度把它随槽位交给 Stage 5 冷审，冷审核实后按 Reviewer B4 / 权责红线归因（`UPSTREAM_STAGE_4` / `UPSTREAM_STAGE_2` / `UPSTREAM_COMPILER`）并登记回退（本规范约定）。
- Agent 文本里可以使用段卡给定的 `<Subject N>` 标签和 `{{Lk}}` 占位符；其余格式层由脚本生成。脚本拼装后对最终提示词做哈希，门禁校验「最终提示词 = 槽位 + 模板」，以此判定格式层未被手改。

---

## 六、创作槽位的写法依据（给冷审与维护者）

1. **逐镜表演时间线与实剪窗口落点**：参照官方 3D 动画流程的逐秒指令，每一秒覆盖五要素——动作/姿态/表情、运镜、空间位置、声音事件、交接到下一秒或下一镜（官方存档 3d-references/shot-table-spec.md:23-28、:38-39、:65）。正文用散文时序短语（"In the first second"、"Over the next two seconds"）组织，与官方正文实例一致（官方存档 reproducible-768p-fl2va-request.sh:13 "Early in the clip"、"As the clip progresses"）；是否可直接写 `0–1s` 标签见第九章 H10。**实剪窗口落点硬规**：R 段短镜（`gen_sec > edit_sec`）须把全部核心动作、关键道具显露与 `{{Lk}}` 锚定在段卡实剪窗口 `keep_window` 内（台词最晚在窗口前半段开口），多余尾部只写姿态保持与余韵；F 段把核心冲突动作起手写在尾部保留窗口起点之后 ≥0.2s。
2. **首帧起势**：Shot 1 先确立首帧里的风格、主体、构图与场景锚点，再写下一步动作（官方存档 base-en:54-56）。
3. **听者**：多人镜每秒交代说话人嘴部开合（官方存档 3d-references/shot-table-spec.md:44，原文针对说话人/旁白口型）；听者特写遇画外心声或他人对白**全程闭唇**（`lips pressed together`），严禁写 `lips parted` / `about to speak`——延伸到听者为本地约定，参照官方「画外音时画内人物闭唇」写法（官方存档 base-en:136）。纯局部/手部微距无脸镜（`face_visible = false`）不写本人闭唇词防幻生人脸。
4. **运镜**：类型 + 必要时的幅度/速度，写成自然动作句（官方存档 base-en:94-123）；与分镜 `camera_move` 一致。禁用 `briskly`、`at normal speed`、`at normal real-time pace` 等多余副词：官方明确正常速度通常省略（官方存档 base-en:96）。
5. **拟音与声场**：分镜每镜 `sfx_events`（Hat2 第三节）经编译器汇入段卡拟音清单，写词 Agent 按发生时刻写进 beats，作为画内声音事件（官方存档 base-en:46、ref-en:7）；`overall_soundscape` 只写环境底噪、物理动作声与非语言人声，严禁写 `question / order / command / dialogue` 等对白行为词（官方存档 base-en:154）。
6. **具体词**：用可见可听的具体名词与动词，空泛词（`cinematic`、`beautiful`、`stunning`、`epic`、`masterpiece`、`dramatic`）不进正文（官方存档 h3-skill:39）。
7. **后续镜角色重述与光效基线**：Shot 2..N 首次提到角色时必从段卡标准 `traits` 中原样摘取 **≥2 个**外观短语，配画面左右位置、视线方向，以弥补后续镜无图（官方存档 ref-en:246；轴线守约见第九章 H6；用户拍板 2026-12-01 决定 12）；`look` 与画面光线描写严格沿用段卡 `lighting_baseline` 保持同场光效一致。
8. **正向表述**：正文用肯定句描述应该出现的状态，禁用 `no / not / never / without` 等否定词（本地实证 经验库:187-188、经验库:205-207）；喊叫类台词写响亮清晰的声音质感（本地实证 经验库:176-185）。
9. **画内文字**：英文双引号原文（官方存档 base-en:146-150）。

---

## 七、采样与工程参数

| 参数 | 取值 | 来源 / 状态 |
|---|---|---|
| 画布 | 704×1248（竖屏） | 本地配置；官方默认短边 768（官方存档 README:75、nodes:33-34），见第九章 H11 |
| 帧数 | 124–362，目标 6–10s，常规合并上限 243f（孤岛吸收 260f） | 官方存档 nodes:122；用户拍板 2026-12-01 |
| 段头裁切 `head_trim` | 带 AddGuide 首帧锁的 R 段 6 帧（0.25s）；无首帧段与 F/S 段 0 | 用户拍板 2026-12-01（裁头处理）；取值待实测 H16 |
| SigmaShift | Ref2VA `12.0 / 3.0` | 官方存档 nodes:430-431 默认值 |
| SigmaShift FL2VA | `10.0 / 3.0` | 本地配置（cloud_batch_minimax_h3_r2v.py:428），无对照实测，见 H12 |
| 采样器 / 调度器 | `res_multistep` + `beta`，20 步 | 本地配置；v2.1 称「官方推荐」无存档依据；经验库:168-169 记录的是 `simple` 4/4 正常，见 H12 |
| Guider | `BasicGuider`（CFG=1，无负向提示词） | 本地实现 cloud_batch_minimax_h3_r2v.py:228 |
| 参考图键名 | `ref_images.ref_image_k` / `ref_audios.ref_audio_k` 平铺点号 | 本地实证 cloud_batch_minimax_h3_r2v.py:200-208 |
| AddGuide | 接 `ref_image_0`，`frame_idx=0` | 官方存档 nodes:183-257；本地实现 cloud_batch_minimax_h3_r2v.py:212-225 |
| `ref_image_size` | `match` | 官方存档 nodes:284-285（`max` 身份保真更高但更慢），见 H13 |
| 参考音 | 每角色 1 条固定（Stage 0 选定）；2–15s（官方），本地取 3–6s、48kHz mono PCM、highpass 80Hz、-16 LUFS、前置静音 80ms / 尾缓冲 120ms | 官方存档 README:85；本地经验；用户拍板 2026-12-01（固定参考音） |
| 开机验音 | 新机首跑 A/B 裸 PCM SHA256 比对 | 本地实证 cloud_batch_minimax_h3_r2v.py:437、:558-600 |

---

## 八、旧规则处置表

| v2.1 / 门禁旧规则 | 处置 | 理由 |
|---|---|---|
| 单镜生成、`--pack-cuts` 仅 `h3_speak+lcut_cover ≤5.2s` 双镜 | **删除**，改为段生成（第二章） | 拍板 A |
| 帧网格 73/90/107/124/141/158；Gate 3 帧数 56..175 | **删除**，改 124–362 | 与官方存档 nodes:122 训练区间冲突 |
| 「73f 紧贴实剪」「短镜防稀释」「动作镜 90–107f」 | **删除** | 拍板 A；生成多出部分后期裁 |
| 2-Beat 实时动作密度模板与速度动词库（briskly、at normal real-time pace） | **删除**，改逐秒五要素 | 官方存档 base-en:96、3d-references/shot-table-spec.md:23-28 |
| `intimate inner-monologue voiceover` 心声句、`keeps her lips closed` 作心声标记 | **删除**，改官方原句 | 官方存档 base-en:136-139 |
| 画风句附加 `cinematic` | **删除** | 官方存档 h3-skill:39 |
| 双镜 `<Picture 2>` 作 Shot 2 首帧 | **删除**，改半身定妆图 + 文字 | 拍板 B；本地实证 经验库:166-170 |
| 切点吸附 17m 锚点帧（51/68/85） | **降级** H5 | 无存档依据 |
| Gate 3 词数上限 Ref2VA 450 / FL2VA 260；经验库「≤100 词」 | **删除**，改 350–500 / 不设上限 | 官方存档 ref-en:242 |
| FL2VA 正文「≥3 句」 | **删除**，由逐秒覆盖取代 | 无存档依据 |
| `same_frame_lock ≤1.2s 定格` | **删除** | 最短生成 124f 后不再适用 |
| 尾帧接力 `track 2` | **移出本规范**，由段生成取代 | 本地实证 经验库:213-215 指出其高风险 |
| 连续 ≥3 镜同速推镜即拦 | **降级**为冷审质量项 | 无记录 |
| 纯背影镜禁提五官 | **降级** H14，冷审保留为风险提示 | 无原始复现记录 |
| 室内声场禁室外词 | **保留**（冷审一致性项） | 场景常识一致性 |
| 6/3 段官方结构、`<d>[Chinese]` 洁净标点与逐字保真 | **保留** | 官方存档 ref-en:13-22、ref-en:274、base-en:129 |
| `The shot begins from <Picture 1>` | **保留** | 官方存档 ref-en:251 |
| `non_diegetic_music: N/A` | **保留** | 官方存档 base-en:162 |
| `<Audio>` 用 `reference` 而非 `fully_copy` | **保留** | 官方存档 ref-en:194-204 |
| 画风硬锁 + 真人漂移黑名单 | **保留** | 本地实证 经验库:199-203 |
| 正文零否定词（CFG=1） | **保留**为冷审/门禁项 | 本地实证 经验库:187-188、205-207 |
| 弱气声词拦截 | **保留但收窄**到喊叫/激动台词 | 本地实证 经验库:176-185；官方实例本身用 "breathy"（官方存档 base-en:132），全局拉黑与官方冲突 |
| 参考音情绪同频（按情绪选参考音） | **改**：每角色 1 条固定参考音，情绪交给 `«delivery»` 描述；风险列 H20 | 用户拍板 2026-12-01 |
| Stage 3 scratch TTS 实测 `tts_dur`、实测重跑 Gate 1、带声白板预演、HITL-2B | **删除**，台词时长改字数估算 | 用户拍板 2026-12-01 |
| Vision-First 先看首帧 | **保留**（仅段首帧） | 官方存档 base-en:54 |
| AddGuide 第 0 帧像素锁、平铺点号键、A/B 验音 | **保留** | 第七章 |
| `beta` 调度器「官方推荐」、FL2VA shift 10 | **降级** H12 | 无存档依据 |
| Seedance 逃生舱 | **保留**（S 段） | 官方存档 3d-references/model-selection.md:12 |
| v3 初稿：断段条件「所有道具/文字特写」「`segment_break` 字段」 | **改**：普通道具特写不断段；`segment_break` 退役，改待抽图清单 HITL 增删 | 用户拍板 2026-12-01 |
| v3 初稿：F 段可单首帧 I2VA；分段规则 v1：无开口段走 I2VA | **删除**，无开口段走无声 R 段，F 段首尾双帧 | 官方存档 nodes:149-150；用户拍板 2026-12-01 |
| 分段规则 v1：12s 软上限 | **删除**，改合并上限 243f | 用户拍板 2026-12-01 |
| v3 初稿：母版无服装变体时 `partially_preserved` 文字补救 | **删除**，改服装状态变体图 | 用户拍板 2026-12-01 |
| v3.2：带入的后半句不可二次拆、超出即拉长 | **改**：一条台词最多跨 3 镜，在标点处连续拆句 | 用户拍板 2026-12-01 决定 15 |
| v3.2：无首帧段与「R 段 `head_trim > 0`」「段首镜 `keyframe ≠ none`」门禁并存 | **改**：`first_frame_mode` 决定是否裁头；HITL 删图写 `keyframe_override` | 冷审 P1 修订（本规范约定） |
| v3.3：台词超窗静默告警放行、允许拆点顶飞自有画内 `h3_speak`、全段画外丢 `<Audio k>`、`axis_side` 兼管物理空镜、F 段落幅复数 `They settles` | **改**：不可 L-cut 超窗 Gate 11 硬报 FAIL、`keep_to_frame` 必覆盖台词完成点；禁拆点顶飞自有画内 `h3_speak`；全段画外保留 `whose timbre follows <Audio k>` 与句首大写/句号；`cam_view` 与 `axis_side` 解耦；主谓一致与无脸微距豁免闭唇；增 260f 孤岛吸收与 `lighting_baseline` | EP.01 干跑 + 官方对照冷审（v3.4） |

---

## 九、待实测假设（未证实前按默认值执行，冷审只作风险提示）

| 编号 | 假设 | 默认执行 | 验证方法 |
|---|---|---|---|
| H1 | `<scenetrans>` 放在 `<d>` 内部（前段句尾、后段句首）可被正确解析 | 放在 `<d>` 内部 | 同段同 seed 对比内部/外部两种放置，听切点处是否断句、重复或吞字 |
| H2 | `<cutoff>` 放在 `<d>` 内被打断处 | 放在 `<d>` 内 | 同上 |
| H3 | Ref2VA + AddGuide 第 0 帧锁会产生第 0→1 帧明暗/色偏跳变 | 保留 AddGuide；剪辑裁段头 `head_trim`（用户拍板 2026-12-01）；Gate 4.5 检测裁切点后首 3 帧亮度差 | 开/关 AddGuide 各 5 段，统计首帧 MAD 与亮度跳变 |
| H4 | 单人半身定妆图诱发角色分身/重复出现 | 每段半身定妆图 ≤3 张，每角色 1 张 | 同段「半身定妆图 0/1/2/3 张」对照；经验库:166-170 的鬼影案例混杂了 turbo LoRA 与多构图分镜，不能直接归因于半身定妆图 |
| H5 | 切点吸附到 17m 帧（latent 时间块边界）更干净 | 不吸附，按帧取整 | 同段切点吸附/不吸附对照 dHash 切点锐度 |
| H6 | 后续镜纯文字描述能守住轴线、左右站位与视线（含同侧正反打） | 每镜重述位置与朝向；仅 `axis_side` 变化（越轴）断段，同侧正反打留段内（用户拍板 2026-12-01） | 10 个多镜段统计站位翻转率；翻转率高时把数据呈报导演重议，不自行改断段条件 |
| H7 | API 层「keyframe 与 reference 不可同时用」的限制在 ComfyUI 节点层不成立（节点层 AddGuide 与 minimax_refs 并存，官方存档 nodes:254-256、nodes:379-380） | 并用 | 观察首帧锁是否生效、参考身份是否被削弱；与 Open Platform 结果对照 |
| H8 | 字数估时常数：对白 4.8 字/s、心声 5.4 字/s、停顿 0.10s/句中标点（句末终结标点不计停顿）；余量起势 0.15s、收口 0.25s（来源：本地即梦成品画布与连拍分镜对标校准 2026-12-01） | 采用该值 | ASR 测每句起止时间回归常数；检查句首句尾是否被切、哑卡或拖慢（同分段规则 T11） |
| H9 | 心声说话人不在画内（或纯局部/手部微距 `face_visible = false`）时，省略闭唇从句不会让画内他人张嘴或微距幻生人脸 | 省略，并由 beats 交代画内有脸人物嘴唇闭合状态 | 抽查对口型与微距画面 |
| H10 | 正文写 `0–1s` 一类时间标签会降低质量（经验库:205-207 案例混杂了否定词与假动作） | 用散文时序短语 | 同段两种写法对照 |
| H11 | 704×1248 相比官方默认 768 短边（约 768×1344）损失可接受 | 704×1248 | 同段两种画布对照清晰度与运动 |
| H12 | `beta` vs `simple` 调度器、FL2VA shift 10 vs 12 | 维持现配置 | 同 seed 对照 |
| H13 | 半身定妆图用 `ref_image_size=max` 能显著提升身份保真 | `match` | 同段对照耗时与身份一致性 |
| H14 | 纯背影镜提五官词会诱发回头 | 冷审风险提示 | 对照 |
| H15 | 多说话人段（2–3 条参考音）不会串声 | 每说话人 1 条 | A/B 裸 PCM + 盲听 |
| H16 | 段头裁 6 帧足以去掉 Ref2VA 第 0 帧跳变 | `head_trim = 6` | 统计首 12 帧逐帧亮度差，取跳变收敛帧号 P90（同分段规则 T8） |
| H17 | 无人开口的 R 段（不挂参考音）不会生成无端人声 | 按路由执行 | 抽查音轨 ASR（同分段规则 T5） |
| H18 | 复用 F 段尾帧图作下一段首帧衔接自然 | 按第三章第 3 节 | 对比上段末帧与下段裁头后首帧 dHash/亮度（同分段规则 T9） |
| H19 | 带台词大幅动作的 R 段单镜，用 AddGuide 额外锁末帧（官方存档 nodes:183-257 支持任意 `frame_idx`）能否稳住落幅 | 不锁末帧 | 同段锁/不锁末帧对照 |
| H20 | 每角色 1 条固定参考音 + `«delivery»` 情绪描述能演出段内情绪变化（本地实证 经验库:172-174 记录过情绪不同频致语气跑偏） | 按第 9 条执行 | 同角色平静/暴怒台词各 5 段盲听；跑偏率高时呈报导演（同分段规则 T10） |
| H21 | 一条台词/心声连续跨 3 镜（中段 `<d>` 首尾各一个 `<scenetrans>`，共两次跨切）可被连贯生成，不重复、不吞字 | 按第二章第 4 节执行（用户拍板 2026-12-01 决定 15） | ASR 比对跨 2 镜与跨 3 镜各 5 段的逐字覆盖与切点处停顿（同分段规则 T12） |

---

## 十、需同步的门禁与代码改动清单（只列不改）

### `shared_scripts/compile_episode.py`
1. `FRAME_GRID` 改为 124–362 的 17k+5 全集；删除 `derive_length_frames` 中 73f/90f/107f 下限分支。
2. `auto_pack_dual_cuts` 替换为第二章第 3–4 节与分段规则第三节的分段与切点算法；输出 `segments[]`（字段见分段规则第三节第 7 小节：段号、类型 R/F/S、`has_ref_audio`、`axis_side`、`cam_view`、`lighting_baseline`、`head_trim_frames`、`first_frame_from/first_frame_reuse/last_frame_from`、镜列表、`gen_sec/edit_sec`、`keep_from_frame/keep_to_frame/keep_window`、`lcut_tail_sec`、`cut_frame/cut_ts`、总帧数、出场角色与 `<Subject N>`、按服装状态选的半身图、说话人 `(Sx)`、台词 ID 与拆分、`ref_audios`）与待抽图清单。
3. 分段改为默认开启，触发时机从「Stage 4 之后」前移到 Stage 3「分段编译与参考音挂载」（Stage 4 需要知道段首镜）；`--pack-cuts/--no-pack-cuts` 退役或改为调试开关。
4. 新增「相邻镜无新信息」告警（回退 Stage 2）、R 段 Shot 1 扣 `head_trim` 对齐 `edit_i`、台词超窗不可 L-cut 或 `lcut_tail_sec > next_edit_sec` 硬拦截与 L-cut 记 `lcut_tail_sec`（第二章第 4 节②第 3 条）、非 L-cut 有声镜 `keep_to_frame` 覆盖 `speech_i` 护栏、合并超 243f 写 `length_split`（支持 `<6s` 单镜孤岛吸收至 260f 记 `island_absorb_260f`）、单镜 >243f 告警、>362f 回退 Stage 2；第二章第 4 节唯一算法（校准后字数估时、`gf_i` 取整、自动拆句与 `carry`、条件 `a`/`d` 禁顶飞自有画内 `h3_speak`、实剪窗口含 F 段尾部窗口）；大动作下一镜改写 `keyframe=first` + `keyframe_reason=length_split` + `keyframe_source`（`reuse_last` 仅限 F 段之后）。
5. 新增提示词拼装器（可放在 `patch_episode.py` 或新脚本）：读 Agent 槽位 JSON + 段卡 → 生成最终提示词并写入哈希。
6. 段卡下发：逐镜 `sfx_events` 汇成拟音清单；按服装状态从 `series_bible.json` 取角色 `traits` 与 `voice_desc` 写入段卡与格式层；下发场级 `lighting_baseline`；**严禁向段中 `keyframe=none` 镜下发旧 `kf_prompt_ref`**。
7. Stage 4 引擎路由（与 `kf_qc.py::classify_kf_engine` 同步）：段首 `keyframe_reason ∈ {contact, extreme_angle, prop_detail}` → `seedream55`，其余段首（含 `costume_change`）与 F 段尾帧 → `qwen21`（用户拍板 2026-12-01 决定 11）。
8. v3.3/v3.4 新增：读分镜 `characters[]`（角色数、`char_half[]`、`<Subject N>`、retention 镜表、画内/画外发声句式、`char_debut` 门禁）与 `cam_view`（按 `0/180/90` 选空镜，与 `axis_side` 解耦）、可选 `face_visible`；`costume_change` 断段与 `keyframe_source = script_costume_change`；读镜级 `keyframe_override`（`add`/`remove`）重建待抽图清单并产出 `removed` 行；段字段 `first_frame_mode` 与 `head_trim_frames` 联动；拆句按第二章第 4 节②；拼装器读 `pronoun`、`env_zones.<key>.name_en`，全段画外说话人保留 `whose timbre follows <Audio k>` 与句首大写/句号、`<d>` 句尾 `……`/裸逗号规范为 `。`、F 段落幅句主谓一致、`face_visible=false` 无脸微距省略闭唇从句。

### `shared_scripts/gate_check.py`（Gate 3）
1. 帧数校验 `56..175` → `124..362`，多镜段 >243 告警（孤岛吸收至 260f 记提示，>260f 阻断）。
2. 删除词数上限 `450/260`；R 段 `detailed_description` <350 词告警（对白密集段放宽），F 段不设上限。
3. 单图规则 `len(imgs) != 1` → R 段 1 首帧（或无首帧段 1 空镜）+ ≤3 半身图、总数 ≤4；F 段首帧 + 尾帧。
4. 参考音 `len(auds) > 1` → ≤3 且等于段内说话人数（无声 R 段为 0，summary 无 `audio reference`）；`<Audio 1>` ×3 → 每个 `<Audio k>` 在 subject_definitions / retention_analysis / detailed_description 各出现（含全段画外说话人）；`(S1)` 必含 → 每个说话人 `(Sx)` 必含，retention 中不得出现 `(Sx)`。
5. `cuts` 双镜规则（要求 `<Picture 2>`+`<scenetrans>`）→ 校验 `[Shot 1]` 无时间戳、`[Shot N] At MM:SS.mmm` 与编译切点逐一相等、严格递增、小于段时长；`<scenetrans>` 成对出现且只用于跨切台词。
6. `<d>` 终结标点校验允许以 `<scenetrans>`/`<cutoff>` 结尾，非此结尾的完整台词句尾 `……` 或裸逗号 `，` 规范为 `。`；逐字保真按整段台词拼接比对；Gate 11 新增 R 段 Shot 1 扣 `head_trim` 对齐 `edit_i`、台词超窗非 L-cut 或 `lcut_tail_sec > next_edit_sec` 硬报错（下镜有台词/心声、无下镜或超出下一静场镜长度时 FAIL）及非 L-cut `keep_to_frame` 未覆盖台词完成点硬拦截。
7. 心声：要求官方短语 `says in an off-screen voiceover:`，说话人在画内且 `face_visible = true` 时 `</d>` 后紧跟 `lips remain completely closed`（`face_visible = false` 无脸微距省略）；`inner monologue|intimate` 句式报错；全段画外说话人句首大写、保留 `whose timbre follows <Audio k>` 且心声无重复 `, off-screen,`、有句尾 `.`。
8. `BANNED_WEAK_VOICE` 全局拉黑改为仅对喊叫/激动情绪台词生效（官方实例含 "breathy"）。
9. `camera_move` 校验从全段正文改为在对应 `[Shot N]` 文本块内匹配；推镜连击统计改为按镜。
10. 新增：summary 前缀精确匹配；半身定妆图与无首帧段空镜不得单列 `<Picture N> is` 条目；`non_diegetic_music: N/A`；空泛词表（`cinematic`/`beautiful`/`stunning`/`epic`/`masterpiece`/`dramatic`/`briskly`/`at normal speed`）与正文否定词（`no`/`not`/`never`/`without`）拦截，`overall_soundscape` 禁 `question`/`order`/`command`/`dialogue`；提示词哈希 = 槽位拼装结果。
11. 删除 `track == 2` 尾帧接力与 `same_frame_lock` 相关校验；`lcut_cover` / 听者闭唇校验改为「每个听者有脸可见镜交代嘴唇闭合、禁 `lips parted`/`about to speak`」。
12. 格式层中的 `traits`、`voice_desc` 与 `series_bible.json` 标准文本逐字一致；Shot 2..N 首次提角色含 ≥2 个 `traits` 短语；`look` 与 `lighting_baseline` 一致；拟音清单每项在对应镜 beats 中出现（告警）。
13. 发声句式按说话人是否在本镜 `characters[]` 及 `face_visible` 选分支；心声闭唇从句与跨切延续短语中的所有格与 `pronoun` 一致；跨 3 镜台词的中段 `<d>` 首尾各有一个 `<scenetrans>`；F 段落幅句主语及动词单复数一致（`They settle` / `He/She/It/The shot settles`）。

### `shared_scripts/cloud_batch_minimax_h3_r2v.py` / `run_remote_h3.py`
1. 以段为单位出片与命名（`videos/<SEG_ID>.mp4`），读取 `segments[]`。
2. `build_ref2va_graph`：`ref_image_0`=段首首帧（AddGuide 仍接 node 20；无首帧段接空镜且不接 AddGuide），`ref_image_1..3`=半身图；`ref_audio_0..2` 顺序与 `<Audio k>` 一致；无声 R 段不接参考音。
3. `align_h3_frames` 后校验 124–362。
4. FL2VA 单镜，首尾帧必备；复用尾帧的段直接上传上一段 `last` 图。

### `shared_scripts/video_qc_strip.py`（Gate 4.5）
1. 「单镜偷切 dHash > 26」改为：在编译切点 ±2 帧内应出现切换，其他位置出现切换才判偷切。
2. 新增首 3 帧亮度跳变指标（H3），R 段从 `head_trim` 帧起算。
3. ASR 覆盖按段内台词拼接比对。

### `shared_scripts/assemble_final_cut.py` / `build_jianying_draft.py`
1. 按第二章第 4 节④与段卡 `keep_from_frame..keep_to_frame` 从段视频切出每镜实剪窗口：R 段 Shot 1 从 `head_trim` 起（无首帧段 `head_trim = 0`），其余镜从 `cut_i` 起，非 L-cut 有声镜必覆盖本镜台词完成点；F 段取尾部窗口 `[T − edit_1, T]`；其余部分丢弃。
2. L-cut 顺延（仅下一镜为 `sfx` / `lcut_cover`）：按 `lcut_tail_sec` 把前镜/前段音频尾巴铺到下镜画面下。

### `shared_scripts/build_ref_audio_bank.py` / `build_animatic.py` / `gen_scratch_tts.py` / `pipeline_cli.py` / Gate 1 / Gate 1.5 / Gate 2 / `kf_qc.py`
1. 参考音按角色绑定唯一固定 `voice_<角色key>.wav`（Stage 0 产出），按「段 × 说话人」挂载，一段最多 3 条；不再按镜/情绪选音。
2. Gate 1（及 Gate 3）中依赖实测 `tts_dur` 的检查（`tts_dur==0` 静默绕过拦截、`speech > edit_sec`）改用字数估算 `speech_i`。
3. `gen_scratch_tts.py`、`build_animatic.py --board-only` 带声白板与 `pipeline_cli.py` 的 `hitl2b_animatic` 关口退役；`build_animatic.py` 仅保留 Stage 4 首帧拼图/分诊用途，首帧去重按段首镜组织。

### 工作流与文档
1. `workflows/agent/wf_stage5_h3_prompts.py`：写词 Agent 改读 Hat3B + exemplars + 段卡 + 段首首帧 + 半身定妆图，**不再读本规范**；输出槽位 JSON；Gate 3 自修只修槽位。冷审读 Reviewer 卡 + 本规范 + 官方存档。
2. `workflows/agent/wf_stage4_kf_prompts.py` 与 `standards/Stage4_首帧摄影提示词规范_v1.md`：只为待抽图清单中需新抽的行（段首首帧 + F 段尾帧）写 `kf_prompt`，底图按 `cam_view`（`0/180/90`）选空镜。
3. 已完成（2026-12-01）：`.agents/skills/drama-pipeline/SKILL.md`、`Hat2`（判定表 + `axis_side` + `cam_view` + `costume_state` + `sfx_events` + `characters[]` + 估时与 L-cut 口径）、`Hat0`（半身图服装变体命名、空镜 A/B、`voice_desc`/`traits`/`pronoun` 标准文本、场景 `name_en`）、`Hat3A`、`Hat3B`（v3.4）、`Reviewer`、正例集对齐；核心规范与角色卡已升至 v1.4 / v3.4。
4. `workflows/agent/wf_stage2_storyboard.py`：分镜 JSON 与体检单新增 `keyframe`/`keyframe_reason`/`axis_side`/`cam_view`/`sfx_events`/`characters`（及可选 `face_visible`）；Gate 1 报错时派分镜修复子 Agent（Hat2 patch 流程）局部修 `epXX_shots.json`。
5. 已有 `storyboard.json`（EP01 等）需按新分段重编译，旧单镜提示词全部作废重写。
6. `series_bible.json`：每角色新增 `voice_desc`（英文名词短语一句）、`traits`（按服装状态的英文外观文本，键 `base` + 各 `costume_state`）与 `pronoun`（`he` | `she`）；每个 `env_zones` 条目新增 `name_en`（英文场景名词）与 `lighting_baseline`（场级光效基线）；字段名为本规范约定，读取逻辑待脚本实现。
7. `shared_scripts/pipeline_cli.py`：`approve --gate hitl2_keyframes` 后把待抽图清单全部 `pending` 行置为 `approved`；`removed` 行由编译器按镜级 `keyframe_override = remove` 生成，保持原状（待脚本实现）。

---

## 十一、已拍板决定（用户拍板 2026-12-01）
1. **无人开口的段走 Ref2VA**（不挂参考音），以便挂角色半身定妆图；第 0 帧明暗跳变通过剪辑裁掉段头 `head_trim` 帧处理（默认 6 帧，待实测 H16）。I2VA 不作常规路由。→ 第二章第 1 节、第 4 节；第三章第 1 节。
2. **大幅动作**：有台词 → Ref2VA 单镜段；无台词 → FL2VA 单镜段（首尾帧）。→ 第二章第 1、3 节；第三章第 2 节。
3. **段长**：目标 6–10 秒，硬上限 15 秒（17k+5，≥124，≤362）；主力上限取网格值 243f。删除 12 秒软上限。→ 第二章第 2 节。
4. **断段条件**：原 7 条判定表并入 `char_debut`（原拟并入的 `voice_switch` 已被第 9 条取消）；`pov`、dutch/斜构图归入 `extreme_angle`；普通道具特写不断段，带字道具或道具与人的具体关系才是 `prop_detail`。→ 第二章第 3 节（与分段规则第二节、Hat2 第四节一致）。
5. **跨轴定义**：机位跨过轴线（越轴/重建轴线）才算 `axis_flip`；常规同侧正反打留在同一段。→ 第二章第 3 节；H6。
6. **大动作段之后的下一镜**：承接结束姿态且机位不变 → 复用大动作段尾帧作新段首帧（不新抽，记录来源）；否则正常抽首帧。→ 第三章第 3 节。
7. **每镜 `axis_side`（A | B）**：判定 `axis_flip`、选择场景空镜 A/B 侧。→ 第二章第 3 节；第三章第 1 节；Hat0 空镜命名。（*v3.4 修订：`axis_side` 与物理空镜朝向解耦，新增 `cam_view` `0|180|90` 专管物理空镜与 `env_plate` 选图。*）
8. **服装状态变体**：外观肉眼可见变化时出单人半身定妆变体图，分段按服装状态选图。→ 第三章第 1 节；Hat0 命名。
9. **砍掉 Stage 3 配音预演**：删除 scratch TTS 实测 `tts_dur`、实测重跑 Gate 1、带声白板预演与 HITL-2B。每角色 1 条固定参考音（音色锁定）在 Stage 0 与定妆一起选定，Ref2VA 段按说话人挂载，格式/卫生规则保留（第七章）。取消 `voice_switch`，情绪由 `«delivery»` 承担（风险 H20）。切点与段时长按字数估算（常数待实测 H8），多镜段台词超槽位用 `<scenetrans>` 跨切延续兜底。原 Stage 3 改名「分段编译与参考音挂载」。→ 第二章第 3–4 节；第三章第 1 节；第七章；第十章。

10. **F 段实剪取尾部窗口** `[T − edit, T]`：保留落幅姿态，以便下一段复用尾帧作首帧；裁掉起势偏慢的头部。→ 第二章第 4 节④；第三章第 2、3 节。
11. **收窄 Stage 4 高危清单**：仅 `contact`（多人肢体接触）、`extreme_angle`（极端机位）、`prop_detail`（带字/具体关系道具）的段首走 `seedream55`；`scene_open`、`axis_flip`、`char_debut`、`length_split`、`big_action` 等段首与 F 段尾帧走常规引擎 `qwen21`。删除单镜时代「15–25% / 75–85%」配额表述，比例由本规则自然产生。→ Hat3A 第二章第 1 节；第十章 `compile_episode.py` 第 7 条。
12. **角色声音与外观标准文本由编译器下发**：`series_bible.json` 为每个角色维护标准 `voice_desc`（年龄/性别/音高/音色/语速，英文一句）与按服装状态的标准 `traits`；Stage 0 由 Hat0 产出并登记，编译器拼进段卡与格式层，写词 Agent 原样使用、不自由改写。→ 第三章第 1 节；第四章；第五章。
13. **段首镜不是建立镜时**，允许但不强制分镜放宽景别以交代站位。→ 第二章第 5 节；Hat2 第二节第 5 条。
14. **接受最短 124f 生成的算力成本**（1.4s 插入镜也生成 5.17s），不再列为争议。→ 第二章第 2 节。
15. **长心声跨镜**：编译器在标点处连续跨镜拆句，一条台词/心声最多跨 3 镜（含开口镜）；跨满 3 镜或到达段末镜仍放不下时，拉长该句所落的最后一镜并告警，或由 Hat2 拆成多条 `dialogue`。此即本剧喜剧引擎：心声持续时画面切给听者反应。替代 v3.2「带入的后半句不可二次拆」。→ 第二章第 4 节②；第四章第 4 节；H21。
16. **`big_action` 边界**：判定表第 1 条加入「不可逆的状态突变（断物、泼墨、碎裂等）」；普通起身、走动、跪移、退场不算 `big_action`。Hat2 判定表、分段规则、本规范三处一致，示例表同步。→ 第二章第 3 节。
17. **非大动作的服装状态变化**：分段脚本自动断段并补抽首帧，新增 `keyframe_reason = costume_change`（脚本判定，分镜可不填；`keyframe_source = script_costume_change`；Stage 4 走常规引擎 `qwen21`），保证同段每角色只挂 1 张半身图。三处一致，Reviewer K13 同步。→ 第二章第 3 节第 9 条；第三章第 1 节。

---

## 附录 A：Stage 6–7 出片与合片操作（由原 Hat3B 第二、三节迁入，主调度执行）

### Stage 6 · 云端出片（热机期零 LLM）
1. 开机前冷准备：本地 Gate 3 全绿 + 本集出场说话角色的固定参考音齐备 + 待抽图清单全部 `approved`（HITL-2 `hitl2_keyframes` 拍板后由 `pipeline_cli.py` 置位，含复用尾帧行；待脚本实现）+ 半身定妆图（含服装状态变体）与无首帧段空镜齐备后才开机；S 段由即梦 Seedance 出片，云端跳过。按段出片需 `run_remote_h3.py` 读 `segments[]`（待脚本实现）。
2. 金丝雀 + 验音：
   ```bash
   python shared_scripts/run_remote_h3.py --config projects/<剧名>/storyboard.json --host <H> --port <P> --pw <PW> --verify-ref-audio --shots <SEG_REF>
   python shared_scripts/run_remote_h3.py --config projects/<剧名>/storyboard.json --host <H> --port <P> --pw <PW> --canary
   ```
3. 按引擎拆机：机 A 跑 F 段（`--engine fl2va --fl2v-rounds 1 --qc-retries 2 --resume --auto-shutdown`），机 B 跑 R 段（`--engine ref2va --r2v-rounds 2 --qc-retries 2 --resume --auto-shutdown`）；AutoDL Pro 追加 `--autodl-uuid <UUID>`；Gate 4.5 云端实时质检。不把云端批跑放进 `run_workflow`。
4. 关机确认零计费后离线质检与粗剪：
   ```bash
   python shared_scripts/video_qc_strip.py projects/<剧名>/videos --config projects/<剧名>/storyboard.json --asr
   python shared_scripts/assemble_final_cut.py projects/<剧名>/storyboard.json
   ```
   导演通看粗剪圈定返工段（区分 `LOCAL_FIX` 换种/改槽位 与 `UPSTREAM_STAGE_4` 重绘段首帧），攒齐后集中补抽 1 次即关机；单段最多 2 轮，仍坏即熔断上报。

### Stage 7 · 确定性合片与剪映草稿
```bash
python shared_scripts/assemble_final_cut.py projects/<剧名>/storyboard.json --video-dir projects/<剧名>/videos
python shared_scripts/build_jianying_draft.py projects/<剧名>/storyboard.json --video-dir projects/<剧名>/videos
```
- 自动加载 `<video-dir>/audio_clean_rules.json`；成片母带 `-14 LUFS / True Peak ≤ -1.0 dBTP`；剪映草稿 0 BGM，保留历史备份草稿。
- 按段切镜（第二章第 4 节④）：按段卡 `keep_from_frame..keep_to_frame` 裁剪（R 段 Shot 1 从 `head_trim` 起、无首帧段 `head_trim = 0`，其余镜从 `cut_i` 起，非 L-cut 有声镜须覆盖本镜台词完成点；F 段取尾部窗口 `[T − edit_1, T]`）；仅当下一镜为纯静场（`sfx`/`lcut_cover`）时按 `lcut_tail_sec` 把前镜/前段音频尾巴铺到下镜画面下（待脚本实现）。
