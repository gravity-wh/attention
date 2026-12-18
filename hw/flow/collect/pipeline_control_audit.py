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
    data = {
        "issue": "#10",
        "rtl_stall_flush_ready_hits": hits,
        "rtl_has_stall_flush_ready": len(hits) > 0,
        "sync_fifo_module_in_current_main": (ROOT / "hw" / "rtl" / "common" / "attn_sync_fifo.sv").exists(),
        "sva_assertions_in_tb": sva_asserts,
        "sva_pass_lines": len([x for x in sva_lines if "[SVA PASS]" in x]),
        "regressions": summaries,
        "conclusion": (
            "PARTIAL / CONDITIONAL: 当前 main 的 RTL 没有 stall/flush/kill/ready 信号，也没有接入反压 FIFO；"
            "已有接口是 valid-only 输出。新增的 8 条 SVA 覆盖现有契约（复位清零、o_vld 与 busy、数据非 X、"
            "o_addr 顺序、最后一拍 done 对齐、done 单拍、start 后 busy）。三方案 smoke 的 18 个类别日志都显示 [SVA PASS]。"
            "没有 stall/flush/kill 结构，因此无法执行这些场景的断言或随机 stall/输出反压测试；#10 保持 OPEN。"
        ),
        "conditions_to_start": [
            "先实现并接入 stall/ready、flush/kill 接口或 FIFO 反压（例如 #9 的同步 FIFO 进入 top），并明确丢弃/允许写回规则",
            "为每一级新增逐拍 valid/ready 和 stall 传播协议；确定 flush/kill 作用范围与复位优先级",
            "在 tb 中加随机 stall、输出反压、输入中断、复位组合测试；当前只有六类 smoke",
            "若结构变化影响延迟/顺序，更新断言和黄金输出；保留关键场景波形或状态轨迹",
        ],
        "work_done": "在 tb_attn.sv 新增 8 条 SVA；在 VM 上对 ref/varA/varB 各跑六类 smoke，18/18 类别 PASS；未改 RTL 数据通路",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rtl_signal_hits": len(hits), "sva_asserts": len(sva_asserts),
                      "sva_pass_lines": data["sva_pass_lines"], "summaries": summaries}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
