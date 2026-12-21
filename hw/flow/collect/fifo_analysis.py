#!/usr/bin/env python3
"""Issue #9: sync FIFO depth/latency/area accounting for the attn output boundary.

Baseline timing follows main f05fdaf: VCS measured 1951 cycles for varB
(528 preload + 1423 compute). The compute count and area come from the
archived metrics row; 2191 is kept only as the pre-streaming archive value.
No EDA tool is invoked. The FIFO unit-test record is in vcs_sim.log beside
this JSON.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "hw" / "results" / "issue09_sync_fifo"


def main():
    # DFFQ_X1M_A9TR40 area from SMIC40 TT Liberty (also in stdcell_dft_audit.json on issue-14 branch).
    dff_area = 4.0698
    metrics = {}
    for line in (ROOT / "hw" / "results" / "metrics.csv").read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split(",")
        metrics[cols[0]] = cols
    q_preload_rows = None
    for line in (ROOT / "hw" / "config" / "variants.mk").read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*qpre_varB\s*:=\s*(\d+)\s*$", line)
        if match:
            q_preload_rows = int(match.group(1))
            break
    if q_preload_rows is None:
        raise RuntimeError("qpre_varB is missing from hw/config/variants.mk")

    varb = metrics["varB-sm40-tt"]
    archived_total_cycles = int(varb[6])
    compute_cycles = int(varb[7])
    var_area = float(varb[9])
    outputs = 256
    elements_per_row = 16
    # f05fdaf preloads K, V, then the first Q row; remaining Q rows stream during compute.
    preload_cycles = 2 * outputs + q_preload_rows * elements_per_row
    total_cycles = preload_cycles + compute_cycles
    if (preload_cycles, compute_cycles, total_cycles, archived_total_cycles) != (528, 1423, 1951, 2191):
        raise ValueError("unexpected timing baseline; check the f05fdaf Q-streaming configuration")

    depths = []
    for d in (1, 2, 4):
        for width in (16, 24):
            data_bits = d * width
            count_bits = d.bit_length()  # $clog2(DEPTH+1): 0..DEPTH inclusive
            flops_lb = data_bits + count_bits
            depths.append({
                "depth": d, "width_bits": width, "data_bits": data_bits,
                "count_bits": count_bits,
                "max_burst_absorb_cycles_at_peak_1_per_cycle": d,
                "registered_bits_lower_bound": flops_lb,
                "dff_area_lower_bound_um2": round(flops_lb * dff_area, 2),
                "dff_area_lower_bound_pct_varB_tt": round(100 * flops_lb * dff_area / var_area, 4),
            })
    whole_result_bits = outputs * 24
    data = {
        "issue": "#9",
        "timing_basis": "main f05fdaf testbench with Q streaming; VCS random N=1 measured varB ld=528 and lat=1423; ref/varA keep Q_PRELOAD_ROWS=16 and ld=768",
        "baseline": {
            "tag": "varB-sm40-tt", "source_commit": "f05fdaf", "total_cycles": total_cycles,
            "preload_cycles": preload_cycles,
            "compute_cycles": compute_cycles, "outputs": outputs,
            "archived_metrics_total_cycles": archived_total_cycles,
            "archived_metrics_load_cycles": archived_total_cycles - compute_cycles,
            "preload_breakdown": {
                "k_cycles": outputs,
                "v_cycles": outputs,
                "q_first_row_cycles": q_preload_rows * elements_per_row,
                "q_rows_preloaded": q_preload_rows,
                "q_rows_streamed": 16 - q_preload_rows,
                "q_streamed_elements": (16 - q_preload_rows) * elements_per_row,
            },
            "avg_output_rate_per_cycle": round(outputs / total_cycles, 4),
            "avg_output_rate_per_compute_cycle": round(outputs / compute_cycles, 4),
            "peak_output_rate_per_cycle": 1.0,
            "peak_sample_rate_Msamples_per_s_at_100MHz": 100.0,
            "avg_output_MHz_at_100MHz": round(100 * outputs / total_cycles, 2),
            "avg_output_during_compute_MHz_at_100MHz": round(100 * outputs / compute_cycles, 2),
            "peak_datapath_MBps_16bit_at_100MHz": round(16 / 8 * 100, 2),
            "peak_fifo_word_MBps_24bit_at_100MHz": round(24 / 8 * 100, 2),
        },
        "depth_rule": "With no upstream backpressure, a peak 1 sample/cycle source needs D >= stall_cycles to avoid overflow. For L >= 1 the minimum integer depth is L; the powers of two in depth_table are suggested depths. For a single task with at most 256 outputs, D=256 can hold the whole result under an unbounded stall; this is finite but expensive. Practical small depths, streams longer than 256 outputs, or continuous streams still require ready upstream or freezing the core.",
        "depth_table": depths,
        "whole_result_256x24_lower_bound": {
            "bits": whole_result_bits,
            "dff_area_lower_bound_um2": round(whole_result_bits * dff_area, 2),
            "pct_of_varB_tt_area": round(100 * whole_result_bits * dff_area / var_area, 2),
            "conclusion": "holding a whole result in flops is expensive but finite; for a single task with at most 256 outputs, D=256 can absorb an unbounded stall. Practical small depths, streams longer than 256 outputs, or continuous streams still require ready upstream or freezing the core.",
        },
        "latency": {
            "write_handshake_to_out_valid_cycles": 1,
            "empty_to_first_word_cycles": 1,
            "steady_state_throughput_samples_per_cycle": 1,
            "full_then_pop_recovers_in_ready_next_cycle": True,
        },
        "simulation": {
            "tool": "Synopsys VCS V-2023.12-SP2_Full64",
            "depths": [2, 4], "width": 16, "random_cycles_per_depth": 4000,
            "evidence": "hw/results/issue09_sync_fifo/vcs_sim.log",
            "result": "both depths PASS, errors=0; see log",
        },
        "limits": [
            "area is a flop-only lower bound with SMIC40 DFFQ_X1M area; no synthesis/mapping, no mux/control area",
            "FIFO is standalone; core top still has o_vld with no ready input and wrapper RTL is absent from main",
            "integration must add out_ready/stall to core (or prove a bounded downstream stall); otherwise finite FIFO cannot guarantee no loss",
        ],
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "fifo_analysis.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"baseline": data["baseline"], "whole_result": data["whole_result_256x24_lower_bound"]}, ensure_ascii=False))
    print("wrote", OUT_DIR / "fifo_analysis.json")


if __name__ == "__main__":
    main()
