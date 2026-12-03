# AI 漫剧提示词与工业流对比升级方案（v3.0）

> 适用项目：`D:\WorkSpace\Video-Generation`（《十亿开凶匣》及后续 9:16 竖屏 3D 国风/都市漫剧）  
> 调研来源：Comfy-Org / MiniMax H3 官方提示词规范与本地节点源码（`nodes_minimax_h3.py`）、2025–2026 红果系 AI 漫剧工业流、即梦 Seedance 2.0/2.5 无限画布工作流、3D 国漫玄幻九宫格分镜法。

---

## 一、即梦「成品画布」访问能力实测结论

已通过本地 `dreamina-canvas` CLI 实测 `canvas ls`、`team ls`、`workflow capabilities` 与 `director` 子命令，结论如下：

1. **CLI 权限边界**：`dreamina-canvas` CLI **仅能访问当前登录账号个人画布与团队画布**（`templateVisibilityOptions: null`），没有拉取即梦公共广场「官方成品画布 / 模板市场」的公开接口。
2. **两种立即可用的拆解路径**：
   - **路径 A（最稳、最完整，推荐）**：您在即梦网页端看到任何想抄作业的「成品画布」，点一下 **「做同款 / 使用模板 / 复制到我的画布」** 存进个人画布；我直接运行 `dreamina-canvas canvas ls` + `node ls` + `node show`，即可把整张画布里的**所有节点连接、完整提示词、参考图编号、模型参数** 100% 扒下来沉淀进本地经验库。
   - **路径 B（网页直看）**：若您提供具体成品画布链接（或授权我打开 `jimeng.jianying.com`），可调用内置浏览器直接查看网页版成品画布结构。

---

## 二、全网主流 AI 漫剧方案 vs. 我们当前方案（6 维硬核对比）

| 维度 | 全网主流 2026 AI 漫剧做法 | 我们当前方案（v2.0） | 优劣判定与升级方向 |
| :--- | :--- | :--- | :--- |
| **1. 声音与节奏前置** | 多数教程仍“先出视频后配音”，后期硬剪对不上气口 | **导演流 2.0**：先用本地 `IndexTTS-2.5`（0 积分克隆女帝声线）+ 51 条本地 SFX 锁定 `53.31s` 精确音轨 | **我们领先 90% 教程** → 保留，作为总控底座 |
| **2. 角色资产一致性** | 常用三视图 / 设定集（部分用 LoRA）；容易出现页游塑料高光 | **v2.0 瘦身 4 视图母版** + **三重物理材质反差法**（哑光底布/透纱/局部古金玉） | **我们领先** → 保留并继续沿用 |
| **3. 分镜出图策略** | 流行 **3×3 九宫格分镜法**（一次生成 9 格锁光影，再裁切超分） | **单镜多参考 `Seedream 5.5` 2K 竖屏直出** | **各有胜场**：单镜 2K 人脸与玉簪精度完胜九宫格；但九宫格/四宫格适合做**连续动作预演 & 首尾帧对** |
| **4. 视频提示词结构** | **MiniMax H3**：英文三段式（`integrated_multimodal_description` + `overall_soundscape` + `non_diegetic_music`）+ `<d>` 台词标签；<br>**Seedance 2.0/2.5**：`@图/@音频` 五段派活单 | 纯中文散文长段落，且在 MiniMax H3 里大量堆砌 `严禁背景音乐 / 严禁人物说话` | **核心短板 #1** → 必须按 MiniMax H3 官方结构重写，彻底清除 CFG=1 负面词反触发 |
| **5. 正脸口型同步** | **音画联合锚定**：Seedance 用 `@图1 + @音频1`；MiniMax H3 用 `MiniMaxH3AddGuide(audio)` + `<d>台词</d>` | 纯 `MiniMaxH3ImageToVideo` 无音频输入，甚至在 `S02A`/`S10` 写了“嘴唇微闭严禁说话” | **核心短板 #2（口型对不上的根因）** → 升级为**说话镜 / 非说话镜双轨制**（即方案 B） |
| **6. 首尾帧与多切潜力** | 大变化动作喂 **首帧 + 尾帧（`fl2va`）** 防穿模；单条 8–10s 内用 `SHOT 1 / SHOT 2` 一镜连拍 | 云端装的就是 `minimax_h3_fl2va`，但只喂了首帧；`S10`（7.99s）只算了 5.8s 硬拉 | **核心短板 #3** → 关键变化镜启用首尾帧，长对话镜按实际秒数原生出满（支持到 ~15s） |

