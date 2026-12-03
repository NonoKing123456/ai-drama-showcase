#!/bin/bash
# 云端 4090 一键执行（已验证零光污染版）：补下 Ref2VA 增量权重 -> 启动 ComfyUI -> 20步标准单镜 1图1音 后台循环抽卡
set -e
source /root/miniconda3/bin/activate 2>/dev/null || true
cd /root/work

echo "=== [1/3] 校验并补齐 MiniMax H3 Ref2VA 增量权重 $(date +%T) ==="
bash /root/work/scripts/cloud_fastdl_h3_r2v_models.sh

echo "=== [2/3] 启动 / 检查 ComfyUI 服务 $(date +%T) ==="
bash /root/start.sh
PORT=6006
curl -s http://127.0.0.1:6008/system_stats >/dev/null 2>&1 && PORT=6008
echo "=== ComfyUI 就绪端口: $PORT ==="

echo "=== [3/3] 启动 MiniMax H3 Ref2VA 全13镜快节奏循环抽卡（20步标准/simple/零毒LoRA） $(date +%T) ==="
python3 -u /root/work/scripts/cloud_batch_minimax_h3_r2v.py \
  --server "http://127.0.0.1:$PORT" \
  --config /root/work/prompts/十亿开凶匣_MiniMaxH3_Ref2VA_v4全13镜快节奏配置.json \
  --work-root /root/work \
  --out-dir /root/work/outputs/planA_videos_r2v_v4 \
  --no-turbo \
  --scheduler simple \
  --rounds 0 \
  --resume \
  --max-minutes 110 \
  --max-consecutive-errors 3 \
  --restart-cmd "bash -lc 'source /root/miniconda3/bin/activate && bash /root/start.sh'"
