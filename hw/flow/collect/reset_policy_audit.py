#!/usr/bin/env python3
"""Issue #5: inspect reset structure in current RTL and attach the VCS unit result."""
from __future__ import annotations

import json
import re
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RTL = ROOT / "hw" / "rtl"
OUT = ROOT / "hw" / "results" / "issue05_reset" / "reset_audit.json"


def main():
    per_file = {}
    rtl_files = sorted(p.relative_to(RTL).as_posix() for p in RTL.rglob("*.sv"))
    for rel in rtl_files:
        t = (RTL / rel).read_text(encoding="utf-8")
        events = re.findall(r"always_ff\s*@\s*\(([^)]*)\)", t)
        per_file[rel] = {
            "always_ff_negedge_rst_n": sum(1 for e in events if "posedge clk" in e and "negedge rst_n" in e),
            "always_ff_negedge_rst_sync_n": sum(1 for e in events if "posedge clk" in e and "negedge rst_sync_n" in e),
            "always_ff_posedge_clk_only": sum(1 for e in events if e.strip() == "posedge clk"),
            "always_ff_negedge_s_axi_aresetn": sum(1 for e in events if "posedge s_axi_aclk" in e and "negedge s_axi_aresetn" in e),
            "always_ff_negedge_arst_n": sum(1 for e in events if "posedge clk" in e and "negedge arst_n" in e),
            "uses_rst_n_in_sensitivity": "negedge rst_n" in t,
            "instantiates_reset_sync": "attn_reset_sync u_rst_sync" in t,
        }
    sync_rtl = (RTL / "common" / "attn_reset_sync.sv").exists()
    axi_wrapper = RTL / "axi" / "attn_axi4_lite_wrap.sv"
    axi_text = axi_wrapper.read_text(encoding="utf-8") if axi_wrapper.exists() else ""
    log = (ROOT / "hw" / "results" / "issue05_reset" / "vcs_sim.log").read_text(encoding="utf-8", errors="ignore")
    mid_log = (ROOT / "hw" / "results" / "issue05_reset" / "midreset_vcs.log")
    regress = {}
    reg_dir = ROOT / "hw" / "results" / "issue05_reset" / "regress"
    for name in ("varB-full", "varB-smoke", "ref-smoke", "varA-smoke"):
        p = reg_dir / (name + ".csv")
        if p.exists():
            rows = list(csv.DictReader(p.open(encoding="utf-8")))
            regress[name] = {
                "tasks": sum(int(r["tasks"]) for r in rows if r.get("tasks", "").isdigit()),
                "pass": sum(int(r["pass"]) for r in rows if r.get("pass", "").isdigit()),
                "fail": sum(int(r["fail"]) for r in rows if r.get("fail", "").isdigit()),
                "all_pass": all(r["status"] == "PASS" for r in rows),
            }
    data = {
        "issue": "#5",
        "scope": "current RTL reset-structure audit + standalone reset synchronizer VCS unit test",
        "per_file": per_file,
        "reset_sync_module_present": sync_rtl,
        "reset_sync_instantiated_in_tops": all(
            per_file[f]["instantiates_reset_sync"]
            for f in ("ref/top_ref.sv", "varA/top_varA.sv", "varB/top_varB.sv")
        ),
        "rtl_file_count": len(rtl_files),
        "always_ff_total": sum(len(re.findall(r"always_ff\s*@", (RTL / rel).read_text(encoding="utf-8"))) for rel in rtl_files),
        "axi_wrapper_present": axi_wrapper.exists(),
        "axi_wrapper_uses_raw_aresetn": "always_ff @(posedge s_axi_aclk or negedge s_axi_aresetn)" in axi_text,
        "axi_wrapper_reset_sync": "attn_reset_sync" in axi_text,
        "sdc_blanket_false_path": "set_false_path -from [get_ports rst_n]" in
            (ROOT / "hw" / "flow" / "synth" / "run_syn.sh").read_text(encoding="utf-8"),
        "vcs_unit_result": {
            "pass": "[TB PASS] attn_reset_sync" in log,
            "release_edges": 2,
            "checks": ["async clear immediate", "release after two rising edges", "mid-transaction reset clears busy/out_valid/out_data",
                       "short async reset pulse between clock edges captured", "new transaction after reset uses new data"],
        },
        "top_level_midreset": {
            "plusarg": "+MIDRESET=1",
            "log_present": mid_log.exists(),
            "pass": mid_log.exists() and "[MIDRESET] PASS" in mid_log.read_text(encoding="utf-8", errors="ignore"),
        },
        "vcs_integration_regression": regress,
        "integration_status": "Reset synchronizer integrated in ref/varA/varB only; AXI wrapper still uses raw s_axi_aresetn for its own registers; VCS logs predate current main and were not rerun; STA/recovery-removal still not run",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"reset_sync_module_present": sync_rtl, "instantiated_in_tops": data["reset_sync_instantiated_in_tops"],
                      "vcs_pass": data["vcs_unit_result"]["pass"], "regressions": regress}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
