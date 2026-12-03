# Hat 3 · 制片与 H3 双轨工程执行卡（v9.1 · Stage 3–7 机器流水线）

> **隔离铁律**：本卡仅供 **Stage 3–7 下游工程执行 Agent** 使用，**绝对禁止喂给 Hat 1（编剧）与 Hat 2（分镜导演）**，防止技术参数与防呆补丁污染上游创作脑子。

---

## 一、Stage 3 · MiniMax `speech-2.8-hd` 强戏感配音与参考音库
- **唯一语音引擎**：`POST https://api.minimaxi.com/v1/t2a_v2` · `speech-2.8-hd`（`shared_scripts/minimax_tts.py`，全面废止本地 IndexTTS-2.5）。
- **治“播音腔肾虚”配方**：
  1. `timbre_weights` 混音锁死角色跨情绪声线；
  2. 必开 `voice_modify.intensity`（怒吼/霸压 `60–75`、哭诉/吐槽 `50–60`、萌妹隐忍 `35–45`）；
  3. 单句最多 1 个原生标签 `(gasps)/(crying)/(chuckle)`，停顿 `<#0.2#>`–`<#0.35#>`，全剧 `speed ≤ 1.15`。
- **一鱼三吃命令**：
  ```bash
  python shared_scripts/gen_scratch_tts.py projects/<剧名>/storyboard.json
  python shared_scripts/build_ref_audio_bank.py projects/<剧名>/storyboard.json
  ```
  ① 实测 `tts_dur` 自动双写 `epXX_state.json` 卡死时长与 L-cut；② `inner_vo` 母带直进 Stage 7 终版成片；③ 裁 **`3.0s–6.5s`** 饱满纯干声（48kHz mono，严禁 `<2.0s`！）供 Ref2VA `<Audio 1>` 锁音色。

---

## 二、Stage 4–5 · 混合首帧管线与两阶段漏斗冷审
1. **自动引擎分流（`kf_qc.classify_kf_engine`）**：
   - **`seedream55`（约 15%–25% 高危镜，即梦 Seedream 5.5 2K 直出）**：`T3` 极端物理交互、`WS/MLS` 多人纵深同框、隐藏微小证物、精确手势、动接动刹停惯性镜；
   - **`qwen21`（约 75%–85% 常规镜，云端 3090 铺底）**：`T1` 单抽、`T2` Best-of-2 + 云端 `kf_qc.py`（YuNet 人脸数/蓝天/曝光/dHash）硬崩当场重抽；可用 `--skip-seedream` 跳过 Seedream 镜。
2. **场景与传输铁律**：角色卡用 2.5D 半厚涂，**场景/道具严禁半厚涂与脚底白雾**（锁 UE5 光追 + 深色建筑暗部锚点 + 清晰斜影）；场景必须 `ENV_0` 定调 → I2I 派生全套；云端传输一律 `tar.gz` 流式压缩。
3. **门禁与低 Token 预演**：
   ```bash
   python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 1.5
   python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 2
   python shared_scripts/build_animatic.py projects/<剧名>/storyboard.json
   ```
   **两阶段漏斗冷审（省 80%+ Token）**：Pass 1 仅看 `triage_grid_*.jpg` + `sheet_<char>.jpg` + `qc_summary.md`；Pass 2 仅放大检查被圈出的 5–10 张原图。

---

