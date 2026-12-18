#!/usr/bin/env python3
"""Issue #12: compare P4 vectorless synthesis power with activity-driven power.

Reads only committed P4 files. It does not launch Genus/Verilator/Innovus.
The available VCD-backed sample set is 4 of the 6 vector classes; this limit is
recorded rather than hidden.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P4 = ROOT / "hw" / "results" / "p4-sm40-20261120"
OUT = ROOT / "hw" / "results" / "issue12_activity_power" / "activity_power_audit.json"


def parse_power_rpt(path: Path):
    rows = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.match(r"^\s*(register|latch|logic|Subtotal)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$", line)
        if m:
            name = m.group(1)
            if name not in rows:
                rows[name] = {
                    "leakage_mw": float(m.group(2)) * 1000,
                    "internal_mw": float(m.group(3)) * 1000,
                    "switching_mw": float(m.group(4)) * 1000,
                    "total_mw": float(m.group(5)) * 1000,
                }
    return rows


def main():
    rows = list(csv.DictReader((P4 / "power" / "summary.csv").open(encoding="utf-8", newline="")))
    by_variant = {}
    for v in ("ref", "varA", "varB"):
        rr = [r for r in rows if r["variant"] == v and r["frequency_mhz"] == "100"]
        tot = [float(r["total_mw"]) for r in rr]
        by_variant[v] = {
            "samples": {r["sample"]: {
                "duration_us": float(r["duration_us"]), "coverage_pct": float(r["coverage_pct"]),
                "dynamic_mw": float(r["dynamic_mw"]), "leakage_mw": float(r["leakage_mw"]),
                "total_mw": float(r["total_mw"]), "energy_nj": float(r["energy_nj"]),
            } for r in rr},
            "mean_total_mw": round(sum(tot) / len(tot), 4),
            "min_total_mw": min(tot), "max_total_mw": max(tot),
        }
    vec = {}
    for v in ("ref", "varA", "varB"):
        rpts = parse_power_rpt(P4 / "synthesis" / v / "power.rpt")
        vec[v] = {
            "categories": rpts,
            "total_mw": round(rpts["Subtotal"]["total_mw"], 4) if "Subtotal" in rpts else None,
        }
    vb_rand = by_variant["varB"]["samples"]["random_0"]
    vb_zero = by_variant["varB"]["samples"]["zero_0"]
    missing = sorted({"random", "zero", "extreme", "cancel", "reset", "cont"} - {k.rsplit("_", 1)[0] for k in by_variant["varB"]["samples"]})
    seq = vec["varB"]["categories"].get("register", {})
    total_act = vb_rand["total_mw"]
    qmkv_bits_share = 7680 / 9411
    data = {
        "issue": "#12",
        "scope": "read-only comparison of committed P4 synthesis reports and gate-level activity power summary",
        "vectorless_genus_25_12_tt_100mhz": vec,
        "activity_driven_innovus_25_12_100mhz": by_variant,
        "varB_comparison": {
            "vectorless_mw": vec["varB"]["total_mw"],
            "activity_random_mw": vb_rand["total_mw"],
            "activity_zero_mw": vb_zero["total_mw"],
            "vectorless_over_random_pct": round(100 * (vec["varB"]["total_mw"] / vb_rand["total_mw"] - 1), 2),
            "vectorless_over_zero_pct": round(100 * (vec["varB"]["total_mw"] / vb_zero["total_mw"] - 1), 2),
            "activity_total_range_mw": [by_variant["varB"]["min_total_mw"], by_variant["varB"]["max_total_mw"]],
        },
        "vector_coverage": {
            "available_activity_classes": sorted({k.rsplit("_", 1)[0] for k in by_variant["varB"]["samples"]}),
            "missing_classes": missing,
            "raw_vcd_committed": False,
            "vcd_script": "hw/results/p4-sm40-20261120/reproduce/gate-vcd.sh",
            "power_script": "hw/results/p4-sm40-20261120/reproduce/run-power-sweep.sh",
        },
        "varB_activity_register_dominance": {
            "register_total_mw": seq.get("total_mw"), "subtotal_mw": vec["varB"]["total_mw"],
            "register_share_pct": round(100 * seq.get("total_mw", 0) / vec["varB"]["total_mw"], 2) if seq else None,
            "qmkv_bits": 7680, "total_regs": 9411, "qmkv_bits_share_pct": round(100 * qmkv_bits_share, 1),
            "coarse_saving_upper_bound_if_qmkv_clock_power_fully_gated_mw": round((seq.get("total_mw", 0)) * qmkv_bits_share, 3),
        },
        "candidates": [
            {"group": "qm/km/vm load arrays", "bits": 7680, "activity": "written only under ld_en; idle during compute",
             "candidate": "clock gate on load write enable group (or operand isolation)", "risk": "flow currently disables ICG for fair comparison; DFT/test mode, reset, scan mux and recovery/removal must be checked",
             "benefit": "coarse upper bound only; exact saving needs per-group clock-pin power"},
            {"group": "erow per-row buffers", "bits": 2*16*17, "activity": "A writes / C reads per row",
             "candidate": "row-level enable already exists; consider ICG if measured clock power is significant",
             "risk": "read/write overlap and early-release timing; small bit count"},
            {"group": "combinational datapath (u_exp, u_quant, multipliers)", "bits": None,
             "activity": "activity varies by vector class",
             "candidate": "operand isolation / enable on unused lanes",
             "risk": "most candidates add muxes on critical paths; must preserve bit-exact regressions"},
        ],
        "gating_implemented": False,
        "status": "analysis only; VCS/SAIF for six classes and any gating implementation not done",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"varB": data["varB_comparison"], "coverage": data["vector_coverage"],
                      "register_dominance": data["varB_activity_register_dominance"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
