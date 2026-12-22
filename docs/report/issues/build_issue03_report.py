#!/usr/bin/env python3
"""Build the Issue #3 Word report from hw/results/load_roofline_summary.json."""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SUMMARY = ROOT / "hw" / "results" / "load_roofline_summary.json"
ASSETS = ROOT / "docs" / "report" / "issues" / "assets"
OUTPUT = ROOT / "deliverables" / "Issue03_装载带宽与计算吞吐roofline_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
NAVY = "1F3864"
BLUE = "2F5597"
ORANGE = "C55A11"
LIGHT = "E8EEF7"
GREY = "666666"


def set_font(run, size=10.5, bold=False, color=None, name="Microsoft YaHei"):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def cell_text(cell, text, size=8.5, bold=False, color="000000"):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    set_font(p.add_run(str(text)), size=size, bold=bold, color=color)


def add_table(doc, headers, rows, widths=None, size=8.5):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    if widths:
        for i, w in enumerate(widths):
            for cell in table.columns[i].cells:
                cell.width = Cm(w)
    for i, h in enumerate(headers):
        c = table.rows[0].cells[i]
        shade(c, NAVY)
        cell_text(c, h, size=size, bold=True, color="FFFFFF")
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for ri, row in enumerate(rows):
        cells = table.add_row().cells
        for i, val in enumerate(row):
            if widths and i < len(widths):
                cells[i].width = Cm(widths[i])
            cell_text(cells[i], val, size=size)
            if ri % 2 == 0:
                shade(cells[i], LIGHT)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    return table


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    set_font(p.add_run(text), size=8.5, color=GREY)


def para(doc, text, size=10.5, bold=False, color="000000", space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.18
    set_font(p.add_run(text), size=size, bold=bold, color=color)
    return p


def bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet 2" if level else "List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    set_font(p.add_run(text), size=10.3)
    return p


def rule(doc, color="C55A11", size=18):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    pPr.append(pBdr)


def footer_page_field(section, text="Issue #3 · 装载带宽与计算吞吐 roofline  ·  "):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(text), size=8, color=GREY)
    r = p.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    r._r.append(fld1); r._r.append(instr); r._r.append(fld2)


def draw_streaming_figure(s):
    """Horizontal stacked bars: current main f05fdaf preload + compute."""
    ASSETS.mkdir(parents=True, exist_ok=True)
    W, H = 1700, 820
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    ft = ImageFont.truetype(FONT_BOLD, 36)
    fs = ImageFont.truetype(FONT, 21)
    fb = ImageFont.truetype(FONT_BOLD, 24)
    d.text((70, 36), "Issue #3：main f05fdaf 之后的 varB 端到端周期", font=ft, fill="#1F3864")
    d.text((70, 88), "预装载（K+V+Q 首行）+ start→done 计算；Q 剩余 240 元素在计算期间流式补装", font=fs, fill="#555555")
    left, right = 260, 1600
    maxv = 2100
    rows = s["rows"]
    for i, r in enumerate(rows):
        y = 180 + i * 125
        total = r["total_cycles"]
        pre = r["preload_cycles"]
        comp = r["compute_cycles"]
        d.text((70, y + 10), f"{r['width_bits']} bit", font=fb, fill="#1F3864")
        x0 = left
        xpre = x0 + (right - left) * pre / maxv
        xend = x0 + (right - left) * total / maxv
        d.rectangle([x0, y, max(xpre, x0 + 2), y + 48], fill="#C55A11")
        d.rectangle([xpre, y, xend, y + 48], fill="#2F5597")
        d.text((xend + 12, y + 8), f"{total} 拍", font=fb, fill="#1F3864")
        d.text((left, y + 58), f"预装载 {pre} 拍 + 计算 {comp} 拍", font=fs, fill="#666666")
    d.rectangle([left, 700, left + 24, 724], fill="#C55A11")
    d.text((left + 34, 696), "预装载（16bit 为 528 拍）", font=fs, fill="#333333")
    d.rectangle([left + 420, 700, left + 444, 724], fill="#2F5597")
    d.text((left + 454, 696), "计算 1423 拍", font=fs, fill="#333333")
    p = ASSETS / "issue03_streaming_width.png"
    img.save(p)
    return p


