#!/bin/bash
# 一键补齐 MiniMax H3 Ref2VA 音画同出所需增量权重（复用已有的 qwen3vl + video_vae + audio_vae！）
# 自动探测 /root/autodl-tmp 与 / 剩余空间，智能软链避免 50GB 数据盘爆满
set -e
D=/root/autodl-tmp/ComfyUI_models
B=https://modelscope.cn/models/Comfy-Org/MiniMax-H3/resolve/master
mkdir -p "$D/diffusion_models" "$D/loras" "$D/text_encoders" "$D/vae"

# 1) 4步 Ref2V Turbo LoRA (1.96 GB) -> 放数据盘 loras/
LORA="minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
if [ ! -s "$D/loras/$LORA" ]; then
  echo "== 下载 Ref2V 4步 Turbo LoRA ($LORA) $(date +%T)"
  aria2c -c -x16 -s16 -k8M --file-allocation=none --summary-interval=15 --console-log-level=warn \
    -d "$D/loras" -o "$LORA" "$B/loras/$LORA"
else
  echo "== 已存在: $D/loras/$LORA"
fi

# 2) Ref2VA 主模型 (20.96 GB fp8_scaled) -> 若数据盘剩余 <23G 则自动落盘到 /root/h3_r2v_weights 并软链
UNET="minimax_h3_ref2va_pruned_fp8_scaled.safetensors"
if [ ! -s "$D/diffusion_models/$UNET" ]; then
  AVAIL_TMP_GB=$(df -BG /root/autodl-tmp | awk 'NR==2{gsub("G",""); print $4}')
  if [ "${AVAIL_TMP_GB:-0}" -ge 23 ]; then
    DST_DIR="$D/diffusion_models"
  else
    DST_DIR="/root/h3_r2v_weights"
    mkdir -p "$DST_DIR"
    echo "== /root/autodl-tmp 剩余 ${AVAIL_TMP_GB}G < 23G，自动存放至 $DST_DIR 并软链回 ComfyUI_models"
  fi
  echo "== 下载 Ref2VA 主模型 ($UNET, 20.96GB) $(date +%T)"
  aria2c -c -x16 -s16 -k8M --file-allocation=none --summary-interval=15 --console-log-level=warn \
    -d "$DST_DIR" -o "$UNET" "$B/diffusion_models/$UNET"
  if [ "$DST_DIR" != "$D/diffusion_models" ]; then
    ln -sfn "$DST_DIR/$UNET" "$D/diffusion_models/$UNET"
  fi
else
  echo "== 已存在: $D/diffusion_models/$UNET"
fi

# 2b) v9.0 双轨增量：补齐 FL2VA 主模型 (像素锁首帧，共享同一套 qwen3vl + video_vae + audio_vae)
FL2V_UNET="minimax_h3_fl2va_pruned_fp8_scaled.safetensors"
if [ ! -s "$D/diffusion_models/$FL2V_UNET" ]; then
  AVAIL_TMP_GB=$(df -BG /root/autodl-tmp | awk 'NR==2{gsub("G",""); print $4}')
  if [ "${AVAIL_TMP_GB:-0}" -ge 23 ]; then
    DST_FL="$D/diffusion_models"
  else
    DST_FL="/root/h3_fl2v_weights"
    mkdir -p "$DST_FL"
  fi
  echo "== 下载 FL2VA 主模型 ($FL2V_UNET) $(date +%T)"
  aria2c -c -x16 -s16 -k8M --file-allocation=none --summary-interval=15 --console-log-level=warn \
    -d "$DST_FL" -o "$FL2V_UNET" "$B/diffusion_models/$FL2V_UNET"
  if [ "$DST_FL" != "$D/diffusion_models" ]; then
    ln -sfn "$DST_FL/$FL2V_UNET" "$D/diffusion_models/$FL2V_UNET"
  fi
else
  echo "== 已存在: $D/diffusion_models/$FL2V_UNET"
fi

# 3) 若缺少共享依赖（新机器开荒时自动补全）
for f in vae/minimax_h3_audio_vae_fp32.safetensors vae/minimax_h3_video_vae_fp16.safetensors text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors; do
  if [ ! -s "$D/$f" ]; then
    echo "== 补下共享依赖 $f $(date +%T)"
    aria2c -c -x16 -s16 -k8M --file-allocation=none --summary-interval=15 --console-log-level=warn \
      -d "$D/$(dirname $f)" -o "$(basename $f)" "$B/$f"
  fi
done
echo "ALL_R2V_MODELS_READY $(date +%T)"
