#!/bin/bash
set -eu
export GIT_OPTIONAL_LOCKS=0
D=$(cd "$(dirname "$0")/.." && pwd)
cd /workspace/ai-drama-showcase
python "$D/核对/snapshot.py" > "$D/核对/after.txt"
git -c core.quotepath=false status --short -uall > "$D/核对/after_git.txt"
cmp "$D/核对/before.txt" "$D/核对/after.txt"
cmp "$D/核对/before_git.txt" "$D/核对/after_git.txt"
echo '工作台文件内容及 git 状态与开始前一致'
cd "$D"
for f in 核对/*.sha256; do sha256sum -c "$f"; done
