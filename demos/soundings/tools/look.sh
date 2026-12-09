#!/usr/bin/env bash
# A frame of Soundings at game time T from a camera, headless (flint playtest
# --render), for checking an exhibit while building it:
#
#   bash demos/soundings/tools/look.sh T "x,y,z,tx,ty,tz" out.png [width height]
#
# The camera is handed to the director as a debug_cam event by a test script.
set -e
T=$1; CAM=$2; OUT=$3; W=${4:-1280}; H=${5:-720}
FLINT=${FLINT:-engine/target/release/flint}
TMP=$(mktemp -d)
sed "s/CAMERA/[${CAM}]/" demos/soundings/tests/cam.rhai > "$TMP/cam.rhai"
"$FLINT" playtest demos/soundings/soundings.scene.toml --render --width "$W" --height "$H" \
  --test-script "$TMP/cam.rhai" --exit-after "$(python -c "print($T + 0.05)")" \
  --screenshot "$OUT" --screenshot-at "$T" 2>&1 | grep -E 'script: t=|FAIL|rror' | sed 's/.*script: //' | cut -c1-300 | tail -3
rm -rf "$TMP"
