#!/usr/bin/env python3
"""Issue #2: storage inventory, SMIC40 cell areas, and wrapper VCS result."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue02_storage" / "storage_audit.json"
LIB = Path(r"D:\virtual machine\centos7-eda\sc9mc_tt.lib")


def cell_area(text: str, name: str):
    m = re.search(r"\bcell\(" + re.escape(name) + r"\)\s*\{", text)
    if not m:
        return None
    end = text.find("\n  cell(", m.end())
    block = text[m.start():end if end > 0 else m.start() + 200000]
    a = re.search(r"\barea\s*:\s*([0-9.]+)", block)
    return {
        "name": name,
        "area_um2": float(a.group(1)) if a else None,
        "latch_present": bool(re.search(r"\blatch\s*\(", block)),
        "dont_use": "dont_use : true" in block,
        "dont_touch": "dont_touch : true" in block,
    }


def main():
    text = LIB.read_text(encoding="utf-8", errors="ignore")
    names = ["DFFQ_X1M_A9TR40", "LATNQ_X1M_A9TR40", "SDFFQ_X1M_A9TR40",
             "RF1R1WS_X1M_A9TR40", "RF1R1WS_X1P4M_A9TR40", "RF1R1WS_X2M_A9TR40"]
    # The std-cell names in this library omit the footprint suffix in some
    # reports; try the exact suffix and the short name used by the truth source.
    cells = {}
    for n in names:
        c = cell_area(text, n)
        if c is None:
            short = n.replace("_A9TR40", "")
            c = cell_area(text, short)
            if c:
                c["liberty_name"] = short
        cells[n] = c
    dff = cells["DFFQ_X1M_A9TR40"]["area_um2"]
    latch = cells["LATNQ_X1M_A9TR40"]["area_um2"]
    sdff = cells["SDFFQ_X1M_A9TR40"]["area_um2"]
    rf1 = cells["RF1R1WS_X1M_A9TR40"]["area_um2"]
    latch_total = 0
    latch_scan = 0
    for m in re.finditer(r"\bcell\((LAT[A-Za-z0-9_]+)\)\s*\{", text):
        latch_total += 1
        end = text.find("\n  cell(", m.end())
        block = text[m.start():end if end > 0 else m.start() + 200000]
        if re.search(r"\bpin\((SE|SI)\)", block):
            latch_scan += 1

    inventory = {
        "ref": {"qm_km_vm": 12288, "sm": 8192, "pu": 4352, "erow": 272, "total_bits": 25104, "p4_regs": 25357, "p4_area_um2": 160620.0},
        "varA": {"qm_km_vm": 7680, "sm": 8192, "pu": 4352, "nzrow": 256, "erow": 544, "total_bits": 21024, "p4_regs": 21384, "p4_area_um2": 140768.0},
        "varB": {"qm_km_vm": 7680, "s_row": 512, "pu_row": 272, "nzrow_r": 16, "erow": 544, "total_bits": 9024, "p4_regs": 9411, "p4_area_um2": 67960.6},
    }
    for v, x in inventory.items():
        x["dff_area_lower_bound_um2"] = round(x["p4_regs"] * dff, 1)
        x["dff_share_of_p4_area_pct"] = round(100.0 * x["p4_regs"] * dff / x["p4_area_um2"], 2)
        x["latch_area_lower_bound_um2"] = round(x["p4_regs"] * latch, 1)
        x["sdff_area_lower_bound_um2"] = round(x["p4_regs"] * sdff, 1)
    blocks = {
        "qm/km/vm": {"bits": 7680, "current": "DFF", "dff_lower_um2": round(7680 * dff, 1),
                     "read_pattern": "load 1 word/cycle; compute reads 4 lanes/cycle -> 4 reads/cycle, not 1R1W without banking",
                     "selection": "DFF (current); 1R1W SRAM macro unavailable; requires banking if ever mapped"},
        "s_row": {"bits": 512, "current": "DFF", "dff_lower_um2": round(512 * dff, 1), "selection": "DFF; too small for macro"},
        "pu_row": {"bits": 272, "current": "DFF", "dff_lower_um2": round(272 * dff, 1), "selection": "DFF; too small for macro"},
        "nzrow_r": {"bits": 16, "current": "DFF", "dff_lower_um2": round(16 * dff, 1), "selection": "DFF; control mask"},
        "erow": {"bits": 544, "current": "DFF", "dff_lower_um2": round(544 * dff, 1), "selection": "DFF; two-bank 1W1R access already implemented with flops; 272 bits/bank"},
    }
    p4_power = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis" / "varB" / "power.rpt"
    reg_power = None
    if p4_power.exists():
        for line in p4_power.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^\s*register\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
            if m:
                reg_power = {"total_mw": round(float(m.group(4)) * 1000, 4), "share_pct": float(m.group(5).rstrip('%'))}
                break
    simlog = ROOT / "hw" / "results" / "issue02_storage" / "vcs_sim.log"
    data = {
        "issue": "#2",
        "liberty": {"file": str(LIB), "cells": cells},
        "inventory": inventory,
        "blocks": blocks,
        "area_assumptions": {
            "dff_cell_um2": dff, "latch_cell_um2": latch, "scan_dff_cell_um2": sdff,
            "rf1r1ws_x1m_um2": rf1,
            "lat_library_cells": latch_total, "lat_cells_with_scan_pin": latch_scan,
            "note": "仅触发器/锁存器单元面积下限，不含 array mux、时钟树、读字线/位线、ECC 等外围；P4 面积来自 SMIC40 TT P4 综合归档。",
        },
        "power_assumptions": {
            "varB_register_total": reg_power,
            "note": "只有 P4 varB 寄存器总功耗，没有按块功耗；不能把寄存器总功耗按 bit 比例当实测。",
        },
        "reset_rule": "当前 v12：qm/km/vm 无复位，靠 testbench/协议在 start 前完整装载；无硬件 valid 位。抽象 wrapper 使用逐字 valid 位并在复位清零，未接入 top。",
        "wrapper": {
            "rtl": "hw/rtl/common/attn_mem_1r1w.sv", "tb": "hw/tb/unit/tb_attn_mem_1r1w.sv",
            "contract": "1R1W, synchronous read with 1-cycle latency, read-old on same-address read/write, per-word valid reset to 0, array data not reset",
            "vcs_pass": simlog.exists() and "[TB PASS]" in simlog.read_text(encoding="utf-8", errors="ignore"),
        },
        "conclusion": (
            "可行性结论：当前三方案继续使用 DFF 阵列；latch 阵列因无扫描 SE/SI、单相边沿设计不采用；"
            "PDK 没有多 bit 1R1W SRAM 编译宏，仅有单 bit latch 型 RF1R1WS 单元（dont_use/dont_touch），"
            "且 qm/km/vm 需要 4 lane 读，不是 1R1W 单读口能直接映射。已交付 1R1W wrapper 与 VCS 单元测试，"
            "覆盖部分装载、valid 复位、同拍读写 read-old、连续访问；wrapper 尚未接入 top，v12 仍靠启动装载协议。"
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cells": {k: v for k, v in cells.items() if v}, "varB": inventory["varB"], "wrapper_pass": data["wrapper"]["vcs_pass"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
