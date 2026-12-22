#!/usr/bin/env python3
"""Issue #7: inventory gate-level netlists, SDF/SPEF, and SDF-annotation flow references."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue07_gate_sdf" / "gate_sdf_audit.json"


def main():
    exts = (".sdf", ".spef", ".v", ".vg", ".def", ".gds")
    artifacts = {}
    for ext in exts:
        artifacts[ext] = sorted(
            str(p.relative_to(ROOT)).replace("\\", "/")
            for p in (ROOT / "hw").rglob("*" + ext) if p.is_file()
        )
    named = {}
    for name in ("netlist.v", "pnr_netlist.v"):
        named[name] = sorted(
            str(p.relative_to(ROOT)).replace("\\", "/")
            for p in (ROOT / "hw").rglob(name) if p.is_file()
        )
    sdf_hits = []
    pat = re.compile(r"\bsdf\b|sdf_annotate|\$sdf_annotate", re.I)
    for p in sorted((ROOT / "hw" / "flow").rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(ROOT / "hw" / "flow").parts
        if "__pycache__" in rel_parts or "collect" in rel_parts:
            continue  # skip bytecode and static audit helpers, not flow launchers
        if p.resolve() == Path(__file__).resolve():
            continue  # do not count this audit's own search terms as flow support
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if pat.search(line):
                sdf_hits.append({"file": str(p.relative_to(ROOT)).replace("\\", "/"), "line": n, "text": line.strip()})
    pnr = ROOT / "hw" / "results" / "p4-sm40-20261120" / "pnr"
    report_files = []
    if pnr.exists():
        report_files = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in pnr.rglob("*") if p.is_file())
    data = {
        "issue": "#7",
        "artifacts_in_hw_by_extension": {k: {"count": len(v), "sample": v[:5]} for k, v in artifacts.items()},
        "named_netlists": {k: {"count": len(v), "paths": v[:5]} for k, v in named.items()},
        "flow_sdf_annotation_hits": sdf_hits,
        "p4_pnr_report_files_count": len(report_files),
        "p4_pnr_reports_present": any("postroute-setup" in x for x in report_files),
        "sdf_annotation_flow_present": len(sdf_hits) > 0,
        "conclusion": (
            "BLOCKED: hw/ 下没有 .sdf、.spef、门级 .v/.vg、.def 或 .gds；hw/flow 中没有 sdf_annotate 流程。"
            "P4 只有 post-route setup/hold/DRC 文本报告，不能当作门级 SDF 反标仿真。"
            "无法验证门级与 RTL 逐位一致、X 传播或复位释放时序。"
        ),
        "conditions_to_start": [
            "提交锁定 RTL 对应的门级网表（综合或 post-route）和 SDF；如需角覆盖，至少 TT/SS/FF 三份",
            "提交单元 Verilog 行为模型和 SDF 反标脚本（VCS +sdfverbose / $sdf_annotate）",
            "确认代表性向量与 RTL 黄金输出；定义 X/unknown 门级判据和仿真时间预算",
            "确认有可复现的寄生参数/布局版本；P4 若只保留文本报告，需重新导出网表/SDF/SPEF",
            "准备上电、复位中断、连续任务和部分装载场景，以及输出不写回 X 的检查",
        ],
        "work_done": "只读盘点网表/SDF/SPEF/流程/报告；未运行门级仿真或 STA",
        "note": "P4 的 gate-vcd.sh 用 Yosys/Verilator 生成零延迟功能模型，用于功耗活动率，不是 SDF 时序仿真；仓库也没有提交该流程需要的映射网表。",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"counts": {k: len(v) for k, v in artifacts.items()}, "named": named,
                      "sdf_hits": len(sdf_hits), "pnr_reports": len(report_files)}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
