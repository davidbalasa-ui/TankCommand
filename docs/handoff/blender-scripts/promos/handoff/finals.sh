#!/bin/bash
# Render every promo scene at final quality, one at a time. Resumable: done clips listed in finals_done.txt.
cd /home/user/TankCommand
DONE=/mnt/project-files/promos/clips/finals_done_v2.txt; touch $DONE
for f in tools/promos/scenes/*.py; do
  id=$(basename $f .py)
  grep -qx "$id" $DONE && continue
  echo "=== $id $(date -u +%H:%M)"
  /home/user/artenv/venv/bin/python $f --quality final --out /mnt/project-files/promos/clips/$id --resume > /home/user/fxwork/final_$id.log 2>&1 \
    && grep -q PROMO_OUT /home/user/fxwork/final_$id.log && [ -s /mnt/project-files/promos/clips/$id/$id.mp4 ] && echo "$id" >> $DONE && rm -rf "/mnt/project-files/promos/clips/${id:?}/frames" || { echo "FAIL $id"; tail -3 /home/user/fxwork/final_$id.log; }
done
echo "ALL DONE $(date -u +%H:%M)"
