#!/usr/bin/env python3
"""Build the Issue #14 Word report from hw/results/stdcell_dft_audit.json."""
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
JSON = ROOT / "hw" / "results" / "stdcell_dft_audit.json"
OUT = ROOT / "deliverables" / "Issue14_顺序单元与DFT取舍_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def chart(d):
    s = d["selected"]
    vals = [("LATNQ\nlatch", s["LATNQ_X1M_A9TR40"]["area_um2"], "#C55A11"),
            ("DFFQ\nDFF", s["DFFQ_X1M_A9TR40"]["area_um2"], "#2F5597"),
            ("SDFFQ\nscan DFF", s["SDFFQ_X1M_A9TR40"]["area_um2"], "#8C7A4A")]
    W, H = 1500, 760
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 24); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 36), "SMIC40 TT：同驱动单元的 cell area（µm²）", font=ft, fill="#1F3864")
    left, right, bottom, top = 140, 1420, 610, 150
    maxv = 6.0
    for tick in [0, 1, 2, 3, 4, 5, 6]:
        yy = bottom - (bottom - top) * tick / maxv
        dr.line((left, yy, right, yy), fill="#D9D9D9", width=2)
        dr.text((65, yy - 14), str(tick), font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555555", width=3)
    dr.line((left, bottom, right, bottom), fill="#555555", width=3)
    for i, (lab, val, col) in enumerate(vals):
        x0 = left + 110 + i * 420
        y0 = bottom - (bottom - top) * val / maxv
        dr.rectangle([x0, y0, x0 + 220, bottom], fill=col)
        dr.text((x0 + 56, y0 - 46), f"{val:.4f}", font=fa, fill="#1F3864")
        for j, part in enumerate(lab.split("\n")):
            dr.text((x0 + 20, bottom + 20 + j * 30), part, font=fa, fill="#222222")
    dr.text((70, H - 40), "来源：sc9mc_logic0040ll...tt....lib；脚本 hw/flow/collect/stdcell_dft_audit.py", font=fs, fill="#777777")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue14_cell_area.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)
    return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    s = d["selected"]; dd = d["derived"]
    p14 = chart(d)
    doc = Document()
    doc.core_properties.title = "Issue #14 顺序单元与 DFT 取舍"
    doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8)
        sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #14 · 顺序单元与 DFT 取舍  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80)
    set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25)
    set_font(p.add_run("Issue #14"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8)
    set_font(p.add_run("顺序单元与 DFT 取舍"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
    set_font(p.add_run("latch 只解决哪类问题"), 20, False, BLUE)
    rule(doc)
    for line in [
        "仓库：github.com/gravity-wh/attention",
        "对应 Issue：#14   ·   P1   ·   area:digital-ic",
        "基线：main 98d6393 / varB SMIC40   ·   数据：hw/results/stdcell_dft_audit.json",
        "日期：2026-12-18",
        "结论：当前不采用 latch；保持边沿 DFF，只把 latch 作为有前提的备选",
    ]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5)
        set_font(pp.add_run(line), 11.3, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "SMIC40 TT 同驱动：LATNQ_X1M 2.394 µm² vs DFFQ_X1M 4.0698 µm²（−41.18%）；SDFFQ_X1M 5.2668 µm²（比 DFFQ_X1M +29.41%）。latch 裸面积确实小。",
        "但 54 个 LAT 单元里 0 个带 SE/SI 扫描引脚；当前设计是单相边沿触发（7 个 always_ff 同一个 clk），没有两相非交叠时钟/脉宽发生器。直接把 DFF 改 latch 会引入透明穿透、hold/race 和 DFT 不可测风险。",
        "当前综合 latch=0.000%、register=68.70%（varB power report）；没有 latch 存量可回收。SDFF 被当 load-enable mux 用，不等于 DFT 已签核。",
        "结论：不采用 latch，也不做 latch-based time borrowing。仅在两相时钟、逐路径借时预算、hold 签核、scan 替代与 at-speed 测试同时到位时才重开。",
    ]:
        bullet(doc, t)

    doc.add_heading("1. SMIC40 库的 cell 级数据", level=1)
    add_table(doc, ["Cell", "类型", "面积 µm²", "引脚", "备注"], [
        ["LATNQ_X1M_A9TR40", "latch", f'{s["LATNQ_X1M_A9TR40"]["area_um2"]:.3f}', "D, GN, Q", "enable=!GN；无 scan"],
        ["DFFQ_X1M_A9TR40", "DFF", f'{s["DFFQ_X1M_A9TR40"]["area_um2"]:.4f}', "CK, D, Q", "边沿触发；无复位"],
        ["SDFFQ_X1M_A9TR40", "scan DFF", f'{s["SDFFQ_X1M_A9TR40"]["area_um2"]:.4f}', "CK,D,Q,SE,SI…", "有 SE/SI；比 DFFQ_X1 +29.41%"],
        ["全部 LAT*", "54 个", "—", "D/G/Q/置位/复位", "带 SE/SI 的 0 个"],
    ], widths=[4.3, 1.8, 1.9, 3.5, 4.6], size=8.0)
    caption(doc, "表 1  SMIC40 TT Liberty 原始 area 与 pin 解析；完整值见 stdcell_dft_audit.json。")
    doc.add_picture(str(p14), width=Cm(15.4))
    caption(doc, "图 1  同驱动 cell 面积：latch 小 41.18%，scan DFF 贵 29.41%；这是裸单元，不含 latch 所需 scan mux。")
    para(doc, f"敏感性上限（不是可实现网表）：varB 有 {dd['varB_regs']} 个寄存器。若全部按 DFFQ_X1M，"
              f"面积 {dd['if_all_regs_dff_x1_area_um2']:.1f} µm²；全部按 LATNQ_X1M，{dd['if_all_regs_latnq_x1_area_um2']:.1f} µm²；"
              f"差 {dd['if_all_regs_area_gap_um2']:.1f} µm² = varB tt 总面积 73,296.9 的 {dd['if_all_regs_gap_pct_of_tt_area']:.2f}%。"
              "实际混合复位/扫描/多驱动 flop，且 latch 要加 scan mux，不能把这 21.52% 当作现实收益。")

    doc.add_heading("2. latch 只解决哪类问题", level=1)
    add_table(doc, ["候选用途", "能解决", "不能解决 / 代价"], [
        ["带使能存储阵列（qm/km/vm, erow）", "latch 天然不透明保持，省 load-enable mux；裸面积低", "单相边沿无法直接用；54 个 latch 无 scan 引脚，scan mux 抵消面积优势"],
        ["关键路径时间借用", "透明窗口可把数据晚到借到关闭沿前（两相）", "不增加平均吞吐；借的时间要在下一相还；改变 hold/最短路径分析，当前单时钟 SDC 无两相约束体系"],
        ["fix2fp16 路径（51~54%）", "只在前述两相/借时预算成立时可能有用", "当前是单相 100 MHz setup 路径；无 phase budget、无 hold 签核，不能宣称收益"],
    ], widths=[3.6, 5.6, 7.3], size=7.8)
    caption(doc, "表 2  latch 的价值来源；当前设计不满足它的使用前提。")
    para(doc, "latch 的用途限于带使能/透明保持的电路形态，以及有相位预算的跨相借时；它不是单相边沿设计的通用低面积方案。"
              "当前设计采用单一时钟和边沿触发，缺少 latch 取得面积收益所需的结构；直接替换会引入可测性和时序风险。")

    doc.add_heading("3. DFT 风险清单", level=1)
    for t in [
        "扫描替代：54 个 LAT 单元无 SE/SI；若用 latch 必须加 scan mux/scan cell，面积不再等于 2.394 µm²。SDFFQ_X1 已比 DFFQ_X1 贵 29.41%。",
        "无 scan chain/test mode/ATPG：RTL 无 scan_in/scan_en 端口，flow 无 scan stitch 产物；当前 SDFF 被综合器当 load-enable mux（docs/03 §5），不能算 DFT 覆盖。",
        "复位可控性：控制状态为 negedge rst_n 异步复位，run_syn.sh:122 set_false_path -from [get_ports rst_n]；测试模式的清零方式与 recovery/removal 未定义。",
        "no at-speed test：无时钟/复位/存储器的测试模式，无 at-speed 捕获；latch 多相时钟让测试更难。",
        "未初始化存储：qm/km/vm、erow 的装载/复位协议目前只在功能仿真约束；scan 模式下无复位阵列可能 X 传播。",
        "clock gating：当前综合禁用 ICG（docs/11）；latch 用于门控会改变时钟口径，不作为本设计的选项。",
    ]:
        bullet(doc, t)

    doc.add_heading("4. 采用 / 禁止条件", level=1)
    para(doc, "采用 latch 必须同时满足：(a) 有两相非交叠时钟或自定时 pulse-latch，SDC 显式建模；"
              "(b) 逐路径借时预算，setup+hold 三角完成；(c) scan 替代覆盖率相同、scan mux 面积计入后仍净省；"
              "(d) 复位/上电/未初始化读/at-speed 测试有方案；(e) 有 RTL 测试和回退版本。")
    para(doc, "任一成立即禁止：只有单相 clk（当前即是）；无 hold 签核；无 scan/ATPG；只为了省面积换 latch；"
              "无 post-route 反标；没有回退版本。")
    para(doc, "复现：python hw/flow/collect/stdcell_dft_audit.py --lib <SMIC40 TT .lib>；输出 "
              "hw/results/stdcell_dft_audit.json（latch_family_count=54, latch_scan_capable_count=0, "
              "latch_vs_dff_x1_area_delta_pct=-41.18, scan_dff_vs_dff_x1_area_delta_pct=29.41, "
              "if_all_regs_gap_pct_of_tt_area=21.52）。工程笔记：docs/engineering/15-顺序单元与DFT取舍.md。")
    para(doc, "边界：未跑 latch 网表综合（无两相方案/test 计划，跑出来没有意义）；所有数字是库面积和已提交 metrics，"
              "不是制造/签核结果。", size=9.2, color=GREY)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print("wrote", OUT); print("chart", p14)


if __name__ == "__main__":
    build()
