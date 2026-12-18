#!/usr/bin/env python3
"""Issue #3: load-bandwidth / compute roofline for varB.

The baseline is not hard-coded twice: the pure-compute cycle count comes from
cycle_model.sim_varb(early_release=True), and the load cycle count is the
measured difference between metrics.csv's cycles and cycles_calc.

Only the ideal interface model is analytic. No RTL or synthesis is needed to
run this file; the area anchors are read from the existing SMIC40 varB report.

Usage:
    python hw/flow/collect/load_roofline.py
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import math
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
N = 16
NELEM = N * N
MATRICES = 3
TOTAL_ELEMENTS = MATRICES * NELEM  # Q + K + V = 768 fp16 elements
WIDTHS = (16, 32, 64, 128)


def _load_cycle_model():
    """Load cycle_model without printing its default CLI output."""
    path = ROOT / "hw" / "flow" / "collect" / "cycle_model.py"
    spec = importlib.util.spec_from_file_location("attention_cycle_model", path)
    mod = importlib.util.module_from_spec(spec)
    old_argv = sys.argv
    sys.argv = [str(path)]
    try:
        with redirect_stdout(io.StringIO()):
            spec.loader.exec_module(mod)
    finally:
        sys.argv = old_argv
    return mod


def _baseline_from_metrics():
    path = ROOT / "hw" / "results" / "metrics.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
    by_tag = {r["tag"]: r for r in rows}
    base = by_tag["varB-sm40-tt"]
    # All three SMIC40 corners must show the same measured split.
    for tag in ("varB-sm40-tt", "varB-sm40-ss", "varB-sm40-ff"):
        r = by_tag[tag]
        assert int(r["cycles"]) == 2191, (tag, r["cycles"])
        assert int(r["cycles_calc"]) == 1423, (tag, r["cycles_calc"])
        assert int(r["cycles"]) - int(r["cycles_calc"]) == 768, tag
    return base


def _area_anchor():
    report = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis" / "varB" / "area.rpt"
    text = report.read_text(encoding="utf-8")
    q = re.search(r"^\s*u_quant\s+\S+\s+\d+\s+([0-9.]+)", text, re.M)
    top = re.search(
        r"^top_varB\s+\S+\s+\d+\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)", text, re.M
    )
    if not q or not top:
        raise RuntimeError(f"cannot parse area report: {report}")
    return float(q.group(1)), float(top.group(3))


def _qb_for_varb():
    text = (ROOT / "hw" / "config" / "variants.mk").read_text(encoding="utf-8")
    m = re.search(r"^\s*qb_varB\s*:=\s*(\d+)", text, re.M)
    if not m:
        raise RuntimeError("qb_varB not found in variants.mk")
    return int(m.group(1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out",
        default=str(ROOT / "hw" / "results" / "load_roofline.csv"),
        help="CSV output path",
    )
    ap.add_argument(
        "--summary",
        default=str(ROOT / "hw" / "results" / "load_roofline_summary.json"),
        help="JSON summary path",
    )
    args = ap.parse_args()

    cm = _load_cycle_model()
    cyc, seg, ok, trace = cm.sim_varb(early_release=True)
    assert ok and cyc == 1423, (cyc, ok)
    # The unsuffixed sim_varb is the documented pre-early-release baseline; keep both checks.
    old_cyc, _, old_ok, _ = cm.sim_varb()
    assert old_ok and old_cyc == 1738, (old_cyc, old_ok)

    base = _baseline_from_metrics()
    cycles = int(base["cycles"])
    cycles_calc = int(base["cycles_calc"])
    load_cycles = cycles - cycles_calc
    assert cycles_calc == cyc
    assert load_cycles == TOTAL_ELEMENTS

    a_times = [t for t, _ in trace["a_start"]]
    c_times = [t for t, _ in trace["c_done"]]
    assert max(c_times) == cyc
    phase = {
        "first_a_start_cycle": min(a_times),
        "last_a_start_cycle": max(a_times),
        "first_output_cycle": min(c_times),
        "last_output_cycle": max(c_times),
        "tail_drain_after_last_row_start": cyc - max(a_times),
        "post_done_drain_cycles": 0,
    }
    assert phase["last_a_start_cycle"] + phase["tail_drain_after_last_row_start"] == cyc

    u_quant_area, varB_area = _area_anchor()
    qb = _qb_for_varb()
    regs = int(base["regs"])
    extra_bits = MATRICES * NELEM * qb
    extra_bits_pct_regs = 100.0 * extra_bits / regs

    rows = []
    for w in WIDTHS:
        k = w // 16
        if w % 16:
            raise ValueError(w)
        assert TOTAL_ELEMENTS % k == 0
        lc = math.ceil(TOTAL_ELEMENTS / k)
        total = cyc + lc
        extra_q = k - 1
        extra_area = extra_q * u_quant_area
        rows.append(
            {
                "width_bits": w,
                "elements_per_cycle": k,
                "ld_addr_bits_if_group_index": int(math.log2(256 // k)),
                "load_cycles": lc,
                "compute_cycles": cyc,
                "total_cycles": total,
                "delta_cycles_vs_16": total - cycles,
                "delta_pct_vs_16": 100.0 * (total - cycles) / cycles,
                "load_share_of_total_pct": 100.0 * lc / total,
                "load_bandwidth_GBps_at_100MHz": w * 100e6 / 8 / 1e9,
                "extra_quant_instances": extra_q,
                "extra_quant_area_um2": extra_area,
                "extra_quant_area_pct_of_varB": 100.0 * extra_area / varB_area,
                "extra_ld_data_pins": w - 16,
                "double_buffer_extra_bits_varB": extra_bits,
                "double_buffer_n2_cycles": lc + 2 * cyc,
                "double_buffer_asymptotic_cycles_per_task": cyc,
            }
        )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)

    summary = {
        "issue": "#3",
        "claim": "load-bandwidth / compute roofline for varB",
        "baseline": {
            "tag": base["tag"],
            "cycles": cycles,
            "cycles_calc": cycles_calc,
            "load_cycles": load_cycles,
            "compute_cycles": cyc,
            "load_pct_of_total": 100.0 * load_cycles / cycles,
            "model_pre_early_release_cycles": old_cyc,
            "model_current_cycles": cyc,
            "phase": phase,
        },
        "area_anchor": {
            "source": "hw/results/p4-sm40-20261120/synthesis/varB/area.rpt",
            "varB_area_um2": varB_area,
            "u_quant_area_um2": u_quant_area,
            "current_total_regs": regs,
            "double_buffer_extra_bits": extra_bits,
            "double_buffer_extra_bits_pct_of_regs": extra_bits_pct_regs,
        },
        "rows": rows,
    }
    Path(args.summary).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"baseline: {cycles} = {cyc} compute + {load_cycles} load")
    print("width  K  load  total  delta%  extra_quant_um2  extra_pins")
    for r in rows:
        print(
            f"{r['width_bits']:>4} {r['elements_per_cycle']:>3} {r['load_cycles']:>5} "
            f"{r['total_cycles']:>6} {r['delta_pct_vs_16']:>7.2f}% "
            f"{r['extra_quant_area_um2']:>14.1f} {r['extra_ld_data_pins']:>6}"
        )
    print(
        "phase: first output t="
        f"{phase['first_output_cycle']}, last A start t={phase['last_a_start_cycle']}, "
        f"tail={phase['tail_drain_after_last_row_start']}"
    )
    print(f"wrote {out}")
    print(f"wrote {args.summary}")


if __name__ == "__main__":
    main()
