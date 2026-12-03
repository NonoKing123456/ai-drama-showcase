#!/bin/bash
D=/root/autodl-tmp/ComfyUI_models
mkdir -p $D/diffusion_models $D/text_encoders $D/vae $D/loras
B=https://modelscope.cn/models/Comfy-Org/MiniMax-H3/resolve/master
for f in vae/minimax_h3_audio_vae_fp32.safetensors vae/minimax_h3_video_vae_fp16.safetensors diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors; do
  echo "== $f $(date +%T)"
  aria2c -c -x16 -s16 -k8M --file-allocation=none --summary-interval=15 --console-log-level=warn -d $D/$(dirname $f) -o $(basename $f) "$B/$f"
  echo "== done $f rc=$? $(date +%T)"
done
ln -sfn $D/diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors $D/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors
echo ALLDONE
