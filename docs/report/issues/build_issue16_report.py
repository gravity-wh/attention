#!/usr/bin/env python3
"""Build the Issue #16 Word report from hw/results/clock_domain_audit.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_issue03_report import (BLUE, GREY, NAVY, ORANGE, add_table, bullet,
                                  caption, footer_page_field, para, rule, set_font)

ROOT = Path(__file__).resolve().parents[3]
JSON = ROOT / "hw" / "results" / "clock_domain_audit.json"
OUT = ROOT / "deliverables" / "Issue16_异步FIFO-CDC不立项审计_报告.docx"


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    doc = Document()
    doc.core_properties.title = "Issue #16 异步 FIFO/CDC 不立项审计"
    doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8)
        sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #16 · 异步 FIFO-CDC 不立项审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80)
    set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25)
    set_font(p.add_run("Issue #16"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8)
    set_font(p.add_run("异步 FIFO / CDC：不立项审计"), 32, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
    set_font(p.add_run("单时钟域下的 reset RDC 审计"), 20, False, BLUE)
    rule(doc)
    for line in [
        "仓库：github.com/gravity-wh/attention",
        "对应 Issue：#16   ·   P2   ·   area:digital-ic",
        "基线：main c635d39（rebase 后）   ·   审计对象：hw/rtl/**/*.sv（12 个文件）+ attn_ports.svh + varB constraints.sdc",
        "日期：2026-12-18；2026-12-22 按 rebase 后 main 更新",
        "结论：没有独立时钟域，不实现异步 FIFO；仅保留 reset RDC 审计",
    ]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5)
        set_font(pp.add_run(line), 11.3, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    para(doc, "当前 main 没有独立时钟域。AXI4-Lite wrapper 已合入，但其 s_axi_aclk 直接驱动 "
              "u_core.clk，wrapper 与 core 共用同一时钟；attn_sync_fifo 和 attn_out_ctrl 也由单一时钟驱动。"
              "Issue #16 写明：无独立时钟时只保留 reset RDC 审计、不实现异步 FIFO。因此本报告不新增 RTL，"
              "结论是：不立项异步 FIFO。")
    for t in [
        "顶层端口契约的时钟名是 clk；RTL 中 clock 标识符为 clk 与 s_axi_aclk。wrapper 的唯一 always_ff 由 s_axi_aclk 驱动，并通过 .clk(s_axi_aclk) 直接驱动 core，二者同域。",
        "11 个 always_ff：3 个 posedge clk（装载数组，无复位）、7 个 posedge clk or negedge rst_n、1 个 posedge s_axi_aclk or negedge s_axi_aresetn（AXI wrapper）。",
        "SDC 只有一条 create_clock clk（10.0000 ns）；无 clock group、无第二时钟、无 generated clock。",
        "main 已包含 hw/rtl/axi/attn_axi4_lite_wrap.sv；s_axi_aclk 不是独立时钟，而是 core.clk 的同源直连，因此不产生 CDC 路径。",
    ]:
        bullet(doc, t)

    doc.add_heading("1. 时钟关系契约", level=1)
    add_table(doc, ["检查项", "审计值", "判定"], [
        ["port contract 时钟名", "clk（顶层契约）", "单时钟域"],
        ["RTL 标识符含 clk", "clk、s_axi_aclk", "wrapper 与 core 共用时钟"],
        ["s_axi_aclk / s_axi_aresetn 出现", "3 / 4", "仅 AXI wrapper 接口信号，无独立时钟域"],
        ["AXI RTL 文件", "1：hw/rtl/axi/attn_axi4_lite_wrap.sv", "已合入 main；.clk(s_axi_aclk) 驱动 core"],
        ["always_ff 总数", "11：3 个 posedge clk / 7 个 posedge clk or negedge rst_n / 1 个 posedge s_axi_aclk or negedge s_axi_aresetn", "全部同源同步时钟"],
        ["SDC create_clock", "1 条：create_clock -name clk -period 10.0000 [get_ports clk]", "无 clock group"],
    ], widths=[4.2, 8.0, 4.3], size=8.4)
    caption(doc, "表 1  源审计与 SDC 证据；由 hw/flow/collect/clock_domain_audit.py 生成。")
    para(doc, "契约：core 顶层仍只接收单一时钟 clk（目标 100 MHz，周期 10 ns）。AXI4-Lite wrapper "
              "对外使用 s_axi_aclk，并将同一信号直接接到 u_core.clk；wrapper 内部唯一时序块也由 "
              "s_axi_aclk 上升沿触发。全设计因此只有一个同步时钟域；没有 generated clock、门控时钟或"
              "独立外部异步接口时钟。没有跨时钟域数据传递，也就不需要异步 FIFO、Gray 指针或 2FF synchronizer。")

    doc.add_heading("2. 保留的 reset RDC 审计", level=1)
    for t in [
        "异步断言、未同步释放：7 个 core/common 状态或控制块使用 posedge clk or negedge rst_n，rst_n 直接异步复位；AXI wrapper 另有 1 个块使用 posedge s_axi_aclk or negedge s_axi_aresetn，并把 core_rst_n = s_axi_aresetn & ~soft_reset_q 送入 core.rst_n。RTL 中没有 reset synchronizer；复位在时钟沿附近释放仍有 recovery/removal 风险。",
        "SDC 把复位路径从时序检查中排除：hw/flow/synth/run_syn.sh:122 生成 set_false_path -from [get_ports rst_n]，所以 WNS=0 不能证明复位释放时序安全。这一项是 Issue #4/#5 的输入，不是本 issue 的 CDC 通过。",
        "三块装载数组无复位：top_ref.sv:136、top_varA.sv:219、top_varB.sv:220 的 always_ff @(posedge clk) 只在 ld_en 时写 qm/km/vm；attn_ports.svh:18 约定先装载再 start。上电未写就读会 X，属于 Issue #5/#2 的未初始化读防护。",
        "边界：这是源级审计，不是 CDC 综合/STA；当前没有异步数据通路，没有 CDC 结构可跑。后续只在 Issue #5 做 reset synchronizer 和 recovery/removal 约束。",
    ]:
        bullet(doc, t)
    doc.add_heading("3. 验收对照", level=1)
    add_table(doc, ["Issue #16 验收项", "本报告结论"], [
        ["时钟契约文档存在，不把同源时钟误判为 CDC", "满足：本文 §1 + clock_domain_audit.json；always_ff_posedge_clocks=[clk,s_axi_aclk]，axi_wrapper_connects_core_clk_to_s_axi_aclk=true，single_clock_domain=true"],
        ["CDC 结构通过审查，约束与同步器位置一致", "N/A：没有 CDC 结构、没有同步器；SDC 只有一条 create_clock，没有 clock group"],
        ["异步读写/满空/复位/指针回绕测试通过", "不适用：无异步 FIFO 可测，按第 4 条不实现"],
        ["无独立时钟时只保留 reset RDC 审计，不实现异步 FIFO", "满足：§2 四条 reset 风险已记录；本 issue 新增 RTL = 0"],
    ], widths=[6.6, 9.9], size=8.4)
    caption(doc, "表 2  Issue #16 验收：前三条在无独立时钟下结案为 N/A，第四条为实际交付。")

    doc.add_heading("4. 复现与重开条件", level=1)
    para(doc, "复现：python hw/flow/collect/clock_domain_audit.py；输出 hw/results/clock_domain_audit.json。"
              "关键结果：clock_names_from_port_contract=[clk]，always_ff_total=11，"
              "always_ff_posedge_clk_only=3，always_ff_posedge_clk_or_negedge_rst_n=7，"
              "always_ff_posedge_s_axi_aclk_or_negedge_s_axi_aresetn=1，aclk_mentions=3，"
              "aresetn_mentions=4，axi_rtl_files=[hw/rtl/axi/attn_axi4_lite_wrap.sv]，"
              "axi_wrapper_connects_core_clk_to_s_axi_aclk=true，single_clock_domain=true。")
    para(doc, "重开条件（任一）：顶层出现第二个独立时钟输入；出现异步跨域信号；AXI wrapper 声明独立于 "
              "core.clk 的时钟域；控制器要求跨时钟域。当前 AXI wrapper 已进入 main，但 s_axi_aclk 与 "
              "core.clk 直连共用；达到上述条件前不实现异步 FIFO。下一步只做 Issue #5 的 "
              "reset synchronizer / recovery-removal 约束。")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    build()
