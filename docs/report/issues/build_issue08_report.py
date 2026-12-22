#!/usr/bin/env python3
"""Build the Issue #8 Word report from hw/results/issue08_fix2fp16_retiming/retiming_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue08_fix2fp16_retiming" / "retiming_audit.json"
OUT = ROOT / "deliverables" / "Issue08_fix2fp16重定时前置审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def share_chart(d):
    W, H = 1500, 760
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 34); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19); fb = ImageFont.truetype(FONT_BOLD, 24)
    dr.text((65, 34), "P4 timing.rpt：显式 u_f2h 点占 Path 1 数据路径的比例", font=ft, fill="#1F3864")
    dr.text((65, 82), "每个方案只报告 Path 1；被展平的 fix2fp16 内部逻辑可能未被显式命名", font=fs, fill="#666666")
    left, right = 250, 1400
    values = [(v, x["timing"]["f2h_named_share_pct"], x["timing"]["endpoint"]) for v, x in d["p4_reports"].items()]
    maxv = 60.0  # keep the old 51-54% claim context; bar values are 0/0/2.77
    for i, (v, pct, endpoint) in enumerate(values):
        y = 190 + i * 150
        dr.text((65, y + 6), v, font=fb, fill="#222222")
        dr.rectangle([left, y, left + (right - left) * maxv / 60.0, y + 45], fill="#E9EEF6")
        x = left + (right - left) * pct / 60.0
        dr.rectangle([left, y, x, y + 45], fill="#C55A11" if pct > 0 else "#2F5597")
        dr.text((x + 12, y + 4), f"{pct:.2f}%", font=fb, fill="#1F3864")
        dr.text((left, y + 62), f"Path 1 endpoint: {endpoint}", font=fs, fill="#777777")
    dr.line((left + (right - left) * 51 / 60.0, 160, left + (right - left) * 51 / 60.0, 640), fill="#C55A11", width=3)
    dr.text((left + (right - left) * 51 / 60.0 + 8, 135), "旧说法 51~54%：当前 P4 Path1 未复现", font=fs, fill="#C55A11")
    dr.rounded_rectangle([60, 635, 1440, 720], radius=14, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((90, 658), "varB 的显式 u_f2h 点是一个 INV_X3M，delay 262 ps / 9468 ps = 2.77%；ref/varA Path 1 没有 u_f2h 点。",
            font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue08_f2h_share.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = share_chart(d)
    doc = Document(); doc.core_properties.title = "Issue #8 fix2fp16重定时前置审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #8 · fix2fp16 重定时前置审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #8"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("fix2fp16 重定时前置审计"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("复核 51~54% 的占比；当前无 Genus，未生成 after 时序"), 19, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#8   ·   P1   ·   area:digital-ic",
                 "基线：main 062edd4（复核；P4 synthesis 归档采集于 98d6393）",
                 "日期：2026-12-18；2026-12-22 按 rebase 后 main 复核", "状态：BLOCKED / 未修改 RTL，未重跑综合"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "Issue #8 背景称 u_f2h 占关键路径 51~54%、约 4.8~5.1 ns。该说法引用的 docs/engineering/15-综合结果分析.md 不在 main，当前 P4 timing.rpt 也没有复现这个比例。",
        "P4 每个方案只报告 Path 1：ref 终点 tsum_reg[19]、varA 终点 a_tsum_reg[19]，都没有显式 u_f2h 点；varB 终点 o_data_reg[14]，有一个显式 u_f2h INV 点，delay 262 ps / 9468 ps = 2.77%。",
        "Genus 可能展平了 fix2fp16 内部层次，Path 1 之外也可能有更大占比；但当前 main 能追溯的证据不足以支持 51~54%。在 Genus 重跑和多路径/层次归因之前，不应按这个数字插流水级。",
        "当前 host 没有 genus/dc_shell，本轮没有改 RTL，也没有 before/after 时序表。Issue #8 保持 OPEN。",
    ]: bullet(doc, t)

    doc.add_heading("1. P4 现有数据", level=1)
    doc.add_picture(str(fig), width=Cm(15.6))
    caption(doc, "图 1  P4 timing.rpt 中显式 u_f2h 点占 Path 1 数据路径的比例；当前的 P4 报告未显示 51~54% 的旧值。")
    rows = []
    for v, x in d["p4_reports"].items():
        t = x["timing"]; m = x["metrics"]
        rows.append([v, str(m["wns_ns"]), str(m["fmax_mhz"]), f'{float(m["area_um2"]):.1f}', str(m["regs"]), t["endpoint"],
                     str(t["data_path_ps"]), str(len(t["f2h_named_points"])), f'{t["f2h_named_share_pct"]:.2f}%'])
    add_table(doc, ["方案", "WNS ns", "Fmax MHz", "面积 µm²", "regs", "Path1 终点", "Data ps", "u_f2h 点", "u_f2h 占比"], rows,
              widths=[0.9, 1.2, 1.4, 1.8, 1.1, 3.4, 1.4, 1.2, 1.4], size=7.3)
    caption(doc, "表 1  P4 综合 metrics.csv 与 timing.rpt；每个 timing.rpt 只有 Path 1。")
    para(doc, "varB 的 u_f2h 证据点：u_f2h_srl_61_16_g2001/Y，INV_X3M，fanout 49、load 63.8 fF、transition 253 ps、delay 262 ps、arrival 7010 ps；前一点 g148086/Y arrival 6748 ps，差值 262 ps；总 Path 9468 ps。")
    para(doc, "P4 综合在 TT 100 MHz 下 WNS 0~1 ps、0 条违例；这是 100 MHz 下闭合数据，不是 Fmax 扫频，也不能说明更高频率的瓶颈。旧版 GPDK045/SMIC40 综合文档里出现过 u_f2h 层次名，但当前 main 没有 docs/15 的 51~54% 原始归因表。")

    doc.add_heading("2. 流水切分的代价（仅分析，未实现）", level=1)
    for t in [
        "top_varB 中 fix2fp16 u_f2h (.y(y_fx[31:0]), .fp(y_fp)) 是组合逻辑，后级 o_data 已经是寄存器；在 f2h 之后没有可切的级。",
        "在 f2h 之前加一级，需要在 P·V 累加器与 fix2fp16 之间寄存 y_fx[31:0]（32 bit），并延时 valid/addr/done 或增加控制状态。",
        "按 DFFQ_X1M 4.0698 µm² 算，32 bit 数据寄存器本身约 130.2 µm²，尚未算控制/暂停逻辑；面积代价小，但端到端延迟至少 +1 拍，输出顺序和 done 对齐要重做。",
        "ref/varA 的当前最差路径是 exp/softmax 而非 f2h；只切 f2h 不会改善它们的 Path 1。",
    ]: bullet(doc, t)

    doc.add_heading("3. Issue #8 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["切分前后的时序、面积、周期数对照表", "只有 before（P4）；没有 after，当前无 Genus"],
        ["保持吞吐目标与逐位一致，六类向量回归通过", "未实现流水；现有 RTL 未改，不能证明 after 版本"],
        ["若增加流水级，明确端到端延迟影响及是否值得", "分析：32 bit 数据寄存器约 130.2 µm²，延迟至少 +1 拍；未实现/未验证"],
        ["记录修改版本和回退方式", "本轮无 RTL 修改；回退基线 main 062edd4"],
    ], widths=[7.4, 7.8], size=8.0)
    caption(doc, "表 2  Issue #8 的验收项均未完成；本次交付是前提复核和阻塞记录。")

    doc.add_heading("4. 启动条件", level=1)
    for t in [
        "恢复 Genus（和必要的层次报告设置），在当前 main 062edd4 上重跑 ref/varA/varB 综合。",
        "导出至少 10 条以上路径和层次归因，确认 u_f2h 的 51~54% 是否成立；当前 timing.rpt 只保留 Path 1，显式 u_f2h 点不足以做完整归因。",
        "若确认 f2h 主导，在单独分支于 fix2fp16 前寄存 y_fx[31:0] 并同步调整 valid/addr/done；不与数值算法修改混在同一实验。",
        "对 after 版本跑六类回归，记录面积、寄存器、端到端延迟、吞吐、WNS/Fmax；保留 main 062edd4 作为回退。",
        "如果 after 时序收益不足以抵消 +1 拍延迟或控制复杂度，则不合并。",
    ]: bullet(doc, t)
    doc.add_heading("5. 复现", level=1)
    para(doc, "python hw/flow/collect/retiming_audit.py → hw/results/issue08_fix2fp16_retiming/retiming_audit.json。"
              "脚本只读 P4 timing.rpt、metrics.csv 并检查 PATH，不运行综合；本轮没有修改 RTL。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
