#!/usr/bin/env python3
"""Issue #6: check whether the referenced AXI4-Lite wrapper/UVM testbench exist."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue06_axi_verification" / "axi_verification_audit.json"


def main():
    refs = {
        "wrapper": "hw/rtl/axi/attn_axi4_lite_wrap.sv",
        "uvm_plan": "docs/engineering/axi4_lite_uvm_plan.md",
    }
    presence = {k: (ROOT / v).exists() for k, v in refs.items()}

    axi_paths = []
    uvm_paths = []
    for base in ("hw/rtl", "hw/tb", "docs/engineering"):
        for p in sorted((ROOT / base).rglob("*")):
            if not p.is_file():
                continue
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
            if "axi" in p.name.lower():
                axi_paths.append(rel)
            if "uvm" in p.name.lower():
                uvm_paths.append(rel)

    pats = {
        "awvalid": re.compile(r"\bawvalid\b", re.I),
        "wvalid": re.compile(r"\bwvalid\b", re.I),
        "wstrb": re.compile(r"\bwstrb\b", re.I),
        "bready": re.compile(r"\bbready\b", re.I),
        "arvalid": re.compile(r"\barvalid\b", re.I),
        "rvalid": re.compile(r"\brvalid\b", re.I),
        "uvm": re.compile(r"\buvm\b", re.I),
        "aclk": re.compile(r"\baclk\b", re.I),
        "aresetn": re.compile(r"\baresetn\b", re.I),
    }
    hits = {k: [] for k in pats}
    for base in ("hw/rtl", "hw/tb"):
        for p in sorted((ROOT / base).rglob("*")):
            if p.suffix.lower() not in (".sv", ".svh", ".v", ".vh", ".f"):
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            for n, line in enumerate(text.splitlines(), 1):
                for key, pat in pats.items():
                    if pat.search(line):
                        hits[key].append({
                            "file": str(p.relative_to(ROOT)).replace("\\", "/"),
                            "line": n,
                            "text": line.strip(),
                        })

    data = {
        "issue": "#6",
        "referenced_paths": refs,
        "presence": presence,
        "axi_named_files": axi_paths,
        "uvm_named_files": uvm_paths,
        "rtl_tb_signal_hits": {k: len(v) for k, v in hits.items()},
        "signal_hits_sample": {k: v[:5] for k, v in hits.items() if v},
        "conclusion": (
            "BLOCKED: Issue #6 的参考对象 attn_axi4_lite_wrap.sv 和 axi4_lite_uvm_plan.md 都不在 main；"
            "仓库中没有 AXI/UVM 文件或 AXI 信号命中。没有 wrapper、寄存器映射和 UVM 环境，无法定位 UVM 崩溃，"
            "也无法运行 AW/W 顺序、B/R 反压、WSTRB、非法地址、busy 访问和复位中断测试。"
        ),
        "conditions_to_start": [
            "提供或先实现 hw/rtl/axi/attn_axi4_lite_wrap.sv（或明确可用的 AXI4-Lite 包装层）",
            "恢复 docs/engineering/axi4_lite_uvm_plan.md：地址映射、寄存器定义、AW/W 顺序和 busy/reset 语义",
            "提供原始 UVM testbench/sequence/agent 或崩溃日志；当前 main 无 AXI/UVM 文件",
            "确认 aclk/aresetn 是否存在；本审计在 RTL/TB 中未检索到这些信号，现有设计只有 clk 域",
            "VCS 可用；若要复现 UVM 崩溃，还需 UVM 库与许可证。",
        ],
        "work_done": "只读盘点参考路径、AXI/UVM 文件与信号；未修改或新增 AXI RTL，未运行 UVM",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"presence": presence, "axi_files": len(axi_paths), "uvm_files": len(uvm_paths),
                      "hits": data["rtl_tb_signal_hits"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
