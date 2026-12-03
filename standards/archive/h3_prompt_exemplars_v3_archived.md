# H3 写词正例集（每种生成单元 1 个完整正例）

> 本文件随 [Hat3B_H3写词与出片卡.md](../roles/Hat3B_H3写词与出片卡.md) 一起投喂写词 Agent。
> 每个正例分三块：**段卡**（编译器给你的输入）→ **槽位 JSON**（你要交付的全部内容）→ **拼装结果**（脚本据此生成的最终提示词，供你对照效果）。
> 素材取自《小师妹心声吃瓜》EP02 v10 剧本。镜头表中的生成时长、切点、实剪窗口与总帧数都由编译器按台词字数估时推导，可按 H3 规范第二章第 4 节复算（每个段卡末尾附推导）。
> 角色的 `traits`（外观）与 `voice_desc`（声音）是 `series_bible.json` 里的标准文本，由段卡给出、脚本直接拼装；你在 beats 里重述外观时从中摘短语照抄。
> R 段的 Shot 1 生成时长已含段头裁切 6 帧（0.25s），成片从第 6 帧起用（无首帧段不裁头）；第一拍让首帧姿态稳住片刻再起动作。
> R 无声段（全段无人开口）照正例 1/2 的写法填，`lines` 为 `{}`；拼装结果里没有 `<Audio>` 条目，summary 前缀为 `[keyframe completion + reference generation]`。无首帧段见正例 4。
> 镜头表的「画内角色」列来自分镜 `characters[]`：每镜只写列出的角色出现在画面里；说话人不在该镜画内时，脚本自动用画外句式（如正例 1 的 S09、正例 2 的 S16）。

---

## 正例 1 · R 段（多镜头对白 + 跨切台词）

### 段卡（输入）
- 段号 `EP02_G03`，类型 R（有声），场景：太清寝殿·日间，`axis_side` A，总长 243f（10.125s），段头裁切 6f
- 角色：`<Subject 1>` 沈清寒（S1，`<Picture 2>` 半身定妆图，`<Audio 1>`）；`<Subject 2>` 姜离（S2，`<Picture 3>` 半身定妆图，`<Audio 2>`）；`<Subject 3>` 环境（`<Picture 1>`）
- 标准文本（`series_bible.json`，服装状态 `base`）：
  - 沈清寒 `traits`：long silver hair held by a white jade crown, ice-blue phoenix eyes, and a frost-white wide-sleeved robe with silver cloud embroidery；`voice_desc`：a man in his late twenties who speaks unhurriedly in a deep, cool, low-pitched voice；`pronoun`：he
  - 姜离 `traits`：a high black ponytail tied by a red silk ribbon, fox-like eyes, and a fitted black-and-red martial outfit；`voice_desc`：a girl of about eighteen who speaks quickly in a bright, sweet, mid-high voice；`pronoun`：she
- 段首首帧 `<Picture 1>`：中全景，沈清寒立于画右书案旁按着镇纸，姜离立于画左门边，脚边是崩开的包袱和油纸
- 镜头表：

| 镜 | 切点 | 生成 / 实剪 | 实剪窗口 | camera_move | 画内角色 | 内容 | 台词 |
|---|---|---|---|---|---|---|---|
| S07 | Shot 1 | 3.625s（87f）/ 3.375s | 00:00.250–00:03.625 | push_in | 沈清寒、姜离 | 沈清寒按住《欠薪账》宣布禁令；姜离愣住 | L1 沈清寒：寝殿禁荤腥。违者罚扫三日。 |
| S08 | 00:03.625 | 3.000s（72f）/ 3.0s | 00:03.625–00:06.625 | static | 姜离 | 姜离秒换甜笑，拱手低头 | L2a 姜离：弟子知错！这就干活！（编译器拆句，后续部分跨切） |
| S09 | 00:06.625 | 3.500s（84f，含尾部留白 6f）/ 3.25s | 00:06.625–00:09.875 | pan_right | 沈清寒 | 沈清寒凉凉瞥她一眼，转身向书案 | L2b 姜离（不在画内，跨切末段）：那半只烤鸭腿，还能还我吗？ |

