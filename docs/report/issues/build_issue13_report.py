#!/usr/bin/env python3
"""Build the Issue #13 Word report from hw/results/fmax_sweep_audit.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_issue03_report import (BLUE, GREY, NAVY, ORANGE, add_table, bullet,
                                  caption, footer_page_field, para, rule, set_font)

ROOT = Path(__file__).resolve().parents[3]
JSON = ROOT / "hw" / "results" / "fmax_sweep_audit.json"
OUT = ROOT / "deliverables" / "Issue13_Fmax与多角余量审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def chart(d):
    W, H = 1700, 980
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fa = ImageFont.truetype(FONT, 24); fs = ImageFont.truetype(FONT, 21)
    dr.text((90, 42), "固定网表 pre-place 扫频：setup WNS vs 频率（TT）", font=ft, fill="#1F3864")
    dr.text((90, 98), "同一 random_0、同一网表；零点仅作上限估计，不是 post-route signoff", font=fs, fill="#666666")
    left, right, top, bottom = 130, 1580, 170, 800
    ymin, ymax = -2.0, 4.5
    def yy(v): return bottom - (bottom - top) * (v - ymin) / (ymax - ymin)
    for tick in [-2, -1, 0, 1, 2, 3, 4]:
        y = yy(tick); dr.line((left, y, right, y), fill="#D9D9D9", width=2)
        dr.text((50, y - 14), str(tick), font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555", width=3); dr.line((left, bottom, right, bottom), fill="#555", width=3)
    def xx(f): return left + (right - left) * (f - 70) / (160 - 70)
    dr.line((xx(120), top, xx(120), bottom), fill="#8EA9C1", width=2)
    dr.text((xx(120) - 22, bottom + 10), "120 通过", font=fs, fill="#2F5597")
    dr.text((xx(150) - 30, bottom + 10), "150 失败", font=fs, fill="#C55A11")
    for label, col in [("ref", "#8C7A4A"), ("varB", "#2F5597")]:
        pts = [(r["frequency_mhz"], r["preplace_setup_wns_ns"]) for r in d["sweep"][label]]
        xy = [(xx(f), yy(v)) for f, v in pts]
        dr.line(xy, fill=col, width=5)
        for (x, y) in xy:
            dr.ellipse((x - 9, y - 9, x + 9, y + 9), fill=col)
        # Label varB only; the ref values live in the table to avoid overlap.
        if label == "varB":
            for f, v in pts:
                if f in (100, 120, 150):
                    dr.text((xx(f) + 12, yy(v) - 30), f"{v:+.3f}", font=fs, fill=col)
    # legend
    dr.line((1200, 115, 1250, 115), fill="#8C7A4A", width=5); dr.text((1260, 98), "ref", font=fa, fill="#222")
    dr.line((1360, 115, 1410, 115), fill="#2F5597", width=5); dr.text((1420, 98), "varB", font=fa, fill="#222")
    dr.text((90, H - 45), "来源：p4 power/summary.csv preplace_setup_wns_ns；辅助线=120/150 采样点", font=fs, fill="#777777")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue13_fmax_sweep.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p13 = chart(d)
    doc = Document(); doc.core_properties.title = "Issue #13 Fmax与多角余量审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #13 · Fmax 与多角余量审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #13"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("Fmax、setup/hold 余量与多角 sweep"), 30, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("100 MHz 综合收敛 ≠ 100 MHz 签核"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#13   ·   P1   ·   area:digital-ic",
                 "基线：main 98d6393 / P4 已提交数据   ·   数据：hw/results/fmax_sweep_audit.json",
                 "日期：2026-12-18", "结论：无签核 Fmax；pre-place TT 粗估约 122–123 MHz，post-route 100 MHz 已失败"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.2, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "P4 的 varB post-route：SS setup WNS −0.875 ns / TNS −183.698 / 582 条违例；FF hold WNS −0.421 ns / TNS −4044.4 / 11353 条违例，DRC 115,649 个 NanoRoute marker。当前 routed netlist 在 100 MHz 未通过，没有可报告的正签核 Fmax。",
        "固定网表 pre-place TT 扫频：varB 80/100/120/150 MHz 的 setup WNS 为 +4.097/+1.722/+0.139/−1.444 ns；零交越在 120–150 之间。线性插值 122.63 MHz，按 120 周期换算 122.04 MHz → 只报约 122–123 MHz（估算）。ref 约 123–124；varA 只有 100 一点。",
        "hold/短路径需要修复：FF hold 最差 −0.421 ns、11353 条违例、TNS −4044.4 ns；setup 的 WNS=0 不能覆盖这些违例。DRC 仍有大量标记，当前结果尚不能证明器件结构极限。",
        "下一步先完成 Issue #15 的 postRoute 优化、hold 修复和 DRC 收敛，再做 signoff 多角扫频。完成前不把 122 MHz 当作目标频率，也不把 122.x 报为已签核 Fmax。",
    ]: bullet(doc, t)
    doc.add_heading("1. 四类证据的适用范围", level=1)
    add_table(doc, ["证据层", "条件", "数值", "支持的解释 / 不支持的解释"], [
        ["综合 pre-layout（05）", "TT/SS/FF 100 MHz，三方案", "varB WNS 0/0/+0.001 ns", "约束下 timing-clean；无 hold/寄生"],
        ["P4 固定网表 pre-place", "TT，同一 random_0，同网表", "varB 120 +0.139→150 −1.444", "上限粗估 122–123 MHz；非签核"],
        ["P4 post-route varB", "SS setup / FF hold，100 MHz", "−0.875 ns/582违例；−0.421 ns/11353违例", "routed netlist 100 MHz 失败"],
        ["P4 post-route ref", "SS setup / FF hold，100 MHz", "−0.699 ns；−0.431 ns", "同流程 ref 也失败；非 varB 独有"],
    ], widths=[3.1, 3.6, 4.3, 5.5], size=7.8)
    caption(doc, "表 1  综合 WNS、pre-place 估算和 post-route 签核属于不同证据层，不能合并为同一结论。")
    doc.add_picture(str(p13), width=Cm(16.4))
    caption(doc, "图 1  固定网表 pre-place TT 扫频：setup WNS vs 频率；两方案零交越都在 120–150 MHz 之间。")

    doc.add_heading("2. 扫频表与 Fmax 估算", level=1)
    rows = []
    for i, fq in enumerate([80, 100, 120, 150]):
        a = d["sweep"]["ref"][i]; b = d["sweep"]["varB"][i]
        rows.append([str(fq), f'{a["preplace_setup_wns_ns"]:+.3f}', f'{b["preplace_setup_wns_ns"]:+.3f}',
                     f'{b["total_mw"]:.2f}', f'{b["energy_nj"]:.2f}'])
    add_table(doc, ["频率 MHz", "ref setup WNS ns", "varB setup WNS ns", "varB mW", "varB E nJ"], rows,
              widths=[2.0, 3.4, 3.4, 2.4, 2.4], size=8.6)
    caption(doc, "表 2  P4 power/summary.csv（preplace_setup_wns_ns）；energy 随频率变化 <0.06%。")
    para(doc, "Fmax 仅按相邻采样点夹出的零交越估算区间：120 MHz 通过、150 MHz 失败。线性插值：varB "
              f'{d["derived"]["varB"]["linear_interp_zero_slack_mhz"]:.2f} MHz，ref '
              f'{d["derived"]["ref"]["linear_interp_zero_slack_mhz"]:.2f} MHz。按 120 MHz 周期换算：varB '
              f'{d["derived"]["varB"]["period_based_estimate_mhz"]:.2f}，ref {d["derived"]["ref"]["period_based_estimate_mhz"]:.2f}。'
              "两种方法差约 0.6–1 MHz，因此只报“约 122–123 / 123–124 MHz”，并标明这是 pre-place、TT、同网表估算，不能作为 signoff 结果。")
    para(doc, "varA 在 power/summary.csv 中只有 100 MHz（wns=1.719），不能据此推算 Fmax；缺少 80/120/150 MHz 的 varA 数据，"
              "本报告不作补充估算。")

    doc.add_heading("3. post-route 与 hold/短路径", level=1)
    add_table(doc, ["对象", "SS setup WNS/TNS/违例", "FF hold WNS/TNS/违例"], [
        ["varB", "−0.875 ns / −183.698 / 582条", "−0.421 ns / −4044.4 / 11353条"],
        ["ref", "−0.699 ns", "−0.431 ns"],
    ], widths=[1.7, 6.1, 6.1], size=8.4)
    caption(doc, "表 3  P4 pnr/summary.csv；setup/hold 只各看一个 signoff view（ss setup / ff hold）。")
    para(doc, "限定条件：`mmmc.tcl:56` 是 `set_analysis_view -setup {view_ss} -hold {view_ff}`，并不是全三角表。"
              "缺 FF setup、SS hold、TT 的 setup/hold 余量；`metrics.csv` 的 `wns_ns` 只有综合后 setup，没有 hold 列。"
              "因此“各角 setup/hold”只能报已有的最差两个签核 view，不能声称全角覆盖。")
    para(doc, "post-route varB 的 DRC 115,649 个 NanoRoute marker、geometry report 达到 1000 条报告上限；connectivity PASS、qrc_incomplete_nets=0。"
              "在 #15 做 timing-driven route、postRoute 优化与正式 rule/tech LEF 前，100 MHz 的 SS setup 与 FF hold 都不能签核。"
              "这些结果只能说明当前 routed 流程尚未收敛，不能据此判断器件上限。")
    doc.add_heading("4. 复现与下一步", level=1)
    para(doc, "复现：python hw/flow/collect/fmax_sweep_audit.py → hw/results/fmax_sweep_audit.json。"
              "输入：p4-sm40-20261120/power/summary.csv、pnr/summary.csv；本报告只读已提交数据，没有启动新工具。")
    para(doc, "决定：不报告“已签核 Fmax=122.x MHz”。可写的结论是：100 MHz 综合通过；固定网表 pre-place TT 零交越约 122–123 MHz；"
              "100 MHz post-route SS setup / FF hold 均失败，故无签核 Fmax。下一步属于 Issue #15：postRoute 优化、hold 修复、DRC 收敛后重扫。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("chart", p13)


if __name__ == "__main__":
    build()
