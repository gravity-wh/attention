#!/usr/bin/env python3
"""Build the Issue #7 Word report from hw/results/issue07_gate_sdf/gate_sdf_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue07_gate_sdf" / "gate_sdf_audit.json"
OUT = ROOT / "deliverables" / "Issue07_门级SDF与时序X传播前置审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board():
    W, H = 1600, 880
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 25); fa = ImageFont.truetype(FONT, 21); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 36), "Issue #7：门级 SDF 仿真输入盘点", font=ft, fill="#1F3864")
    dr.text((70, 90), "只有 post-route 文本报告；没有网表、SDF、SPEF 或反标脚本", font=fa, fill="#666666")
    cards = [
        (".sdf", "0", "所有角都缺"),
        (".spef", "0", "寄生参数未入库"),
        ("门级 .v / .vg", "0 / 0", "netlist.v / pnr_netlist.v 也缺"),
        ("SDF 反标流程", "0", "hw/flow 中无 sdf_annotate"),
        ("P4 报告", "23 个文件", "只是文本，不是仿真输入"),
    ]
    for i, (title, val, sub) in enumerate(cards):
        x = 65 + i * 300
        col = "#2F5597" if i == 4 else "#C55A11"
        bg = "#F4F7FB" if i == 4 else "#FFF5F2"
        dr.rounded_rectangle([x, 200, x + 270, 450], radius=18, fill=bg, outline=col, width=4)
        dr.text((x + 18, 230), title, font=fs, fill="#333333")
        dr.text((x + 18, 298), val, font=ft if len(val) < 6 else fb, fill=col)
        dr.text((x + 18, 390), sub, font=ImageFont.truetype(FONT, 17), fill="#777777")
    dr.rounded_rectangle([65, 520, 1535, 790], radius=20, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((105, 550), "结论：BLOCKED / 无法运行门级 SDF 仿真", font=fb, fill="#1F3864")
    lines = [
        "P4 的 23 个报告包含 ref/varB 的 post-route setup/hold、DRC、面积和功耗文本，但没有网表/SDF/SPEF/DEF/GDS。",
        "没有门级模型，就无法与 RTL 输出逐位比较，也无法给出 X/unknown、上电或复位释放的门级结论。",
        "gate-vcd.sh 是 Yosys/Verilator 的零延迟功能模型，用于功耗活动率，不是 SDF 时序仿真；映射网表也未入库。",
        "启动条件：锁定 RTL 的网表 + SDF（至少 TT/SS/FF 或明确角范围）+ 单元模型 + 反标脚本 + 向量/判据。",
    ]
    for i, line in enumerate(lines):
        dr.text((105, 615 + i * 38), line, font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue07_gate_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board()
    doc = Document(); doc.core_properties.title = "Issue #7 门级SDF与时序X传播前置审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #7 · 门级 SDF 与时序/X 传播前置审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(70); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #7"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("门级 SDF 与时序/X 传播前置审计"), 32, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("条件阻塞：没有网表、SDF、SPEF 或反标流程"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#7   ·   P1   ·   area:digital-ic",
                 "基线：main 062edd4（2026-12-22 复核；初始盘点于 98d6393）",
                 "日期：2026-12-18；2026-12-22 按 rebase 后 main 复核", "状态：BLOCKED / 未运行门级仿真或 STA"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "hw/ 下没有 .sdf、.spef、.v、.vg、.def 或 .gds 文件，也没有 netlist.v 或 pnr_netlist.v；hw/flow 中没有 sdf_annotate/$sdf_annotate 流程。",
        "P4 归档只有 23 个 post-route 文本报告（ref/varB 的 setup/hold、DRC、面积、功耗等），不是门级仿真输入。没有模型就无法验证门级与 RTL 逐位一致、X/unknown 传播、上电或复位释放时序。",
        "综合 STA 的 WNS/TNS 不能替代门级 SDF 仿真。Issue #7 保持 OPEN，等待网表和 SDF。",
    ]: bullet(doc, t)

    doc.add_heading("1. 盘点结果", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  门级仿真输入盘点：网表、SDF、SPEF、反标脚本全部缺失，只有文本报告。")
    add_table(doc, ["对象", "hw/ 中数量"], [
        [".sdf", "0"], [".spef", "0"],
        ["门级 .v / .vg", "0 / 0"],
        [".def / .gds", "0 / 0"],
        ["netlist.v / pnr_netlist.v", "0 / 0"],
        ["hw/flow 中 SDF 反标引用（脚本自身除外）", "0"],
        ["P4 post-route 文本报告", "23 个文件"],
    ], widths=[11.5, 4.2], size=8.6)
    caption(doc, "表 1  gate_sdf_audit.py 的只读盘点结果。")
    para(doc, "P4 的 23 个文件包括 pnr/ref 与 pnr/varB 的 postroute-setup.summary、postroute-hold.summary、routing-drc.rpt 等。"
        "这些报告说明 P4 执行过 PnR，但仓库里没有网表、SDF、SPEF 或 DEF。")
    para(doc, "hw/results/p4-sm40-20261120/reproduce/gate-vcd.sh 用 Yosys 从 Liberty 生成零延迟单元模型，"
              "再用 Verilator 对映射网表运行仿真产生 VCD，用于活动率功耗；该流程不是 SDF 时序仿真，仓库里也没有它所需的映射网表。")

    doc.add_heading("2. Issue #7 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["门级仿真命令、网表版本和 SDF 版本可复现", "阻塞：没有网表或 SDF"],
        ["代表性向量通过，且与 RTL 逐位一致", "未开始：没有门级仿真实体"],
        ["X/unknown 传播场景有明确结论", "未做：没有门级模型和反标时序"],
        ["记录仿真时间预算和判定标准", "未定义：先确认工具/模型可跑，再定预算"],
    ], widths=[8.2, 7.6], size=8.4)
    caption(doc, "表 2  Issue #7 的验收项均未满足；本次只记录输入缺口和启动条件。")

    doc.add_heading("3. 启动条件", level=1)
    for t in [
        "提交锁定 RTL 对应的门级网表（综合或 post-route）和 SDF；角覆盖至少 TT/SS/FF，或明确说明只有部分角。",
        "提交单元 Verilog 行为模型和 SDF 反标脚本（例如 VCS 的 $sdf_annotate / +sdfverbose），并在日志中记录网表、SDF、库版本或 SHA256。",
        "确认代表性向量和 RTL 黄金输出；定义逐位一致和 X/unknown 判据，不能把仿真完成本身作为通过。",
        "明确仿真时间预算和超时处理。",
        "准备上电、复位中断、连续任务和部分装载场景，检查 X 不写回输出、不污染后续状态。",
    ]: bullet(doc, t)
    doc.add_heading("4. 复现", level=1)
    para(doc, "python hw/flow/collect/gate_sdf_audit.py → hw/results/issue07_gate_sdf/gate_sdf_audit.json。"
              "脚本只读文件系统与流程脚本文本，不运行 VCS、Genus 或 Innovus。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
