---
name: shorts-studio
description: >-
  个人短片与私梗极简导演工作台（10–60 秒 / 1–6 条短包 / 零审美说教）。
  当用户想做一条个性化短片、私梗脑洞、实验视频或产品/舞蹈短片时加载本 Skill。
---

# Shorts Studio · 个人短片极简导演工作台

> **核心理念**：创作者的品味与私梗是唯一标准，绝不用商业短剧八股干涉审美；只保留客观物理/音画硬排雷护栏，3 步直接出片。
>
> **专项玩法直达**（不走下方分镜流程）：
> - **舞蹈换人**：直接看 [`H3_舞蹈换人卡.md`](../../../standards/playbooks/H3_舞蹈换人卡.md)
> - **产品展示四宫格**：直接看 [`产品展示_四宫格轻转卡.md`](../../../standards/playbooks/产品展示_四宫格轻转卡.md)
> - **后期剪辑（心法与软件解耦）**：先读 [`通用剪辑心法卡.md`](../../../standards/playbooks/通用剪辑心法卡.md)，再按软件选 [`达芬奇剪辑卡.md`](../../../standards/playbooks/达芬奇剪辑卡.md) 或 [`剪映5.9_MCP剪辑卡.md`](../../../standards/playbooks/剪映5.9_MCP剪辑卡.md)

---

## 极简 4 步解耦流程（零审美说教 · 分镜与模型拆包彻底分离）

### Step 1 · 脑暴定梗 → 直写通用轻分镜表（模型无关） + 排雷
1. 自由碰撞创意与节奏档位（需要深聊可用 `/grill-me`），读取 [`短片分镜直写卡.md`](../../../standards/playbooks/短片分镜直写卡.md)，直接产出**纯镜头序列的 Markdown 通用轻分镜表**（附场景罗盘与笑点/情绪节点清单，不绑具体视频模型的时长/帧数上限），同时准备好参考图与干声 WAV。
2. **客观排雷**：派 1 名陌生 `research` 子 Agent（`[ROLE: REVIEWER]`），只读 [`通用审片排雷卡.md`](../../../standards/playbooks/通用审片排雷卡.md)（第一、二节）+ 通用轻分镜表；只列 `【必坏】/【提醒】`，不写替换句、不评审美。修完 `【必坏】` 即可进入下一工序。

### Step 2 · 选定视频模型 → 独立拆包打包 & 冻结锚点
- 按选用的目标视频模型读取对应单卡（H3 看 [`H3_视频写词指南.md`](../../../standards/models/H3_视频写词指南.md) 第一节，其余按需读 `standards/models/` 下对应指南），将通用分镜表拆分为符合该模型时长/帧数/说话人/参考图上限的生成短包（如 H3 拆为 `124–192f` 的 `P01, P02...` 及按需 `B01`）。
- 若用 H3 多包出片：先亲眼看参考图，**冻结 1 份共享锚点块**（全片逐字复用的 2 句画风+主光锁、`subject_definitions` 固定排序「空镜→角色→道具」），再直出干净的 6 段式英文 `clip01.txt`、`clip02.txt`...

### Step 3 · 模型拆包与提示词排雷 → 直跑出片
1. **技术排雷**：派零上下文 `research` 子 Agent（`[ROLE: REVIEWER]`，核图用 `flash` 且 ≤4 张/次），只读 [`通用审片排雷卡.md`](../../../standards/playbooks/通用审片排雷卡.md)（第三节）+ `clipXX.txt` + 本包笑点 + 参考图；多包时顺带核一眼跨包接缝、拆包硬边界与锚点一致性。修完 `【必坏】` 即 `CLEAN`。
2. **直跑出片**：使用 [`run_h3_quick.py`](../../../shared_scripts/run_h3_quick.py) 本地体检或上云端 4090 直出（跑完自动关机核验零计费）：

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
