#!/bin/zsh
# run a command once no Blender render is using the GPU (waits up to $QMAX s, default 60)
n=0; while pgrep -f "MacOS/Blender" >/dev/null && [ $n -lt ${QMAX:-60} ]; do sleep 1; n=$((n+1)); done
pgrep -f "MacOS/Blender" >/dev/null && echo "WARN: GPU shared with Blender"; "$@"; pgrep -f "MacOS/Blender" >/dev/null && echo "WARN: Blender started during run"; true
