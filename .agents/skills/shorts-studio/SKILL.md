---
name: shorts-studio
description: >-
  个人私梗与精品小短片极简导演工作台（10–60 秒 / 1–6 条短包 / 零编译机 / 零审美说教）。
  当用户想做一个个性化小视频、私梗脑洞、实验短片、不想走 80 集商业短剧重型流水线时加载本 Skill。
---

# Shorts Studio · 个人短片极简导演工作台

> **核心理念**：创作者的品味与私梗是唯一标准，绝不用商业短剧八股（3 秒钩子、三段笑点心电图）干涉审美；只保留 **MiniMax H3 客观物理/音画硬排雷护栏**，3 步直接出片。

---

## 一、极简 4 步流程（两道纯技术排雷，零审美说教）

1. **Step 1 · 热聊脑暴 + 直写轻分镜表（Markdown）**
   - 自由碰撞创意、私梗与氛围（推荐先用 `/grill-me` 深度磨梗），读取 [编剧分镜直写精华卡.md](../../../standards/shorts_studio/编剧分镜直写精华卡.md)，直接产出 **1–6 个短包（`2–3 镜 / 124–192f`）** 的 Markdown 轻分镜表，一次性抽好参考图与干声 WAV，**无需 `series_bible.json` 或 `compile_v11.py`**。

2. **Step 2 · 零上下文「编剧分镜排雷官」抽物理/节奏硬雷**
   - 派 1 名陌生 `research` 子 Agent（`[ROLE: REVIEWER]`），只读 [Reviewer_编剧分镜排雷卡.md](../../../standards/shorts_studio/Reviewer_编剧分镜排雷卡.md) + 轻分镜表，严禁评价审美与梗，只抽掉站桩、物理地狱、景别打架、语速撑爆、孤立单镜、越轴与资产超载 5 类硬雷。

3. **Step 3 · 冻结共享锚点块 → 直写 H3 最终提示词 `.txt`**
   - 读取 [H3_直写精华卡.md](../../../standards/shorts_studio/H3_直写精华卡.md)，先亲眼看参考图并**冻结 1 份 15 行「共享锚点块」**（含全片逐字复用的 2 句画风+主光锁、全部角色/空镜/道具精炼英文锚点、`subject_definitions` 固定排序「空镜→角色→道具」及统一景别全称与慢动作语法位）；
   - 多包并行写词时，向中后段写词师额外投喂**上一包尾镜的 1 镜接缝上下文（站位、距离与手持道具落点）**，直接产出干净的 6 段式英文提示词 `clip01.txt`、`clip02.txt`...

4. **Step 4 · 单包纯技术排雷 + 全片接缝与戏味终核 → 直跑出片**
   - **4A 单包技术排雷**：派零上下文 `research` 子 Agent（`[ROLE: REVIEWER]`，核图用 `flash`），只读 [Reviewer_纯技术排雷卡.md](../../../standards/shorts_studio/Reviewer_纯技术排雷卡.md) + `clipXX.txt`（+ 可选参考图 ≤4 张），抽干语法/音画绑定、CFG=1 粉红大象与图文打架雷（严守「等量戏味替换红线」）；
   - **4B 全片接缝与戏味终核（多包必跑）**：单包补丁打完后，派 1 名轻量 `research` 子 Agent 通读 `轻分镜表 + 全部 clipXX.txt`，专核 3 项：① 跨包接缝站位/道具连续性；② 全片 2 句画风+主光锁与 `subject_definitions` 排序 100% 逐字一致；③ 技术补丁是否稀释了原剧本的喜剧符号、手势或微表情张力；
   - 两道终核全 `CLEAN` 后，用 [run_h3_quick.py](../../../shared_scripts/run_h3_quick.py) 直接上卡出片（或拖入 ComfyUI 网页跑）：

```bash
# 本地 0 元体检与拓扑校验
python shared_scripts/run_h3_quick.py \
  --prompt clip01.txt --refs env.png,char.png --auds voice.wav --frames 158 \
  --out clip01.mp4 --dry-run

# 上云端 4090 直出（跑完自动关机）
python shared_scripts/run_h3_quick.py \
  --prompt clip01.txt --refs env.png,char.png --auds voice.wav --frames 158 \
  --out clip01.mp4 --host <H> --port <P> --pw <PW> --auto-shutdown
```
