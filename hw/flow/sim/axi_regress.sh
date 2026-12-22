#!/usr/bin/env bash
# Issue #6: one-command AXI4-Lite wrapper regression for ref/varA/varB.
# Run from anywhere: bash hw/flow/sim/axi_regress.sh
set -euo pipefail

HW=$(cd "$(dirname "$0")/../.." && pwd)
cd "$HW"
SEED=${SEED:-20261220}
OUT=${OUT:-runs/axi_wrap}
mkdir -p "$OUT"

# VCS is normally on PATH after the site profile. Fall back to the lab install
# used by the 2026-12 VM (VCS V-2023.12-SP2).
if [ -f /etc/profile.d/synopsys.sh ]; then
  . /etc/profile.d/synopsys.sh >/dev/null 2>&1 || true
fi
if ! command -v vcs >/dev/null 2>&1 && [ -d /usr/synopsys/vcs/V-2023.12-SP2/bin ]; then
  export VCS_HOME=/usr/synopsys/vcs/V-2023.12-SP2
  export PATH="$VCS_HOME/bin:$PATH"
fi

summary="$OUT/summary.txt"
: > "$summary"

for V in ref varA varB; do
  CFG=$(make -s --no-print-directory cfgof VARIANT="$V")
  QB=$(printf '%s\n' "$CFG" | sed -E 's/^qb([0-9]+)qf([0-9]+)$/\1/')
  QF=$(printf '%s\n' "$CFG" | sed -E 's/^qb([0-9]+)qf([0-9]+)$/\2/')
  LUT=$(sed -n "s/^lut_${V}[[:space:]]*:=[[:space:]]*//p" config/variants.mk | tail -1 | tr -d ' \r')
  TOP=top_$V

  echo "[axi] build $V cfg=$CFG qb=$QB qf=$QF lut=$LUT top=$TOP"
  vcs -full64 -sverilog -timescale=1ns/1ps \
    +define+ATTN_AXI_DUT="$TOP" +define+DUT_NAME="\"$TOP\"" \
    +define+ATTN_QB="$QB" +define+ATTN_QF="$QF" +define+ATTN_LUT="$LUT" \
    -f "rtl/$V/filelist.f" rtl/axi/attn_axi4_lite_wrap.sv tb/sys/tb_axi_attn_wrap.sv \
    -Mdir="$OUT/csrc_$V" -o "$OUT/simv_$V" -l "$OUT/build_$V.log" \
    > "$OUT/build_$V.stdout" 2>&1
  echo "[axi] vcs_rc_$V=$?"

  timeout 600 "$OUT/simv_$V" +VECDIR=tb/vectors/s20260101 +CFG="$CFG" +SEED="$SEED" \
    -l "$OUT/axi_$V.log" > "$OUT/axi_$V.stdout" 2>&1
  echo "[axi] sim_rc_$V=$?"
  grep -E '^\[AXI-SUMMARY\]' "$OUT/axi_$V.log" | tee -a "$summary"
  grep -q '^\[AXI-SUMMARY\].*status=PASS' "$OUT/axi_$V.log"
done
echo "[axi] all three variants PASS; summary: $summary"
