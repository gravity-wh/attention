#!/usr/bin/env python3
"""Issue #17: check whether ECC/MBIST has a real SRAM/1R1W macro target yet.

Parses a SMIC40 Liberty file for RF1R1WS cells, and scans the committed RTL for
SRAM/MBIST/ECC/parity constructs. It does not write or run BIST logic.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue17_mbist_ecc" / "ecc_mbist_audit.json"


def parse_liberty(path: Path):
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="ignore")
    cells = []
    for m in re.finditer(r"\bcell\((RF1R1WS_[^)]+)\)\s*\{", text):
        name = m.group(1)
        # The cell block before the next top-level cell is enough for our fields.
        start = m.start()
        end = text.find("\n  cell(", start + 10)
        if end < 0:
            end = len(text)
        block = text[start:end]
        area = re.search(r"\barea\s*:\s*([0-9.]+)", block)
        pins = sorted(set(re.findall(r"\bpin\(([^)]+)\)", block)))
        cells.append({
            "name": name,
            "area_um2": float(area.group(1)) if area else None,
            "pins": pins,
            "latch_based": bool(re.search(r"\blatch\s*\(", block)),
            "latch_enable": "WWL" if 'enable : "WWL"' in block else None,
            "dont_use": "dont_use : true" in block,
            "dont_touch": "dont_touch : true" in block,
        })
    return {
        "liberty_path": str(path),
        "liberty_file": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "cells": cells,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--liberty", default=r"D:\virtual machine\centos7-eda\sc9mc_tt.lib")
    args = ap.parse_args()
    lib = parse_liberty(Path(args.liberty))

    rtl_hits = []
    terms = re.compile(r"\b(SRAM|MBIST|ECC|parity|RF1R1WS|bist)\b", re.IGNORECASE)
    for p in sorted((ROOT / "hw" / "rtl").rglob("*")):
        if p.suffix.lower() not in (".sv", ".svh", ".v", ".vh"):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if terms.search(line):
                rtl_hits.append({"file": str(p.relative_to(ROOT)).replace("\\", "/"), "line": n, "text": line.strip()})

    data = {
        "issue": "#17",
        "scope": "read-only preflight for ECC/parity and MBIST; #2 selected DFF arrays, no compiled SRAM macro available",
        "issue2_storage_decision": {
            "issue": "#2",
            "pr": 32,
            "merge_commit": "aa1c8882743798dca4d39a6fc597420e9b50a7c1",
            "decision": "keep DFF arrays; latch and compiled 1R1W SRAM macro not adopted",
            "compiled_sram_macro_available": False,
            "wrapper": "hw/rtl/common/attn_mem_1r1w.sv (1R1W wrapper/test; not integrated into top)",
        },
        "smic40_rf1r1ws": lib,
        "rtl_mbist_ecc_hits": rtl_hits,
        "rtl_has_ecc_or_mbist": any(re.search(r"MBIST|ECC|parity", h["text"], re.I) for h in rtl_hits),
        "storage_without_macro": {
            "varB_qm_km_vm_bits": 7680, "varB_s_row_bits": 512, "varB_pu_row_bits": 272, "varB_erow_bits": 544,
            "p4_varB_regs": 9411, "p4_area_um2": 67960.6,
            "note": "all are synthesized DFF arrays; no compiled SRAM/1R1W macro instance or BIST collar",
        },
        "conditional_ecc_sizing": {
            "if_10bit_data_word_1r1w": {"data_bits": 10, "secded_check_bits": 5, "total_bits": 15, "overhead_pct": 50,
                                       "note": "standard Hamming SECDED expansion; not implemented"},
            "if_16bit_data_word_1r1w": {"data_bits": 16, "secded_check_bits": 6, "total_bits": 22, "overhead_pct": 37.5,
                                       "note": "standard Hamming SECDED expansion; not implemented"},
        },
        "decision": "BLOCKED / NOT APPLICABLE ON CURRENT DFF ARCHITECTURE: #2 已合并并决定保持 DFF 阵列，没有选定或提供多 bit SRAM 编译宏。当前 RTL 只有 DFF 阵列，SMIC40 标准单元库只提供 RF1R1WS 单 bit 1R1W 寄存器文件单元，没有多 bit SRAM/1R1W 编译宏、ECC/MBIST collar 或错误注入对象。",
        "conditions_to_start": [
            "若未来改变 #2 的 DFF 结论并选定具体 SRAM 宏，或自建 1R1W RF 阵列：提交位宽、深度、宏数量、读延迟、是否有 BIST/ECC 端口，并提供 .lib/.lef/.gds 或可仿真模型",
            "确认宏提供厂商 ECC 或可加 parity/ECC 的读写端口；否则先做宏外围 ECC 编解码",
            "确认 March 测试时钟、复位和测试访问路径，再生成 BIST collar 与错误注入",
            "工具环境具备可综合/可仿真的 SRAM 宏模型与故障注入模型",
        ],
        "work_done": "PDK 审查、RTL 扫描、条件 ECC 位数说明；#2 结论为保持 DFF；未生成 BIST/March/错误注入",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cells": lib["cells"], "rtl_hits": len(rtl_hits), "rtl_has_ecc_or_mbist": data["rtl_has_ecc_or_mbist"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
