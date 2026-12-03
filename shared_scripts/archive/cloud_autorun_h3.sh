#!/bin/bash
source /root/miniconda3/bin/activate 2>/dev/null
D=/root/autodl-tmp/ComfyUI_models
need="diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors vae/minimax_h3_video_vae_fp16.safetensors vae/minimax_h3_audio_vae_fp32.safetensors loras/minimax_h3_turbo_v4_step600_ema_pruned_comfyui.safetensors"
while true; do
  ok=1
  for f in $need; do
    { [ -s "$D/$f" ] && [ ! -e "$D/$f.aria2" ]; } || ok=0
  done
  pgrep -f "aria2c.*(fl2va|qwen3vl|turbo_v4)" >/dev/null && ok=0
  [ $ok = 1 ] && break
  sleep 10
done
echo "models ready $(date +%T)"
ln -sfn $D/diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors $D/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors
bash /root/start.sh
PORT=6006; curl -s http://127.0.0.1:6008/system_stats >/dev/null && PORT=6008
cd /root/work
python -u scripts/cloud_batch_minimax_h3.py --server http://127.0.0.1:$PORT --rounds 0 --resume --restart-cmd "bash /root/start.sh"
