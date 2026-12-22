#!/usr/bin/env python3
"""Issue #13: collect the existing P4 frequency sweep and post-route margins.

Reads committed P4 tables only. It does not launch Innovus and does not turn a
pre-place, same-netlist sweep into a sign-off Fmax claim.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
POWER = ROOT / "hw" / "results" / "p4-sm40-20261120" / "power" / "summary.csv"
PNR = ROOT / "hw" / "results" / "p4-sm40-20261120" / "pnr" / "summary.csv"
OUT = ROOT / "hw" / "results" / "fmax_sweep_audit.json"


def f(x):
    return float(x) if x not in ("", None) else None


def main():
    power = list(csv.DictReader(POWER.open(encoding="utf-8", newline="")))
    pnr = list(csv.DictReader(PNR.open(encoding="utf-8", newline="")))
    sweep = {}
    for variant in ("ref", "varB"):
        rr = [r for r in power if r["variant"] == variant and r["sample"] == "random_0"
              and int(r["frequency_mhz"]) in (80, 100, 120, 150)]
        rr.sort(key=lambda r: int(r["frequency_mhz"]))
        sweep[variant] = [{
            "frequency_mhz": int(r["frequency_mhz"]),
            "preplace_setup_wns_ns": f(r["preplace_setup_wns_ns"]),
            "total_mw": f(r["total_mw"]),
            "energy_nj": f(r["energy_nj"]),
            "coverage_pct": f(r["coverage_pct"]),
        } for r in rr]
    def interp_fmax(pts):
        # Linear interpolation between adjacent sampled points where WNS crosses zero.
        for a, b in zip(pts, pts[1:]):
            if a["preplace_setup_wns_ns"] >= 0 >= b["preplace_setup_wns_ns"]:
                f0, s0 = a["frequency_mhz"], a["preplace_setup_wns_ns"]
                f1, s1 = b["frequency_mhz"], b["preplace_setup_wns_ns"]
                return round(f0 + (0 - s0) * (f1 - f0) / (s1 - s0), 2)
        return None
    derived = {v: {
        "crossing_bracket_mhz": [next(x["frequency_mhz"] for x in reversed(sweep[v]) if x["preplace_setup_wns_ns"] >= 0), 150],
        "linear_interp_zero_slack_mhz": interp_fmax(sweep[v]),
        "period_based_estimate_mhz": round(1000.0 / (1000.0 / 120.0 - next(x["preplace_setup_wns_ns"] for x in sweep[v] if x["frequency_mhz"] == 120)), 2),
    } for v in sweep}
    pn = next(r for r in pnr if r["variant"] == "varB")
    pnref = next(r for r in pnr if r["variant"] == "ref")
    out = {
        "issue": "#13",
        "scope": "read-only summary of committed hw/results/p4-sm40-20261120; no new simulator/Innovus run",
        "sweep": sweep,
        "derived": derived,
        "postroute_varB": {
            "ss_setup_wns_ns": f(pn["ss_setup_wns_ns"]), "ss_setup_tns_ns": f(pn["ss_setup_tns_ns"]),
            "ss_setup_violations": f(pn["ss_setup_violations"]), "ff_hold_wns_ns": f(pn["ff_hold_wns_ns"]),
            "ff_hold_tns_ns": f(pn["ff_hold_tns_ns"]), "ff_hold_violations": f(pn["ff_hold_violations"]),
            "nanoroute_drc_markers": f(pn["nanoroute_drc_markers"]),
        },
        "postroute_ref_setup_hold_wns_ns": {"ss_setup": f(pnref["ss_setup_wns_ns"]), "ff_hold": f(pnref["ff_hold_wns_ns"])},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(derived, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
