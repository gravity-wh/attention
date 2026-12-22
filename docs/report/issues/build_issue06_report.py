#!/usr/bin/env python3
"""Build the Issue #6 Word report from hw/results/issue06_axi_verification/axi_verification_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue06_axi_verification" / "axi_verification_audit.json"
OUT = ROOT / "deliverables" / "Issue06_AXI4-Lite协议验证_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board(d):
    W, H = 1600, 760
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 22); fs = ImageFont.truetype(FONT, 20); fb = ImageFont.truetype(FONT_BOLD, 24)
    dr.text((65, 34), "Issue #6：AXI4-Lite wrapper 与 VCS 协议回归", font=ft, fill="#1F3864")
    dr.text((65, 84), "三方案 PASS；543 checks/variant，errors=0，sva_fail=0", font=fa, fill="#666666")
    cards = [
        ("VCS PASS", "3 / 3", "ref / varA / varB"),
        ("checks", "543×3", "0 errors"),
        ("SVA fail", "0", "stable hold / order checks"),
        ("场景", "9 类", "AW/W 顺序、B/R 反压、WSTRB、非法地址"),
    ]
    for i, (title, val, sub) in enumerate(cards):
        x = 65 + i * 380
        dr.rounded_rectangle([x, 155, x + 345, 400], radius=18, fill="#F4F7FB", outline="#2F5597", width=4)
        dr.text((x + 18, 180), title, font=fs, fill="#333333")
        dr.text((x + 18, 235), val, font=ft if len(val) < 8 else fb, fill="#1F3864")
        dr.text((x + 18, 335), sub, font=ImageFont.truetype(FONT, 16), fill="#777777")
    dr.rounded_rectangle([65, 440, 1535, 710], radius=18, fill="#F4F7FB", outline="#2F5597", width=3)
    lines = [
        "wrapper: hw/rtl/axi/attn_axi4_lite_wrap.sv；testbench: hw/tb/sys/tb_axi_attn_wrap.sv",
        "寄存器图：CTRL/STATUS/LOAD_ADDR/LOAD_DATA/LAST_OUT_*/OUT_IDX/OUT_DATA/OUT_COUNT/OUT_VALID/LOAD_COUNT",
        "覆盖：AW先到、W先到、同时到、B/R反压、WSTRB、非法地址、busy访问、计算中读、流中复位、连续任务",
        "边界：原 UVM plan / testbench / crash log 不在仓库；本交付是 directed+random 替代测试，不声称复现 UVM 崩溃",
    ]
    for i, line in enumerate(lines):
        dr.text((95, 478 + i * 46), line, font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue06_axi_wrap_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board(d)
    doc = Document(); doc.core_properties.title = "Issue #6 AXI4-Lite协议验证"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #6 · AXI4-Lite 协议验证  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #6"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("AXI4-Lite 协议验证"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("wrapper、寄存器映射与定向+随机 VCS 回归"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#6   ·   P1   ·   area:digital-ic",
                 "基线：main 98d6393",
                 "日期：2026-12-20", "状态：COMPLETE；VCS V-2023.12-SP2；UVM 原文件缺失"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "Issue #6 原先的 hw/rtl/axi/attn_axi4_lite_wrap.sv 与 docs/engineering/axi4_lite_uvm_plan.md 不在 main。本轮补齐 AXI4-Lite wrapper、寄存器映射和 tb_axi_attn_wrap.sv。",
        "VCS V-2023.12-SP2 对 ref、varA、varB 三方案各完成 543 个检查，errors=0、sva_fail=0，status=PASS；三方案的 sva_checks 分别为 7464、4060、3344。",
        "覆盖 AW 先到、W 先到、同时到，B/R 反压，WSTRB 字节使能，非法地址 SLVERR，busy 期间读写，计算中读状态，流中异步复位和连续任务；结果区 OUT_DATA[0..255] 与黄金 expv 逐项一致。",
        "原仓库没有 UVM testbench、plan 或崩溃日志；本轮没有运行 UVM，也不把替代测试说成 UVM 回归。它覆盖的是 wrapper 的 AXI4-Lite 接口与寄存器语义。",
    ]: bullet(doc, t)

    doc.add_heading("1. 实现与接口", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  Issue #6 交付与三方案 VCS 汇总。")
    add_table(doc, ["文件", "作用"], [
        ["hw/rtl/axi/attn_axi4_lite_wrap.sv", "AXI4-Lite slave wrapper；实例化 ATTN_AXI_DUT（默认 top_varB）"],
        ["hw/tb/sys/tb_axi_attn_wrap.sv", "AW/W 顺序、B/R 反压、WSTRB、非法地址、busy/reset 场景与断言"],
        ["hw/flow/sim/axi_regress.sh", "一键编译并运行 ref/varA/varB 的三方案回归"],
        ["hw/results/issue06_axi_verification/axi_wrap/", "VCS 日志、build log、summary.txt、script_run.txt"],
    ], widths=[7.2, 9.0], size=8.0)
    caption(doc, "表 1  Issue #6 新增文件。")

    doc.add_heading("2. 寄存器映射", level=1)
    add_table(doc, ["地址", "名称", "读写语义"], [
        ["0x00", "CTRL", "bit0 START W1P；bit1 SOFT_RST W1P；bit2 CLEAR_DONE W1P"],
        ["0x04", "STATUS", "bit0 busy；bit1 done_sticky；bit2 out_count!=0；bit3 core_o_vld；bit4 core_done"],
        ["0x08", "LOAD_ADDR", "RW；[7:0] 地址；[9:8] 矩阵选择（0=Q,1=K,2=V）"],
        ["0x0C", "LOAD_DATA", "RW；写入触发 ld_en，[15:0] FP16"],
        ["0x10", "LAST_OUT_ADDR", "RO；最近 core o_addr"],
        ["0x14", "LAST_OUT_DATA", "RO；最近 core o_data"],
        ["0x18", "OUT_IDX", "RW；OUT_DATA/OUT_VALID 的 0..255 下标"],
        ["0x1C", "OUT_DATA", "RO；outmem[OUT_IDX]，未有效时为 0"],
        ["0x20", "OUT_COUNT", "RO；最近 START 起捕获的 o_vld 数"],
        ["0x24", "OUT_VALID", "RO；out_seen[OUT_IDX]"],
        ["0x28", "LOAD_COUNT", "RO；复位以来被接受的 LOAD_DATA 写入数"],
    ], widths=[1.5, 2.8, 11.9], size=7.8)
    caption(doc, "表 2  AXI4-Lite 寄存器；未列出的地址返回 SLVERR。W1P 是写 1 产生单周期脉冲。")
    para(doc, "busy=1 时 LOAD_ADDR、LOAD_DATA 和 CTRL.start 写返回 SLVERR，不改状态；STATUS、OUT_COUNT 读正常；"
              "SOFT_RST 可以在 busy 期间使用。WSTRB 按字节合并；未见地址返回 SLVERR。")

    doc.add_heading("3. 协议行为与断言", level=1)
    for t in [
        "AW 和 W 各自有 pending 寄存器：AW 先到、W 先到或同拍都接受；两个都到后执行一次写并产生单拍 BVALID。BVALID/BRESP 在 BREADY=0 时保持。",
        "AR 接受后产生 RVALID；RVALID/RDATA/RRESP 在 RREADY=0 时保持。每次一个 outstanding 事务；响应在相关通道握手后出现。",
        "每次 core o_vld 写 outmem 并增加 out_count；core done 置 done_sticky，CTRL.CLEAR_DONE 清除。写 LOAD_DATA 后产生 ld_en 脉冲并让 LOAD_COUNT 加一。",
        "tb 断言包括 BVALID/BRESP、RVALID/RDATA/RRESP、AWVALID/AWADDR、WVALID/WDATA/WSTRB、ARVALID/ARADDR 的 hold，以及 BVALID/RVALID 必须先有通道握手、BRESP/RRESP 仅 OKAY/SLVERR。",
    ]: bullet(doc, t)

    doc.add_heading("4. VCS 结果", level=1)
    rows = []
    for v in ("ref", "varA", "varB"):
        s = d["regressions"][v]
        rows.append([v, str(s["checks"]), str(s["errors"]), str(s["sva_checks"]), str(s["sva_fail"]),
                     str(s["aw_first"]), str(s["w_first"]), str(s["simul"]), str(s["b_backpressure"]),
                     str(s["r_backpressure"]), str(s["wstrb"]), str(s["illegal"]), s["status"]])
    add_table(doc, ["DUT", "checks", "errors", "sva_checks", "sva_fail", "AW先", "W先", "同拍", "B反压", "R反压", "WSTRB", "非法", "状态"], rows,
              widths=[0.9, 0.8, 0.8, 1.0, 0.8, 0.7, 0.7, 0.7, 0.8, 0.8, 0.8, 0.8, 0.9], size=6.5)
    caption(doc, "表 3  VCS V-2023.12-SP2 的 AXI4-Lite 回归汇总。AW/W 顺序计数覆盖 1806 次写入。")
    para(doc, "验证的副作用链：LOAD_COUNT 0→770（2 次 WSTRB 写 + 768 次装载）；start 后 busy=1；完成后 done_sticky=1，"
              "CLEAR_DONE 后为 0；OUT_COUNT=256，OUT_DATA[0..255] 与 expv 逐项一致。"
              "流中异步复位后 STATUS/OUT_COUNT 清零；不重装输入再次 START，OUT_COUNT 回到 256。")

    doc.add_heading("5. 场景覆盖与 UVM 边界", level=1)
    add_table(doc, ["场景", "证据"], [
        ["AW 先到 / W 先到 / 同时到", "aw_first=785, w_first=504, simul=517；全部响应正确"],
        ["B 反压 / R 反压", "BREADY 延迟 148 次、RREADY 延迟 1 次；bvalid/rvalid 与 payload 保持"],
        ["WSTRB / 非法地址", "3 次部分字节写，读回 0x55/0x155/0xAB34；4 次非法/忙时访问返回 SLVERR"],
        ["busy 期间读写 / 计算中读", "STATUS.busy=1 时读 STATUS/OUT_COUNT 成功；写 LOAD_ADDR/CTRL.start 返回 SLVERR"],
        ["复位中断 / 连续任务", "计算中 aresetn=0 后状态清零；不重装输入重启，OUT_COUNT=256"],
        ["UVM 原回归", "无 UVM plan/testbench/崩溃日志；未运行，未复现。替代测试只覆盖 wrapper AXI 边界"],
    ], widths=[4.5, 11.5], size=7.8)
    caption(doc, "表 4  验收场景与可追溯证据；UVM 的覆盖边界单独说明。")

    doc.add_heading("6. 复现", level=1)
    para(doc, "cd hw && bash flow/sim/axi_regress.sh（或 make axi）。脚本按 config/variants.mk 取 QB/QF/LUT，"
              "编译三个方案并运行 tb_axi_attn_wrap.sv；seed=20261220，向量 s20260101。"
              "python flow/collect/axi_verification_audit.py 生成审计 JSON。")
    para(doc, "日志与汇总：hw/results/issue06_axi_verification/axi_wrap/；报告生成："
              "docs/report/issues/build_issue06_report.py。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
