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


def footer_page_field(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("Issue #3 · 装载带宽与计算吞吐 roofline  ·  "), size=8, color=GREY)
    r = p.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    r._r.append(fld1); r._r.append(instr); r._r.append(fld2)


def draw_figures(s):
    ASSETS.mkdir(parents=True, exist_ok=True)
    # Figure 1: stacked bars, compute fixed 1423 + load.
    W, H = 1800, 1040
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_BOLD, 40)
    f_axis = ImageFont.truetype(FONT, 24)
    f_small = ImageFont.truetype(FONT, 22)
    f_bar = ImageFont.truetype(FONT_BOLD, 30)
    d.text((110, 45), "varB 端到端周期：装载 vs 计算", font=f_title, fill="#1F3864")
    d.text((110, 103), "100 MHz；下柱=1423 拍 compute，上柱=768/K 拍 load；虚线为 compute 地板 1423",
           font=f_small, fill="#555555")
    left, right, top, bottom = 150, 1740, 170, 830
    maxv = 2400
    def y(v): return bottom - (bottom - top) * v / maxv
    # axes / grid
    for tick in [0, 500, 1000, 1500, 2000, 2500]:
        yy = y(tick)
        d.line((left, yy, right, yy), fill="#D9D9D9", width=2)
        d.text((48, yy - 15), str(tick), font=f_axis, fill="#666666")
    d.line((left, top, left, bottom), fill="#555555", width=3)
    d.line((left, bottom, right, bottom), fill="#555555", width=3)
    # compute floor dashed
    for xx in range(left, right, 24):
        d.line((xx, y(1423), xx + 10, y(1423)), fill="#C55A11", width=4)
    rows = s["rows"]
    bw = 250
    gap = 95
    colors = ["#2F5597"] * 4
    for i, r in enumerate(rows):
        x0 = left + gap + i * (bw + gap)
        cy = y(1423)
        ly = y(1423 + r["load_cycles"])
        d.rectangle([x0, cy, x0 + bw, bottom], fill=colors[i])
        d.rectangle([x0, ly, x0 + bw, cy], fill="#D9963B")
        d.text((x0 + bw / 2 - 50, ly - 48), str(r["total_cycles"]), font=f_bar, fill="#1F3864")
        lab = f'{r["width_bits"]} bit  K={r["elements_per_cycle"]}'
        d.text((x0 + bw / 2 - 78, bottom + 18), lab, font=f_axis, fill="#222222")
        d.text((x0 + bw / 2 - 35, bottom + 50), f'{r["delta_pct_vs_16"]:.1f}%', font=f_axis,
               fill="#C55A11" if i else "#777777")
    # legend
    d.rectangle([1170, 105, 1196, 131], fill="#2F5597")
    d.text((1205, 100), "compute 1423", font=f_small, fill="#333333")
    d.rectangle([1390, 105, 1416, 131], fill="#D9963B")
    d.text((1425, 100), "load 768/K", font=f_small, fill="#333333")
    d.text((110, H - 50), "数据：hw/results/load_roofline.csv · 模型：hw/flow/collect/load_roofline.py",
           font=f_small, fill="#777777")
    p1 = ASSETS / "issue03_roofline_cycles.png"
    img.save(p1)

    # Figure 2: register cost of full double buffer.
    W, H = 1600, 630
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((90, 45), "完整双缓冲的寄存器代价（varB, QB=10）", font=f_title, fill="#1F3864")
    d.text((90, 103), "当前 9411 个寄存器 → 第二套 Q/K/V +7680 bit → 17091（+81.6%）",
           font=f_small, fill="#555555")
    left, right = 360, 1480
    scale = (right - left) / 18000
    for i, (label, total, extra) in enumerate([("当前", 9411, 0), ("加完整双缓冲", 17091, 7680)]):
        yy = 230 + i * 150
        d.text((95, yy + 18), label, font=f_axis, fill="#222222")
        d.rectangle([left, yy, left + total * scale, yy + 76], fill="#2F5597")
        if extra:
            d.rectangle([left + (total - extra) * scale, yy, left + total * scale, yy + 76], fill="#C55A11")
        d.text((left + total * scale + 18, yy + 12), str(total), font=f_bar, fill="#1F3864")
    d.rectangle([1200, 110, 1226, 136], fill="#2F5597"); d.text((1235, 105), "原有寄存器", font=f_small, fill="#333333")
    d.rectangle([1350, 110, 1376, 136], fill="#C55A11"); d.text((1385, 105), "新增 +7680 bit", font=f_small, fill="#333333")
    d.text((90, H - 45), "额外数据位 = 3×256×10 = 7680 bit = 960 B；未计 bank mux / 控制逻辑",
           font=f_small, fill="#777777")
    p2 = ASSETS / "issue03_double_buffer_regs.png"
    img.save(p2)
    return p1, p2