- 拟音清单：S07 油纸窸窣；S08 衣袖摩擦；S09 衣袖拂过镇纸、脚步轻响
- 编译器推导（对白 4.5 字/s，停顿 0.15s/标点，起势 0.3s，收口 0.5s）：S07 `own` = 0.3 + 11÷4.5 + 2×0.15 + 0.5 = 3.544s ≤ `base` 3.375+0.25 = 3.625s → 生成 3.625s。S08 整句 19 字 4 标点，无带入文字（`carry` = 0），`own` = 5.622s > `base` 3.0s，且非段末 → 窗口保持 3.0s；可拆标点取估算时刻 ≤3.0s 且其后仍有文字的最后一个标点「这就干活！」（0.3 + 8÷4.5 + 2×0.15 = 2.378s；下一个「烤鸭腿，」为 3.861s，超出窗口）；后续部分带入 S09（该台词落第 2 镜），`carry` = 11÷4.5 + 2×0.15 + 0.5 = 3.244s ≤ `base` 3.25s → 生成 3.25s（78f）。合计 87+72+78 = 237f → 网格 243f，差额 6f 加给 S09。

### 槽位 JSON（输出）
```json
{
  "segment": "EP02_G03",
  "look": "Late-morning daylight falls through paper lattice windows onto white jade floor tiles, with warm rosewood browns and frost-white silk.",
  "picture1": "the master standing beside the writing desk at frame right with one palm on a jade paperweight, and the disciple standing near the doorway at frame left above a burst cloth bundle",
  "environment": "white jade floor tiles, paper lattice windows, a dark rosewood writing desk, and a pale gauze screen",
  "subjects": {
    "shen_qinghan": {"who": "the tall young immortal master"},
    "jiang_li": {"who": "the young female disciple"}
  },
  "lines": {
    "L1": "says in a flat, clipped tone at a slow pace",
    "L2a": "says in a coaxing tone at a quick pace"
  },
  "summary": "In <Subject 3>, <Subject 1> pins the disciple's ledger and bans meat in the bedchamber, <Subject 2> switches to a sweet smile and asks for her roast duck leg back, and <Subject 1> answers with one cool glance as he turns back to his desk.",
  "shots": [
    {"shot": "S07",
     "framing": "a medium-wide eye-level shot of <Subject 3>, the bright bedchamber with white jade floor tiles, a dark rosewood writing desk at frame right, and a pale gauze screen behind the desk",
     "camera": "The camera pushes in with small amplitude at slow speed toward the desk.",
     "beats": [
       "<Subject 1>, the tall master with long silver hair held by a white jade crown and a frost-white wide-sleeved robe with silver cloud embroidery, stands at frame right with his right palm resting on a green jade paperweight that pins a thin ledger titled \"欠薪账\".",
       "<Subject 2>, the young disciple with a high black ponytail tied by a red silk ribbon and a fitted black-and-red martial outfit, stands at frame left near the doorway, a torn cloth bundle hanging open from her left hand and a greasy paper wrapper lying on the tiles beside her boots.",
       "Both hold the opening pose for a brief moment; then, in the first second, <Subject 1> lifts his chin and fixes his ice-blue eyes on her. {{L1}}",
       "Across the room, <Subject 2> freezes with one hand still stretched toward the wrapper, the oiled paper crackling softly under her fingertips, her shoulders hunched and her mouth pulled into a crumpled pout, her lips pressed together while she listens."
     ]},
    {"shot": "S08",
     "framing": "a medium close-up of <Subject 2> just left of center, her red ribbon bright against the glowing lattice window, facing right toward the desk",
     "camera": "The camera holds a static shot.",
     "beats": [
       "Within half a second, her crumpled pout snaps into a sweet, wide smile and her fox-like eyes curve into crescents.",
       "She brings her palms together in a quick disciple's salute with a soft rustle of sleeves and bows her head, the red ribbon swinging forward over her shoulder. {{L2a}}",
       "Her cheeks lift with each phrase."
     ]},
    {"shot": "S09",
     "framing": "a close-up of <Subject 1> at frame right, his long silver hair and white jade crown lit by the window, his eyes turned left toward her",
     "camera": "The camera pans right with small amplitude at slow speed.",
     "beats": [
       "{{L2b}} He lets his ice-blue eyes slide sideways toward her in one cool glance, his lips pressed together while her voice carries on.",
       "He turns his shoulders toward the desk with a light footstep on the stone floor, his wide sleeve brushing the paperweight with a soft whisper of silk.",
       "He holds the turned pose with his lips closed to the end of the shot."
     ]}
  ],
  "soundscape": "Quiet daytime room tone fills the bedchamber, with faint birdsong beyond the lattice windows. The oiled paper wrapper crackles softly on the jade tiles, silk sleeves rustle with each movement, and a light footstep taps on the stone floor as the master turns.",
  "upstream_flags": []
}
```

