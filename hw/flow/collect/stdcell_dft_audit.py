#!/usr/bin/env python3
"""Issue #14: read SMIC40 Liberty to price DFF vs latch vs scan-flop."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SEARCH = Path("/opt/cadence/PDK/smic40/sc9mc_base_rvt_c40/r1p1/lib")


def cell_blocks(text):
    for m in re.finditer(r"\bcell\((\w+)\)\s*\{", text):
        i = m.end()
        depth = 1
        while i < len(text) and depth:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        yield m.group(1), text[m.start():i]


def attr(block, name):
    m = re.search(rf"\b{name}\s*:\s*\"?([^\";]+)", block)
    return m.group(1).strip() if m else None


def pins(block):
    return sorted(set(re.findall(r"\bpin\((\w+)\)\s*\{", block)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", required=True, help="SMIC40 TT .lib")
    ap.add_argument("--out", default=str(ROOT / "hw" / "results" / "stdcell_dft_audit.json"))
    args = ap.parse_args()
    text = Path(args.lib).read_text(errors="ignore")
    info = {}
    latches = []
    for name, block in cell_blocks(text):
        if name.startswith("LAT"):
            p = pins(block)
            latches.append(name)
            info[name] = {"area_um2": float(attr(block, "area")), "pins": p,
                          "scan_capable": bool(set(p) & {"SE", "SI"})}
    selected = ["LATNQ_X1M_A9TR40", "LATNQ_X0P5M_A9TR40", "DFFQ_X1M_A9TR40",
                "DFFQ_X0P5M_A9TR40", "SDFFQ_X1M_A9TR40"]
    for name in selected:
        if name in info:
            continue
        for n, b in cell_blocks(text):
            if n == name:
                info[n] = {"area_um2": float(attr(b, "area")), "pins": pins(b),
                           "scan_capable": bool(set(pins(b)) & {"SE", "SI"})}
                break
    metrics = list(csv.DictReader((ROOT / "hw" / "results" / "metrics.csv").open(encoding="utf-8")))
    base = next(r for r in metrics if r["tag"] == "varB-sm40-tt")
    regs = int(base["regs"])
    lat = info["LATNQ_X1M_A9TR40"]["area_um2"]
    dff = info["DFFQ_X1M_A9TR40"]["area_um2"]
    sdf = info["SDFFQ_X1M_A9TR40"]["area_um2"]
    data = {
        "issue": "#14",
        "library": Path(args.lib).name,
        "latch_family_count": len(latches),
        "latch_scan_capable_count": sum(1 for n in latches if info[n]["scan_capable"]),
        "selected": info,
        "derived": {
            "latch_vs_dff_x1_area_delta_pct": round(100 * (lat / dff - 1), 2),
            "scan_dff_vs_dff_x1_area_delta_pct": round(100 * (sdf / dff - 1), 2),
            "varB_regs": regs,
            "if_all_regs_dff_x1_area_um2": round(regs * dff, 1),
            "if_all_regs_latnq_x1_area_um2": round(regs * lat, 1),
            "if_all_regs_area_gap_um2": round(regs * (dff - lat), 1),
            "if_all_regs_gap_pct_of_tt_area": round(100 * regs * (dff - lat) / float(base["area_um2"]), 2),
        },
    }
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data["derived"], ensure_ascii=False))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