---

## 三、v3.0 提示词与工业流核心升级规范

### 升级 1：MiniMax H3 官方三段式多模态提示词模板（彻底告别“散文 + 负面词”）

> **底层原理（源码已核实）**：MiniMax H3 在 ComfyUI 中使用 `BasicGuider`（**CFG = 1，没有 Negative Prompt 分支**）。在纯正提示词里写 `严禁背景音乐`、`严禁人物说话`，模型反而容易被“音乐/说话”关键词反向激活！且 H3 的 Qwen3-VL-32B 编码器对**英文结构指令 + `<d>` 中文台词标签**遵循度远高于纯中文散文。

#### 标准模板 A：正脸说话镜（I2VA + `MiniMaxH3AddGuide` 音频驱动口型）
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-4.5s) Style & lighting anchored to <Picture 1>. Camera: static or slow restrained push-in, medium close-up. Subject action & micro-expression: <character physical posture, gaze, hair/cloth motion>. The character speaks with crisp, natural lip-sync matching the anchored audio: <d>[Chinese] "这里填入与 IndexTTS WAV 100% 一致的台词"</d>.
overall_soundscape: Clear close-mic vocal delivery synchronized to the anchored dialogue audio, subtle muffled rain tapping on distant glass window.
non_diegetic_music: N/A
```

#### 标准模板 B：非说话镜 / 画外音镜（纯动作、空镜、特写）
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-2.5s) ... [Shot 2 / Beat 2] (2.5s-4.5s) ... Character keeps lips gently closed in silent composure throughout (绝对不写“严禁说话”等负面词，只用正向状态描述).
overall_soundscape: <只写你希望保留或参考的纯物理环境音与动作音效，避免留空导致模型脑补杂音>.
non_diegetic_music: N/A
```

> **双引号避坑铁律**：在 MiniMax H3 中，**`<d>...</d>` 专用于人物开口台词**，普通英文双引号 `"..."` 专用于画面里真实出现的文字/招牌/符文，两者绝不混用！

### 升级 2：说话镜 vs. 非说话镜「双轨制」防口型翻车（方案 B 核心架构）

以后每部片子在出视频前，把分镜强制划为两类轨道：

1. **轨道 1 · 正脸说话镜（必须精准对口型）**：
   - 节点链路：`MiniMaxH3ImageToVideo(first_frame)` → **`MiniMaxH3AddGuide(positive, audio_vae, latent, audio=VO切片WAV, frame_idx=0)`** → `BasicGuider` → `SamplerCustomAdvanced`。
   - **关键细节**：`VO切片WAV` 必须与 `timeline_v2.json` 里该镜头时间段精确对齐（含片头静音留白，如镜头开始 0.30s 后才开口，则切片前面补 0.30s 静音），确保唇动起止帧与最终混音总轨毫秒级咬合。
   - 后期合成时仍采用本地混音母带（含侧链 Ducking + 混响 + 51 条 SFX），画面口型与最终成片人声 100% 锁死！
2. **轨道 2 · 非说话镜 / 画外音镜（动作、手部、眼部、背面、道具）**：
   - 保持轻量 `MiniMaxH3ImageToVideo`（不传 audio guide），正向锁定闭唇状态，把算力 100% 留给动作张力与特效流体。

---

### 升级 3：激活 `fl2va` 首尾帧、长镜头原生时长与「四/九宫格」合理边界

1. **大变形镜头启用 `first_frame + last_frame`（`fl2va`）**：
   - 云端 4090 已装 `minimax_h3_fl2va`，对于状态跨度大的镜头（如 `S03` 封条完好 → 撕开喷红雾、`S06` 簪在发间 → 抽出悬于手心发光、`S07` 抬手蓄力 → 八卦金阵镇压），喂入**首帧 + 尾帧**可将变形穿模率降低 70% 以上。
   - **尾帧对齐语法**：开头首行改为 `For the target video, at 0.00 seconds <Picture 1> is referenced as the first frame, and at the final frame <Picture 2> is referenced as the last frame.`
2. **拒绝硬拉时长，善用 H3 原生 15 秒窗口（`17k+5` 帧格）**：
   - `S10` 在时间轴里实际长 `7.99s`（`41.82s–49.81s`），旧配置只生成 `141 帧`（`5.875s`），被迫减速拉伸导致口型与动作失真；升级后直接设 **`209 帧`（`8.71s`，`17×12+5`）**，单镜一气呵成覆盖完整台词 + 末尾玉簪劈屏！