## 三、Stage 6 · MiniMax H3 双轨四模引擎（唯一权威规范：[MiniMax_H3_工业级执行规范_v1.md](../MiniMax_H3_工业级执行规范_v1.md)）
- **必读真理源**：写 H3 视频词与跑 4090 前必须完整执行 [MiniMax_H3_工业级执行规范_v1.md](../MiniMax_H3_工业级执行规范_v1.md) 的 10 条铁律（对标官方 `SKILL.md` / `base-en.txt` / `ref-en.txt` / `nodes_minimax_h3.py` 源码）。
- **黄金锁死参数**：云端 4090 · **20 步无 Turbo LoRA** · `simple` 调度器 · `res_multistep` 采样器 · `BasicGuider(CFG=1)` · 自动级联 `MiniMaxH3SigmaShift(12.0, 3.0)` · `704×1248` · 帧数 `n%17==5`（**`h3_speak ≥ 107f` 主力 `124f–158f`，动作镜 `≥ 90f`，微表情 `≥ 73f`，淘汰 `56f`**）· 参考音库 `3.0s–6.5s` 饱满纯干声。
- **自动双轨四模路由（`--engine auto`，省 ~38% 算力）**：
  - **`I2VA / L2VA / FL2VA`（`MiniMaxH3ImageToVideo`，占 ~75%）**：支持单首帧、单尾帧（`frame_role: "last"` 救场终态图如 S14）与首尾双帧插值；`--fl2v-rounds 1`（1 抽直出）；**严格遵循官方 `base-en.txt` 3 段式完整时序散文（≥3 句主谓句 + 独立三维度运镜句，严禁单句逗号串烧）**，忠实 `style_lock` 画风，`non_diegetic_music: N/A`，严禁含 `<Audio 1>` 或 `<d>`。
  - **`Ref2VA`（`MiniMaxH3ReferenceToVideo` + 自动级联 `MiniMaxH3AddGuide(frame_idx=0)` 第0帧像素锁，占 ~25%）**：仅限 `h3_speak` 开口镜（平铺点号 `ref_images.ref_image_0` / `ref_audios.ref_audio_0` + 双路接图），`--r2v-rounds 2`；**严格遵循官方 `ref-en.txt` 6 段式**：必齐 6 字段 + `<Audio 1>` 3 处绑定（`reference` 禁 `fully_copy`）+ 同屏全主体 `<Subject 1..N>` 穷举防串嘴 + `The shot begins from <Picture 1>` + `<d>[Chinese] 洁净标点原文</d>`（禁 `……`/`——`/`？！`，末尾必终结标点）。
  - 批跑自动先跑完 FL2VA 再切 1 次 UNET 跑 Ref2VA（新 4090 机跑 `shared_scripts/cloud_fastdl_h3_r2v_models.sh` 一键补齐双 UNET）。
- **Vision-First 写词与 Gate 3 硬门禁（100% 代码硬拦）**：必须在首帧成图后先核图再写词；锁死 `style_lock`（3D CG 项目封杀 `2.5D/cel-shaded`）；动作正文 100% 肯定句；`camera_move` 与 Prompt 运镜 100% 一致且禁 `dutch_15 + track_side`；背影镜严禁提 `lips/mouth`；可见人脸 `inner_vo/lcut_cover` 强锁 `lips remain completely closed`；室内声场禁 `sunlit/outdoor/breeze`。
- **执行与上云自检（先跑 A/B 裸 PCM 验音再全量开跑！）**：
  ```bash
  python shared_scripts/gate_check.py projects/<剧名>/storyboard.json --gate 3
  python shared_scripts/run_remote_h3.py --config storyboard.json --host <H> --port <P> --pw <PW> --verify-ref-audio --shots S07
  python shared_scripts/run_remote_h3.py --config storyboard.json --host <H> --port <P> --pw <PW> --canary
  python shared_scripts/run_remote_h3.py --config storyboard.json --host <H> --port <P> --pw <PW> --engine auto --resume
  python shared_scripts/video_qc_strip.py projects/<剧名>/videos --config projects/<剧名>/storyboard.json
  ```
  云端每条 MP4 出片当场自动跑 **Gate 4.5**（`f0_MAD > 32` 或 `jump_dH > 26` 或 `h3_speak < -35dB` / `sfx < -48dB` 静音 → 自动移入 `_rejected/` 换种重抽）。完事后务必 `--shutdown` 关机止损！

---

## 四、Stage 7 · 自动双源母带合片与剪映精剪
```bash
python shared_scripts/assemble_final_cut.py projects/<剧名>/storyboard.json
```
- **音轨自动分流**：`h3_speak` 用 H3 原生对白、`inner_vo` 用 Stage 3 MiniMax 母带、`sfx`/`lcut_cover` 保留原生动作音效，输出 `48kHz / -14 LUFS` `EPXX_master.mp4` + `.srt`。
- **剪映 5.9 精剪**：掐头尾 `0.2s` 僵硬帧，补 `-25 dB` 连贯环境底噪（高潮一刀静音）+ 侧链压限 BGM，终版 `-14 LUFS` 交付。
