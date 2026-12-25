#!/bin/sh
# final bakes + panoramas (≈ 20-30 min on an M-series GPU)
cd "$(dirname "$0")"; B="blender -b --factory-startup"
for c in window sun lamp; do $B -P 60_bake.py -- 1024 4096 1 $c 2>&1 | grep -E "BAKED|Error|line [0-9]"; date; done
$B -P 60_bake.py -- 512 4096 1 sunind 2>&1 | grep -E "BAKED|Error|line [0-9]"
for k in far env; do $B -P 40_pano.py -- $k 4096 768 2>&1 | grep -E "Saved: .*pano|Error|line [0-9]"; date; done
echo ALLDONE
