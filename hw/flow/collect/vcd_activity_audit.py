#!/usr/bin/env python3
"""Issue #12: summarize switching activity in the committed Yosys varB gate VCDs.

Reads only files under hw/results/issue12_activity_power/yosys_varB/ and writes
activity_summary.json next to them. It does not run Yosys, Verilator or Innovus,
and it does not convert toggles to power.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "hw" / "results" / "issue12_activity_power" / "yosys_varB"
CLASSES = ["reset_0", "cont_0", "random_0", "zero_0", "extreme_0", "cancel_0"]


def parse_window_log(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^P4_WINDOW PASS start_ns=([0-9.]+) end_ns=([0-9.]+) duration_ns=([0-9.]+) outputs=(\d+) cycles=(\d+)$", text, re.M)
    if not m:
        return {"pass": False}
    return {
        "pass": True,
        "start_ns": float(m.group(1)),
        "end_ns": float(m.group(2)),
        "duration_ns": float(m.group(3)),
        "outputs": int(m.group(4)),
        "cycles": int(m.group(5)),
        "dump_warnings": len(re.findall(r"^%Warning:", text, re.M)),
    }


def parse_vcd(path: Path):
    vars_by_id = {}
    scope = []
    in_defs = True
    prev = {}
    transitions = {}
    bit_toggles = {}
    timestamps = 0
    first_t = last_t = None
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if in_defs:
                if line.startswith("$scope"):
                    scope.append(line.split()[2])
                elif line.startswith("$upscope"):
                    scope.pop()
                elif line.startswith("$var"):
                    parts = line.split()
                    width = int(parts[2])
                    vid = parts[3]
                    name = ".".join(scope + [parts[4]])
                    vars_by_id.setdefault(vid, []).append((name, width))
                elif line.startswith("$enddefinitions"):
                    in_defs = False
                continue
            if line[0] == "#":
                timestamps += 1
                t = int(line[1:])
                if first_t is None:
                    first_t = t
                last_t = t
                continue
            if line[0] in "bBrR":
                parts = line.split()
                if len(parts) < 2:
                    continue
                val, vid = parts[0][1:], parts[1]
            elif line[0] in "01xXzZ":
                val, vid = line[0], line[1:]
            else:
                continue
            if vid not in vars_by_id:
                continue
            old = prev.get(vid)
            if old is not None:
                width = max(len(old), len(val))
                a = old.rjust(width, "0")
                b = val.rjust(width, "0")
                diff = sum(1 for x, y in zip(a, b) if x in "01" and y in "01" and x != y)
                if diff:
                    bit_toggles[vid] = bit_toggles.get(vid, 0) + diff
                    transitions[vid] = transitions.get(vid, 0) + 1
            prev[vid] = val
    names = {vid: max(v, key=lambda item: item[0].count(".")) for vid, v in vars_by_id.items()}
    total_bits = sum(width for _, width in names.values())
    by_name = {}
    for vid, flips in bit_toggles.items():
        by_name[names[vid][0]] = flips
    clock = by_name.pop("TOP.top_varB.clk", 0)
    top = sorted(by_name.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return {
        "signals": len(vars_by_id),
        "signal_bits": total_bits,
        "timestamps": timestamps,
        "first_time_ps": first_t,
        "last_time_ps": last_t,
        "active_signals": len(bit_toggles),
        "bit_toggles": sum(bit_toggles.values()),
        "clock_bit_toggles": clock,
        "bit_toggles_excluding_clock": sum(bit_toggles.values()) - clock,
        "value_changes": sum(transitions.values()),
        "top_signals_by_bit_toggles": [{"signal": k, "bit_toggles": v} for k, v in top],
    }


def main():
    check = json.loads((BASE / "cell_check.json").read_text(encoding="utf-8"))
    classes = {}
    for cls in CLASSES:
        vcd = BASE / "vcd" / f"{cls}.vcd"
        log = parse_window_log(BASE / "logs" / f"{cls}-window.log")
        stats = parse_vcd(vcd)
        stats["sha256"] = hashlib.sha256(vcd.read_bytes()).hexdigest()
        stats["vcd_bytes"] = vcd.stat().st_size
        stats["simulation"] = log
        classes[cls] = stats
    total = sum(v["bit_toggles"] for v in classes.values())
    data = {
        "issue": "#12",
        "scope": "zero-delay gate-level VCD from the Yosys SMIC40-mapped varB netlist, simulated with Verilator; switching counts only, no power conversion",
        "generated_by": "hw/flow/collect/vcd_activity_audit.py",
        "mapping": {
            "tool": "Yosys 0.72+34 with bundled read_slang",
            "rtl_top": "top_varB",
            "defines": {"ATTN_QB": 10, "ATTN_QF": 7, "ATTN_LUT": 4},
            "liberty": "/root/tools/sc9mc_tt.lib (SMIC 40LL SC9MC RVT TT, copy of sc9mc_logic0040ll_base_rvt_c40_tt_typical_max_1p10v_25c.lib)",
            "netlist": "yosys_varB/netlist_varB_yosys.v",
            "netlist_sha256": hashlib.sha256((BASE / "netlist_varB_yosys.v").read_bytes()).hexdigest(),
            "instances": check["instances"],
            "distinct_cell_types": check["distinct_cell_types"],
            "sequential_cells": check["sequential_cells"],
            "liberty_cells": check["liberty_cells"],
            "all_cell_types_in_liberty": check["not_in_liberty"] == [],
            "area_liberty_units": check["area"],
            "read_slang_warning": "rtl/varB/top_varB.sv:233: asynchronous load value missing for variable '\\nzrow_r'",
        },
        "simulation": {
            "simulator": "Verilator 5.055 devel rev v5.054-666-g82c52b78e (mod), --cc --exe --trace without --timing",
            "harness": "yosys_varB/gate_harness.cpp (clock and bounded window driven from C++; equivalent to tb_power.sv)",
            "cell_models": "yosys_varB/cells-functional.v (Yosys read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch -ignore_buses sc9mc_tt.lib; write_verilog -noattr)",
            "host_compiler": "clang 10.0.0 from VCS V-2023.12-SP2 qualis-llvm with VCS libc++ headers/libc++.so.1; system g++ 4.8.5 rejected Verilator --timing output (-faligned-new, -fcf-protection=none, -fcoroutines)",
            "clock_mhz": 100,
            "timescale": "1ps",
            "window": "first load edge to last output sample; VCD dump starts at 70000 ps, window_start at 75000 ps",
            "trace_scope": "Verilator public signals of top_varB (856 unique signals / 9519 bits); anonymous synthesized gate nets are not traced",
        },
        "classes": classes,
        "coverage": {
            "classes_present": CLASSES,
            "missing_classes": [c for c in CLASSES if c not in classes or not classes[c]["simulation"].get("pass")],
            "all_six_pass": all(classes[c]["simulation"].get("pass") for c in CLASSES),
        },
        "boundaries": [
            "Zero-delay functional VCD from the Yosys mapping netlist; not the P4 Genus/Innovus netlist and not SDF-annotated.",
            "No Innovus or other power engine was run on this netlist; no mW or nJ values are derived from these VCDs.",
            "P4 activity-driven power summary.csv still covers only random/zero/extreme/cancel; reset/cont have VCD and toggle counts here but no P4 mW sample.",
            "Clock gating and operand isolation are not implemented.",
        ],
    }
    out = BASE / "activity_summary.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"total_bit_toggles": total, "coverage": data["coverage"],
                      "classes": {k: {"bit_toggles": v["bit_toggles"], "pass": v["simulation"].get("pass")} for k, v in classes.items()}}, ensure_ascii=False))
    print("wrote", out)


if __name__ == "__main__":
    main()