def build():
    s = json.loads(SUMMARY.read_text(encoding="utf-8"))
    rows = s["rows"]
    b = s["baseline"]
    p1, p2 = draw_figures(s)
    doc = Document()
    doc.core_properties.title = "Issue #3 装载带宽与计算吞吐 roofline"
    doc.core_properties.author = "attention team"
    doc.core_properties.subject = "768 拍装载是否值得隐藏"
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(1.8)
        section.left_margin = Cm(2.1)
        section.right_margin = Cm(2.1)
        footer_page_field(section)
    st = doc.styles["Normal"]
    st.font.name = "Microsoft YaHei"
    st.font.size = Pt(10.5)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    # Cover
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80)
    set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), size=14, bold=True, color=ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25)
    set_font(p.add_run("Issue #3"), size=24, bold=True, color=GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8)
    set_font(p.add_run("装载带宽与计算吞吐 roofline"), size=34, bold=True, color=NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
    set_font(p.add_run("768 拍装载的隐藏收益与接口宽度取舍"), size=20, color=BLUE)
    rule(doc)
    for line in [
        "仓库：github.com/gravity-wh/attention",
        "对应 Issue：#3   ·   P0   ·   area:digital-ic",
        "基线：varB @ main 98d6393   ·   数据口径：100 MHz，SMIC40 tt/ss/ff",
        "日期：2026-12-18",
        "状态：分析完成；未改 RTL，不把模型值当实测值",
    ]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5)
        set_font(pp.add_run(line), size=11.5, color="333333")
    doc.add_page_break()

    doc.add_heading("摘要", level=1)
    para(doc, "本报告分析 Issue #3：varB 的 768 拍装载能否隐藏，以及接口宽度和双缓冲的取舍。"
              "基线来自 hw/results/metrics.csv 的三个 SMIC40 角：端到端 2191 = 纯计算 1423 + 装载 768，"
              "装载占 35.05%。模型同时用 cycle_model.sim_varb(early_release=True) 复算 1423 拍，"
              "并核对 768 拍来自实测的 cycles−cycles_calc，并非脚本估算。")
    for t in [
        "首选把装载接口从 16 bit 加宽到 64 bit（K=4）：端到端 2191→1615，−26.29%。代价是 3 个额外 fp16_quant，约 966.7 µm²（同轮 varB 面积 1.42%），不新增存储 bit。",
        "32 bit 是改动最小的方案：2191→1807，−17.53%，只多 1 个量化器；64 bit 的收益与额外量化器数量更均衡，128 bit 只再省 4.38%，却要再增加 4 个量化器。",
        "本轮不采用双缓冲。它只对 N≥2 的背靠背任务有效，单任务从开始装载计时没有变化；完整的第二套 Q/K/V 需 7680 bit，相当于当前 9411 个寄存器的 81.6%。",
        "64 bit 后 compute 已占端到端 88.1%，后续应优化计算路径，不再继续增加接口宽度；理论带宽无限时的下限是 1423 拍。",
    ]:
        bullet(doc, t)

    doc.add_heading("1. 问题与基线口径", level=1)
    para(doc, "这里区分三个量：cycles（端到端，含装载）、cycles_calc（start→done，纯计算）、ld（tb 实测装载拍数）。"
              "2026-11-14 起 collect 按 cycles = cycles_calc + ld 汇总；三个 SMIC40 角一致。")
    add_table(doc, ["段", "拍数", "依据"], [
        ["装载 load", "768", "metrics.csv：cycles−cycles_calc；equals 3×256×16bit / 16bit per cycle；tb drive_load 实测 ld=768"],
        ["纯计算 start→done", "1423", "metrics.csv cycles_calc；cycle_model.sim_varb(early_release=True) 同样返回 1423"],
        ["端到端", "2191", "metrics.csv cycles；= 1423 + 768"],
        ["done 后额外 drain", "0", "top_varB.sv:366–368：done 与最后一拍 o_vld 同拍；S_DONE 下一拍回 IDLE"],
    ], widths=[3.5, 1.8, 11.2], size=8.7)
    caption(doc, "表 1  1423 / 768 / 2191 的口径链；数字来自 hw/results/metrics.csv 与 cycle_model.py。")
    para(doc, "模型 trace 的内部边界：first a_start=2，first c_done=208（首个输出），last a_start=1217，last c_done=done=1423。"
              "因此最后一个 A 行进入后还有 206 拍 tail drain（在 1423 内），done 之后没有额外拍。"
              "另有 207 拍左右的首行填充；这两段都在 cycles_calc 的 1423 内，不能重复计数。")
    para(doc, "口径注意：cycle_model.py 的无参默认输出仍是 1738（早释放补丁前）；当前主线的 1423 来自 "
              "sim_varb(early_release=True)。新脚本同时断言 1738 旧值与 1423 新值，以确保基线取值正确。", size=9.5, color=GREY)

    doc.add_heading("2. Roofline 模型", level=1)
    para(doc, "令 W 为 ld_data 宽度（bit），K = W/16 为每拍并行送入的 FP16 元素数。原设计单缓冲、无 overlap，"
              "所以端到端严格是两段相加：")
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("T_total(W) = T_compute + T_load(W) = 1423 + ceil(768 / K)  [cycles]"), size=13, bold=True, color=NAVY)
    para(doc, "当 K=1（16 bit）时，T_load=768，T_total=2191；K=2/4/8 分别对 384/192/96 拍，"
              "总时延为 1807/1615/1519。即使接口带宽无限大，T_floor=1423：从 2191 最多只能省 768 拍（−35.05%）。"
              "所以装载不是唯一瓶颈，64 bit 后剩余 1423 拍中 88.1% 是 compute。")
    doc.add_picture(str(p1), width=Cm(16.4))
    caption(doc, "图 1  varB 端到端周期的 stacked bar：下=compute 1423，上=load 768/K；虚线=1423 的 compute 地板。")
    para(doc, "模型假设（缺一不可）：外部仍传 FP16，每拍 K 个连续元素；每个 lane 有独立 fp16_quant，"
              "或等价 K 路并行量化（只把总线加宽但仍复用 1 个量化器不会提速）；ld_addr 改为 256/K 组的组地址，"
              "8→7/6/5 bit；ld_sel 不变；每拍无 ready/backpressure；768 可被 K 整除，无尾部半拍。"
              "存储按宽字打包、总 bit 数不变（varB QB=10 → 3×256×10=7680 bit）；打包后读 mux 的 2:1 叶子数同级。")

    doc.add_heading("3. 宽度扫描、资源代价与选择", level=1)
    table_rows = []
    for r in rows:
        delta = "—" if r["width_bits"] == 16 else f'{r["delta_pct_vs_16"]:.2f}%'
        table_rows.append([
            f'{r["width_bits"]} bit', str(r["elements_per_cycle"]), str(r["load_cycles"]),
            str(r["total_cycles"]), delta, str(r["extra_quant_instances"]),
            f'{r["extra_quant_area_um2"]:.1f}', f'{r["extra_quant_area_pct_of_varB"]:.2f}%', str(r["extra_ld_data_pins"]),
        ])
    add_table(doc, ["接口", "K", "装载拍", "端到端", "vs16", "额外量化器", "额外面积 µm²", "占 varB", "额外数据脚"],
              table_rows, widths=[1.45, 0.8, 1.35, 1.55, 1.35, 1.7, 2.1, 1.5, 1.6], size=8.2)
    caption(doc, "表 2  四种接口宽度的理想周期与一阶面积代价。面积为同报告 top_varB 67,960.633 µm² / u_quant 322.232 µm²；"
                 "只计额外量化器，不含宽线、pad、布线；不是综合签核值。")
    para(doc, "面积锚点只在同一份 hw/results/p4-sm40-20261120/synthesis/varB/area.rpt 内相除："
              "u_quant 322.232 µm² 是 varB 报告里 280 cells 的真实实例面积；主表仍保留 metrics.csv 的 73,296.9 µm²，"
              "两者不混作同一轮。即使按 73,296.9 的旧分母，额外比例也仅 0.44%/1.32%/3.08%，量级结论不变。")
    para(doc, "加宽到 64 bit 的依据：16→32 用 1 个量化器换 384 拍（−17.53%）；32→64 用 2 个换 192 拍（再 −8.76%）；"
              "64→128 要 4 个才换 96 拍（再 −4.38%，且多 112 根数据脚）。32 bit 是改动最小的方案；"
              "64 bit 在收益和额外量化器数量之间更均衡；128 bit 的新增收益有限，不采用。")
    para(doc, "时序/端口代价：单 lane 的 ld_data→fp16_quant→qm/km/vm 组合深度不变，但 ld_en/ld_sel 的 fanout 变 K 倍，"
              "宽数据线负载、输入 capture 和 I/O pad 未计；改后 WNS 仍需综合验证。实施判据："
              "共享 attn_ports.svh 三方案同步改后，VCS 616 例回归过，且 tt/ss/ff make syn 仍 WNS≥0、面积增幅不超过下界太多。")

    doc.add_heading("4. 双缓冲的周期收益与代价", level=1)
    para(doc, "完整 ping-pong 需要第二套 Q/K/V：3×256×QB。varB QB=10 时为 7680 bit（960 B），"
              "把当前 9411 个寄存器推到 17091（+81.6%，不计 bank mux/控制）。"
              "这比 64bit 接口的 3 个量化器（1.42% 面积）贵几十倍。")
    doc.add_picture(str(p2), width=Cm(15.6))
    caption(doc, "图 2  完整双缓冲的寄存器代价：新增 7680 bit，相当于当前寄存器的 81.6%。")
    add_table(doc, ["接口", "单任务无DB", "N=2无DB", "N=2有DB", "稳态DB/任务"], [
        ["16 bit", "2191", "4382", "3614（−17.5%）", "1423"],
        ["32 bit", "1807", "3614", "3230（−10.6%）", "1423"],
        ["64 bit", "1615", "3230", "3038（−5.9%）", "1423"],
        ["128 bit", "1519", "3038", "2942（−3.2%）", "1423"],
    ], widths=[2.3, 3.0, 2.8, 3.9, 3.4], size=8.7)
    caption(doc, "表 3  双缓冲只在背靠背任务流中摊薄首次装载；T_stream(N,W,DB)=T_load(W)+N×1423。")
    para(doc, "结论：本轮不采用双缓冲。当前评分是从开始装载到结果全部输出的单任务端到端，第一笔 768 拍发生在 start 前，"
              "双缓冲对 T_single 没有改善。即使按吞吐流计算，64 bit 之后双缓冲最多再省 192 拍（8.8%），"
              "却要增加 7680 FF（+81.6% 寄存器）。只有“稳定背靠背任务流 + 面积预算 + 64 bit 已实施”三者同时成立时才重新评估。")

    doc.add_heading("5. 建议与可执行验证", level=1)
    for t in [
        "先做 64 bit 接口试点（K=4，4 个 fp16_quant）：预计 2191→1615 拍，−26.29%；如只允许最小改动则 32 bit（−17.53%）。",
        "不改 128 bit，不做双缓冲；64 bit 后把预算投到 compute/softmax 路径。",
        "实施步骤：同步修改 hw/rtl/common/attn_ports.svh、三个 top 的加载端口与 tb_attn.sv 的 drive_load；运行 616 例 full 回归；三温 make syn 检查 WNS/面积。若 WNS<0 或新增面积超过 2%，回退到 32 bit。",
        "当前数字均为理想接口模型估算，不是 RTL 实测值；修改后需用同一 commit/TAG 重跑并更新 metrics。",
    ]:
        bullet(doc, t)
    para(doc, "复现：在仓库根目录运行 python hw/flow/collect/load_roofline.py（或 cd hw && make roofline）。"
              "输出 hw/results/load_roofline.csv、load_roofline_summary.json。"
              "本文数据：hw/results/metrics.csv 的 varB-sm40-{tt,ss,ff} 三行；hw/results/p4-sm40-20261120/synthesis/varB/area.rpt；"
              "模型：hw/flow/collect/cycle_model.py（sim_varb(early_release=True)）；"
              "叙述：docs/engineering/13-装载带宽与计算吞吐roofline.md。")
    para(doc, "边界说明：这是控制级周期模型与一阶面积下界；未改 RTL，不能替代 VCS 回归或 Genus 三角综合。"
              "如果 K 路量化、宽 mux 或 I/O pad 使 WNS 变负，应按真实综合结果重新选择宽度。", size=9.3, color=GREY)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(f"wrote {OUTPUT}")
    print(f"assets: {p1}, {p2}")


if __name__ == "__main__":
    build()