### 拼装结果（脚本生成）
```text
subject_definitions:
<Picture 1> is the first frame of [Shot 1], showing the master standing beside the writing desk at frame right with one palm on a jade paperweight, and the disciple standing near the doorway at frame left above a burst cloth bundle.
<Subject 1> is the tall young immortal master, as shown in <Picture 2>, with long silver hair held by a white jade crown, ice-blue phoenix eyes, and a frost-white wide-sleeved robe with silver cloud embroidery.
<Subject 2> is the young female disciple, as shown in <Picture 3>, with a high black ponytail tied by a red silk ribbon, fox-like eyes, and a fitted black-and-red martial outfit.
<Subject 3> is the bedchamber environment in <Picture 1>, featuring white jade floor tiles, paper lattice windows, a dark rosewood writing desk, and a pale gauze screen.
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).
<Audio 2> is the voice-timbre reference for <Subject 2> (S2).

summary:
[keyframe completion + reference generation + audio reference] In <Subject 3>, <Subject 1> pins the disciple's ledger and bans meat in the bedchamber, <Subject 2> switches to a sweet smile and asks for her roast duck leg back, and <Subject 1> answers with one cool glance as he turns back to his desk. <Picture 1> anchors the first frame of [Shot 1], <Picture 2> and <Picture 3> define the appearance of <Subject 1> and <Subject 2>, and <Audio 1> and <Audio 2> provide the voice timbres of <Subject 1> and <Subject 2>.

retention_analysis:
<Picture 1> ([Shot 1] first frame): fully_preserved - the opening composition, character positions, lighting, and layout of [Shot 1] match <Picture 1>.
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - the identity, long silver hair held by a white jade crown, ice-blue phoenix eyes, and a frost-white wide-sleeved robe with silver cloud embroidery are retained.
<Subject 2> (appears in [Shot 1], [Shot 2]): fully_preserved - the identity, a high black ponytail tied by a red silk ribbon, fox-like eyes, and a fitted black-and-red martial outfit are retained.
<Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - white jade floor tiles, paper lattice windows, a dark rosewood writing desk, and a pale gauze screen are retained.
<Audio 1>: reference - the speech of <Subject 1> follows <Audio 1>'s voice timbre without copying the original signal.
<Audio 2>: reference - the speech of <Subject 2> follows <Audio 2>'s voice timbre without copying the original signal.

detailed_description:
The target video is in 3D CG Chinese xianxia animation style. Late-morning daylight falls through paper lattice windows onto white jade floor tiles, with warm rosewood browns and frost-white silk.
[Shot 1] The shot begins from <Picture 1>, a medium-wide eye-level shot of <Subject 3>, the bright bedchamber with white jade floor tiles, a dark rosewood writing desk at frame right, and a pale gauze screen behind the desk. The camera pushes in with small amplitude at slow speed toward the desk. <Subject 1>, the tall master with long silver hair held by a white jade crown and a frost-white wide-sleeved robe with silver cloud embroidery, stands at frame right with his right palm resting on a green jade paperweight that pins a thin ledger titled "欠薪账". <Subject 2>, the young disciple with a high black ponytail tied by a red silk ribbon and a fitted black-and-red martial outfit, stands at frame left near the doorway, a torn cloth bundle hanging open from her left hand and a greasy paper wrapper lying on the tiles beside her boots. Both hold the opening pose for a brief moment; then, in the first second, <Subject 1> lifts his chin and fixes his ice-blue eyes on her. <Subject 1> (S1), a man in his late twenties who speaks unhurriedly in a deep, cool, low-pitched voice whose timbre follows <Audio 1>, says in a flat, clipped tone at a slow pace, <d>[Chinese] 寝殿禁荤腥。违者罚扫三日。</d> Across the room, <Subject 2> freezes with one hand still stretched toward the wrapper, the oiled paper crackling softly under her fingertips, her shoulders hunched and her mouth pulled into a crumpled pout, her lips pressed together while she listens.
[Shot 2] At 00:03.625, the camera cuts to a medium close-up of <Subject 2> just left of center, her red ribbon bright against the glowing lattice window, facing right toward the desk. The camera holds a static shot. Within half a second, her crumpled pout snaps into a sweet, wide smile and her fox-like eyes curve into crescents. She brings her palms together in a quick disciple's salute with a soft rustle of sleeves and bows her head, the red ribbon swinging forward over her shoulder. <Subject 2> (S2), a girl of about eighteen who speaks quickly in a bright, sweet, mid-high voice whose timbre follows <Audio 2>, says in a coaxing tone at a quick pace, <d>[Chinese] 弟子知错！这就干活！<scenetrans></d> and her line continues seamlessly across the cut. Her cheeks lift with each phrase.
[Shot 3] At 00:06.625, the camera cuts to a close-up of <Subject 1> at frame right, his long silver hair and white jade crown lit by the window, his eyes turned left toward her. The camera pans right with small amplitude at slow speed. <Subject 2> (S2) continues off-screen, <d>[Chinese] <scenetrans>那半只烤鸭腿，还能还我吗？</d> carrying over from the previous shot. He lets his ice-blue eyes slide sideways toward her in one cool glance, his lips pressed together while her voice carries on. He turns his shoulders toward the desk with a light footstep on the stone floor, his wide sleeve brushing the paperweight with a soft whisper of silk. He holds the turned pose with his lips closed to the end of the shot.

overall_soundscape:
Quiet daytime room tone fills the bedchamber, with faint birdsong beyond the lattice windows. The oiled paper wrapper crackles softly on the jade tiles, silk sleeves rustle with each movement, and a light footstep taps on the stone floor as the master turns.

non_diegetic_music:
N/A
```

