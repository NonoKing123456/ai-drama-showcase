# AI 短片极简导演工作台 · AI Shorts Studio

一套**开箱即用**的个人 AI 短片创作知识库与轻量 Agent 工作台（适配 Antigravity / Claude Code / Cursor 等 AI 编程与创作工具）。  
拉取仓库后，直接用 AI 打开本目录，即可按沉淀好的正向指南写分镜、出图、写视频提示词、排雷与剪辑出片。

> 在线成片展映页（GitHub Pages）：👉 **https://nonoking123456.github.io/ai-drama-showcase/**

---

## 一、快速开始（拉取即用）

```bash
git clone https://github.com/NonoKing123456/ai-drama-showcase.git
cd ai-drama-showcase
```

1. **用 AI Agent 打开本目录**：Agent 会自动读取 [`AGENTS.md`](AGENTS.md) 与 [`.agents/skills/shorts-studio/SKILL.md`](.agents/skills/shorts-studio/SKILL.md)。
2. **新手先看入门教程**：[`docs/同事上手/01_即梦AI短片新手教程.md`](docs/同事上手/01_即梦AI短片新手教程.md)（零基础跑通第一条短片）。
3. **直接开干**：告诉 AI 你想拍什么短片（如“帮我用 H3 / HappyWan / 即梦做一条 20 秒的搞笑短片”或“把这段舞蹈视频换人”），AI 会按需翻阅下方对应单卡带你 3 步出片。

---

## 二、核心目录架构

```text
├── AGENTS.md                        # AI 协作 5 条核心原则
├── .agents/skills/shorts-studio/    # 极简 3 步短片工作台 Skill
├── standards/
│   ├── models/                      # 【按模型】一模型一卡：提示词怎么写
│   │   ├── H3_视频写词指南.md
│   │   ├── Seedream_生图指南.md
│   │   ├── HappyWan_写词指南.md
│   │   └── MAGI-2_写词指南.md
│   └── playbooks/                   # 【按场景/工序】一件事一卡：这类片怎么做
│       ├── 短片分镜直写卡.md
│       ├── 通用审片排雷卡.md         # 编剧 / 分镜 / H3 技术三合一排雷
│       ├── H3_舞蹈换人卡.md
│       ├── 产品展示_四宫格轻转卡.md
│       ├── 通用剪辑心法卡.md         # 软件无关：Murch 六法则 + 声画桥接 + 混音规范
│       ├── 达芬奇剪辑卡.md           # DaVinci Resolve 21+ MCP 执行角色卡
│       └── 剪映5.9_MCP剪辑卡.md      # 剪映 5.9 MCP 草稿执行角色卡
├── refs/
│   └── H3_提示词正反示范与自查手册.md # H3 写词正反案例速查
├── docs/同事上手/                    # 新手教程、写词参考包与画布脚本
└── shared_scripts/                  # 原子工具脚本（H3 直出、云端算力、剪辑辅助）
```

---

## 三、9 张实战正向单卡速查

### 按模型（`standards/models/`）
- **MiniMax H3（Ref2VA 音画同出 + 动作戏）**：[`standards/models/H3_视频写词指南.md`](standards/models/H3_视频写词指南.md)
- **Seedream（角色/场景/道具抽卡生图）**：[`standards/models/Seedream_生图指南.md`](standards/models/Seedream_生图指南.md)
- **HappyWan（多模态视频写词）**：[`standards/models/HappyWan_写词指南.md`](standards/models/HappyWan_写词指南.md)
- **MAGI-2（视频生成写词）**：[`standards/models/MAGI-2_写词指南.md`](standards/models/MAGI-2_写词指南.md)

### 按场景与工序（`standards/playbooks/`）
- **短片分镜直写**：[`standards/playbooks/短片分镜直写卡.md`](standards/playbooks/短片分镜直写卡.md)
- **客观审片排雷（3 合 1）**：[`standards/playbooks/通用审片排雷卡.md`](standards/playbooks/通用审片排雷卡.md)
- **舞蹈视频换人**：[`standards/playbooks/H3_舞蹈换人卡.md`](standards/playbooks/H3_舞蹈换人卡.md)
- **产品展示四宫格轻转**：[`standards/playbooks/产品展示_四宫格轻转卡.md`](standards/playbooks/产品展示_四宫格轻转卡.md)
- **通用剪辑心法（软件无关）**：[`standards/playbooks/通用剪辑心法卡.md`](standards/playbooks/通用剪辑心法卡.md)
- **达芬奇 MCP 后期剪辑**：[`standards/playbooks/达芬奇剪辑卡.md`](standards/playbooks/达芬奇剪辑卡.md)
- **剪映 5.9 MCP 后期剪辑**：[`standards/playbooks/剪映5.9_MCP剪辑卡.md`](standards/playbooks/剪映5.9_MCP剪辑卡.md)

---

## 四、原子脚本工具（`shared_scripts/`）

- [`run_h3_quick.py`](shared_scripts/run_h3_quick.py)：H3 提示词本地 0 元体检 & 云端 GPU 一键直出（支持跑完自动关机）
- [`autodl_pro.py`](shared_scripts/autodl_pro.py)：AutoDL 云端算力管理与关机核验
- [`baidu_pan.py`](shared_scripts/baidu_pan.py)：网盘素材传输工具
- [`build_jianying_draft.py`](shared_scripts/build_jianying_draft.py) / [`retime_align.py`](shared_scripts/retime_align.py)：剪映草稿生成与变速对齐辅助

---

## 五、往期成片展映

在线播放页：**https://nonoking123456.github.io/ai-drama-showcase/**

1. **《霸道总统特朗普爱上离异带娃在白宫干保洁的我》· EP01**（1080×1920 竖屏喜剧；4K 原片见 [Releases](https://github.com/NonoKing123456/ai-drama-showcase/releases)）
2. **《小师妹她表面乖巧，心里全在吃瓜》· EP01**（3D 仙侠轻喜剧）
