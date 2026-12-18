#!/usr/bin/env python3
"""Issue #5: inspect reset structure in current RTL and attach the VCS unit result."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RTL = ROOT / "hw" / "rtl"
OUT = ROOT / "hw" / "results" / "issue05_reset" / "reset_audit.json"


def main():
    per_file = {}
    top_files = ["ref/top_ref.sv", "varA/top_varA.sv", "varB/top_varB.sv", "core/recip_unit.sv"]
    for rel in top_files:
        t = (RTL / rel).read_text(encoding="utf-8")
        per_file[rel] = {
            "always_ff_negedge_rst_n": len(re.findall(r"always_ff\s*@\s*\(\s*posedge\s+clk\s+or\s+negedge\s+rst_n\s*\)", t)),
            "always_ff_posedge_clk_only": len(re.findall(r"always_ff\s*@\s*\(\s*posedge\s+clk\s*\)", t)),
            "uses_rst_n_in_sensitivity": "negedge rst_n" in t,
            "instantiates_reset_sync": "attn_reset_sync" in t,
        }
    sync_rtl = (RTL / "common" / "attn_reset_sync.sv").exists()
    log = (ROOT / "hw" / "results" / "issue05_reset" / "vcs_sim.log").read_text(encoding="utf-8", errors="ignore")
    data = {
        "issue": "#5",
        "scope": "current RTL reset-structure audit + standalone reset synchronizer VCS unit test",
        "per_file": per_file,
        "reset_sync_module_present": sync_rtl,
        "reset_sync_instantiated_in_tops": any(v["instantiates_reset_sync"] for v in per_file.values()),
        "sdc_blanket_false_path": "set_false_path -from [get_ports rst_n]" in
            (ROOT / "hw" / "flow" / "synth" / "run_syn.sh").read_text(encoding="utf-8"),
        "vcs_unit_result": {
            "pass": "[TB PASS] attn_reset_sync" in log,
            "release_edges": 2,
            "checks": ["async clear immediate", "release after two rising edges", "mid-transaction reset clears busy/out_valid/out_data",
                       "short async reset pulse between clock edges captured", "new transaction after reset uses new data"],
        },
        "integration_status": "NOT INTEGRATED: tops still use raw rst_n; top-level reset-category regression and STA not run",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"reset_sync_module_present": sync_rtl, "instantiated_in_tops": data["reset_sync_instantiated_in_tops"],
                      "vcs_pass": data["vcs_unit_result"]["pass"], "per_file": per_file}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