---

## 正例 2 · R 段（心声 + 听者反应）

### 段卡（输入）
- 段号 `EP02_G06`，类型 R（有声），场景：太清寝殿·入夜掌灯，`axis_side` A，总长 243f（10.125s），段头裁切 6f
- 角色：`<Subject 1>` 姜离（S1，`<Picture 2>` 半身定妆图，`<Audio 1>` 固定音色参考音，本句 emotion：sly）；`<Subject 2>` 沈清寒（`<Picture 3>` 半身定妆图，本段无台词）；`<Subject 3>` 环境（`<Picture 1>`）
- 标准文本（`series_bible.json`，服装状态 `base`）：姜离、沈清寒的 `traits` 同正例 1；姜离 `voice_desc` 同正例 1
- 段首首帧 `<Picture 1>`：中景，姜离跪在画左前景软榻边拧抹布，书案与沈清寒在画右深处
- 镜头表：

| 镜 | 切点 | 生成 / 实剪 | 实剪窗口 | camera_move | 画内角色 | 内容 | 台词 |
|---|---|---|---|---|---|---|---|
| S15 | Shot 1 | 5.375s（129f）/ 5.125s | 00:00.250–00:05.375 | push_in | 姜离、沈清寒 | 姜离拧抹布，斜瞄榻底，嘴角越憋越翘；沈清寒在画右深处伏案写字 | L1a 姜离（心声，画内）：大冷天藏床底，入夜还禁足，准是单身师尊追白月光被拒，（编译器拆句，后续部分跨切） |
| S16 | 00:05.375 | 2.500s（60f）/ 2.5s | 00:05.375–00:07.875 | static | 沈清寒 | 沈清寒握笔指节骤然攥白 | L1b 姜离（心声，不在画内，跨切末段）：背地藏了一箱酸情诗！ |
| S17 | 00:07.875 | 2.250s（54f，含尾部留白 6f）/ 2.0s | 00:07.875–00:09.875 | static | 姜离、沈清寒 | 姜离埋头猛擦，肩头憋笑耸动；沈清寒僵坐 | — |

