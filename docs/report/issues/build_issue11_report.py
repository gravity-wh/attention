#!/usr/bin/env python3
"""Build the Issue #11 Word report from hw/results/fixed_point_bounds_audit.json."""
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
JSON = ROOT / "hw" / "results" / "fixed_point_bounds_audit.json"
OUT = ROOT / "deliverables" / "Issue11_定点范围与不变量审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def required_bits(magnitude: int, signed: bool) -> int:
    if magnitude == 0:
        return 1
    if signed:
        n = 1
        while (1 << (n - 1)) - 1 < magnitude:
            n += 1
        return n
    return magnitude.bit_length()


def chart(d):
    c = d["configs"]["varA/varB"]
    items = [
        ("QK 乘积", c["qk_product_max"], required_bits(c["qk_product_max"], True), 20),
        ("S", c["S_max_s32"], required_bits(c["S_max_s32"], True), 32),
        ("d", c["d_max_s32"], required_bits(c["d_max_s32"], True), 32),
        ("T", c["T_range"][1], required_bits(c["T_range"][1], False), 21),
        ("R", c["R_range"][1], required_bits(c["R_range"][1], False), 25),
        ("p", c["p_range"][1], required_bits(c["p_range"][1], False), 17),
        ("P·V 乘积", c["pv_product_abs_max"], required_bits(c["pv_product_abs_max"], True), 27),
        ("P·V 和", c["pv_sum_abs_max"], required_bits(c["pv_sum_abs_max"], True), 64),
        ("y", c["y_abs_max"], required_bits(c["y_abs_max"], True), 32),
    ]
    W, H = 1550, 980
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 19)
    dr.text((60, 34), "varA/varB（QB=10,QF=7）：必要位宽 vs RTL 已声明位宽", font=ft, fill="#1F3864")
    dr.text((60, 86), "必要位数按最大绝对值求最小可表示位宽；余量为 已声明−必要", font=fs, fill="#666666")
    left = 260; right = 1490; top = 140; rowh = 85
    maxb = 68
    for i, (name, mag, need, decl) in enumerate(items):
        y = top + i * rowh
        dr.text((60, y + 8), name, font=fa, fill="#222")
        xw = (right - left) / maxb
        dr.rectangle([left, y + 6, left + decl * xw, y + 36], fill="#C8D3E6")
        dr.rectangle([left, y + 42, left + need * xw, y + 62], fill="#2F5597")
        dr.text((left + decl * xw + 8, y + 4), f"{decl}", font=fa, fill="#1F3864")
        dr.text((left + need * xw + 8, y + 40), f"{need}", font=fs, fill="#C55A11")
    dr.text((60, H - 55), "蓝条=必要位宽，浅条=声明位宽；T/R/p/PV 乘积等几项正好贴边，说明选型不是随意留大", font=fs, fill="#777777")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue11_fixedpoint_bits.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p, items


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p11, items = chart(d)
    doc = Document(); doc.core_properties.title = "Issue #11 定点范围与不变量审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #11 · 定点范围与不变量审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #11"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("定点范围与不变量"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("位宽上界、原语穷举、顶层 SVA 与约束随机"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#11   ·   P1   ·   area:digital-ic",
                 "基线：origin/main f05fdaf + issue-11（rebase）   ·   VCS V-2023.12-SP2_Full64",
                 "日期：2026-12-20", "状态：算术边界、原语穷举、顶层 SVA 与约束随机均完成"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.2, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "题面合法 FP16 输入下，ref（QB=16,QF=13）与 varA/varB（QB=10,QF=7）的每一级中间量都能装进 RTL 声明的位宽，没有溢出或静默回绕。",
        "S 最大 4,194,304，d 最大 8,388,608；e∈[0,65536] 存 17 位，T∈[65536,1,048,576] 存 21 位；R∈[2^20,2^24] 存 25 位，p≤65536 存 17 位；varA/varB 的 P·V 单项乘积最大 33,554,432，存 signed 27 位。",
        "Python 逐点检查了 exp2 的全部 n<16 区间（726,821 个 d），T 的全部 983,041 个值，FP16→s10.7 的全部 65,536 个码型；VCS 小测例的 exp2 扫描与 recip 边界+2000 个随机 T 全部通过。",
        "顶层验证结果：tb_attn.sv 在 ld_en 时检查 ld_sel、ld_data 有限且 |x|≤2；在 o_vld 时检查输出地址与有限性。+INJECT_BAD_LD (+Inf) 与 +INJECT_RANGE_LD (3.0) 均触发 [SVA FAIL]；三方案六类 smoke 18/18、+SVA_STRESS=4 15/15 通过。检测属于顶层仿真断言，不新增硬件 error 引脚。",
    ]: bullet(doc, t)

    doc.add_heading("1. 位宽上界推导", level=1)
    para(doc, "浮点输入先量化为 signed QB 位整数，范围 [-2^(QB-1), 2^(QB-1)-1]。QKᵀ 的单项乘积最大 2^(2QB-2)，"
              "16 项累加最大 2^(2QB+2)，在 64 位累加器中。换算到 s32.16：")
    para(doc, "QB=16,QF=13：16×2^30=2^34，右移 2×13+2−16=12 位，得 S_max=2^22=4,194,304。\n"
              "QB=10,QF=7：16×2^18=2^22，右移 2×7+2−16=0 位，得 S_max=2^22=4,194,304。", size=10.0)
    para(doc, "d=max−S ∈ [0, 8,388,608]。exp2 的 t=RNE(d·log2e)，n=t>>16；n≥16 直接输出 0。"
              "T 最小 65,536（d=0 的项必为 65,536），最大 16×65,536=1,048,576。"
              "R=RNE(2^40/T) ∈ [2^20,2^24]，25 位无符号装得下，quo[24:0]+1 最大 2^24。"
              "p=RNE(e·R>>24) 最大 65,536，存 17 位无符号。")
    para(doc, "varA/varB 的 P·V 单项 pv_p 宽 17+QB=27 位有符号；P≤65,536、V∈[-512,511]，"
              "乘积绝对值 ≤65,536×512=33,554,432；signed 26 位上限 33,554,431 差 1，所以必须 27 位且足够。"
              "16 项和 ≤2^29=536,870,912，进 64 位累加器；y=和>>10 最大 524,288，在 signed 32 位内。")
    add_table(doc, ["信号", "varA/varB 最大幅度", "必要位宽", "RTL 声明", "余量"], [
        [n, str(mag), str(need), str(decl), str(decl - need)] for n, mag, need, decl in items
    ], widths=[3.0, 4.0, 2.0, 2.0, 1.6], size=8.2)
    caption(doc, "表 1  varA/varB（QB=10,QF=7）位宽核算；必要位数按最大值能表示的最小 signed/unsigned 位宽计算。")
    doc.add_picture(str(p11), width=Cm(16.2))
    caption(doc, "图 1  必要位宽与 RTL 声明位宽；T、R、p、P·V 乘积四项贴边，说明位宽选择来自上界而不是随意留大。")

    doc.add_heading("2. 原语穷举结果", level=1)
    add_table(doc, ["检查对象", "范围 / 数量", "结果"], [
        ["exp2_unit 整数模型", "d=0..726,820，726,821 个点；另测 n≥16 边界与 d=-1", "e 最大 65,536，单调不增，d=0 时 65,536；n≥16 输出 0；PASS"],
        ["recip_unit RNE 规则", "T=65,536..1,048,576，983,041 个值", "R∈[1,048,576, 16,777,216]，全部在 25 位内；PASS"],
        ["recip 逐位长除法交叉核对", "20,007 个 T（边界+确定性抽样）", "与 RNE(2^40/T) 完全一致；PASS"],
        ["fp16_quant 码型", "全部 65,536 个 16 位码型（QB=10,QF=7）", "输出全部在 signed 10 位内，无回绕"],
    ], widths=[4.0, 5.7, 6.8], size=8.0)
    caption(doc, "表 2  fixed_point_bounds_audit.py 的结果；这是整数模型穷举，不是形式化工具证明。")

    doc.add_heading("3. VCS 边界测试", level=1)
    para(doc, "tb_fixed_point_bounds.sv 直接实例化 exp2_unit 与 recip_unit：exp2 扫描 d=0..726,820 并检查输出范围、单调性、n≥16 为 0、d=-1 防御分支；"
              "recip 检查 65,536、65,537、131,072、524,288、1,048,576 以及 2,000 个确定性随机 T 的 r_out，并测试 T=0 返回 0 且不挂起。")
    para(doc, "日志（hw/results/issue11_fixedpoint_bounds/vcs_sim.log）：[PASS] exp2 range/monotonic/tail: 726821 d values checked；"
              "[PASS] recip boundary + 2000 random T values (expect rne_recip)；[TB PASS] fixed_point_bounds errors=0。compile_rc=0，sim_rc=0。")

    doc.add_heading("4. 顶层 SVA 与约束随机", level=1)
    para(doc, "在 hw/tb/sys/tb_attn.sv 中增加顶层端口断言：ld_sel<=2、ld_addr<256、ld_data 有限且 |x|≤2.0、o_addr<256、o_data 有限；"
              "汇总行增加 sva_checks、sva_fail、sva_stress，status 要求任务失败与 SVA 失败均为 0。+SVA_STRESS=N 随机生成合法有限 FP16（exp 0..15 或精确 ±2.0），"
              "只检查断言/握手/顺序；+INJECT_BAD_LD 注入 16'h7c00 (+Inf)，+INJECT_RANGE_LD 注入 16'h4200 (+3.0) 作为负向对照。")
    add_table(doc, ["测试", "ref", "varA", "varB"], [
        ["六类 smoke（N=1）", "6/6 PASS，sva_fail=0", "6/6 PASS，sva_fail=0", "6/6 PASS，sva_fail=0"],
        ["+SVA_STRESS=4（含 1 个原任务）", "5/5 PASS，checks=17920，sva_fail=0", "5/5 PASS，checks=17920，sva_fail=0", "5/5 PASS，checks=17920，sva_fail=0"],
        ["+INJECT_BAD_LD (+Inf)", "status=FAIL，sva_fail=2", "status=FAIL，sva_fail=2", "status=FAIL，sva_fail=2"],
        ["+INJECT_RANGE_LD (3.0)", "status=FAIL，sva_fail=1", "status=FAIL，sva_fail=1", "status=FAIL，sva_fail=1"],
    ], widths=[4.2, 3.6, 3.6, 3.6], size=7.6)
    caption(doc, "表 3  VCS V-2023.12-SP2 顶层 SVA 实测；负向注入的 FAIL 是预期检测结果，不是回归失败。")
    para(doc, "日志在 hw/results/issue11_fixedpoint_bounds/：smoke/ 下 18 个六类日志，*_stress.log、*_inject.log、*_range.log 与 sva_stress_matrix.txt。"
              "本轮已 rebase 到 origin/main f05fdaf 并重跑：ref/varA 使用 Q_PRELOAD_ROWS=16，varB 使用 1；varB 预装载 528 拍，"
              "其余 Q 行在 run_task 中流式补装；SVA 同时覆盖预装载与流式装载两段，数值判据不变。")

    doc.add_heading("5. 越界防护与边界说明", level=1)
    for t in [
        "已有防护：fp16_quant 用 attn_sat 饱和到 QB 范围；exp2 d_fx<0 强制 t=0、n≥16 输出 0；recip t_sum==0 输出 0；p_sat 限制 pr_c 在 [0,65536]。",
        "顶层 SVA 检测：非有限 FP16（ex=31）与有限但超出 |x|≤2 的输入在装载 posedge 立即报 [SVA FAIL] 并把 status 置 FAIL，不再静默进入量化饱和路径；输出也检查非有限。",
        "边界：不新增硬件 error 引脚，检测发生在仿真断言层；RTL 数值/端口未改。原语级验证仍是整数模型、穷举与 VCS 断言，没有正式形式化工具输出。",
    ]: bullet(doc, t)
    doc.add_heading("6. 复现", level=1)
    para(doc, "python hw/flow/collect/fixed_point_bounds_audit.py → hw/results/fixed_point_bounds_audit.json。"
              "VCS：vcs -full64 -sverilog -timescale=1ns/1ps +incdir+. attn_pkg.sv exp2_unit.sv recip_unit.sv tb_fixed_point_bounds.sv -o simv_fp；./simv_fp。"
              "工程笔记：docs/engineering/19-定点范围与不变量.md；数据：hw/results/fixed_point_bounds_audit.json；日志：hw/results/issue11_fixedpoint_bounds/。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("chart", p11)


if __name__ == "__main__":
    build()
