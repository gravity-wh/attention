#!/usr/bin/env python3
"""Build the Issue #2 Word report from hw/results/issue02_storage/storage_audit.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_issue03_report import (BLUE, GREY, NAVY, ORANGE, add_table, bullet,
                                  caption, para, rule, set_font)

ROOT = Path(__file__).resolve().parents[3]
JSON = ROOT / "hw" / "results" / "issue02_storage" / "storage_audit.json"
OUT = ROOT / "deliverables" / "Issue02_存储体系可行性_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def footer_page_field(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("Issue #2 · 存储体系可行性  ·  "), size=8, color=GREY)
    r = p.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    r._r.append(fld1); r._r.append(instr); r._r.append(fld2)


def area_chart(d):
    W, H = 1600, 800
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19); fb = ImageFont.truetype(FONT_BOLD, 24)
    dr.text((65, 34), "仅触发器/锁存器单元面积下限（不含 mux、时钟树与读写逻辑）", font=ft, fill="#1F3864")
    dr.text((65, 84), "按 P4 寄存器数 × SMIC40 TT Liberty 单单元面积；latch 低面积不等于可直接替换", font=fs, fill="#666666")
    inv = d["inventory"]; area = d["area_assumptions"]
    variants = ["ref", "varA", "varB"]
    left, right, top, bottom = 150, 1500, 155, 590
    maxv = 140000.0
    for t in range(0, 141, 20):
        yy = bottom - (bottom - top) * (t * 1000) / maxv
        dr.line((left, yy, right, yy), fill="#DDDDDD", width=2)
        dr.text((60, yy - 12), f"{t}k", font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555", width=3); dr.line((left, bottom, right, bottom), fill="#555", width=3)
    cols = [("#2F5597", "DFF 下限", "dff_area_lower_bound_um2"), ("#C55A11", "latch 下限", "latch_area_lower_bound_um2"),
            ("#8FAADC", "扫描 DFF 下限", "sdff_area_lower_bound_um2")]
    for vi, v in enumerate(variants):
        for ci, (col, label, key) in enumerate(cols):
            val = inv[v][key]
            x0 = left + 90 + vi * 440 + ci * 110
            y0 = bottom - (bottom - top) * val / maxv
            dr.rectangle([x0, y0, x0 + 88, bottom], fill=col)
            dr.text((x0 - 2, y0 - 36), f"{val/1000:.1f}k", font=fs, fill="#1F3864")
        dr.text((left + 120 + vi * 440, bottom + 15), v, font=fb, fill="#222222")
    for i, (col, label, key) in enumerate(cols):
        x = left + i * 410
        dr.rectangle([x, H - 100, x + 30, H - 75], fill=col)
        dr.text((x + 42, H - 100), label, font=fa, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue02_storage_area.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = area_chart(d)
    doc = Document(); doc.core_properties.title = "Issue #2 存储体系可行性"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #2"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("存储体系可行性"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("DFF、latch 与 1R1W SRAM 的取舍；1R1W wrapper 已仿真"), 19, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#2   ·   P0   ·   area:digital-ic",
                 "基线：main f05fdaf（Q 流式装载）/ SMIC40 TT Liberty / P4 归档",
                 "日期：2026-12-20", "状态：可行性结论与 wrapper 仿真完成；wrapper 未接入 top"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "三个方案继续使用 DFF 阵列。latch 单元虽然更小，但 SMIC40 LAT 库 54 个单元里 0 个带 SE/SI 扫描引脚，当前又是单相边沿设计，不采用 latch。",
        "PDK 没有多 bit 1R1W SRAM 编译宏；只有 3 个单 bit latch 型 RF1R1WS 单元，dont_use=true、dont_touch=true。qm/km/vm 计算时每拍读 4 个 lane，单读口 1R1W 需要 4 bank，不能直接替换。",
        "面积下限：ref/varA/varB 的 DFF 单元下限分别 103197.9/87028.6/38300.9 µm²，占 P4 面积 64.25%/61.82%/56.36%；latch 下限 60704.7/51193.3/22529.9 µm²，但不满足扫描/DFT 条件。",
        "已实现 1R1W wrapper：1 拍同步读、写使能、同拍同址读写返回旧值、逐字 valid 复位清零。VCS 测试通过，覆盖未写先读、部分装载、读写同拍、连续访问和复位。wrapper 尚未接入 top；当前 RTL 仍无硬件 valid 位。main f05fdaf 的 testbench 在 start 前完整预装 K/V，varB 的 Q 只预装第 0 行，其余 Q 行在计算期间流式写入；ref/varA 仍预装全部 16 行 Q。",
        "main f05fdaf 只改 testbench、config、Makefile 和 build.sh 的装载调度，RTL 未改，P4 综合面积与功耗数据继续适用。当前 varB 端到端为 1951 拍 = 预装 528 + 计算 1423；旧 main 98d6393 的 2191 拍 = 装载 768 + 计算 1423，仅作历史对照。",
    ]: bullet(doc, t)

    doc.add_heading("1. 存储清单", level=1)
    add_table(doc, ["方案", "qm/km/vm", "sm", "pu", "nzrow", "erow", "合计 bit", "P4 regs", "P4 面积 (µm²)"], [
        [v, str(x["qm_km_vm"]), str(x.get("sm", "—")), str(x.get("pu", "—")), str(x.get("nzrow", x.get("nzrow_r", "—"))),
         str(x["erow"]), str(x["total_bits"]), str(x["p4_regs"]), f'{x["p4_area_um2"]:.1f}']
        for v, x in d["inventory"].items()
    ], widths=[1.0, 1.7, 1.2, 1.2, 1.2, 1.0, 1.4, 1.4, 2.2], size=7.7)
    caption(doc, "表 1  以 bit 计的逻辑数组清单；ref 的 sm/pu 为 256 深，varB 只有行缓冲 s_row/pu_row，因此小很多。")
    para(doc, "varB：qm/km/vm=3×256×10=7680；s_row=16×32=512；pu_row=16×17=272；nzrow_r=16；erow=2×16×17=544；合计 9024 bit。"
              "ref：qm/km/vm=3×256×16=12288；sm=256×32=8192；pu=256×17=4352；erow=16×17=272；合计 25104 bit。"
              "varA：qm/km/vm=7680；sm=8192；pu=4352；nzrow=16×16=256；erow=544；合计 21024 bit。")
    bc = d["varB_block_contract"]
    add_table(doc, ["varB 块", "写", "读", "生命周期", "复位"], [
        [k, v["write"], v["read"], v["lifetime"], v["reset"]] for k, v in bc.items()
    ], widths=[1.6, 3.4, 3.3, 2.8, 3.0], size=7.3)
    caption(doc, "表 1A  varB 每块的访问、生命周期和复位；qm/km/vm 的 K/V 与 Q 第 0 行在 start 前预装，其余 Q 行在计算期间流式写入。异步复位只清状态机/流水控制，不清这些数组。")
    para(doc, "P4 综合面积与功耗来自未改动的 RTL，main f05fdaf 的 Q 流式装载只改 testbench/config/Makefile/build.sh，因此这些数值继续适用；端到端周期按当前口径单列。"
              "528 = K 256 + V 256 + Q 第 0 行 16，剩余 15 行 Q 与计算重叠，不计入端到端拍数。")

    doc.add_heading("2. 单元面积与面积下限", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  按 P4 寄存器数计算的单元面积下限；不含数组 mux、时钟树、读写外围逻辑。")
    add_table(doc, ["SMIC40 TT 单元", "面积 (µm²)", "说明"], [
        ["DFFQ_X1M_A9TR40", "4.0698", "普通边沿 DFF"],
        ["LATNQ_X1M_A9TR40", "2.394", "latch；54 个 LAT 单元中 0 个带 SE/SI"],
        ["SDFFQ_X1M_A9TR40", "5.2668", "扫描 DFF"],
        ["RF1R1WS_X1M_A9TR40", "3.1122", "单 bit 1R1W RF，latch，dont_use/dont_touch"],
        ["RF1R1WS_X1P4M/X2M", "3.8304", "单 bit 1R1W RF，latch，dont_use/dont_touch"],
    ], widths=[4.8, 2.4, 7.7], size=8.2)
    caption(doc, "表 2  从 68 MB 的 SMIC40 TT Liberty 解析出的单元面积；RF 单元不是多 bit SRAM 宏。")
    rows = []
    for v, x in d["inventory"].items():
        rows.append([v, f'{x["dff_area_lower_bound_um2"]:.1f}', f'{x["dff_share_of_p4_area_pct"]:.2f}%',
                     f'{x["latch_area_lower_bound_um2"]:.1f}', f'{x["sdff_area_lower_bound_um2"]:.1f}'])
    add_table(doc, ["方案", "DFF 下限 µm²", "占 P4 面积", "latch 下限 µm²", "扫描 DFF 下限 µm²"], rows,
              widths=[1.4, 3.0, 2.2, 3.2, 3.4], size=8.4)
    caption(doc, "表 3  寄存器阵列是面积主项；latch 的单元面积低约 41%，但无扫描引脚、需要单相 latch 方案。")
    para(doc, "P4 varB 综合功耗报告里 register 总功耗 5.7677 mW（68.7%）；没有按块功耗，不能把 bit 比例当每块实测值。")
    para(doc, "没有 SRAM 编译器/宏数据时使用参数化模型，不把 DFF 或 RF 单元面积当宏面积："
              "A_est = B * (A_periph(W, bits/B) + a_bit * (bits/B))；"
              "B 为 bank 数，a_bit 为位单元面积，A_periph 为字/行外围面积。"
              "时序假设为 1 拍同步读、posedge 写、同拍同址 read-old；qm/km/vm 的 4-lane 读要求 B>=4 或更宽/多读口宏。"
              "功耗模型 E_task = N_read*E_read + N_write*E_write + P_leak*T。"
              "a_bit、A_periph、E_read、E_write、P_leak 都没有 PDK 宏数据，本报告不填造数值；只有模型和假设。")

    doc.add_heading("3. 每块选型与假设", level=1)
    add_table(doc, ["块", "bit", "选择", "DFF 下限 µm²", "时序/功耗假设"], [
        ["qm/km/vm", "7680", "DFF", f'{d["blocks"]["qm/km/vm"]["dff_lower_um2"]:.1f}', "预装与 Q 流式写入均 1 字/拍；计算 4 lane 读/拍；DFF 读不增拍；换 1R1W 宏需 4 bank、1 拍读延迟；无按块功耗"],
        ["s_row", "512", "DFF", f'{d["blocks"]["s_row"]["dff_lower_um2"]:.1f}', "行内读写；小于宏经济尺寸；无单独功耗数据"],
        ["pu_row", "272", "DFF", f'{d["blocks"]["pu_row"]["dff_lower_um2"]:.1f}', "行内归一化输出；规模小于宏的最小经济尺寸，无单独功耗数据"],
        ["nzrow_r", "16", "DFF", f'{d["blocks"]["nzrow_r"]["dff_lower_um2"]:.1f}', "非零标志掩码；随写路径置位/清零"],
        ["erow", "544", "DFF", f'{d["blocks"]["erow"]["dff_lower_um2"]:.1f}', "双 bank A 写/C 读，272 bit/bank；DFF 可同拍读写，无宏读延迟"],
    ], widths=[1.8, 1.0, 1.0, 2.1, 9.4], size=7.6)
    caption(doc, "表 4  varB 的每块选型；ref/varA 的 sm（8192 bit）、pu（4352 bit）、nzrow（256 bit）同样保持 DFF。")
    para(doc, "ref 的 sm/pu、varA 的 sm/pu/nzrow 也保持 DFF：它们是行间共享数组或行掩码，当前没有 1R1W 宏且多 lane 读不能直接映射；"
              "没有按块实测时序/功耗，沿用 DFF 读路径与 P4 总功耗假设，不作定量分配。")

    doc.add_heading("4. 未初始化读防护与 1R1W wrapper", level=1)
    for t in [
        "现有 v12 RTL：qm/km/vm 无复位、无硬件 valid 位；直接对未装载地址 start 时硬件不会拦截。main f05fdaf 的 testbench 在 start 前预装 K/V 与 varB 的 Q 第 0 行，其余 Q 行在计算期间流式写入；ref/varA 仍预装全部 16 行 Q。",
        "wrapper：每个字维护 valid 位，复位清零 valid；未写地址读时 rd_valid=0。阵列数据不复位，只清 valid 和读输出。",
        "wrapper 契约：同步写；同步读 1 拍；同拍同址读写返回旧值（read-old），下一拍再读得到新值。",
    ]: bullet(doc, t)
    add_table(doc, ["VCS 测例", "结果"], [
        ["未写地址先读", "rd_valid=0"],
        ["部分装载：写 0..3，读 0..3/4", "0..3 数据一致且 valid=1；地址 4 valid=0"],
        ["同拍同址读写", "返回旧值 100，下一拍读得新值 682"],
        ["连续 16 拍读", "16 个 beat 全部匹配"],
        ["复位后读 / 重写后读", "valid=0 / 重写后数据 77 valid=1"],
    ], widths=[6.2, 9.0], size=8.4)
    caption(doc, "表 5  tb_attn_mem_1r1w.sv 在 2026-12-20 的 VCS 复跑结果：[TB PASS] ... errors=0；compile_rc=0，sim_rc=0。")
    para(doc, "wrapper 还没有接入 top。接入会影响 qm/km/vm 的 4-lane 读接口、1 拍读延迟和 valid 位面积/时序；本轮只交付可行性抽象与仿真，不改数据通路。")
    para(doc, "同一轮用当前 main f05fdaf 的 testbench 复跑 varB（Q_PRELOAD_ROWS=1、qb10qf7、100 MHz、每类 N=1）：random/zero/extreme/cancel/reset/cont 六类均为 status=PASS；各类 ld=528，除 cancel 的 lat_max=1375 外其余五类 lat_max=1423，最坏端到端为 528+1423=1951 拍。"
              "日志在 hw/results/issue02_storage/qstream_20261220/。该回归验证 Q 流式装载下现有 RTL 的行为，不代表 wrapper 已接入 top。")

    doc.add_heading("5. 验收与复现", level=1)
    add_table(doc, ["Issue #2 验收项", "状态"], [
        ["每块存储都有选型结论和面积、时序、功耗假设", "已给出 DFF 结论、面积下限和时序/功耗假设；功耗只有 P4 总寄存器数据，无按块实测"],
        ["定义未初始化读防护：valid 位、复位清零或启动装载协议", "现有 v12 RTL 无硬件 valid；当前 testbench 用启动装载加 Q 流式补装；wrapper 用逐字 valid 位并在复位清零"],
        ["抽象存储 wrapper，仿真覆盖部分装载、复位、读写同拍、连续访问", "完成：1R1W wrapper 与 VCS 测例通过；未接入 top"],
        ["结论写入 docs，原始数据留在 hw/results，可追溯版本和条件", "完成：工程笔记、JSON、VCS 日志（含 2026-12-20 复跑）、P4/Liberty 来源已记录"],
    ], widths=[7.2, 8.0], size=8.0)
    caption(doc, "表 6  Issue #2 的可行性验收项；wrapper 未接入 top 是后续实现，不属于本轮抽象验证。")
    para(doc, "python hw/flow/collect/storage_audit.py → hw/results/issue02_storage/storage_audit.json。"
              "VCS 单测（在 hw 目录）：vcs -full64 -sverilog -timescale=1ns/1ps rtl/common/attn_mem_1r1w.sv tb/unit/tb_attn_mem_1r1w.sv -Mdir=csrc_mem02 -o simv_mem02 -l vcs_compile.log；./simv_mem02 -l vcs_sim.log。"
              "当前 main 的 varB Q 流式回归：vcs -full64 -sverilog -timescale=1ns/1ps -pvalue+tb_attn.Q_PRELOAD_ROWS=1 -pvalue+tb_attn.CLK_MHZ=100 +define+DUT=top_varB '+define+DUT_NAME=\"top_varB\"' +define+ATTN_QB=10 +define+ATTN_QF=7 +define+ATTN_LUT=4 -f rtl/varB/filelist.f tb/common/attn_tb_pkg.sv tb/sys/tb_attn.sv -Mdir=csrc_02_varB -o simv_02_varB -l varB_build.log；./simv_02_varB +VECDIR=tb/vectors/s20260101 +CFG=qb10qf7 +CAT=random +N=1 +VERBOSE=0 -l varB_random.log。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