- 拟音清单：S15 拧水入桶、抹布擦砖吱声；S16 笔尖顿住；S17 抹布擦砖吱声
- 编译器推导（心声 5.0 字/s）：S15 整句 32 字 4 标点，无带入文字，`own` = 0.3 + 32÷5 + 4×0.15 + 0.5 = 7.8s > `base` 5.125+0.25 = 5.375s，且非段末 → 窗口保持 5.375s；可拆标点取估算时刻 ≤5.375s 且其后仍有文字的最后一个标点「被拒，」（0.3 + 23÷5 + 3×0.15 = 5.35s；句末「诗！」是本镜最后一条台词的终结标点，不作拆点）；后续部分带入 S16（该心声落第 2 镜），`carry` = 9÷5 + 0.15 + 0.5 = 2.45s ≤ `base` 2.5s → 生成 2.5s，无需再拆。S17 无台词，生成 2.0s（48f）。合计 129+60+48 = 237f → 网格 243f，差额 6f 加给 S17。心声时刻：起势 0.3s 开口，晚于段头裁切 0.25s；S15 第一拍先稳姿再放 `{{L1a}}`。

### 槽位 JSON（输出）
```json
{
  "segment": "EP02_G06",
  "look": "A single green-glass oil lamp casts warm amber light, and bamboo shadows sway across the paper windows in cool blue.",
  "picture1": "the disciple kneeling beside a white jade daybed in the left foreground with a damp rag, and the master seated at the lamplit writing desk deep in the background at frame right",
  "environment": "dark green floor bricks, a white jade daybed, paper windows with bamboo shadows, and a rosewood writing desk with an oil lamp",
  "subjects": {
    "jiang_li": {"who": "the young female disciple"},
    "shen_qinghan": {"who": "the tall young immortal master"}
  },
  "lines": {
    "L1a": "gleeful and conspiratorial at a fast pace"
  },
  "summary": "In <Subject 3> at night, <Subject 1> scrubs the floor beside the daybed while her gleeful inner voice guesses that <Subject 2> hides love poems under it, and <Subject 2> freezes at his desk as he hears every word.",
  "shots": [
    {"shot": "S15",
     "framing": "a medium shot of <Subject 3>, the lamplit bedchamber with dark green floor bricks, a white jade daybed at frame left, and the rosewood desk at frame right",
     "camera": "The camera pushes in with small amplitude at slow speed toward her face.",
     "beats": [
       "<Subject 1>, the young disciple with a high black ponytail tied by a red silk ribbon and a fitted black-and-red martial outfit, kneels on the bricks in the left foreground beside the daybed, both hands on a damp grey rag.",
       "Deep in the background at frame right, <Subject 2>, the tall master with long silver hair held by a white jade crown, sits behind the lamplit desk with a brush in hand, his eyes lowered to a scroll and his lips pressed together.",
       "Both hold the opening pose for a brief moment; then, in the first second, her fox-like eyes slide sideways toward the dark gap under the daybed. {{L1a}}",
       "Over the next two seconds, she wrings the rag over a wooden bucket, water trickling into it with a bright splash, and her mouth curls into a sly, growing grin.",
       "By the fourth second, her eyebrows bounce once and she scrubs the brick in quick circles with a rhythmic squeak, while behind her the master's brush keeps moving in slow strokes.",
       "In the final second, she leans closer to the daybed, still scrubbing."
     ]},
    {"shot": "S16",
     "framing": "a medium close-up of <Subject 2>, the tall master with long silver hair held by a white jade crown and ice-blue phoenix eyes, seated behind the desk at frame right",
     "camera": "The camera holds a static shot.",
     "beats": [
       "{{L1b}} On the last words, his knuckles whiten around the brush and its tip stops in mid-stroke above the scroll with a faint scratch.",
       "His jaw tightens and his lips stay pressed together while one bead of ink swells at the brush tip."
     ]},
    {"shot": "S17",
     "framing": "a medium-wide shot with <Subject 1>, the disciple with a high black ponytail tied by a red silk ribbon, small in the left foreground beside the daybed, and <Subject 2>, the master with long silver hair held by a white jade crown, rigid behind the desk at frame right",
     "camera": "The camera holds a static shot.",
     "beats": [
       "She ducks her head and scrubs harder, her shoulders shaking with suppressed laughter while the rag squeaks against the brick.",
       "Behind her, he sits motionless with the brush raised, his gaze fixed on the back of her head, lips closed to the end of the shot."
     ]}
  ],
  "soundscape": "A soft night room tone fills the bedchamber while bamboo leaves rustle faintly against the windows. Water trickles into the wooden bucket, the damp rag squeaks in quick circles on the bricks, a brush tip scratches to a stop on paper, and the oil lamp flame hisses quietly.",
  "upstream_flags": []
}
```

