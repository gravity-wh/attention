#!/usr/bin/env python3
"""Issue #3: load-bandwidth / compute roofline for varB after main f05fdaf.

main f05fdaf switches the testbench to Q-streaming overlap: varB preloads K+V
and only the first Q row (528 elements), then loads the remaining Q rows while
compute runs. This model uses the measured VCS summary logs in
hw/results/issue03_rebaseline/ as the current baseline and keeps the older
pre-streaming metrics only for historical comparison.

Only the ideal interface model is analytic. No RTL or synthesis is needed to
run this file; the area anchors are read from the existing SMIC40 varB report.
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
LOG_DIR = ROOT / "hw" / "results" / "issue03_rebaseline"


def _load_cycle_model():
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


def _summary(variant):
    text = (LOG_DIR / f"main_{variant}_random.log").read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"^\[SUMMARY\] (.+)$", text, re.M)
    if not m:
        raise RuntimeError(f"no [SUMMARY] in main_{variant}_random.log")
    d = dict(part.split("=", 1) for part in m.group(1).split())
    for k in ("ld", "lat_max", "pass", "fail", "mism"):
        d[k] = int(d[k])
    if d.get("status") != "PASS" or d["mism"] != 0:
        raise RuntimeError(f"{variant} main smoke not PASS: {d}")
    return d


def _archival_metrics():
    path = ROOT / "hw" / "results" / "metrics.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
    by_tag = {r["tag"]: r for r in rows}
    base = by_tag["varB-sm40-tt"]
    for tag in ("varB-sm40-tt", "varB-sm40-ss", "varB-sm40-ff"):
        r = by_tag[tag]
        assert int(r["cycles"]) == 2191, (tag, r["cycles"])
        assert int(r["cycles_calc"]) == 1423, (tag, r["cycles_calc"])
    return base


def _area_anchor():
    report = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis" / "varB" / "area.rpt"
    text = report.read_text(encoding="utf-8")
    q = re.search(r"^\s*u_quant\s+\S+\s+\d+\s+([0-9.]+)", text, re.M)
    top = re.search(r"^top_varB\s+\S+\s+\d+\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)", text, re.M)
    if not q or not top:
        raise RuntimeError(f"cannot parse area report: {report}")
    return float(q.group(1)), float(top.group(3))


def _config():
    text = (ROOT / "hw" / "config" / "variants.mk").read_text(encoding="utf-8")
    qb = re.search(r"^\s*qb_varB\s*:=\s*(\d+)", text, re.M)
    qpre = re.search(r"^\s*qpre_varB\s*:=\s*(\d+)", text, re.M)
    if not qb or not qpre:
        raise RuntimeError("qb_varB or qpre_varB not found in variants.mk")
    return int(qb.group(1)), int(qpre.group(1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "hw" / "results" / "load_roofline.csv"))
    ap.add_argument("--summary", default=str(ROOT / "hw" / "results" / "load_roofline_summary.json"))
    args = ap.parse_args()

    cm = _load_cycle_model()
    cyc, seg, ok, trace = cm.sim_varb(early_release=True)
    assert ok and cyc == 1423, (cyc, ok)
    old_cyc, _, old_ok, _ = cm.sim_varb()
    assert old_ok and old_cyc == 1738, (old_cyc, old_ok)

    hist = _archival_metrics()
    archive_cycles = int(hist["cycles"])
    archive_calc = int(hist["cycles_calc"])
    archive_load = archive_cycles - archive_calc
    assert archive_cycles == 2191 and archive_calc == 1423 and archive_load == 768

    summaries = {v: _summary(v) for v in ("ref", "varA", "varB")}
    varb = summaries["varB"]
    assert varb["ld"] == 528 and varb["lat_max"] == 1423, varb
    assert summaries["ref"]["ld"] == 768 and summaries["ref"]["lat_max"] == 9665
    assert summaries["varA"]["ld"] == 768 and summaries["varA"]["lat_max"] == 2855
    qb, qpre_rows = _config()
    assert qpre_rows == 1
    preload_elements = 2 * NELEM + qpre_rows * N
    assert preload_elements == 528 and varb["ld"] == preload_elements
    compute = varb["lat_max"]
    assert compute == cyc
    cycles = preload_elements + compute
    assert cycles == 1951
    remaining_q = NELEM - qpre_rows * N
    assert remaining_q == 240

    a_times = [t for t, _ in trace["a_start"]]
    c_times = [t for t, _ in trace["c_done"]]
    phase = {
        "first_a_start_cycle": min(a_times),
        "last_a_start_cycle": max(a_times),
        "first_output_cycle": min(c_times),
        "last_output_cycle": max(c_times),
        "tail_drain_after_last_row_start": cyc - max(a_times),
        "post_done_drain_cycles": 0,
    }

    u_quant_area, varB_area = _area_anchor()
    regs = int(hist["regs"])
    db_extra_bits = MATRICES * NELEM * qb
    db_pct = 100.0 * db_extra_bits / regs

    rows = []
    for w in WIDTHS:
        k = w // 16
        if w % 16 or preload_elements % k:
            raise ValueError(w)
        preload_cycles = preload_elements // k
        total = preload_cycles + compute
        remaining_cycles = math.ceil(remaining_q / k)
        if remaining_cycles > compute:
            raise RuntimeError(f"width {w}: Q streaming cannot finish during compute")
        extra_q = k - 1
        extra_area = extra_q * u_quant_area
        db_n2 = preload_cycles + 2 * compute
        nodb_n2 = 2 * total
        rows.append({
            "width_bits": w,
            "elements_per_cycle": k,
            "preload_elements": preload_elements,
            "preload_cycles": preload_cycles,
            "remaining_q_elements": remaining_q,
            "remaining_q_stream_cycles": remaining_cycles,
            "compute_cycles": compute,
            "total_cycles": total,
            "delta_cycles_vs_16": total - cycles,
            "delta_pct_vs_16": 100.0 * (total - cycles) / cycles,
            "delta_cycles_vs_pre_streaming": total - archive_cycles,
            "preload_share_of_total_pct": 100.0 * preload_cycles / total,
            "load_bandwidth_GBps_at_100MHz": w * 100e6 / 8 / 1e9,
            "extra_quant_instances": extra_q,
            "extra_quant_area_um2": extra_area,
            "extra_quant_area_pct_of_varB": 100.0 * extra_area / varB_area,
            "extra_ld_data_pins": w - 16,
            "ld_addr_bits_if_group_index": int(math.log2(256 // k)),
            "n2_no_db_cycles": nodb_n2,
            "n2_db_cycles": db_n2,
            "n2_db_saving_cycles": nodb_n2 - db_n2,
            "n2_db_saving_pct": 100.0 * (nodb_n2 - db_n2) / nodb_n2,
            "double_buffer_extra_bits_varB": db_extra_bits,
            "double_buffer_asymptotic_cycles_per_task": compute,
        })

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)

    summary = {
        "issue": "#3",
        "claim": "load-bandwidth / compute roofline for varB after Q-streaming overlap",
        "main_commit": "f05fdaf",
        "baseline": {
            "tag": "varB-sm40-tt",
            "cycles": cycles,
            "cycles_calc": compute,
            "preload_cycles": preload_elements,
            "compute_cycles": compute,
            "preload_pct_of_total": 100.0 * preload_elements / cycles,
            "q_preload_rows_varB": qpre_rows,
            "q_preload_rows_ref_varA": 16,
            "remaining_q_elements": remaining_q,
            "remaining_q_stream_cycles_at_16bit": remaining_q,
            "measured": {"ref": summaries["ref"], "varA": summaries["varA"], "varB": varb},
            "model_pre_early_release_cycles": old_cyc,
            "model_current_cycles": cyc,
            "phase": phase,
        },
        "pre_streaming_baseline": {
            "source": "hw/results/metrics.csv (archival, commit a0e713a, before f05fdaf)",
            "cycles": archive_cycles,
            "cycles_calc": archive_calc,
            "load_cycles": archive_load,
            "load_pct_of_total": 100.0 * archive_load / archive_cycles,
            "streaming_saving_cycles": archive_cycles - cycles,
            "streaming_saving_pct": 100.0 * (archive_cycles - cycles) / archive_cycles,
        },
        "area_anchor": {
            "source": "hw/results/p4-sm40-20261120/synthesis/varB/area.rpt",
            "varB_area_um2": varB_area,
            "u_quant_area_um2": u_quant_area,
            "current_total_regs": regs,
            "double_buffer_extra_bits": db_extra_bits,
            "double_buffer_extra_bits_pct_of_regs": db_pct,
        },
        "rows": rows,
    }
    Path(args.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"baseline: {cycles} = {compute} compute + {preload_elements} preload (main f05fdaf, measured)")
    print(f"pre-streaming archival: {archive_cycles} = {archive_calc} compute + {archive_load} load; saving {archive_cycles-cycles} cycles ({100.0*(archive_cycles-cycles)/archive_cycles:.2f}%)")
    print("width  K  preload  remainingQ  total  delta%  extra_quant_um2  extra_pins  n2_db  n2_saving")
    for r in rows:
        print(f"{r['width_bits']:>4} {r['elements_per_cycle']:>3} {r['preload_cycles']:>7} {r['remaining_q_stream_cycles']:>11} {r['total_cycles']:>6} {r['delta_pct_vs_16']:>7.2f}% {r['extra_quant_area_um2']:>14.1f} {r['extra_ld_data_pins']:>11} {r['n2_db_cycles']:>6} {r['n2_db_saving_pct']:>9.2f}%")
    print(f"wrote {out}")
    print(f"wrote {args.summary}")


if __name__ == "__main__":
    main()