def build():
    s = json.loads(SUMMARY.read_text(encoding="utf-8"))
    fig = draw_streaming_figure(s)
    b = s["baseline"]
    h = s["pre_streaming_baseline"]
    area = s["area_anchor"]
    rows = {r["width_bits"]: r for r in s["rows"]}

    doc = Document()
    doc.core_properties.title = "Issue #3 装载带宽与计算吞吐 roofline（f05fdaf 基线）"
    doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"; normal.font.size = Pt(10.5)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65)
    set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), size=14, bold=True, color=ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25)
    set_font(p.add_run("Issue #3"), size=24, bold=True, color=GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8)
    set_font(p.add_run("装载带宽与计算吞吐 roofline"), size=32, bold=True, color=NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
    set_font(p.add_run("基于 origin/main f05fdaf 的 Q 流式装载实测基线"), size=19, color=BLUE)
    rule(doc)
    for line in [
        "仓库：github.com/gravity-wh/attention",
        "对应 Issue：#3   ·   P0   ·   area:digital-ic",
        "基线：origin/main f05fdaf（Q 流式装载已实施）",
        "日期：2026-12-20",
        "状态：模型与审计完成；未改 RTL",
    ]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5)
        set_font(pp.add_run(line), size=11.2, color="333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        f"当前主线 varB 端到端 {b['cycles']} 拍 = {b['compute_cycles']} 拍计算 + {b['preload_cycles']} 拍预装载。main f05fdaf 让 varB 只预装 K、V 与 Q 首行，剩余 {b['remaining_q_elements']} 个 Q 元素在 run_task 接收输出期间逐拍补装；ref/varA 仍需预装全部 Q 的 16 行，保持 768 拍预装载。",
        f"相对旧归档基线 2191 拍（1423 计算 + 768 装载），Q 流式装载减少 {h['streaming_saving_cycles']} 拍，降幅 {h['streaming_saving_pct']:.2f}%。本轮在 VM 上用 VCS V-2023.12-SP2 复跑 main f05fdaf 的 random N=1：ref ld=768/lat=9665，varA ld=768/lat=2855，varB ld=528/lat=1423，三方案均 PASS。",
        f"在当前 1951 拍基线上，64 bit 宽接口把端到端降到 {rows[64]['total_cycles']} 拍（{rows[64]['delta_pct_vs_16']:.2f}%），代价为 +3 个 fp16_quant（约 966.7 µm²，一阶下界）。32 bit 为 {rows[32]['total_cycles']} 拍（{rows[32]['delta_pct_vs_16']:.2f}%）；128 bit 为 {rows[128]['total_cycles']} 拍（{rows[128]['delta_pct_vs_16']:.2f}%），需 +7 个量化器，不作为首选。",
        "双缓冲不改善单任务 1951 拍。N=2 时 16 bit 仅从 3902 降到 3374 拍（省 528 拍，13.53%），却增加 7680 bit 的第二套 Q/K/V（约当前 9411 个寄存器的 81.6%）及 mux/控制；64 bit 下双缓冲只再省 132 拍（4.24%）。当前不采用双缓冲。",
    ]:
        bullet(doc, t)

    doc.add_heading("1. 新基线与实测证据", level=1)
    add_table(doc, ["DUT", "QPRE 行", "VCS ld（拍）", "VCS lat_max（拍）", "端到端 ld+lat（拍）", "结果"], [
        ["ref", "16", str(b["measured"]["ref"]["ld"]), str(b["measured"]["ref"]["lat_max"]), str(b["measured"]["ref"]["ld"] + b["measured"]["ref"]["lat_max"]), "PASS, mism=0"],
        ["varA", "16", str(b["measured"]["varA"]["ld"]), str(b["measured"]["varA"]["lat_max"]), str(b["measured"]["varA"]["ld"] + b["measured"]["varA"]["lat_max"]), "PASS, mism=0"],
        ["varB", "1", str(b["measured"]["varB"]["ld"]), str(b["measured"]["varB"]["lat_max"]), str(b["measured"]["varB"]["ld"] + b["measured"]["varB"]["lat_max"]), "PASS, mism=0"],
    ], widths=[1.5, 1.8, 2.3, 2.8, 3.3, 2.8], size=8.2)
    caption(doc, "表 1  origin/main f05fdaf 测试台的 random N=1 独立复跑；日志在 hw/results/issue03_rebaseline/。main 提交报告另记录 varB 六类 full 616/616 PASS，本轮未重复该 full 回归。")
    para(doc, "口径：Q 流式装载由 testbench 完成，RTL 与端口未改。预装载为 K 256 拍 + V 256 拍 + Q 首行 16 拍 = 528 拍；剩余 15 行 Q 共 240 个元素在计算窗口内流式写入。旧归档 metrics.csv 中 varB-sm40-* 的 cycles=2191、cycles_calc=1423 来自 f05fdaf 之前的提交 a0e713a，只用于历史比较，不再作为当前端到端基线。")

    doc.add_heading("2. 接口宽度扫描：当前 1951 拍基线", level=1)
    doc.add_picture(str(fig), width=Cm(16.2))
    caption(doc, "图 1  当前主线下不同接口宽度的理想端到端拍数；橙色为预装载，蓝色为 1423 拍计算。")
    wrows = []
    for w in (16, 32, 64, 128):
        r = rows[w]
        wrows.append([f"{w} bit", str(r["elements_per_cycle"]), str(r["preload_cycles"]), str(r["remaining_q_stream_cycles"]),
                      str(r["total_cycles"]), "—" if w == 16 else f"{r['delta_pct_vs_16']:.2f}%",
                      f"+{r['extra_quant_instances']}" if r["extra_quant_instances"] else "0",
                      f"{r['extra_quant_area_um2']:.1f}", f"{r['extra_quant_area_pct_of_varB']:.2f}%", f"+{r['extra_ld_data_pins']}" if r["extra_ld_data_pins"] else "0"])
    add_table(doc, ["接口", "K", "预装载拍", "剩余Q流装拍", "端到端拍", "相对16bit", "额外量化器", "额外面积 µm²", "占 varB", "额外数据脚"], wrows,
              widths=[1.1, 0.6, 1.4, 1.8, 1.3, 1.5, 1.45, 1.85, 1.4, 1.6], size=7.2)
    caption(doc, "表 2  模型假设 K=W/16、每 lane 独立 fp16_quant、无 backpressure；额外面积只计量化器，不含宽线/输入 pad/布线。")
    para(doc, "模型：预装载元素 528，宽接口每拍 K 个元素，预装载拍 = 528/K；剩余 Q 240 元素在计算期间需 240/K 拍，均小于 1423 拍。端到端 = 预装载拍 + 1423。宽度增加对计算路径不改；但 ld_en/ld_sel fanout、宽数据线负载和 pad 未计，改后必须重新综合验证 WNS 与面积。")

    doc.add_heading("3. 双缓冲代价与周期收益", level=1)
    dbr = []
    for w in (16, 32, 64, 128):
        r = rows[w]
        dbr.append([f"{w} bit", str(r["total_cycles"]), str(r["n2_no_db_cycles"]), str(r["n2_db_cycles"]),
                    f"{r['n2_db_saving_cycles']}（{r['n2_db_saving_pct']:.2f}%）", str(r["double_buffer_asymptotic_cycles_per_task"])])
    add_table(doc, ["接口", "单任务无DB", "N=2无DB", "N=2有DB", "DB节省（N=2）", "稳态每任务"], dbr,
              widths=[1.5, 2.1, 2.1, 2.1, 3.4, 2.2], size=8.2)
    caption(doc, "表 3  双缓冲只隐藏后续任务的预装载；N=2 有 DB = L + 2×1423，无 DB = 2×(L+1423)。")
    para(doc, f"完整第二套 Q/K/V 在 varB QB=10 下为 {area['double_buffer_extra_bits']} bit，相当于当前 {area['current_total_regs']} 个寄存器的 {area['double_buffer_extra_bits_pct_of_regs']:.1f}%；尚未计 2:1 bank mux 与控制。当前评分口径为单任务，双缓冲对 1951 拍无改善；只有稳定背靠背任务流、面积预算可接受且 64 bit 已实施时才重新评估。")

    doc.add_heading("4. 建议与验证条件", level=1)
    for t in [
        "保留 main f05fdaf 的 Q 流式重叠装载：它不增加面积，已把 varB 从 2191 拍降到 1951 拍（−10.95%）。ref/varA 的 QK 阶段一次读全 Q，不能套用；qpre_ref=qpre_varA=16 保持不变。",
        "若继续压缩装载时间，优先试点 64 bit：模型 1951→1555 拍（−20.30%），需同步修改 attn_ports.svh、三个 top 与 tb_attn.sv 的装载端口；跑 616 例 full 回归和三温 make syn 验证 WNS/面积。",
        "不采用 128 bit 和双缓冲。128 bit 再多 4 个量化器只比 64 bit 少 66 拍；双缓冲增加 7680 个触发器，收益仅限后续任务预装载。",
        "本文所有宽度扫描为控制级模型与一阶面积下界，不是 RTL 实测或综合签核；当前 1951 拍来自 main f05fdaf 的 testbench 调度与 VCS 实测。",
    ]:
        bullet(doc, t)

    doc.add_heading("5. 复现", level=1)
    para(doc, "python hw/flow/collect/load_roofline.py；输出 hw/results/load_roofline.csv、load_roofline_summary.json。脚本读取 hw/results/issue03_rebaseline/main_{ref,varA,varB}_random.log，断言 varB ld=528/lat=1423、ref/varA ld=768，并断言旧归档 2191/1423 只作历史值。")
    para(doc, "VCS 基线日志：hw/results/issue03_rebaseline/；main f05fdaf 原报告：仓库根目录 issue3_装载调度优化报告.docx。工程笔记：docs/engineering/13-装载带宽与计算吞吐roofline.md。")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(f"wrote {OUTPUT}")
    print(f"asset: {fig}")


if __name__ == "__main__":
    build()