### 拼装结果（脚本生成，只展示 detailed_description；其余各段同正例 1 规则生成）
```text
detailed_description:
The target video is in 3D CG Chinese xianxia animation style. A single green-glass oil lamp casts warm amber light, and bamboo shadows sway across the paper windows in cool blue.
[Shot 1] The shot begins from <Picture 1>, a medium shot of <Subject 3>, the lamplit bedchamber with dark green floor bricks, a white jade daybed at frame left, and the rosewood desk at frame right. The camera pushes in with small amplitude at slow speed toward her face. <Subject 1>, the young disciple with a high black ponytail tied by a red silk ribbon and a fitted black-and-red martial outfit, kneels on the bricks in the left foreground beside the daybed, both hands on a damp grey rag. Deep in the background at frame right, <Subject 2>, the tall master with long silver hair held by a white jade crown, sits behind the lamplit desk with a brush in hand, his eyes lowered to a scroll and his lips pressed together. Both hold the opening pose for a brief moment; then, in the first second, her fox-like eyes slide sideways toward the dark gap under the daybed. <Subject 1> (S1), a girl of about eighteen who speaks quickly in a bright, sweet, mid-high voice whose timbre follows <Audio 1>, gleeful and conspiratorial at a fast pace, says in an off-screen voiceover: <d>[Chinese] 大冷天藏床底，入夜还禁足，准是单身师尊追白月光被拒，<scenetrans></d> while her lips remain completely closed, and the voiceover continues seamlessly across the cut. Over the next two seconds, she wrings the rag over a wooden bucket, water trickling into it with a bright splash, and her mouth curls into a sly, growing grin. By the fourth second, her eyebrows bounce once and she scrubs the brick in quick circles with a rhythmic squeak, while behind her the master's brush keeps moving in slow strokes. In the final second, she leans closer to the daybed, still scrubbing.
[Shot 2] At 00:05.375, the camera cuts to a medium close-up of <Subject 2>, the tall master with long silver hair held by a white jade crown and ice-blue phoenix eyes, seated behind the desk at frame right. The camera holds a static shot. <Subject 1> (S1) says in an off-screen voiceover: <d>[Chinese] <scenetrans>背地藏了一箱酸情诗！</d> carrying over from the previous shot. On the last words, his knuckles whiten around the brush and its tip stops in mid-stroke above the scroll with a faint scratch. His jaw tightens and his lips stay pressed together while one bead of ink swells at the brush tip.
[Shot 3] At 00:07.875, the camera cuts to a medium-wide shot with <Subject 1>, the disciple with a high black ponytail tied by a red silk ribbon, small in the left foreground beside the daybed, and <Subject 2>, the master with long silver hair held by a white jade crown, rigid behind the desk at frame right. The camera holds a static shot. She ducks her head and scrubs harder, her shoulders shaking with suppressed laughter while the rag squeaks against the brick. Behind her, he sits motionless with the brush raised, his gaze fixed on the back of her head, lips closed to the end of the shot.
```
（本段只有姜离发声，subject_definitions 只含 `<Audio 1>`；summary 前缀仍为 `[keyframe completion + reference generation + audio reference]`。）

---

## 正例 3 · F 段（无台词大幅物理动作单镜，首尾帧）

