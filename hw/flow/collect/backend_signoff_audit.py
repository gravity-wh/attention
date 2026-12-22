#!/usr/bin/env python3
"""Issue #15: audit available P4 post-route evidence and signoff prerequisites.

audit_run_head records the checked-out branch HEAD when this JSON is generated.
It is a pre-commit snapshot and may be older than the final PR head after a
maintenance commit; it is not a self-referential final-head claim.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P4 = ROOT / "hw" / "results" / "p4-sm40-20261120"
OUT = ROOT / "hw" / "results" / "issue15_backend_signoff" / "backend_signoff_audit.json"


def main():
    rows = {}
    with (P4 / "pnr" / "summary.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["variant"]] = {
                k: (int(v) if re.fullmatch(r"-?\d+", v) else float(v) if re.fullmatch(r"-?\d+\.\d+", v) else v)
                for k, v in row.items()
            }
    pnr_files = [p for p in (P4 / "pnr").rglob("*") if p.is_file()]
    extensions = {}
    for p in pnr_files:
        extensions[p.suffix or "(none)"] = extensions.get(p.suffix or "(none)", 0) + 1
    readme = (P4 / "reproduce" / "README.md").read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"git worktree add --detach \"\$scratch\" ([0-9a-f]{40})", readme)
    p4_baseline = m.group(1) if m else None
    def git_rev(ref):
        try:
            return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", ref], text=True).strip()
        except Exception:
            return None

    head = git_rev("HEAD")
    current_main = git_rev("origin/main") or head
    input_hashes = {}
    for v in ("ref", "varB"):
        f = P4 / "pnr" / v / "physical-inputs.sha256"
        if f.exists():
            input_hashes[v] = {}
            for line in f.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) == 2:
                    input_hashes[v][parts[1]] = parts[0]
    lef_count = sum(1 for p in (ROOT / "hw").rglob("*.lef") if p.is_file())
    tools = {t: shutil.which(t) for t in ("genus", "innovus", "calibre")}
    data = {
        "issue": "#15",
        "current_head": current_main,
        "audit_run_head": head,
        "audit_run_head_note": "checked-out branch HEAD at JSON generation time; pre-commit snapshot, may lag final PR head",
        "p4_reproduce_worktree_commit": p4_baseline,
        "p4_inputs_match_current_head": bool(current_main and p4_baseline and current_main.startswith(p4_baseline[:7])),
        "p4_pnr_summary": rows,
        "p4_pnr_file_count": len(pnr_files),
        "p4_pnr_extensions": extensions,
        "p4_pnr_gate_netlist_artifact_present": any(p.suffix in (".v", ".vg", ".def", ".gds", ".sdf", ".spef") for p in pnr_files),
        "p4_physical_inputs_sha256": input_hashes,
        "derived_tech_lef_used": any(
            "derived_smic40_tech.lef" in (hashes or {}) for hashes in input_hashes.values()
        ),
        "lef_files_in_hw": lef_count,
        "host_tools": tools,
        "current_vm_tools_note": "VM check: genus/innovus/calibre not found; only VCS/Verdi/SCL installed",
        "conclusion": (
            "BLOCKED: P4 只有 ref/varB 的 post-route 文本报告，输入来自历史 worktree 9cdb03c、使用派生 tech LEF，"
            "不是当前锁定 RTL；setup/hold 与 nanoroute DRC 仍有大量违例，且仓库没有门级网表/DEF/GDS/SDF/SPEF，"
            "当前 VM 也没有 Genus/Innovus/Calibre 和官方 tech LEF。不能据此签核。"
        ),
        "conditions_to_start": [
            "恢复 Genus/Innovus/Calibre 工具环境，并取得与当前 RTL 锁定的官方 tech LEF 或明确其缺失",
            "从当前 main 的锁定 RTL 重新综合和 PnR，保留网表、约束、布局、DEF、GDS 及输入/输出 SHA256",
            "开启 timing-driven route 和 postRoute 优化，修 setup/hold；随后做三角提取和 STA",
            "使用可追溯的官方 rule/tech LEF 做 DRC/LVS；区分流程问题与 PDK 规则限制",
            "记录可签核项与受限项；所有产物路径、工具版本和运行条件可复查",
        ],
        "work_done": "只读解析 P4 post-route 报告、输入指纹和工具环境检查；未重跑综合/布线/DRC",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"p4_baseline": p4_baseline, "current_head": current_main, "audit_run_head": head,
                      "match": data["p4_inputs_match_current_head"],
                      "pnr_files": len(pnr_files), "tools": tools}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
