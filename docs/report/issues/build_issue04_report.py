#!/usr/bin/env python3
"""Build the Issue #4 Word report from hw/results/sdc_audit.json."""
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
JSON = ROOT / "hw" / "results" / "sdc_audit.json"
OUT = ROOT / "deliverables" / "Issue04_SDC完整性与STA覆盖审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board():
    W, H = 1600, 860
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 25); fa = ImageFont.truetype(FONT, 21); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 36), "Issue #4：SDC 完整性与 STA 覆盖审计", font=ft, fill="#1F3864")
    dr.text((70, 90), "静态审计结论：WNS=0 不能证明约束完整或端点覆盖完整", font=fa, fill="#666666")
    cards = [
        ("check_timing", "0", "没有输出", "#C55A11"),
        ("report_analysis_coverage", "0", "没有输出", "#C55A11"),
        ("report_timing", "1 / 10", "只报最差路径", "#2F5597"),
        ("reset false_path", "1", "屏蔽 recovery/removal", "#C55A11"),
        ("max_transition/cap/fanout", "0 / 0 / 0", "生成 SDC 无这些约束", "#C55A11"),
        ("hold / recovery 列", "0", "metrics.csv 无这些列", "#C55A11"),
    ]
    for i, (title, val, sub, col) in enumerate(cards):
        r, c = divmod(i, 3)
        x = 65 + c * 500; y = 170 + r * 265
        dr.rounded_rectangle([x, y, x + 460, y + 230], radius=18, fill="#FFF5F2" if col == "#C55A11" else "#F4F7FB", outline=col, width=4)
        dr.text((x + 22, y + 24), title, font=fs, fill="#333333")
        dr.text((x + 22, y + 82), val, font=ft if len(val) < 8 else fb, fill=col)
        dr.text((x + 22, y + 170), sub, font=ImageFont.truetype(FONT, 18), fill="#777777")
    dr.rounded_rectangle([65, 735, 1535, 835], radius=16, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((95, 758), "结论：BLOCKED。当前 VM 无 Genus，不能重跑 check_timing/coverage；先修 SDC 和复位路径，再签核。",
            font=fb, fill="#1F3864")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue04_sdc_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board()
    doc = Document(); doc.core_properties.title = "Issue #4 SDC完整性与STA覆盖审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #4 · SDC 完整性与 STA 覆盖审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #4"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("SDC 完整性与 STA 覆盖审计"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("静态审计：WNS=0 不能证明覆盖完整；缺少 check_timing 与 coverage"), 19, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#4   ·   P1   ·   area:digital-ic",
                 "基线：main 062edd4（复核；P4 SMIC40 varB 数据采集基线 98d6393）",
                 "日期：2026-12-18；2026-12-22 按 rebase 后 main 复核", "状态：BLOCKED / 未重跑 STA，不关闭 issue"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "当前 WNS=0 不能当 SDC 完整或 STA 覆盖完整的证据。已提交文件没有 check_timing 输出，也没有 report_analysis_coverage 输出；report_timing 只报最差 1 条和 10 条路径，不能枚举未约束端点或给出全端点 setup/hold 覆盖表。",
        "已提交 P4 的 varB SDC 只有 1 条 create_clock、1 条未区分 -setup/-hold 的 clock uncertainty、1 条 input_delay、1 条 output_delay、1 条 false_path；没有 multicycle、max_transition、max_capacitance、max_fanout 约束。",
        "唯一例外 set_false_path -from [get_ports rst_n] 把所有从 rst_n 出发的路径排除；当前 main 的 8 个异步复位时序块（7 个 core/common 的 negedge rst_n + 1 个 AXI wrapper 的 negedge s_axi_aresetn）没有 reset synchronizer，recovery/removal 没有检查；P4 SDC 也未覆盖 wrapper 的 s_axi_aclk/s_axi_aresetn。",
        "metrics.csv 只有 wns_ns，没有 hold、recovery/removal 或 endpoint coverage。当前重建 VM 没有 Genus，不能重跑 check_timing/report_analysis_coverage 或签核；Issue #4 保持 OPEN。",
    ]: bullet(doc, t)

    doc.add_heading("1. 已读到的 SDC", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  静态审计发现的 SDC/报告缺口；红色卡片是缺失项。")
    counts = d["counts"]
    add_table(doc, ["SDC 命令", "条数"], [
        ["create_clock", str(counts["create_clock"])],
        ["set_clock_uncertainty（未区分 setup/hold）", str(counts["set_clock_uncertainty"])],
        ["set_input_delay", str(counts["set_input_delay"])],
        ["set_output_delay", str(counts["set_output_delay"])],
        ["set_false_path", str(counts["set_false_path"])],
        ["set_multicycle_path", str(counts["set_multicycle_path"])],
        ["set_max_transition", str(counts["set_max_transition"])],
        ["set_max_capacitance", str(counts["set_max_capacitance"])],
        ["set_max_fanout", str(counts["set_max_fanout"])],
    ], widths=[10.0, 3.0], size=8.4)
    caption(doc, "表 1  hw/results/p4-sm40-20261120/synthesis/varB/constraints.sdc 的命令计数。")
    para(doc, "SDC 中有 set_false_path -from [get_ports rst_n]；同时有 set_driving_cell、set_input_transition 和 set_load。"
              "没有 hold 或 recovery/removal 的独立约束/报告列。")

    doc.add_heading("2. 报告命令覆盖", level=1)
    rc = d["report_commands"]
    add_table(doc, ["报告/检查命令", "是否存在"], [
        ["report_timing -max_paths 1", "是" if rc["report_timing_max1"] else "否"],
        ["report_timing -max_paths 10", "是" if rc["report_timing_max10"] else "否"],
        ["report_analysis_coverage", "是" if rc["report_analysis_coverage"] else "否"],
        ["report_constraint -violators", "是" if rc["report_constraint_violators"] else "否"],
        ["check_timing", "是" if rc["check_timing"] else "否"],
        ["timeDesign -postRoute", "是" if rc["timeDesign_postRoute"] else "否"],
    ], widths=[8.0, 3.0], size=8.4)
    caption(doc, "表 2  hw/flow/synth/syn.tcl 的报告命令审计；没有覆盖表/未约束端点检查。")

    doc.add_heading("3. Issue #4 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["check_timing 无未约束端点", "未满足：syn.tcl 从未调用，check_timing=0"],
        ["setup/hold 覆盖全部端点并输出表", "未满足：只有 max 1/10 路径；无 report_analysis_coverage；metrics 无 hold 列"],
        ["每条 false/multicycle 有 justification + 仿真/结构证据", "未满足：唯一 false_path 只有“异步复位”注释，无结构/仿真证据；无 multicycle"],
        ["复位按同步器方案建模并检查 recovery/removal", "未满足：8 个异步复位时序块（7 个 rst_n + 1 个 s_axi_aresetn）无 synchronizer；false_path 屏蔽 rst_n 路径"],
        ["约束审计结论写入 docs，命令/报告可复现", "部分：工程笔记与 JSON 已记录；完整的 STA 复跑被 Genus 缺失阻塞"],
    ], widths=[6.7, 8.7], size=7.8)
    caption(doc, "表 3  当前 WNS=0 只说明已报告的最差路径满足 100 MHz，不说明 SDC 或覆盖完整。")

    doc.add_heading("4. 缺口与下一步", level=1)
    for t in [
        "在 syn.tcl 的 report 段增加 check_timing -verbose → check_timing.rpt、report_analysis_coverage → coverage.rpt；需要 Genus 实测，本轮不盲改。",
        "把单条 set_clock_uncertainty 分成 -setup / -hold 两条，并对 hold 列和 recovery/removal 建报告。",
        "复位例外 set_false_path -from rst_n 把所有从该端口出发的路径排除了；在没有 reset synchronizer 时 recovery/removal 未检查。当前 main 另有 AXI wrapper 的 s_axi_aclk/s_axi_aresetn 未纳入 P4 SDC；先采用 #5 的异步断言/同步释放方案，再按工具要求设置复位检查或例外。",
        "补 multicycle 例外台账（当前 0 条也要说明是有意为之）；增加 max_transition/max_capacitance/max_fanout 约束或在报告中说明由库/工具默认处理。",
        "恢复 Genus 后重跑 check_timing/report_analysis_coverage，保存 setup/hold 全端点覆盖表和 recovery/removal 结果；在此之前不签核、不关闭 #4。",
    ]: bullet(doc, t)

    doc.add_heading("5. 复现", level=1)
    para(doc, "python hw/flow/collect/sdc_audit.py → hw/results/sdc_audit.json。"
              "脚本只读生成的 SDC 与 syn.tcl，不启动 Genus/STA；本轮没有修改 RTL 或 SDC。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
