# H3 音画同出多镜短包正例（v11.2 · 无预演/无首帧 · 人声+环境音/零 BGM）

> 写词 Agent（Hat 3B）每次交付 1 份精简**槽位 JSON**；格式层（`subject_definitions` / `retention_analysis` / `[Shot N] At MM:SS.mmm` / `<Audio>` / `<d>` / `non_diegetic_music: N/A`）全部由 `shared_scripts/assemble_h3_v11.py` 确定性拼装。

---

## 正例：3 镜 8.0 秒（192f）双空镜 + 道具 + H3 原生人声/环境音

### 1. 写词 Agent 交付的槽位 JSON（`h3_slots/EP01_G03.json`）

```json
{
  "seg_id": "EP01_G03",
  "summary": "In the sunlit wooden corridor, <Subject 1> raises <Subject 5> to question <Subject 2>, whose smile briefly stiffens as she cradles <Subject 6>.",
  "env_details": {
    "CORR": "dark wooden corridor planks, carved lattice windows, tall vermilion pillars, warm afternoon sunbeams",
    "CORR_180": "reverse corridor archway, deep wooden eaves, carved side windows, warm golden side light"
  },
  "line_tones": {
    "L1": "cold, calm, incisive"
  },
  "shots": [
    {
      "shot_index": 1,
      "framing": "A close-up in <Subject 3> of <Subject 1> centered, facing three-quarter right, raising <Subject 5> lightly by two fingers.",
      "camera": "The camera pushes in slowly.",
      "beats": "<Subject 1>'s ice-blue gaze sharpens on the warm iron surface of <Subject 5>. {{L1}} His jaw stays crisp and steady as afternoon sunbeams glint across the dark token."
    },
    {
      "shot_index": 2,
      "framing": "an eye-level medium close-up in <Subject 4> of <Subject 2> centered, facing three-quarter left, cradling <Subject 6>.",
      "camera": "The camera pushes in slowly.",
      "beats": "<Subject 2>'s gentle smile freezes for a brief beat at his question. She lowers her lashes gracefully, shifting <Subject 6> slightly closer to her waist with calm composure."
    },
    {
      "shot_index": 3,
      "framing": "an eye-level medium two-shot in <Subject 3> with <Subject 1> at frame left holding <Subject 5> and <Subject 2> at frame right cradling <Subject 6>.",
      "camera": "The camera holds a static shot.",
      "beats": "<Subject 1> holds <Subject 5> steady in cold scrutiny while <Subject 2> inclines her head modestly with a soft rustle of silk sleeves."
    }
  ],
  "soundscape": "Quiet sunlit wooden corridor ambience with a faint metallic brush of the iron token and soft silk sleeve rustle.",
  "upstream_flags": []
}
```

---

### 2. `assemble_h3_v11.py` 拼装出的最终 H3 提示词（全文 ~390 词）

```text
subject_definitions:
<Subject 1> is the tall young immortal master, as shown in <Picture 3>, with long silver hair held by a white jade crown, ice-blue phoenix eyes, and a frost-white wide-sleeved robe with silver cloud embroidery.
<Subject 2> is the gentle senior female disciple, as shown in <Picture 4>, with soft black hair pinned with pink pearl hairpins, large watery doe eyes, and a pale pink-and-white lotus silk gown.
<Subject 3> is the wooden palace corridor environment shown in <Picture 1>, featuring dark wooden corridor planks, carved lattice windows, tall vermilion pillars, warm afternoon sunbeams.
<Subject 4> is the reverse wooden palace corridor environment shown in <Picture 2>, featuring reverse corridor archway, deep wooden eaves, carved side windows, warm golden side light.
<Subject 5> is the dark matte cold iron token with fine ash and a dry square vermilion stamp mark, as shown in <Picture 5>.
<Subject 6> is the vermilion lacquer spirit-stone box, as shown in <Picture 6>.
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
[reference generation + audio reference] In the sunlit wooden corridor, <Subject 1> raises <Subject 5> to question <Subject 2>, whose smile briefly stiffens as she cradles <Subject 6>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - identity, hair, and outfit retained.
<Subject 2> (appears in [Shot 2], [Shot 3]): fully_preserved - identity, hair, and outfit retained.
<Subject 3> (appears in [Shot 1], [Shot 3]): fully_preserved - environment architecture and lighting retained.
<Subject 4> (appears in [Shot 2]): fully_preserved - environment architecture and lighting retained.
<Subject 5> (appears in [Shot 1], [Shot 3]): fully_preserved - prop shape, color, and details retained.
<Subject 6> (appears in [Shot 2], [Shot 3]): fully_preserved - prop shape, color, and details retained.
<Audio 1>: reference - speech follows <Audio 1>'s voice timbre without copying the original signal.

detailed_description:
The target video is in 3D CG Chinese xianxia donghua animation style. Warm golden afternoon sunlight slants through the carved side lattice windows of the dark wooden palace corridor, illuminating faces and silk folds with crisp rim highlights.
[Shot 1] A close-up in <Subject 3> of <Subject 1> centered, facing three-quarter right, raising <Subject 5> lightly by two fingers. The camera pushes in slowly. <Subject 1>'s ice-blue gaze sharpens on the warm iron surface of <Subject 5>. <Subject 1> (S1), a man in his late twenties with a deep, cool, low-pitched voice whose timbre follows <Audio 1>, says in a cold, calm, incisive tone at a slow, deliberate pace, <d>[Chinese] 寒铁牌向来冰寒，何以温热带灰？</d>. His jaw stays crisp and steady as afternoon sunbeams glint across the dark token.
[Shot 2] At 00:03.625, the camera cuts to an eye-level medium close-up in <Subject 4> of <Subject 2> centered, facing three-quarter left, cradling <Subject 6>. The camera pushes in slowly. <Subject 2>'s gentle smile freezes for a brief beat at his question. She lowers her lashes gracefully, shifting <Subject 6> slightly closer to her waist with calm composure.
[Shot 3] At 00:05.875, the camera cuts to an eye-level medium two-shot in <Subject 3> with <Subject 1> at frame left holding <Subject 5> and <Subject 2> at frame right cradling <Subject 6>. The camera holds a static shot. <Subject 1> holds <Subject 5> steady in cold scrutiny while <Subject 2> inclines her head modestly with a soft rustle of silk sleeves.

overall_soundscape:
Quiet sunlit wooden corridor ambience with a faint metallic brush of the iron token and soft silk sleeve rustle.

non_diegetic_music:
N/A
```

> **示范亮点**：0°/180° 双空镜与双道具分别绑定；角色外观在段首一次性定义，正文凝练直入动作；`{{L1}}` 自动按分镜情绪注入语速（`at a slow, deliberate pace`）与音色参考；环境拟音贴合画面，BGM 留白交后期。
