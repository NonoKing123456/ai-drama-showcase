# MiniMax H3 官方文档存档（权威留档，仅供查证，不直接投喂写词 Agent）

- 归档日期：2026-12-01
- 来源仓库：https://github.com/MiniMax-AI/MiniMax-H3 @ commit 199b7d0e1fd95e7b3eafa8c15eca692534142427（2026-10-28）→ 本地 repo/
- ComfyUI 节点：https://github.com/Comfy-Org/ComfyUI/blob/a286ac2fb49ef3f1a3f599e42c48f8af906fce71/comfy_extras/nodes_minimax_h3.py（2026-11-19）→ 本地 comfyui/
- 获取方式：GitHub contents API 原文，未做任何修改。规范引用时写「官方存档 文件:行号」。
- 更新方式：上游有新 commit 时整体重拉，旧版本另存为 _archive/<commit>/，不要手改本目录文件。

| 文件 | 字节 | sha256 | 用途 |
|---|---|---|---|
| `comfyui/nodes_minimax_h3.py` | 42150 | `32da0ea654f884b6…` | 节点参数、训练帧区间、AddGuide 像素锁 |
| `repo/README.md` | 40195 | `c2110b3754d927b1…` | 仓库总览 |
| `repo/README.zh-CN.md` | 36954 | `9f6d4d9c030f9505…` | 仓库总览 |
| `repo/processor/chat_template.json` | 5499 | `5c72a170d2a4a1a3…` | 文本编码器 chat 模板（核对是否内置拼接模板） |
| `repo/scripts/readme/full-2k-i2va-h3-base.sh` | 1166 | `d7d9a3f7d0dd90b6…` | 官方可复现请求（完整提示词实例） |
| `repo/scripts/readme/full-2k-ref2va-h3-base.sh` | 1456 | `a7fcd7ac1bba8924…` | 官方可复现请求（完整提示词实例） |
| `repo/scripts/readme/reproducible-768p-fl2va-request.sh` | 5718 | `82d1c06897da37e5…` | 官方可复现请求（完整提示词实例） |
| `repo/scripts/readme/reproducible-768p-ref2va-request.sh` | 5047 | `73ea0e5cc94440b2…` | 官方可复现请求（完整提示词实例） |
| `repo/scripts/readme/reproducible-768p-t2va-request.sh` | 3425 | `78bfe72365f27a53…` | 官方可复现请求（完整提示词实例） |
| `repo/skills/3d-animation-short-generator/SKILL.cn.md` | 39545 | `54767a6b3c019439…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/SKILL.md` | 14961 | `92f1130ccf456b3e…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/meta.yaml` | 2197 | `dbc9a379b7a808e7…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/references/fallback-policy.md` | 3930 | `c3dcfd75c1744dfb…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/references/model-selection.md` | 4686 | `fb020acd0a8a4225…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/references/qc-checklist.md` | 7308 | `ffd9b192f09aff8c…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/references/shot-table-spec.md` | 7803 | `d4770ff3f7c6d1d8…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/3d-animation-short-generator/references/storyboard-guidelines.md` | 14959 | `a1a5aaed9681dd2f…` | 官方 3D 动画短片流程（分镜表、逐秒指令、参考锚点） |
| `repo/skills/README.md` | 8408 | `d993939102d1b062…` | 仓库总览 |
| `repo/skills/co-op-game-intro-generator/SKILL.cn.md` | 7673 | `42120f68416eb0ba…` | 官方 H3 视频/确认图提示词模板示例 |
| `repo/skills/co-op-game-intro-generator/references/h3-confirmation-image-template.md` | 14001 | `344325132841a673…` | 官方 H3 视频/确认图提示词模板示例 |
| `repo/skills/co-op-game-intro-generator/references/h3-video-prompt-template.md` | 10331 | `7fac20c236de585d…` | 官方 H3 视频/确认图提示词模板示例 |
| `repo/skills/h3-prompt-writing/SKILL.md` | 2623 | `a7000443588ca3f1…` | 写词总则（时长 4–15s、具体词优先） |
| `repo/skills/h3-prompt-writing/references/base-en.txt` | 15773 | `2cfebc096a6e0837…` | I2VA/FL2VA/T2VA 写法（多镜头 [Shot N] At、画外音、运镜幅度速度） |
| `repo/skills/h3-prompt-writing/references/ref-en.txt` | 23553 | `1e574f356716ad55…` | Ref2VA 六段式、retention 级别、keyframe vs reference |
