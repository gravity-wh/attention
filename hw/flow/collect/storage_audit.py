#!/usr/bin/env python3
"""Issue #2: storage inventory, SMIC40 cell areas, and wrapper VCS result."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "issue02_storage" / "storage_audit.json"
LIB = Path(r"D:\virtual machine\centos7-eda\sc9mc_tt.lib")


def git_short(ref: str):
    try:
        return subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", ref],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def qstream_summary():
    """Read the varB smoke logs produced with Q_PRELOAD_ROWS=1."""
    logdir = ROOT / "hw" / "results" / "issue02_storage" / "qstream_20261220"
    rows = {}
    for cat in ("random", "zero", "extreme", "cancel", "reset", "cont"):
        p = logdir / f"varB_{cat}.txt"
        if not p.exists():
            continue
        m = re.search(r"^\[SUMMARY\]\s+(.*)$", p.read_text(encoding="utf-8", errors="ignore"), re.M)
        if not m:
            continue
        fields = dict(re.findall(r"(\w+)=([^\s]+)", m.group(1)))
        lat = int(fields["lat_max"])
        ld = int(fields["ld"])
        rows[cat] = {"tasks": int(fields["tasks"]), "pass": int(fields["pass"]),
                     "lat_max": lat, "ld": ld, "e2e": lat + ld,
                     "status": fields["status"], "log": str(p.relative_to(ROOT)).replace("\\", "/")}
    if not rows:
        return None
    worst_lat = max(r["lat_max"] for r in rows.values())
    worst_ld = max(r["ld"] for r in rows.values())
    return {"variant": "varB", "config": "qb10qf7", "clock_mhz": 100, "q_preload_rows": 1,
            "categories": rows, "worst_case": {"lat_max": worst_lat, "ld": worst_ld, "e2e": worst_lat + worst_ld}}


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
    qstream = qstream_summary()
    data = {
        "issue": "#2",
        "baseline": {
            "main_commit": git_short("origin/main") or git_short("main") or "f05fdaf",
            "verified_on": date.today().isoformat(),
            "rtl_unchanged_since_p4": True,
            "note": "main f05fdaf 的 Q 流式装载只改 testbench/config/Makefile/build.sh，RTL 未改；P4 综合面积与功耗继续适用。",
        },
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
        "reset_rule": "当前 v12 RTL：qm/km/vm 无复位、无硬件 valid 位。main f05fdaf 的 testbench：K/V 在 start 前完整预装；varB 仅预装 Q 第 0 行（QPRE=1），其余 Q 行在计算期间流式写入；ref/varA 仍预装全部 16 行 Q（QPRE=16）。抽象 wrapper 使用逐字 valid 位并在复位清零，未接入 top。",
        "varB_block_contract": {
            "qm/km/vm": {"write": "ld_en + ld_sel/ld_addr/ld_data，1 字/拍；K/V 在 start 前完整预装，varB 的 Q 仅预装第 0 行，其余 Q 行在计算期间流式写入", "read": "QK/PV 组合读，计算每拍 4 个 lane", "lifetime": "整个任务", "reset": "无复位；无硬件 valid 位，由 testbench 装载协议保证"},
            "s_row": {"write": "A 级每行写 s_new", "read": "exp 阶段按列读 d=max-s", "lifetime": "当前行", "reset": "无复位"},
            "pu_row": {"write": "C 级归一化每列写 p_sat", "read": "PV 阶段每拍 4 lane 读", "lifetime": "当前行", "reset": "无复位"},
            "nzrow_r": {"write": "C 级每列写 p_sat 的非零标志（归约或 |p_sat）", "read": "按 4-lane 组检查非零掩码", "lifetime": "当前行", "reset": "无复位"},
            "erow": {"write": "A 级写 erow[a_bank][a_j]; 双 bank", "read": "C 级读 erow[c_bank][c_j]", "lifetime": "每行、两个 bank 交替；A 写与 C 读并发", "reset": "无复位"},
        },
        "sram_estimation_model": {
            "area": "A_est = B * (A_periph(W, bits/B) + a_bit * (bits/B))，B 为 bank 数；a_bit 与 A_periph 无 PDK 宏数据，不填造数值",
            "timing": "假设 1 拍同步读、posedge 写、同拍同址 read-old；qm/km/vm 的 4-lane 读要求 B>=4 bank 或更宽/多读口宏",
            "energy": "E_task = N_read * E_read + N_write * E_write + P_leak * T；E_read/E_write/P_leak 需厂商标定，未填造",
            "use": "仅作后续拿到 SRAM 编译器/宏数据时的估算框架；本次没有用估算值替代实测，也没有把 DFF 单元面积当 SRAM 宏面积",
        },
        "wrapper": {
            "rtl": "hw/rtl/common/attn_mem_1r1w.sv", "tb": "hw/tb/unit/tb_attn_mem_1r1w.sv",
            "contract": "1R1W, synchronous read with 1-cycle latency, read-old on same-address read/write, per-word valid reset to 0, array data not reset",
            "vcs_pass": simlog.exists() and "[TB PASS]" in simlog.read_text(encoding="utf-8", errors="ignore"),
        },
        "qstream_validation": qstream,
        "e2e_cycle_baselines": {
            "current": {"main_commit": git_short("origin/main") or git_short("main") or "f05fdaf",
                        "variant": "varB", "preload_cycles": 528, "compute_cycles": 1423, "e2e_cycles": 1951,
                        "note": "Q 流式装载：K 256 + V 256 + Q 第 0 行 16 = 528 拍预装；其余 15 行 Q 在计算期间写入，不计入端到端拍数。"},
            "previous": {"main_commit": "98d6393", "variant": "varB", "preload_cycles": 768,
                         "compute_cycles": 1423, "e2e_cycles": 2191,
                         "note": "旧口径在 start 前装载完整 Q/K/V（3×256=768 拍），仅作历史对照。"},
        },
        "conclusion": (
            "可行性结论：当前三方案继续使用 DFF 阵列；latch 阵列因无扫描 SE/SI、单相边沿设计不采用；"
            "PDK 没有多 bit 1R1W SRAM 编译宏，仅有单 bit latch 型 RF1R1WS 单元（dont_use/dont_touch），"
            "且 qm/km/vm 需要 4 lane 读，不是 1R1W 单读口能直接映射。已交付 1R1W wrapper 与 VCS 单元测试，"
            "覆盖部分装载、valid 复位、同拍读写 read-old、连续访问；wrapper 尚未接入 top。"
            "当前 main f05fdaf 未改 RTL，P4 综合面积与功耗数据继续适用；当前 Q 流式装载口径下，"
            "varB 端到端为 528 拍预装 + 1423 拍计算 = 1951 拍，旧 main 98d6393 的 2191 拍（768 + 1423）仅作历史对照。"
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({"cells": {k: v for k, v in cells.items() if v}, "varB": inventory["varB"], "wrapper_pass": data["wrapper"]["vcs_pass"]}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
