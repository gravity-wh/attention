#!/usr/bin/env python3
"""Issue #8: inspect P4 timing reports for the fix2fp16 (u_f2h) critical-path share."""
from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P4 = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis"
OUT = ROOT / "hw" / "results" / "issue08_fix2fp16_retiming" / "retiming_audit.json"


def parse_timing(path: Path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    data_path = re.search(r"Data Path:-\s*(\d+)", text)
    slack = re.search(r"Slack:=\s*(-?\d+)", text)
    start = re.search(r"Startpoint:\s+\([A-Z]+\)\s+(\S+)", text)
    end = re.search(r"Endpoint:\s+\([A-Z]+\)\s+(\S+)", text)
    paths = len(re.findall(r"^Path \d+:", text, re.M))
    f2h = []
    for line in text.splitlines():
        if "u_f2h" not in line and "f2h_" not in line:
            continue
        m = re.search(r"(\d+)\s+(\d+)\s+\(-,-\)\s*$", line)
        if m:
            f2h.append({"line": line.split()[0], "delay_ps": int(m.group(1)), "arrival_ps": int(m.group(2))})
    total_delay = int(data_path.group(1)) if data_path else None
    f2h_delay = sum(x["delay_ps"] for x in f2h)
    return {
        "paths_in_report": paths,
        "startpoint": start.group(1) if start else None,
        "endpoint": end.group(1) if end else None,
        "data_path_ps": total_delay,
        "slack_ps": int(slack.group(1)) if slack else None,
        "f2h_named_points": f2h,
        "f2h_named_delay_sum_ps": f2h_delay,
        "f2h_named_share_pct": round(100.0 * f2h_delay / total_delay, 2) if total_delay else None,
    }


def main():
    variants = {}
    for v in ("ref", "varA", "varB"):
        tp = P4 / v / "timing.rpt"
        mp = P4 / v / "metrics.csv"
        metrics = {}
        for row in csv.reader(mp.open(encoding="utf-8", newline="")):
            if len(row) == 2:
                metrics[row[0]] = row[1]
        variants[v] = {
            "timing": parse_timing(tp),
            "metrics": {k: metrics.get(k) for k in ("area_um2", "regs", "wns_ns", "tns_ns", "nviol_paths", "fmax_mhz", "power_mw")},
        }
    tools = {t: shutil.which(t) for t in ("genus", "dc_shell")}
    data = {
        "issue": "#8",
        "p4_reports": variants,
        "tools": tools,
        "old_claim": "issue 背景引用 docs/engineering/15 的 u_f2h 占关键路径 51~54%、约 4.8~5.1 ns；这些文档不在 main，最新 P4 timing.rpt 也没有复现该比例。",
        "conclusion": (
            "BLOCKED / PREMISE NOT REPRODUCED: P4 最新 timing.rpt 每方案只报 Path 1。ref/varA 的 Path 1 分别是 tsum/a_tsum（exp 路径），没有 u_f2h 点；"
            "varB 的 Path 1 是 c_j→o_data，显式带 u_f2h 名字的只有一个 INV 点，延迟 262 ps，占 9468 ps 数据路径 2.77%。"
            "因此现有 P4 报告不支持 51~54% 的 u_f2h 占比；当前 host 没有 genus/dc_shell，无法重跑综合或做 before/after 时序。"
        ),
        "conditions_to_start": [
            "恢复 Genus 环境；用同一脚本重跑当前锁定 RTL 的 ref/varA/varB 综合，导出多路径 timing report（不能只报 Path1）",
            "先复核 u_f2h 占比：区分层次名被展平的单元；检查是否引用了旧版 GPDK045/旧 RTL 的 51~54% 数字",
            "若确认 f2h 是主路径，再在 P·V 累加器与 fix2fp16 之间加流水寄存器，评估 32-bit 寄存器、1 拍延迟和控制改动",
            "保留 bit-exact 六类回归，并在 after 综合中给面积、周期数、吞吐、WNS/Fmax 对照；保存回退 commit",
        ],
        "work_done": "只读解析 P4 三方案 timing.rpt/metrics.csv 并检查工具 PATH；未改 RTL，未插入流水级",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"variants": {v: {"endpoint": x["timing"]["endpoint"], "paths": x["timing"]["paths_in_report"],
                                            "f2h_points": len(x["timing"]["f2h_named_points"]),
                                            "f2h_share_pct": x["timing"]["f2h_named_share_pct"]}
                                   for v, x in variants.items()}, "tools": tools}, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