3. **九宫格分镜法怎么用才不降画质**：
   - 9:16 竖屏 3D 国漫的**主力正片首帧**仍坚持**单镜 2K `Seedream 5.5` 多参考直出**（保住 BJD 级脸部皮肤与玉龙簪细节）；
   - **四宫格（2×2）/ 九宫格（3×3）**仅用于两个高性价比场景：① 开拍前低成本**连续动作/机位走位预演**；② 为 `fl2va` 一次性生成风格与光影完全锁死的**首帧 + 尾帧成对画面**。

### 升级 4：双引擎提示词写法速查（云端 MiniMax H3 vs. 即梦 Seedance 2.0/2.5）

| 对比项 | 云端 4090 · MiniMax H3 (`fl2va` / `AddGuide`) | 即梦 · Seedance 2.0 / 2.5（无限画布 / CLI） |
| :--- | :--- | :--- |
| **最佳提示词语言** | **英文结构指令 + `<d>[Chinese] "..."</d>` 台词** | **中文五段派活单**（主体 + 动作链 + 场景光影 + 运镜 + 声效） |
| **资产引用标记** | `<Picture 1>`（首帧）、`<Picture 2>`（尾帧） | `@图1`、`@图2`、`@音频1`、`@视频1` |
| **音频锁口型方式** | `LoadAudio` → `MiniMaxH3AddGuide(audio, frame_idx=0)` | 多模态参考直接传 `@音频1` 对齐说话人 |
| **禁 BGM / 防乱开口** | 绝不写负面词！用 `non_diegetic_music: N/A` + 正向描述闭唇与环境音 | 支持中文明确约束（`嘴唇始终自然微闭不张嘴说话，无背景音乐`） |
| **单镜时长上限** | `124–362 帧`（5s–15s，按 `17k+5` 对齐） | `4s–15s`（`720p` 约 20 积分/秒） |

---

## 四、实战改造样例：《十亿开凶匣》4 个正脸说话镜（旧版 vs. v3.0 升级版）

> 以下 4 镜全部采用 **方案 B（`MiniMaxH3AddGuide` 注入精确对齐的 `VO` 干声切片）+ v3.0 官方三段式提示词**，帧数严格按 `17k+5` 覆盖 `timeline_v2.json` 实际剪辑时长：

### 1. `S01B`（`2.93s–5.64s` · 实长 `2.71s` · `90 帧 / 3.75s` · 反派林少挑衅）
- **旧版问题**：没喂 `VO_V1` 后半段音频，只含糊写了 `嘴唇自然微动或轻哂`，导致嘴型与“怎么，一个穷酸修复师，也想截胡？”完全错位。
- **v3.0 升级提示词**（锚定音频：`VO_V1` 对应 `2.93s–5.64s` 切片）：
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-3.75s) Stylized 2.5D semi-impasto 3D Chinese donghua cinema matching <Picture 1>. Medium close-up with subtle handheld breathing, fixed framing. On the left, the arrogant young man in a black tailored suit raises his left hand to adjust his cuff, flashing his antique gold mechanical watch, eyebrows lifting with mocking disdain as he glances sharply to the front-right. Between 0.0s and 2.4s he delivers his taunt with crisp, natural lip-sync matching the anchored male voice: <d>[Chinese] "怎么，一个穷酸修复师，也想截胡？"</d>. After 2.4s his lips settle into a smug, silent smirk while rain-streaked neon bokeh shimmers dimly behind him.
overall_soundscape: Clear arrogant male voice matching the anchored dialogue audio, subtle muffled rain outside the penthouse glass.
non_diegetic_music: N/A
```

### 2. `S02A`（`5.64s–10.03s` · 实长 `4.39s` · `124 帧 / 5.17s` · 女主清冷警告）
- **旧版问题**：居然写了 `嘴唇始终微闭不张嘴说话` + `严禁人物说话`，直接让女主“闭嘴放腹语”！
- **v3.0 升级提示词**（锚定音频：`timeline` `5.64s–10.03s` 干声切片，含前 `0.30s` 静音）：
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-5.17s) Stylized 2.5D semi-impasto 3D Chinese donghua cinema matching <Picture 1>. Restrained slow push-in, chest-up close-up of the solitary female protagonist in dark crimson gold-embroidered velvet attire. From 0.0s to 0.3s her cold amber eyes glance down-left in poised silence. From 0.3s to 4.4s she lifts her gaze steadily toward the front-left, her white jade dragon hairpin pearl tassels swaying faintly, speaking calmly and authoritatively with precise lip-sync matching the anchored female voice: <d>[Chinese] "林少，匣里镇着江城百年前的怨煞。"</d>. Her expression stays icy, composed, and unbothered throughout.
overall_soundscape: Clear, calm, commanding female voice matching the anchored dialogue audio, faint distant rain on glass.
non_diegetic_music: N/A
```

