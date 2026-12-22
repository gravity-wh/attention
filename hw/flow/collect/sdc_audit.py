#!/usr/bin/env python3
"""Issue #4: static audit of the generated SDC and STA report coverage.

This is intentionally a blocker audit: it cannot replace a Genus check_timing run.
It records exactly what the committed SDC and syn.tcl do and do not contain.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SDC = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis" / "varB" / "constraints.sdc"
TCL = ROOT / "hw" / "flow" / "synth" / "syn.tcl"
OUT = ROOT / "hw" / "results" / "sdc_audit.json"
RTL = ROOT / "hw" / "rtl"


def main():
    sdc = SDC.read_text(encoding="utf-8")
    tcl = TCL.read_text(encoding="utf-8")
    lines = [l.rstrip() for l in sdc.splitlines()]
    counts = {
        "create_clock": len(re.findall(r"^create_clock\b", sdc, re.M)),
        "set_clock_uncertainty": len(re.findall(r"^set_clock_uncertainty\b", sdc, re.M)),
        "set_input_delay": len(re.findall(r"^set_input_delay\b", sdc, re.M)),
        "set_output_delay": len(re.findall(r"^set_output_delay\b", sdc, re.M)),
        "set_false_path": len(re.findall(r"^set_false_path\b", sdc, re.M)),
        "set_multicycle_path": len(re.findall(r"^set_multicycle_path\b", sdc, re.M)),
        "set_max_transition": len(re.findall(r"^set_max_transition\b", sdc, re.M)),
        "set_max_capacitance": len(re.findall(r"^set_max_capacitance\b", sdc, re.M)),
        "set_max_fanout": len(re.findall(r"^set_max_fanout\b", sdc, re.M)),
    }
    checks = {
        "report_timing_max1": "report_timing -max_paths 1" in tcl,
        "report_timing_max10": "report_timing -max_paths 10" in tcl,
        "report_analysis_coverage": "report_analysis_coverage" in tcl,
        "report_constraint_violators": "report_constraint" in tcl,
        "check_timing": "check_timing" in tcl,
        "timeDesign_postRoute": "timeDesign -postRoute" in tcl,
    }
    rtl_files = sorted(RTL.rglob("*.sv"))
    always_events = []
    posedge_clocks = set()
    reset_blocks = []
    reset_sync_present = False
    for path in rtl_files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "module attn_reset_sync" in text:
            reset_sync_present = True
        for event in re.findall(r"always_ff\s*@\s*\(([^)]*)\)", text):
            always_events.append(event.strip())
            posedge_clocks.update(re.findall(r"posedge\s+([A-Za-z_]\w*)", event))
            if "negedge" in event:
                reset_blocks.append({"file": path.relative_to(ROOT).as_posix(), "event": event.strip()})
    data = {
        "issue": "#4",
        "scope": "static source audit: generated varB constraints.sdc + hw/flow/synth/syn.tcl; not a STA run",
        "sdc": str(SDC.relative_to(ROOT)),
        "sdc_lines": lines,
        "counts": counts,
        "report_commands": checks,
        "rtl_always_ff_total": len(always_events),
        "rtl_posedge_clocks": sorted(posedge_clocks),
        "rtl_async_reset_blocks": reset_blocks,
        "rtl_async_reset_count": len(reset_blocks),
        "rtl_reset_synchronizer_present": reset_sync_present,
        "rtl_axi_wrapper_present": (RTL / "axi" / "attn_axi4_lite_wrap.sv").exists(),
        "false_paths": [l for l in lines if l.startswith("set_false_path")],
        "clock_uncertainty_lines": [l for l in lines if l.startswith("set_clock_uncertainty")],
        "blockers": [
            "no check_timing output: unconstrained endpoints cannot be enumerated",
            "no report_analysis_coverage: setup/hold endpoint coverage not tabulated",
            "only report_timing max 1 / max 10 paths are generated; no all-endpoint coverage table",
            "single set_clock_uncertainty without -setup/-hold: cannot compare separately",
            "set_false_path -from [get_ports rst_n] masks recovery/removal of async reset; no reset synchronizer exists",
            "no multicycle exception is declared (count=0), but no exception ledger exists to say that is intentional",
            "no explicit max_transition / max_capacitance / max_fanout constraints in generated SDC",
            "no hold or recovery/removal report columns in metrics.csv",
        ],
        "status": "BLOCKED: needs Genus check_timing/report_analysis_coverage rerun plus SDC fixes before sign-off",
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "report_commands": checks, "status": data["status"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
