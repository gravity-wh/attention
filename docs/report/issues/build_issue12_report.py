#!/usr/bin/env python3
"""Build the Issue #12 Word report from hw/results/issue12_activity_power/activity_power_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue12_activity_power" / "activity_power_audit.json"
OUT = ROOT / "deliverables" / "Issue12_活动率功耗与clock-gating评估_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def chart(d):
    v = d["vectorless_genus_25_12_tt_100mhz"]["varB"]["total_mw"]
    rows = [("综合默认\nvectorless", v, "#C55A11")]
    order = ["zero_0", "extreme_0", "cancel_0", "random_0"]
    for name in order:
        rows.append((name.replace("_0", "\n活动率"), d["activity_driven_innovus_25_12_100mhz"]["varB"]["samples"][name]["total_mw"], "#2F5597"))
    W, H = 1600, 800
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 35); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19)
    dr.text((65, 34), "varB 100 MHz TT：综合默认活动率 vs 门级 VCD 活动率功耗", font=ft, fill="#1F3864")
    dr.text((65, 85), "单位 mW；VCD 只有四类（缺 reset、cont）；两者工具/活动率口径不同", font=fs, fill="#666666")
    left, right, top, bottom = 150, 1460, 155, 610
    maxv = 9.0
    for tick in range(0, 10):
        yy = bottom - (bottom - top) * tick / maxv
        dr.line((left, yy, right, yy), fill="#D9D9D9", width=2)
        dr.text((75, yy - 14), str(tick), font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555", width=3); dr.line((left, bottom, right, bottom), fill="#555", width=3)
    for i, (label, val, col) in enumerate(rows):
        x0 = left + 75 + i * 245
        y0 = bottom - (bottom - top) * val / maxv
        dr.rectangle([x0, y0, x0 + 150, bottom], fill=col)
        dr.text((x0 + 15, y0 - 42), f"{val:.3f}", font=fa, fill="#1F3864")
        for j, part in enumerate(label.split("\n")):
            dr.text((x0 + 5, bottom + 16 + j * 26), part, font=fs, fill="#222222")
    dr.text((65, H - 42), "数据：hw/results/p4-sm40-20261120/synthesis/varB/power.rpt 与 power/summary.csv", font=fs, fill="#777777")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue12_power_compare.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p12 = chart(d)
    doc = Document(); doc.core_properties.title = "Issue #12 活动率功耗与 clock gating 评估"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #12"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("活动率驱动的功耗与 clock gating 评估"), 28, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("P4 已有数据审计：4/6 类向量、未实现门控"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#12   ·   P1   ·   area:digital-ic",
                 "基线：main 98d6393 / P4 归档（Genus 25.12、Innovus 25.12、TT 100 MHz）",
                 "日期：2026-12-18", "状态：对比与候选分析完成；只覆盖 4/6 类，原始 VCD 未入库，未改 RTL"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "P4 同轮 varB 100 MHz TT：综合默认活动率功耗 8.3957 mW；门级 VCD 活动率的四个样本为 5.0674（zero）、5.3189（extreme）、5.3641（cancel）、5.6007 mW（random）。vectorless 比 random 高 49.9%，比 zero 高 65.7%，会明显高估任务功耗。",
        "P4 varB 综合报告里 register 占 68.7%（5.7677 mW）；活动率 random_0 报告里 Sequential 占 90.75%（5.083 mW）。qm/km/vm 三块装载数组 7680 bit，占 9411 个寄存器的 81.6%，只在 ld_en 时写，是 clock gating 首选。按 bit 比例的粗上限约 4.7 mW（vectorless）/4.15 mW（activity random），不能当收益预测。",
        "未满足的验收项：VCD 只覆盖 4/6 类（缺 reset、cont），原始 VCD 没进仓库，当前 VM 没有 Yosys/Verilator/Innovus 无法重生成；本轮没有实现门控，也没有门控仿真。",
        "结论用于排序，不是签核功耗：数据是 pre-place、零延迟 VCD 反标，不含 CTS 时钟树和 SDF 毛刺。",
    ]: bullet(doc, t)

    doc.add_heading("1. 数据来源和口径", level=1)
    add_table(doc, ["数据","工具/条件","路径"], [
        ["综合默认活动率功耗","Genus 25.12，TT 1.10V 25°C，100 MHz，无 VCD，默认活动率","p4-sm40-20261120/synthesis/{ref,varA,varB}/power.rpt"],
        ["门级活动率功耗","Yosys 零延迟单元模型 → Verilator 映射网表 VCD → Innovus 25.12 反标","p4-sm40-20261120/power/summary.csv"],
        ["生成脚本","gate-vcd.sh、tb_power.sv、run-power-sweep.sh、power-sweep.tcl","p4-sm40-20261120/reproduce/"],
        ["窗口","第一拍装载到最后一个输出；varB random_0 为 21.91 µs","power/summary.csv"],
    ], widths=[2.8, 7.0, 6.0], size=7.8)
    caption(doc, "表 1  两类功耗数据来自不同工具/活动率模型，不能直接相减当作同工具收益。")
    para(doc, "活动率功耗是 pre-place、零延迟门级 VCD 反标，未计 CTS 后的时钟树，也无 SDF 毛刺；与 post-route 签核功耗不是一回事。"
              "P4 vector 类别只有 random/zero/extreme/cancel；power/summary.csv 里 varB 100 MHz 四类的 coverage 均为 98.9467%。")

    doc.add_heading("2. vectorless 与活动率对比", level=1)
    doc.add_picture(str(p12), width=Cm(15.8))
    caption(doc, "图 1  varB 100 MHz TT：综合默认活动率 8.3957 mW 与四个门级 VCD 样本 5.0674–5.6007 mW 的对比。")
    av = d["activity_driven_innovus_25_12_100mhz"]; vv = d["vectorless_genus_25_12_tt_100mhz"]
    rows = []
    for v in ("ref", "varA", "varB"):
        rows.append([v, f'{vv[v]["total_mw"]:.4f}', f'{av[v]["mean_total_mw"]:.4f}',
                     f'{av[v]["min_total_mw"]:.4f}–{av[v]["max_total_mw"]:.4f}',
                     f'{vv[v]["total_mw"] / av[v]["mean_total_mw"]:.2f}×'])
    add_table(doc, ["方案","vectorless mW","活动率均值 mW","活动率范围 mW","vectorless/均值"], rows,
              widths=[1.5, 2.7, 2.7, 3.8, 2.6], size=8.4)
    caption(doc, "表 2  三方案 100 MHz TT：vectorless 均比活动率均值高（ref 1.34×、varA 1.35×、varB 1.57×）。")
    para(doc, "varB 四类明细：zero 5.0674 mW / 111.03 nJ，extreme 5.3189 mW / 116.54 nJ，"
              "cancel 5.3641 mW / 114.95 nJ，random 5.6007 mW / 122.71 nJ。最高与最低相差 0.53 mW（约 10%），"
              "说明这四类下功耗主要来自固定的时钟/寄存器活动；reset、cont 未跑，不能推广到六类。")
    para(doc, "vectorless 的默认 toggle/static 假设没有按具体输入传播，寄存器时钟引脚的内部功耗占大头，因此 8.3957 mW 高于四个活动率样本。"
              "报“任务功耗”应以活动率样本为主口径，但本数据只有四类，验收项 1 仍未完整满足。")

    doc.add_heading("3. 寄存器占比与 clock gating 候选", level=1)
    seq = d["varB_activity_register_dominance"]
    t3 = [
        ["P4 varB 综合（vectorless）","register 5.7677 mW（68.7%），logic 2.6280 mW（31.3%），latch 0"],
        ["P4 varB random_0 活动率","Sequential 5.083 mW（90.75%），Combinational 0.5179 mW（9.25%），pre-CTS Clock 组 0"],
        ["寄存器规模","qm/km/vm = 3×256×10 = 7680 bit，占 varB 9411 个寄存器的 81.6%；erow 544、s_row 512、pu_row 272 bit"],
    ]
    add_table(doc, ["视角","占比与说明"], t3, widths=[4.6, 11.2], size=8.2)
    caption(doc, "表 3  活动率数据的功耗主要集中在寄存器；单 cell 最高功耗只有 u_quant 里一个 OR2（约 0.005 mW 量级），不能据此说组合逻辑是主项。")
    add_table(doc, ["候选","活动特征","可能的收益","代价/风险"], [
        ["qm/km/vm 装载数组","只在 ld_en 时写；计算期间只读不改","粗上限 4.7 mW（vectorless）/4.15 mW（random 口径）","流程为公平对比禁用 ICG；启用会改变面积/时序比较，须整套重跑；需 test mode/scan、复位与使能时序检查"],
        ["erow/s_row/pu_row 行缓冲","按行写/读","bit 数小（544/512/272），约 0.3–0.5 mW 级粗估","行级使能已存在；加 ICG 需处理 bank 占用/释放时序，收益小、验证成本高"],
        ["u_quant/u_exp/乘法器","随输入变化","操作数隔离可能减翻转","关键路径加 mux 会吃 slack；组合只占 9.25% 活动率功耗，上限低"],
    ], widths=[3.2, 3.0, 4.0, 5.6], size=7.6)
    caption(doc, "表 4  候选与风险；收益数字只是按 bit 比例的粗上限，不是实现预测。")
    para(doc, "粗上限算法：varB register 总功耗 5.7677 mW × 7680/9411 = 4.707 mW（vectorless）；"
              "活动率 random_0 Sequential 5.083 mW × 7680/9411 = 4.15 mW。实际只能省时钟引脚内部功耗的一部分，"
              "数据翻转和 mux 仍耗电；真正的数字需要 per-hierarchy 功耗报告。")

    doc.add_heading("4. 验收距离与下一步", level=1)
    add_table(doc, ["Issue #12 验收项","状态"], [
        ["VCD/SAIF 来源、向量、口径可复现","部分：脚本和汇总在，VCD 未入库且只有 4/6 类（缺 reset、cont）；当前 VM 无 Yosys/Verilator/Innovus，没有重生成"],
        ["vectorless 与活动率结果有对比并解释差异","完成：表 2/图 1 与工具/活动率口径说明"],
        ["至少给出 clock gating 候选及收益风险","完成候选表；收益为粗上限，需 per-group 功耗报告定量"],
        ["若门控实现则仿真验证使能/保持/复位","未实现，本轮不适用"],
    ], widths=[6.2, 9.4], size=8.2)
    caption(doc, "表 5  Issue #12 仍未完全满足：六类 VCD/SAIF 和原始数据缺失，因此保持 open。")
    para(doc, "下一步：用 P4 的 gate-vcd.sh 补 reset、cont 两类并归档/记录哈希；在允许 ICG 的实验分支对 qm/km/vm 做一版组级 clock gating，"
              "用 Genus 对比面积/时序/功耗并验证使能时序与复位；同时生成 per-hierarchy 功耗报告替换 bit 比例粗估。")
    doc.add_heading("5. 复现", level=1)
    para(doc, "python hw/flow/collect/activity_power_audit.py → hw/results/issue12_activity_power/activity_power_audit.json。"
              "脚本只读 P4 归档里的 synthesis/*/power.rpt 与 power/summary.csv，不启动 EDA。"
              "工程笔记：docs/engineering/21-活动率功耗与时钟门控评估.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("chart", p12)


if __name__ == "__main__":
    build()
