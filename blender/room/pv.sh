#!/bin/zsh
# pv.sh name pos tgt fov [b]
cd ${0:a:h}; blender -b --factory-startup -P pv_near.py -- "$@" 2>&1 | grep -iE "error|Traceback|line " ; cache/venv/bin/python tone.py ../../shots/room/$1.png cache/$1.exr
