#!/bin/bash
# Renders campaign cutscenes at ship quality and encodes each to an mp4. Resumable: run again until ALLDONE.
#   run_cuts.sh <classic|fun> <dest dir> <scene> [scene ...]
# Frames stay on the local disk (OUT, default /home/user/scratch/cuts); only the mp4s go to <dest dir>.
set -u
ED=$1; DEST=$2; shift 2
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
OUT=${OUT:-/home/user/scratch/cuts}
mkdir -p "$OUT" "$DEST"
cd "$HERE"
if [ "$ED" = fun ]; then
  export TC_EDITION=fun
  export TC_MODELS="$OUT/fun-models"
  python3 -c "import sys; sys.path.insert(0, '.'); import fun; fun.models_dir('$REPO', '$TC_MODELS')" >/dev/null 2>&1 || { echo "fun models failed"; exit 1; }
else
  export TC_EDITION=classic
  export TC_MODELS="$REPO/public/assets/models"
fi
for s in "$@"; do
  [ -s "$DEST/$s.mp4" ] && { echo "HAVE $s"; continue; }
  python3 cuts.py --scene=$s --out="$OUT" --quality=ship 2>&1 | grep -E "^FRAME|Error|Traceback" 
  python3 cuts.py --encode=$s --out="$OUT" --quality=ship --dest="$OUT/$ED-$s.mp4" || { echo "INCOMPLETE $s"; exit 2; }
  cp "$OUT/$ED-$s.mp4" "$DEST/$s.mp4" && sleep 10 && [ -s "$DEST/$s.mp4" ] && echo "DONE $s" && rm -rf "$OUT/ship/cut-$ED/${s}_"* "$OUT/ship/cut-$ED/_enc_$s"
done
echo ALLDONE
