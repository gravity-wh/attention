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
ASSETS = ROOT / "docs" / "report" / "issues" / "assets"


def chart(d):
    v = d["vectorless_genus_25_12_tt_100mhz"]["varB"]["total_mw"]
    rows = [("综合默认\nvectorless", v, "#C55A11")]
    order = ["zero_0", "extreme_0", "cancel_0", "random_0"]
    for name in order:
        rows.append((name.replace("_0", "\n活动率"), d["activity_driven_innovus_25_12_100mhz"]["varB"]["samples"][name]["total_mw"], "#2F5597"))
    W, H = 1600, 800
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 35); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19)
    dr.text((65, 34), "varB 100 MHz TT：综合默认活动率 vs P4 门级 VCD 活动率功耗", font=ft, fill="#1F3864")
    dr.text((65, 85), "单位 mW；P4 功耗样本只有四类（缺 reset、cont）；两者工具/活动率口径不同", font=fs, fill="#666666")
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
    p = ASSETS / "issue12_power_compare.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def chart_toggles(d):
    classes = d["yosys_varB_gate_vcd_20261221"]["classes"]
    order = ["reset_0", "cont_0", "random_0", "extreme_0", "cancel_0", "zero_0"]
    colors = {"reset_0": "#2F5597", "cont_0": "#2F5597", "random_0": "#2F5597", "extreme_0": "#2F5597", "cancel_0": "#2F5597", "zero_0": "#C55A11"}
    W, H = 1600, 800
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 34); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19)
    dr.text((65, 34), "varB Yosys 门级 VCD：六类向量 bit 翻转计数（含 clk）", font=ft, fill="#1F3864")
    dr.text((65, 85), "单位 bit 翻转；Verilator 5.055 零延迟仿真，100 MHz 等效窗口；翻转计数不是功耗", font=fs, fill="#666666")
    left, right, top, bottom = 150, 1500, 155, 610
    maxv = 80000.0
    for tick in range(0, 9):
        yy = bottom - (bottom - top) * tick * 10000 / maxv
        dr.line((left, yy, right, yy), fill="#D9D9D9", width=2)
        dr.text((70, yy - 14), f"{tick * 10}k", font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555", width=3); dr.line((left, bottom, right, bottom), fill="#555", width=3)
    for i, name in enumerate(order):
        val = classes[name]["bit_toggles"]
        x0 = left + 45 + i * 220
        y0 = bottom - (bottom - top) * val / maxv
        dr.rectangle([x0, y0, x0 + 140, bottom], fill=colors[name])
        dr.text((x0 + 8, y0 - 40), f"{val:,}", font=fa, fill="#1F3864")
        dr.text((x0 + 10, bottom + 16), name.replace("_0", ""), font=fs, fill="#222222")
    dr.text((65, H - 42), "数据：hw/results/issue12_activity_power/yosys_varB/activity_summary.json（VCD 公开信号 856 个 / 9,519 bit）", font=fs, fill="#777777")
    p = ASSETS / "issue12_yosys_toggles.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p12 = chart(d)
    ptog = chart_toggles(d)
    y = d["yosys_varB_gate_vcd_20261221"]
    ym = y["mapping"]
    doc = Document(); doc.core_properties.title = "Issue #12 活动率功耗与 clock gating 评估"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #12 · 活动率功耗与 clock gating 评估  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #12"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("活动率驱动的功耗与 clock gating 评估"), 28, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("P4 功耗审计与 Yosys 六类门级 VCD：未实现门控"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#12   ·   P1   ·   area:digital-ic",
                 "基线：origin/main 062edd4（复核；P4/Yosys 数据采集于 f05fdaf）+ P4 归档（Genus 25.12、Innovus 25.12、TT 100 MHz）+ 2026-12-21 Yosys 0.72+34 映射",
                 "日期：2026-12-21（P4 功耗数据为 2026-12-18；2026-12-22 按 rebase 后 main 复核）",
                 "状态：P4 对比与候选分析完成；varB Yosys 映射与六类门级 VCD 功能通过；P4 功耗仍为 4/6 类，未改 RTL"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "P4 同轮 varB 100 MHz TT：综合默认活动率功耗 8.3957 mW；P4 门级 VCD 活动率四个样本为 5.0674（zero）、5.3189（extreme）、5.3641（cancel）、5.6007 mW（random）。vectorless 比 random 高 49.9%，比 zero 高 65.7%。",
        "P4 varB 综合报告里 register 占 68.7%（5.7677 mW）；活动率 random_0 报告里 Sequential 占 90.75%（5.083 mW）。qm/km/vm 三块装载数组 7680 bit，占 9411 个寄存器的 81.6%，只在 ld_en 时写，是 clock gating 首选。按 bit 比例的粗上限约 4.7 mW（vectorless）/4.15 mW（activity random），不能当收益预测。",
        "2026-12-21 补做 varB 的 Yosys SMIC40 映射：55,479 个实例、66 种单元类型，全部在 Liberty 的 1,027 个 cell 中；时序单元 9,413 个（DFFQ 9024、DFFRPQ 388、DFFSQ 1），Liberty 面积 87,285.9582。Verilator 5.055 零延迟门级仿真六类全部 PASS、outputs=256；reset/cont/random/zero/extreme 各 1422 拍、21,910 ns，cancel 1374 拍、21,430 ns。",
        "Yosys 门级 VCD 的公开信号为 856 个、9,519 bit，六类 bit 翻转共 334,022：reset 76,002、cont 76,246、random 75,321、extreme 50,574、cancel 40,139、zero 15,740。这些翻转计数是非签核的活动近似，只覆盖公开信号，不是功耗，没有换算成 mW。",
        "未满足的边界：P4 Innovus 功耗仍只有 random/zero/extreme/cancel 四类，reset、cont 没有 mW；Yosys 网表未跑 Innovus 功耗引擎；未实现门控或门控仿真。P4 功耗是 pre-place、零延迟 VCD 反标，不含 CTS 时钟树和 SDF 毛刺。",
    ]: bullet(doc, t)

    doc.add_heading("1. 数据来源和口径", level=1)
    add_table(doc, ["数据", "工具/条件", "路径"], [
        ["综合默认活动率功耗", "Genus 25.12，TT 1.10V 25°C，100 MHz，无 VCD，默认活动率", "p4-sm40-20261120/synthesis/{ref,varA,varB}/power.rpt"],
        ["P4 门级活动率功耗", "Yosys 零延迟单元模型 → Verilator 跑 P4 映射网表 VCD → Innovus 25.12 反标", "p4-sm40-20261120/power/summary.csv"],
        ["P4 生成脚本", "gate-vcd.sh、tb_power.sv、run-power-sweep.sh、power-sweep.tcl", "p4-sm40-20261120/reproduce/"],
        ["P4 窗口", "第一拍装载到最后一个输出；varB random_0 为 21.91 µs", "power/summary.csv"],
        ["varB Yosys 映射网表", "Yosys 0.72+34 read_slang，memory_map、dfflibmap、abc -liberty，SMIC40 TT 100 MHz", "issue12_activity_power/yosys_varB/netlist_varB_yosys.v"],
        ["varB Yosys 门级 VCD", "Verilator 5.055 --cc --exe --trace + gate_harness.cpp，100 MHz 等效，零延迟", "issue12_activity_power/yosys_varB/vcd/*.vcd"],
        ["翻转计数汇总", "vcd_activity_audit.py 解析上述 VCD", "issue12_activity_power/yosys_varB/activity_summary.json"],
    ], widths=[2.8, 7.0, 6.0], size=7.6)
    caption(doc, "表 1  P4 功耗与 Yosys 门级 VCD 是两套数据；P4 的两类功耗来自不同工具/活动率模型，不能直接相减当作同工具收益。")
    para(doc, "P4 活动率功耗是 pre-place、零延迟门级 VCD 反标，未计 CTS 后的时钟树，也无 SDF 毛刺；它不等同于 post-route 签核功耗。"
              "P4 power/summary.csv 里 varB 100 MHz 四类的 coverage 均为 98.9467%。"
              "本次 Yosys 网表的 VCD 是零延迟功能仿真，只跟踪 Verilator 保留的 856 个公开信号（9,519 bit），不含综合出的匿名门级连线，也没有功率换算。")

    doc.add_heading("2. P4 vectorless 与活动率对比", level=1)
    doc.add_picture(str(p12), width=Cm(15.8))
    caption(doc, "图 1  P4 varB 100 MHz TT：综合默认活动率 8.3957 mW 与四个门级 VCD 样本 5.0674–5.6007 mW 的对比。")
    av = d["activity_driven_innovus_25_12_100mhz"]; vv = d["vectorless_genus_25_12_tt_100mhz"]
    rows = []
    for v in ("ref", "varA", "varB"):
        rows.append([v, f'{vv[v]["total_mw"]:.4f}', f'{av[v]["mean_total_mw"]:.4f}',
                     f'{av[v]["min_total_mw"]:.4f}–{av[v]["max_total_mw"]:.4f}',
                     f'{vv[v]["total_mw"] / av[v]["mean_total_mw"]:.2f}×'])
    add_table(doc, ["方案", "vectorless mW", "活动率均值 mW", "活动率范围 mW", "vectorless/均值"], rows,
              widths=[1.5, 2.7, 2.7, 3.8, 2.6], size=8.4)
    caption(doc, "表 2  三方案 100 MHz TT：vectorless 均比 P4 活动率均值高（ref 1.34×、varA 1.35×、varB 1.57×）。")
    para(doc, "P4 varB 四类明细：zero 5.0674 mW / 111.03 nJ，extreme 5.3189 mW / 116.54 nJ，"
              "cancel 5.3641 mW / 114.95 nJ，random 5.6007 mW / 122.71 nJ。最高与最低相差 0.53 mW（约 10%），"
              "说明 P4 这四类下功耗主要来自固定的时钟/寄存器活动；reset、cont 在 P4 没有功耗样本，不能推广到六类。")
    para(doc, "vectorless 的默认 toggle/static 假设没有按具体输入传播，寄存器时钟引脚的内部功耗占大头，因此 8.3957 mW 高于四个活动率样本。"
              "报“任务功耗”应以活动率样本为主口径，但 P4 数据只有四类。")

    doc.add_heading("3. Yosys SMIC40 映射与六类门级 VCD", level=1)
    para(doc, f"Yosys 0.72+34 用自带的 read_slang 读入 varB RTL（ATTN_QB=10、ATTN_QF=7、ATTN_LUT=4），映射到 SMIC40 TT Liberty。"
              f"网表共 {ym['instances']:,} 个实例、{ym['distinct_cell_types']} 种单元类型，全部在 Liberty 的 {ym['liberty_cells']:,} 个 cell 中；"
              f"时序单元 9,413 个（DFFQ_X0P5M_A9TR40 9024、DFFRPQ_X0P5M_A9TR40 388、DFFSQ_X0P5M_A9TR40 1），Liberty 面积 {ym['area_liberty_units']:,.4f}。"
              "read_slang 有一条 warning：rtl/varB/top_varB.sv:233 asynchronous load value missing for variable '\\nzrow_r'；"
              "ABC 另报告检测到 12 个多输出 cell，映射正常结束。")
    para(doc, "Verilator 5.055 的 --binary --timing 路径在本机编译失败：VM 默认 g++ 4.8.5 不识别生成的 -faligned-new、-fcf-protection=none、-fcoroutines。"
              "实际 VCD 由 Verilator 5.055 以 --cc --exe --trace（不带 --timing）生成 C++ 模型，由 gate_harness.cpp 驱动时钟和窗口；"
              "编译器使用 VCS V-2023.12-SP2 自带的 clang 10.0.0 和 libc++。harness 的逻辑等价于 tb_power.sv，不改 RTL 或网表。")
    order = ["reset_0", "cont_0", "random_0", "extreme_0", "cancel_0", "zero_0"]
    rows = []
    for name in order:
        c = y["classes"][name]
        rows.append([name, "PASS" if c["pass"] else "FAIL", str(c["cycles"]), f'{c["duration_ns"]:,.0f}', f'{c["active_signals"]}/{c["signals"]}',
                     f'{c["bit_toggles"]:,}', f'{c["bit_toggles_excluding_clock"]:,}'])
    add_table(doc, ["类别", "结果", "拍数", "窗口 ns", "活动/总信号", "bit 翻转含 clk", "bit 翻转不含 clk"], rows,
              widths=[1.8, 1.2, 1.2, 1.8, 2.3, 2.6, 2.8], size=8.0)
    caption(doc, "表 3  varB Yosys 门级 VCD 六类结果：全部输出 256 个元素且与 s20260101/*_exp_qb10qf7.hex 一致；clk 自身翻转 4383 次（cancel 4287 次）。")
    doc.add_picture(str(ptog), width=Cm(15.8))
    caption(doc, "图 2  varB Yosys 门级 VCD 六类 bit 翻转计数（含 clk）；翻转计数只描述公开信号的活动，不是功耗。")
    para(doc, "六类 bit 翻转合计 334,022。zero_0 的翻转最少（15,740 bit），与它在 P4 四类里功耗最低一致；"
              "reset_0、cont_0 的翻转高于 random_0，但 P4 没有这两类的 mW 样本，因此只报计数，不推断其功耗。"
              "翻转最多的公开信号：reset/cont/random/extreme 为 c_acc 与 a_acc；cancel 为 a_acc（13,226 bit）与 ld_data（4,085 bit）；zero 为 a_g（1,536 bit）与 ld_addr（1,522 bit）。"
              "完整排名在 activity_summary.json 的 top_signals_by_bit_toggles 中，只覆盖公开信号，不是全部门级节点的功耗排名。")

    doc.add_heading("4. 寄存器占比与 clock gating 候选", level=1)
    t3 = [
        ["P4 varB 综合（vectorless）", "register 5.7677 mW（68.7%），logic 2.6280 mW（31.3%），latch 0"],
        ["P4 varB random_0 活动率", "Sequential 5.083 mW（90.75%），Combinational 0.5179 mW（9.25%），pre-CTS Clock 组 0"],
        ["寄存器规模", "qm/km/vm = 3×256×10 = 7680 bit，占 varB 9411 个寄存器的 81.6%；erow 544、s_row 512、pu_row 272 bit"],
    ]
    add_table(doc, ["视角", "占比与说明"], t3, widths=[4.6, 11.2], size=8.2)
    caption(doc, "表 4  P4 活动率数据的功耗主要集中在寄存器；单 cell 最高功耗只有 u_quant 里一个 OR2（约 0.005 mW 量级），不能据此说组合逻辑是主项。")
    add_table(doc, ["候选", "活动特征", "可能的收益", "代价/风险"], [
        ["qm/km/vm 装载数组", "只在 ld_en 时写；计算期间只读不改", "粗上限 4.7 mW（vectorless）/4.15 mW（random 口径）", "流程为公平对比禁用 ICG；启用会改变面积/时序比较，须整套重跑；需 test mode/scan、复位与使能时序检查"],
        ["erow/s_row/pu_row 行缓冲", "按行写/读", "bit 数小（544/512/272），约 0.3–0.5 mW 级粗估", "行级使能已存在；加 ICG 需处理 bank 占用/释放时序，收益小、验证成本高"],
        ["u_quant/u_exp/乘法器", "随输入变化", "操作数隔离可能减翻转", "关键路径加 mux 会消耗时序余量；P4 组合只占 9.25% 活动率功耗，上限低"],
    ], widths=[3.2, 3.0, 4.0, 5.6], size=7.6)
    caption(doc, "表 5  候选与风险；收益数字只是按 bit 比例的粗上限，不是实现预测。")
    para(doc, "粗上限算法：varB register 总功耗 5.7677 mW × 7680/9411 = 4.707 mW（vectorless）；"
              "活动率 random_0 Sequential 5.083 mW × 7680/9411 = 4.15 mW。实际只能省时钟引脚内部功耗的一部分，"
              "数据翻转和 mux 仍耗电；真正的数字需要 per-hierarchy 功耗报告。")

    doc.add_heading("5. 验收距离与下一步", level=1)
    add_table(doc, ["Issue #12 验收项", "状态"], [
        ["VCD/SAIF 来源、向量、口径可复现", "Yosys 网表口径完成：映射脚本、网表、Liberty 功能模型生成记录、六类 VCD、窗口日志和翻转汇总已入库，向量为 hw/tb/vectors/s20260101；P4 网表原始 VCD 未入库，P4 功耗样本仍只有 4/6 类（缺 reset、cont）"],
        ["vectorless 与活动率结果有对比并解释差异", "P4 部分完成：表 2/图 1 与工具/活动率口径说明；Yosys 网表只有六类翻转计数，没有功耗引擎结果"],
        ["至少给出 clock gating 候选及收益风险", "完成候选表；收益为粗上限，需 per-group 功耗报告定量"],
        ["若门控实现则仿真验证使能/保持/复位", "未实现，本轮不适用"],
    ], widths=[4.6, 11.2], size=8.0)
    caption(doc, "表 6  P4 活动率功耗仍是 4/6 类，reset、cont 只有 Yosys 门级 VCD 翻转计数，因此 Issue #12 保持 open。")
    para(doc, "下一步：在装有 Innovus 25.12 的环境对同一张网表补 reset、cont 两类的功耗反标，得到六类 mW；"
              "在允许 ICG 的实验分支对 qm/km/vm 做一版组级 clock gating，用 Genus 对比面积/时序/功耗并验证使能时序与复位；"
              "同时生成 per-hierarchy 功耗报告替换 bit 比例粗估。")

    doc.add_heading("6. 复现", level=1)
    para(doc, "本机：python hw/flow/collect/vcd_activity_audit.py 写 yosys_varB/activity_summary.json；"
              "python hw/flow/collect/activity_power_audit.py 写 activity_power_audit.json；"
              "python docs/report/issues/build_issue12_report.py 重建本报告。")
    para(doc, "VM（/root/issue12/hw）：yosys -Q -l synth_varB_fast.log synth_varB_fast.ys 生成网表；"
              "read_liberty + write_verilog -noattr 生成 cells-functional.v；"
              "verilator --cc --exe --trace --top-module top_varB 生成 C++ 模型，再用 VCS 自带 clang 10.0.0 与 libc++ 编译；"
              "Vgate +CLK_MHZ=100 +INPUT=<class>_qkv.hex +EXPECTED=<class>_exp_qb10qf7.hex +VCD=<class>.vcd 跑六类。"
              "工程笔记：docs/engineering/21-活动率功耗与时钟门控评估.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("charts", p12, ptog)


if __name__ == "__main__":
    build()
