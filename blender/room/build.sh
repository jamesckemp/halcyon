#!/bin/sh
# Full rebuild, stage by stage (python = cache/venv/bin/python with numpy pillow scipy scikit-image opencv-python-headless OpenEXR pyoidn)
set -e; cd "$(dirname "$0")"; PY=cache/venv/bin/python; B="blender -b --factory-startup -P"
$PY 00_fetch.py; $PY tex_chart.py; $PY tex_chart_paper.py; $PY tex_misc.py; $PY tex_room.py      # downloads + textures
$B 20_near.py; $B 10_room.py; $B 50_uv.py; $PY uvcheck.py; $B 30_calib.py                         # geometry, lightmap UVs, unit light strengths
./run_final.sh                                                                                    # bakes + panoramas (~25 min)
$B 70_export.py; $PY 71_tex.py; node 72_pack.mjs                                                  # room.glb
$PY 80_encode_lm.py; $PY 81_encode_pano.py; $PY 85_meta.py                                        # lightmaps, panos, JSON
$B 90_verify.py; node verify/run.mjs; $PY 91_compare.py; node verify/pbr.mjs                      # proof
$B pv_scene.py -- ref 30,55,330 0,8,0 28 1600 900 512 bottle; $PY mix.py ref                      # mood references