### 段卡（输入）
- 段号 `EP02_G11`，类型 F（FL2VA 首尾帧），场景：太清寝殿·入夜，`axis_side` A，不裁头
- 生成 3.0s（72f）→ 总长 124f（5.167s）；实剪 3.0s，保留**尾部窗口** 00:02.167–00:05.167（第 52–124 帧），前 2.167s 为蓄势、成片裁掉
- 段首首帧 Picture 1：低机位中全景，素纱屏风居中，屏后沈清寒剪影半披新袍，画左露出软榻一角
- 尾帧 Picture 2：`track_side` 的落幅构图——同一机位高度与景别，机位已随他向左横移后停住：软榻移到画面中部，沈清寒敞襟白袍、压低重心蹲在软榻边（画面中部偏左），左手探向榻底阴影，屏风退到画右边缘、在他身后回稳
- 下一镜若承接这个蹲姿且机位与这一落幅构图一致，下一段直接复用 Picture 2 作首帧；成片保留的末帧正是这个姿态
- 镜头表：S31，camera_move `track_side`，画内角色 沈清寒，内容：血符嗡鸣，屏风被劲风掀开，沈清寒敞襟破屏冲出扑向软榻，里襟露出灵气封严的油纸角
- 拟音清单：S31 血符低频嗡鸣、屏风"哗啦"、急促脚步、衣袍翻飞

### 槽位 JSON（输出）
```json
{
  "segment": "EP02_G11",
  "shots": [
    {"shot": "S31",
     "framing": "the silhouette of the tall master with long silver hair behind a tall pale gauze screen at the center of a low-angle medium-wide shot of the night bedchamber",
     "camera": "From the second second onward, the camera tracks left at fast speed beside him and comes to rest as he reaches the daybed.",
     "beats": [
       "Dark green floor bricks fill the foreground, the edge of a white jade daybed shows at frame left, and the silk panel glows amber from the oil lamp behind the camera while the silhouette stands frozen, one arm half inside a fresh white robe.",
       "In the first two seconds, a low droning hum rises from under the daybed and a pulse of dark red light flickers across the bricks; the silhouette snaps its head toward the sound and yanks the robe over both shoulders.",
       "Just after the second second, he lunges forward, and the gust from his body whips the gauze panel aside with a sharp silk crack while the stand rocks on its feet.",
       "By the third second, he bursts through the opening into full view: long silver hair streaming behind a white jade crown, ice-blue phoenix eyes wide and fixed on the daybed, the frost-white robe hanging open and untied, its silver cloud embroidery flashing in the lamplight.",
       "In the fourth second, he crosses two long strides toward the daybed, the open robe flaring behind him and revealing, at the inner fold of his under-robe, one corner of a sealed oil-paper packet held in place by a faint pale-blue shimmer of spirit energy. His boots strike the bricks with hard, quick thuds.",
       "In the fifth second, the camera stops with the daybed at center frame; he drops his weight low beside it, just left of center, his left hand reaching ahead toward the shadow beneath it, while the gauze panel at the right edge of frame swings back and settles on its stand and the dark red light pulses again across his white sleeve to the end of the shot."
     ]}
  ],
  "soundscape": "A low droning hum from beneath the daybed runs under the whole shot, joined by the sharp crack of the gauze panel whipping aside and the wooden stand rattling on the bricks. Silk robes snap and rustle as he moves, his boots land in hard, quick thuds, and the gauze settles with a soft hiss.",
  "upstream_flags": []
}
```

