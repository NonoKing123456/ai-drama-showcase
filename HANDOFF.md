# AI 影视工作台接力

**从 [ai-film-studio/HANDOFF.md](ai-film-studio/HANDOFF.md) 开始。** 请把 [ai-film-studio/](ai-film-studio/) 作为新工作台根目录，读取[新工作台入口](ai-film-studio/AGENTS.md)。仓库顶层的工作台与项目属于旧版，保持原样。

- [第一性原理完整版](ai-film-studio/PRINCIPLES.review.md)供审阅。[v0.2](ai-film-studio/PRINCIPLES.md)仍是当前入口。
- [最新实验](ai-film-studio/tests/分镜改稿_01/README.md)记录了《豆包》和《小师妹》的六对分镜、十八次盲比及结论限度。
- [独立交接包](ai-film-studio-handoff.zip)包含新工作台的全部 264 个文件，可单独解压。仓库版另适配了早期报告中指向旧项目的链接。
- [历史研究](studio-history/README.md)仅供溯源。旧提案和实验结论不自动生效。

只需新工作台时可下载独立交接包。需要连同历史查看时，使用本分支。

```bash
git clone --branch codex/ai-film-studio-handoff --single-branch --depth 1 https://github.com/NonoKing123456/ai-drama-showcase.git
cd ai-drama-showcase/ai-film-studio
python3 -B -m unittest discover -s tests
python3 -B tests/分镜改稿_01/复核.py
```
