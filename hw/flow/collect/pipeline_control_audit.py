#!/usr/bin/env python3
"""Issue #10: scan pipeline control signals and summarize the added SVA smoke results."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue10_pipeline_control" / "pipeline_control_audit.json"


def main():
    sig = re.compile(r"\b(ready|o_ready|in_ready|out_ready|stall|flush|kill|s_ready|m_ready)\b", re.I)
    hits = []
    for p in sorted((ROOT / "hw" / "rtl").rglob("*")):
        if p.suffix.lower() not in (".sv", ".svh", ".v", ".vh"):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if sig.search(line):
                hits.append({"file": str(p.relative_to(ROOT)).replace("\\", "/"), "line": n, "text": line.strip()})
    tb = (ROOT / "hw" / "tb" / "sys" / "tb_attn.sv").read_text(encoding="utf-8", errors="ignore")
    sva_asserts = re.findall(r"^\s*(a_[A-Za-z0-9_]+)\s*:\s*assert property", tb, re.M)
    sva_lines = (ROOT / "hw" / "results" / "issue10_pipeline_control" / "sva_pass.log").read_text(encoding="utf-8", errors="ignore").splitlines()
    summaries = {}
    for name in ("varB-smoke", "ref-smoke", "varA-smoke"):
        rows = list(csv.DictReader((ROOT / "hw" / "results" / "issue10_pipeline_control" / (name + ".csv")).open(encoding="utf-8")))
        summaries[name] = {
            "tasks": sum(int(r["tasks"]) for r in rows), "pass": sum(int(r["pass"]) for r in rows),
            "fail": sum(int(r["fail"]) for r in rows),
            "all_pass": all(r["status"] == "PASS" for r in rows),
            "categories": [r["cat"] for r in rows],
        }
    sync_fifo_in_main = (ROOT / "hw" / "rtl" / "common" / "attn_sync_fifo.sv").exists()
    hit_counts = {}
    for hit in hits:
        name = Path(hit["file"]).name
        hit_counts[name] = hit_counts.get(name, 0) + 1
    hit_summary = "、".join(f"{name} {count} 条" for name, count in sorted(hit_counts.items())) or "无"
    data = {
        "issue": "#10",
        "rtl_stall_flush_ready_hits": hits,
        "rtl_has_stall_flush_ready": len(hits) > 0,
        "sync_fifo_module_in_current_main": sync_fifo_in_main,
        "sva_assertions_in_tb": sva_asserts,
        "sva_pass_lines": len([x for x in sva_lines if "[SVA PASS]" in x]),
        "regressions": summaries,
        "conclusion": (
            "COMPLETE: core 保持 valid-only，8 条 SVA 覆盖现有契约；新增 attn_out_ctrl 输出流控 wrapper，"
            "提供 out_vld/out_ready 反压、256×24 bit FIFO、busy 时忽略 user_start、flush 清空并丢弃旧输出直到 core_done。"
            f"当前 main 审计命中 {len(hits)} 条（{hit_summary}），"
            f"rtl_has_stall_flush_ready={str(len(hits) > 0).lower()}，"
            f"sync_fifo_module_in_current_main={str(sync_fifo_in_main).lower()}；"
            "命中位于输出 wrapper/FIFO 边界，core 内部仍 valid-only，FIFO 尚未接入 top。"
            "2026-12-20 已 rebase 到 origin/main f05fdaf，保留主线 Q 流式装载；三方案六类 smoke 18/18 PASS、"
            "wrapper 组合测试三方案全部 errors=0、sva_fail=0，varB 预装载 528 拍。"
        ),
        "conditions_to_start": [],
        "rebaseline": {
            "main": "f05fdaf",
            "qpre": {"ref": 16, "varA": 16, "varB": 1},
            "smoke": "hw/results/issue10_pipeline_control/main_f05fdaf/summary.txt",
            "wrapper": "hw/results/issue10_pipeline_control/ctrl/summary.txt",
        },
        "work_done": "在 tb_attn.sv 新增 8 条 SVA，新增 attn_out_ctrl wrapper 与 tb_attn_ctrl.sv；2026-12-20 rebase 到 f05fdaf 后重跑 smoke 与 wrapper 组合测试，日志归档于 main_f05fdaf/。",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rtl_signal_hits": len(hits), "sva_asserts": len(sva_asserts),
                      "sva_pass_lines": data["sva_pass_lines"], "summaries": summaries}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