### 拼装结果（脚本生成）
```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 5.17-second mark of the target video.

integrated_multimodal_description: [Shot 1] 3D CG Chinese xianxia animation, the silhouette of the tall master with long silver hair behind a tall pale gauze screen at the center of a low-angle medium-wide shot of the night bedchamber begins in the position and framing established by Picture 1. From the second second onward, the camera tracks left at fast speed beside him and comes to rest as he reaches the daybed. Dark green floor bricks fill the foreground, the edge of a white jade daybed shows at frame left, and the silk panel glows amber from the oil lamp behind the camera while the silhouette stands frozen, one arm half inside a fresh white robe. In the first two seconds, a low droning hum rises from under the daybed and a pulse of dark red light flickers across the bricks; the silhouette snaps its head toward the sound and yanks the robe over both shoulders. Just after the second second, he lunges forward, and the gust from his body whips the gauze panel aside with a sharp silk crack while the stand rocks on its feet. By the third second, he bursts through the opening into full view: long silver hair streaming behind a white jade crown, ice-blue phoenix eyes wide and fixed on the daybed, the frost-white robe hanging open and untied, its silver cloud embroidery flashing in the lamplight. In the fourth second, he crosses two long strides toward the daybed, the open robe flaring behind him and revealing, at the inner fold of his under-robe, one corner of a sealed oil-paper packet held in place by a faint pale-blue shimmer of spirit energy. His boots strike the bricks with hard, quick thuds. In the fifth second, the camera stops with the daybed at center frame; he drops his weight low beside it, just left of center, his left hand reaching ahead toward the shadow beneath it, while the gauze panel at the right edge of frame swings back and settles on its stand and the dark red light pulses again across his white sleeve to the end of the shot. He settles into the pose, spacing, and composition established by Picture 2 at the end of the shot.

overall_soundscape: A low droning hum from beneath the daybed runs under the whole shot, joined by the sharp crack of the gauze panel whipping aside and the wooden stand rattling on the bricks. Silk robes snap and rustle as he moves, his boots land in hard, quick thuds, and the gauze settles with a soft hiss.

non_diegetic_music: N/A
```
（F 段只填 `framing`、`camera`、`beats`、`soundscape`；`framing` 以主体开头，脚本在其后接 "begins in the position and framing established by Picture 1"；关键动作与落幅写进尾部保留窗口，最后一拍写到与尾帧 Picture 2 一致的姿态与构图——带运镜的 F 段，尾帧就是运镜停住时的落幅构图，最后一拍同时写清镜头停在哪里、地标移到画面哪里；首行对齐句与末尾落幅句由脚本生成，落幅句主语按 `characters[]` 与 `pronoun` 取 `He`。带台词的大幅动作是 R 段单镜，按正例 1 的槽位填写，`beats` 写成一条连续动作路径。）

---

## 正例 4 · R 无首帧段（片段，挂场景空镜）

### 段卡（输入）
- 段号 `EP02_G08`，类型 R（无首帧、无人开口；`first_frame_mode = env_plate`，导演 HITL 删图后形成），场景：太清寝殿·入夜，`axis_side` A，总长 124f，段头裁切 0f（不接 AddGuide，Shot 1 实剪从第 0 帧起）
- `<Picture 1>` = 场景空镜 `env_taiqing_bedchamber_night_A.png`（只提供环境外观）；`<Subject 1>` 沈清寒（`<Picture 2>` 半身定妆图，`traits` 同正例 1）；`<Subject 2>` 环境
- 段卡站位：沈清寒坐在画右书案后，面朝画左（S20 画内角色：沈清寒）

### 槽位 JSON（输出，节选）
```json
{
  "picture1": "",
  "environment": "dark green floor bricks, a white jade daybed, paper windows with bamboo shadows, and a rosewood writing desk with an oil lamp",
  "lines": {},
  "shots": [
    {"shot": "S20",
     "framing": "a medium shot of the lamplit bedchamber from the daybed side, with <Subject 1> seated behind the rosewood desk at frame right facing left, the oil lamp at his elbow and the paper windows glowing behind him",
     "camera": "The camera holds a static shot.",
     "beats": ["..."]}
  ]
}
```

### 拼装结果（节选）
```text
subject_definitions:
<Subject 1> is the tall young immortal master, as shown in <Picture 2>, with long silver hair held by a white jade crown, ice-blue phoenix eyes, and a frost-white wide-sleeved robe with silver cloud embroidery.
<Subject 2> is the bedchamber environment shown in <Picture 1>, featuring dark green floor bricks, a white jade daybed, paper windows with bamboo shadows, and a rosewood writing desk with an oil lamp.

summary:
[reference generation] ... <Picture 1> defines the environment of <Subject 2>, and <Picture 2> defines the appearance of <Subject 1>.

detailed_description:
The target video is in 3D CG Chinese xianxia animation style. ...
[Shot 1] A medium shot of the lamplit bedchamber from the daybed side, with <Subject 1> seated behind the rosewood desk at frame right facing left, the oil lamp at his elbow and the paper windows glowing behind him. The camera holds a static shot. ...
```
（无首帧段：`picture1` 填 `""`，Shot 1 的 `framing` 写出完整开场画面与站位；空镜不单列 Picture 条目、retention 没有首帧行、`[Shot 1]` 直接从 `framing` 开始。）