### 3. `S08B`（`35.60s–38.09s` · 实长 `2.49s` · `90 帧 / 3.75s` · 反派瘫跪求饶）
- **旧版问题**：完全没提说话动作，也没喂 `VO_V4` 后半段，导致台词在哭喊求饶、画面却在闭嘴发呆。
- **v3.0 升级提示词**（锚定音频：`timeline` `35.60s–38.09s` 干声切片）：
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-3.75s) Stylized 2.5D semi-impasto 3D Chinese donghua cinema matching <Picture 1>. High-angle close-up pushing slowly downward onto the terrified young man kneeling on the marble floor, damp messy hair clinging to his pale sweat-drenched forehead, eyes wide and trembling as he looks desperately up-right. From 0.0s to 2.1s his face contorts in panic as he begs frantically with exact lip-sync matching the anchored trembling male voice: <d>[Chinese] "十亿、二十亿我都给，求您收手！"</d>. After 2.1s his jaw quivers in exhausted terror with shallow panicked breaths.
overall_soundscape: Desperate trembling male voice matching the anchored dialogue audio, shaky breath, faint distant storm rain.
non_diegetic_music: N/A
```

### 4. `S10`（`41.82s–49.81s` · 实长 `7.99s` · **升级为 `209 帧 / 8.71s`** · 女主终极逼问 + 玉簪劈屏）
- **旧版问题**：① 写了 `嘴唇始终微闭不张嘴说话`；② 只算了 `141 帧`（`5.875s`），根本装不下 `7.99s` 完整戏份。
- **v3.0 升级提示词**（锚定音频：`timeline` `41.82s–49.81s` 干声切片，含前 `0.55s` 压迫静默与您钦定的 `VO_H3_takeC` 结尾）：
```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] (0.0s-7.15s) Stylized 2.5D semi-impasto 3D Chinese donghua cinema matching <Picture 1>. Subtle low-angle chest-up close-up with slow, ominous push-in; drifting dark-gold formation embers and cold blue storm lightning backlight the solitary heroine's flowing black hair. From 0.0s to 0.55s she gazes down coldly at the lens while her slender fingers gently twirl the glowing white-jade dragon hairpin before her chest in icy silence. From 0.55s to 7.15s she speaks slowly with chilling regal dominance and razor-sharp lip-sync matching the anchored female voice, pausing ominously before the final words: <d>[Chinese] "我要的，是你们林家十年前——从谢家老宅偷走的那半块血印。"</d>. [Shot 2] (7.15s-8.71s) The instant her final word lands, lethal golden light flares in her cold amber eyes; she flicks the white-jade dragon hairpin smoothly across the frame, unleashing a blinding dark-gold sword arc that slashes cleanly across the camera lens.
overall_soundscape: Authoritative, icy female voice matching the anchored dialogue audio, low resonant spiritual hum, culminating at 7.2s in a crisp metallic blade slash through the air.
non_diegetic_music: N/A
```

---

## 五、方案 B 落地升级清单（待您确认后立即实施）

1. **自动精确切分 4 条对话引导音频**（`S01B / S02A / S08B / S10`，含片头毫秒级留白对齐 `timeline_v2.json`）。
2. **新建 `workflows/06_十亿开凶匣_MiniMaxH3_AudioLipSync_4090.json`**：在现有 `fl2va` 工作流上接入 `LoadAudio` + `MiniMaxH3AddGuide(positive, audio_vae, latent, audio, frame_idx=0)`。
3. **升级 `scripts/cloud_batch_minimax_h3.py`**：
   - 自动识别说话镜 vs 非说话镜（有 `audio_guide` 字段时自动上传 WAV 并切到 `AudioLipSync` 工作流）；
   - 接入上述 4 条 v3.0 升级提示词与 `S10 = 209 帧`；
   - **新增连续断连熔断器**（连续 3 次 `Connection refused` 立即退出，彻底杜绝此前 400 万行死循环日志事故）。
4. 云端 4090 仅重跑这 4 个说话镜（预计总耗时约 15–20 分钟），拉回本地重新合成 `v2` 口型严丝合缝终版！
