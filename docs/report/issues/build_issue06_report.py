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
OUT = ROOT / "deliverables" / "Issue06_AXI4-Lite协议验证前置审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board():
    W, H = 1600, 880
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 25); fa = ImageFont.truetype(FONT, 21); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 36), "Issue #6：AXI4-Lite 协议验证前置盘点", font=ft, fill="#1F3864")
    dr.text((70, 90), "参考路径、RTL、UVM 和 AXI 信号全部缺失", font=fa, fill="#666666")
    cards = [
        ("attn_axi4_lite_wrap.sv", "不存在", "hw/rtl/axi/"),
        ("axi4_lite_uvm_plan.md", "不存在", "docs/engineering/"),
        ("AXI 命名文件", "0", "RTL + TB"),
        ("UVM 命名文件", "0", "hw/tb"),
        ("AXI 握手信号命中", "0", "awvalid/wstrb/bready…"),
    ]
    for i, (title, val, sub) in enumerate(cards):
        x = 65 + i * 300
        dr.rounded_rectangle([x, 200, x + 270, 450], radius=18, fill="#FFF5F2", outline="#C55A11", width=4)
        dr.text((x + 18, 230), title, font=fs, fill="#333333")
        dr.text((x + 18, 300), val, font=ft if len(val) < 6 else fb, fill="#C55A11")
        dr.text((x + 18, 390), sub, font=ImageFont.truetype(FONT, 17), fill="#777777")
    dr.rounded_rectangle([65, 520, 1535, 790], radius=20, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((105, 550), "结论：BLOCKED / 验证对象缺失", font=fb, fill="#1F3864")
    lines = [
        "main 中没有 AXI4-Lite wrapper、寄存器映射、UVM agent/sequence 或崩溃日志。",
        "awvalid / wvalid / wstrb / bready / arvalid / rvalid 在 RTL/TB 中命中数均为 0。",
        "aclk / aresetn 在 RTL/TB 中命中 0 / 0；现有设计是单时钟 clk 的原生 ld_*/start/done 接口。",
        "VCS V-2023.12-SP2 在 VM 中可用，但当前没有可编译的 AXI/UVM 测试；UVM 库与许可证未验证。",
    ]
    for i, line in enumerate(lines):
        dr.text((105, 615 + i * 38), line, font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue06_axi_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board()
    doc = Document(); doc.core_properties.title = "Issue #6 AXI4-Lite协议验证前置审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(70); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #6"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("AXI4-Lite 协议验证前置审计"), 32, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("条件阻塞：没有 wrapper、寄存器映射或 UVM 测试"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#6   ·   P1   ·   area:digital-ic",
                 "基线：main 98d6393",
                 "日期：2026-12-18", "状态：BLOCKED / 验证对象缺失，未运行 UVM"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "Issue #6 引用的两个对象都不在 main：hw/rtl/axi/attn_axi4_lite_wrap.sv 不存在，docs/engineering/axi4_lite_uvm_plan.md 也不存在；hw/rtl 没有 axi/ 目录。",
        "在 hw/rtl 与 hw/tb 中检索 awvalid、wvalid、wstrb、bready、arvalid、rvalid、uvm、aclk、aresetn，全部 0 条命中；也没有文件名含 uvm 的 testbench。没有 wrapper、寄存器映射和 UVM 环境，无法定位崩溃或运行协议场景。",
        "VCS V-2023.12-SP2 在 VM 中可用，但当前没有可编译的 AXI/UVM 测试；UVM 库和许可证本轮未验证。Issue #6 保持 OPEN，等待前置对象。",
    ]: bullet(doc, t)

    doc.add_heading("1. 盘点结果", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  Issue #6 依赖的 wrapper、计划、AXI/UVM 文件和信号盘点。")
    add_table(doc, ["检查项", "结果"], [
        ["hw/rtl/axi/attn_axi4_lite_wrap.sv 存在", "否"],
        ["docs/engineering/axi4_lite_uvm_plan.md 存在", "否"],
        ["hw/rtl、hw/tb 中文件名含 axi", "0"],
        ["hw/tb 中文件名含 uvm", "0"],
        ["awvalid/wvalid/wstrb/bready/arvalid/rvalid 文本命中", "均为 0"],
        ["aclk / aresetn 文本命中", "0 / 0"],
        ["uvm 文本命中", "0"],
    ], widths=[11.0, 4.8], size=8.6)
    caption(doc, "表 1  axi_verification_audit.py 的只读盘点结果。")
    para(doc, "现有三个方案使用原生 ld_en/ld_sel/ld_addr/ld_data/start/busy/done/o_vld/o_addr/o_data 端口，单时钟 clk；"
              "没有 AXI4-Lite 地址译码、WSTRB、读数据通道或响应通道。此前 #16 的时钟域审计也记录了 aclk=0、AXI RTL 文件=0。")

    doc.add_heading("2. Issue #6 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["测试可在当前 VCS 环境一键运行", "阻塞：没有 testbench"],
        ["AW 先到、W 先到、同时到、B/R 反压、WSTRB、非法地址有通过记录", "未开始：没有 wrapper/寄存器映射"],
        ["busy 期间读写、读计算中寄存器、复位中断、连续事务", "未开始：没有 wrapper/测试"],
        ["AXI 握手稳定性、响应顺序、寄存器副作用断言", "未开始：没有 AXI 信号"],
        ["UVM 崩溃若受许可证或工具限制，说明替代测试边界", "无法判断：无 UVM 文件，无崩溃日志"],
    ], widths=[8.2, 7.6], size=8.2)
    caption(doc, "表 2  Issue #6 的验收项均未满足；本次只记录阻塞和启动条件。")

    doc.add_heading("3. 启动条件", level=1)
    for t in [
        "提供或先实现 hw/rtl/axi/attn_axi4_lite_wrap.sv，或明确一个可用的 AXI4-Lite 包装层；要有完整端口和复位语义。",
        "恢复 docs/engineering/axi4_lite_uvm_plan.md 或同等文档：寄存器/地址映射、写通道行为、busy 期间访问规则、读出计算中寄存器的规则、错误响应规则。",
        "提供原始 UVM testbench/sequence/agent 或最小复现和崩溃日志；若要确认 UVM 工具限制，需要在当前 VCS 上实际加载 UVM 库，不能推测。",
        "确认 aclk/aresetn 是否存在及与 clk 的关系；当前 RTL/TB 未检索到这些信号。",
        "再按 issue 要求补 AW/W 先后、WSTRB、非法地址、B/R 反压、busy 访问、复位中断和连续事务的定向+随机测试及断言。",
    ]: bullet(doc, t)
    doc.add_heading("4. 复现", level=1)
    para(doc, "python hw/flow/collect/axi_verification_audit.py → hw/results/issue06_axi_verification/axi_verification_audit.json。"
              "脚本只读文件系统与 RTL/TB 文本，不生成 AXI RTL，不运行 UVM 或 VCS。")
    doc.add_heading("5. 与当前工具环境的关系", level=1)
    para(doc, "VCS V-2023.12-SP2 在 VM 中可用，Issue #9/#11/#5 已实际编译、仿真通过。"
              "当前分支缺少待测 RTL、寄存器计划和 UVM 测试文件，"
              "UVM 库及许可证尚未验证。要复现或否定“UVM 崩溃”的说法，先要提供原始复现对象。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
