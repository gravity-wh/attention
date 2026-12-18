#!/usr/bin/env python3
"""Build the Issue #17 Word report from hw/results/issue17_mbist_ecc/ecc_mbist_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue17_mbist_ecc" / "ecc_mbist_audit.json"
OUT = ROOT / "deliverables" / "Issue17_ECC与MBIST前置条件审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def flow_chart():
    W, H = 1600, 880
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 27); fa = ImageFont.truetype(FONT, 23); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 38), "Issue #17：ECC/parity 与 MBIST 的前置条件链", font=ft, fill="#1F3864")
    dr.text((70, 92), "没有具体存储宏，就没有 ECC 校验子、BIST collar 和故障注入对象", font=fa, fill="#666666")
    boxes = [
        (70, "#2 存储体系选型", "尚未完成：DFF 阵列仍是现状", "#C55A11"),
        (610, "#2 选定具体宏", "位宽 / 深度 / 读延迟 / 测试端口", "#9E9E9E"),
        (1150, "#17 ECC + MBIST", "本次不立项，等待前置条件", "#2F5597"),
    ]
    for x, title, desc, col in boxes:
        dr.rounded_rectangle([x, 230, x + 380, 470], radius=22, fill="#F4F7FB", outline=col, width=5)
        dr.text((x + 28, 265), title, font=fb, fill=col)
        for j, part in enumerate(desc.split(" / ")):
            dr.text((x + 28, 340 + j * 36), part, font=fa, fill="#333333")
    for x in (450, 990):
        dr.line([(x + 15, 350), (x + 135, 350)], fill="#1F3864", width=7)
        dr.polygon([(x + 135, 325), (x + 170, 350), (x + 135, 375)], fill="#1F3864")
    dr.rounded_rectangle([70, 540, 1530, 795], radius=20, fill="#FFF7F0", outline="#E2B58C", width=3)
    dr.text((105, 570), "查到的事实", font=fb, fill="#C55A11")
    lines = [
        "RTL：没有任何 SRAM 宏实例、ECC/parity 逻辑或 MBIST collar；varB 共 9411 个 DFF 寄存器。",
        "PDK：SMIC40 标准单元库有 3 个单 bit 1R1W 寄存器文件单元 RF1R1WS_*，latch 型，均 dont_use/dont_touch。",
        "它们只有 RBL/RWL/WBL/WWL 四个逐 bit 端口，不是多 bit SRAM 编译宏，没有 ECC 或 BIST 接口。",
        "结论：保留 Issue #17 OPEN；等 #2 选定宏并给出模型后，再定义 parity/ECC、March 测试与错误注入。",
    ]
    for i, line in enumerate(lines):
        dr.text((105, 625 + i * 38), line, font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue17_prerequisite_flow.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = flow_chart()
    doc = Document(); doc.core_properties.title = "Issue #17 ECC与MBIST前置条件审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(70); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #17"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("ECC/parity 与 MBIST 前置条件审计"), 32, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("条件阻塞，暂不立项；缺少可验证的 SRAM 模型"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#17   ·   P2   ·   area:digital-ic",
                 "基线：main 98d6393 / SMIC40 TT Liberty",
                 "日期：2026-12-18", "状态：BLOCKED / 暂不立项（#2 未选定存储宏）"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "当前 RTL 没有任何 SRAM 宏实例、ECC/parity 逻辑或 MBIST collar。varB 共 9411 个寄存器，qm/km/vm 占 7680 bit，全部是综合出来的 DFF 阵列；没有编译宏或 BIST collar 可以作为测试对象。",
        "SMIC40 标准单元库里查到 3 个单 bit 1R1W 寄存器文件单元 RF1R1WS_*：X1M 面积 3.1122 µm²，X1P4M/X2M 面积 3.8304 µm²；均为 latch 型、dont_use=true、dont_touch=true，只有 RBL/RWL/WBL/WWL 端口，不是多 bit SRAM 宏，也没有 ECC/BIST 接口。",
        "因此本轮不生成 March 测试、BIST collar 或错误注入。Issue #17 保持 OPEN；等 #2 选定具体宏/位宽/深度/读写端口并提供模型后，再设计 parity/ECC、测试访问路径和故障注入。",
    ]: bullet(doc, t)

    doc.add_heading("1. 核查结果", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  前置条件链：存储选型未完成，ECC/MBIST 尚无可实施的具体对象。")
    cells = d["smic40_rf1r1ws"]["cells"]
    add_table(doc, ["Liberty 单元", "面积 (µm²)", "端口", "类型/属性"], [
        [c["name"], f'{c["area_um2"]:.4f}', "/".join(c["pins"]),
         ("latch，enable=WWL；" if c["latch_based"] else "") + ("dont_use / dont_touch" if c["dont_use"] and c["dont_touch"] else "")]
        for c in cells
    ], widths=[5.0, 2.3, 4.5, 4.2], size=8.2)
    caption(doc, "表 1  SMIC40 TT Liberty 中的 RF1R1WS 单元；单 bit 1R1W 寄存器文件单元，不是多 bit 编译宏。")
    sw = d["storage_without_macro"]
    add_table(doc, ["现状项", "数据"], [
        ["varB 寄存器总数", "9411（P4 综合）"],
        ["qm/km/vm", "7680 bit（3×256×10）"],
        ["s_row / pu_row / erow", "512 / 272 / 544 bit"],
        ["P4 varB 面积", "67,960.6 µm²"],
        ["RTL 中 SRAM/MBIST/ECC/parity 命中", "0 条"],
    ], widths=[6.0, 9.8], size=8.6)
    caption(doc, "表 2  当前存储实现全部是 DFF 阵列，没有可测试的 SRAM 宏。")
    para(doc, "Liberty 文件 68,834,930 B，SHA256 07cc4778…3b2b2f（完整值保存在 JSON）。解析脚本只提取 RF1R1WS_* 字段，不把 68 MB 库提交进仓库。")
    para(doc, "PDK 里同时存在 RF1R1WS 的 OA/FRAM 视图；即使自建阵列，也要明确是否取消 dont_use、如何映射/仿真，并给出读写外围与阵列面积。当前 P4 综合结果没有实例化这些单元，已有面积/时序不能用于推断 RF 阵列。")

    doc.add_heading("2. 如果 #2 将来选定 1R1W 阵列：ECC 条件尺寸", level=1)
    add_table(doc, ["方案", "数据字宽", "校验位（SECDED）", "总字宽", "存储开销"], [
        ["标准 Hamming SECDED，逐字保护", "10 bit", "5", "15 bit", "+50%"],
        ["标准 Hamming SECDED，逐字保护", "16 bit", "6", "22 bit", "+37.5%"],
    ], widths=[5.5, 2.2, 3.2, 2.3, 2.3], size=8.6)
    caption(doc, "表 3  条件核算，不是已实现设计。10-bit 对应 varA/varB 的 QB=10；16-bit 对应 ref 的 QB=16。")
    para(doc, "若只按 10-bit 字保护 q/k/v 共 768 个字，需要额外 768×5 = 3840 个存储 bit。"
              "代价还包括读路径的校验子 XOR 与纠错 mux、写路径的编码逻辑；阵列深、读路径在 QK/PV 之前，ECC 逻辑可能进入关键路径。"
              "软错误率、双 bit 错误是否只检测不纠正、保护哪些阵列，目前没有基线数据，不能给面积/时序收益结论。")

    doc.add_heading("3. 不实现 MBIST 与错误注入的原因", level=1)
    for t in [
        "没有宏的测试接口、没有 BIST 控制器，也没有可注入故障的 SRAM 模型；缺少这些对象时，MBIST 只能验证虚构模型。",
        "March 测试需要明确的时钟、复位和测试访问路径；当前 RTL 没有这些端口或 collar。",
        "验收要求的可纠正/不可纠正错误注入、面积/时序/测试时间数据都没有对象和数据来源，无法形成可审计数据。",
    ]: bullet(doc, t)
    doc.add_heading("4. 继续推进的启动条件", level=1)
    for t in [
        "#2 选定至少一个具体宏或自建阵列，给出位宽、深度、宏数量、读延迟和端口；自建阵列要有完整读写外围。",
        "有宏的 Liberty/LEF/GDS 或可仿真 Verilog；若自建 RF 阵列，要提供阵列与外围模型。",
        "明确 ECC/parity 是逐字、逐行还是只检测，以及错误上报/中断路径。",
        "定义 March 算法、BIST collar 的时钟/复位/测试模式，并准备故障注入模型。",
        "工具环境允许综合、时序与故障仿真；当前重建 VM 只有 VCS/Verdi/SCL，没有 Genus/Innovus。",
    ]: bullet(doc, t)
    doc.add_heading("5. 验收项状态与复现", level=1)
    add_table(doc, ["Issue #17 验收项", "状态"], [
        ["ECC/parity 能力与不覆盖故障类型写清楚", "未开始：无对象，待 #2"],
        ["BIST 模式、测试访问路径和复位行为明确", "未开始：无 BIST collar"],
        ["错误注入覆盖可纠正与不可纠正场景", "未做：无故障模型"],
        ["面积、时序、测试时间代价有数据", "未做：无宏模型/综合环境"],
    ], widths=[8.5, 7.3], size=8.6)
    caption(doc, "表 4  Issue #17 仍未满足任何验收项；本次交付只是前置条件审计与阻塞记录，不关闭 issue。")
    para(doc, "python hw/flow/collect/ecc_mbist_audit.py → hw/results/issue17_mbist_ecc/ecc_mbist_audit.json。"
              "脚本只读 Liberty 和 hw/rtl，不生成 RTL 或宏。工程笔记：docs/engineering/22-ECC与MBIST前置条件审计.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
