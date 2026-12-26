# 本地交接工具

搭档在工作台根目录使用 `python3 tools/studio.py 项目名 命令`。Python 标准库即可。一个项目由一位搭档顺序写入。以下用虚构项目说明操作，正文文件由实际讨论和创作产生，路径相对当前目录，文件编码 UTF-8。

## 从讨论到交稿

```bash
python3 tools/studio.py 雨夜 init --target 120
python3 tools/studio.py 雨夜 freeze projects/雨夜/共识.md --user "就守住两个人都想道歉这个点"
python3 tools/studio.py 雨夜 brief
python3 tools/studio.py 雨夜 submit projects/雨夜/剧本.md --author 编剧会话1 --seconds 156
python3 tools/studio.py 雨夜 status
```

`--target` 是期望时长，`--limit` 是用户明确的硬上限，单位为秒，均可省略。剧本交稿需另报当前估时。例中多出来的 36 秒会被标出。若超过硬上限，工具保留审阅原话并阻止采用。估时由创作者提供，工具不代替试读。

`brief` 交给创作者，包含已确认共识、时长条件和各环节选中的文字原件。创作者另取必要素材。改稿时另传本轮原稿和具体争议。

## 剧本和分镜岗位

在剧本、分镜环节，给 `brief`、`blind`、`impression` 加 `--role`，分别附上当前环节的创作、初读、复读说明。三次输出分开交。其余环节先按岗位说明人工组织。

```bash
python3 tools/studio.py 雨夜 brief --role
python3 tools/studio.py 雨夜 submit projects/雨夜/分镜.md --author 分镜会话1
python3 tools/studio.py 雨夜 blind 分镜审阅会话1 --role
python3 tools/studio.py 雨夜 impression 分镜审阅会话1 "我一直在等门外那个人进来。" --role
```

上例从已选好剧本、美术的分镜环节开始。每镜以单独一行 `### 01 · 4.5秒` 起头，后接正文，二级标题可分场。镜号从 1 连续排列。交稿会累加时长并在 `status` 标出超时。逐镜标时可用小数，省略 `--seconds`。没有镜号标题的旧自由稿可用 `--seconds` 手报整秒。工具只核对标时，台词和动作能否演完仍需排演。

## 分两步审阅

```bash
python3 tools/studio.py 雨夜 blind 文学编辑会话1
python3 tools/studio.py 雨夜 impression 文学编辑会话1 "我以为他会开口，他只是把伞收了回去。"
python3 tools/studio.py 雨夜 review 文学编辑会话1 ok projects/雨夜/独立审阅.md
```

1. 用独立上下文。先只给 `blind` 输出和必要的匿名素材。多稿顺序随机，同轮重取顺序不变。搭档检查正文和附件中的署名、版号或评价，避免泄露。
2. 用 `impression` 记录第一感受，随后给出匿名编号对应的估时、共识与已选上游原件。多稿时请审阅者逐稿判断并比较。审完再由搭档用 `show vN` 查看本次交稿的 `blind.order`，依序对应作品 1、2 等。只把本次交稿的结论记入 `review`，保留完整比较原文。仍有争议时另行追问。
3. `ok` 表示专业底线成立，允许带着艺术分歧选稿。`return` 表示有具体底线问题，需修复。重新 `submit` 会生成新版本，换上下文复审。第二轮艺术改稿用 `--idea` 说明遗留问题和新办法，连续两次底线失败后用 `--recovery` 记录已经采取的调整。

## 选择、授权和回查

```bash
python3 tools/studio.py 雨夜 show v1 --text
python3 tools/studio.py 雨夜 choose v1 --user "用原稿" --reason "停顿多留一拍更动人"
python3 tools/studio.py 雨夜 delegate 美术 on --user "美术这轮你来选"
python3 tools/studio.py 雨夜 status
```

- `show v1` 查看稿件及对应审阅，`show c1` 查看共识及确认依据。加 `--text` 只取原文。`log` 回查按时间记录的操作和决定。
- `delegate` 逐环节记录剧本、美术、分镜的授权，`off` 撤回。托管只覆盖该次选择，采用后失效。已托管和日常提示词执行可省去 `choose` 的 `--user`，仍要说明理由。提示词涉及改变核心方向时先回到共识讨论。
- 在已选上游要重做时使用 `reopen 美术 --user "重新做美术" --reason "改变造型"`。保留剧本，清掉美术及后续的当前选择和托管。变更核心共识须重新 `freeze`，附用户原话与 `--reason`。第一阶段保守地从剧本开始重新核对，历史记录可查。
- `--user` 只能记真实确认原话。工具能阻止同一标识自审，无法核验身份、原话真伪或上下文隔离。没有独立审阅时停在待审。不可用示例文字代替实际记录。
