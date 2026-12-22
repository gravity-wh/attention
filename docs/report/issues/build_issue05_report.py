#!/usr/bin/env python3
"""Build the Issue #5 Word report from hw/results/issue05_reset/reset_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue05_reset" / "reset_audit.json"
OUT = ROOT / "deliverables" / "Issue05_复位与时钟策略_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def timing_chart():
    W, H = 1600, 820
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 23); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 35), "复位同步器：异步断言、同步释放", font=ft, fill="#1F3864")
    x0, x1 = 230, 1500
    # 8 clock cycles as grid; boundaries at ticks
    n = 8; step = (x1 - x0) / n
    for i in range(n + 1):
        x = x0 + i * step
        dr.line((x, 150, x, 700), fill="#E4E8EF", width=2)
        dr.text((x - 8, 705), str(i), font=fs, fill="#777777")
    def y(row): return 205 + row * 150
    dr.text((40, y(0) - 8), "clk（示意）", font=fa, fill="#222")
    # clock square wave
    pts = []
    for i in range(n):
        a = x0 + i * step; b = a + step / 2; c = a + step
        pts += [(a, y(0) + 35), (b, y(0) + 35), (b, y(0) - 25), (c, y(0) - 25)]
    dr.line(pts, fill="#2F5597", width=4)
    # arst_n: low at start, released high at cycle 2.5 (between edges; clock rises at .5)
    dr.text((40, y(1) - 8), "arst_n", font=fa, fill="#222")
    aa = x0 + 2.5 * step
    dr.line([(x0, y(1) + 30), (aa, y(1) + 30), (aa, y(1) - 25), (x1, y(1) - 25)], fill="#C55A11", width=4)
    dr.text((aa + 10, y(1) - 62), "在沿间释放", font=fs, fill="#C55A11")
    # rst_sync_n: low through edges 3.5 and 4.5, rises after 2nd posedge (at 4.5)
    dr.text((40, y(2) - 8), "rst_sync_n", font=fa, fill="#222")
    bb = x0 + 4.5 * step  # posedges at 3.5 and 4.5 after release at 2.5
    dr.line([(x0, y(2) + 30), (bb, y(2) + 30), (bb, y(2) - 25), (x1, y(2) - 25)], fill="#2F5597", width=4)
    dr.text((bb + 10, y(2) - 62), "第二个上升沿后才为 1", font=fs, fill="#2F5597")
    dr.text((70, H - 45), "单元 VCS：async clear、release after 2 edges、mid-txn reset、short pulse、new txn 均 PASS", font=fs, fill="#777777")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue05_reset_timing.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p05 = timing_chart()
    doc = Document(); doc.core_properties.title = "Issue #5 复位与时钟策略"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #5 · 复位与时钟策略  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #5"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("复位与时钟策略"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("异步断言、同步释放、事务中复位与 RDC"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#5   ·   P0   ·   area:digital-ic",
                 "基线：origin/main 062edd4（复核；VCS 数据采集于 f05fdaf）   ·   VCS V-2023.12-SP2_Full64",
                 "日期：2026-12-20；2026-12-22 按 rebase 后 main 复核", "状态：同步器已接入三个 core 顶层；既有 VCS 证据保留，未重跑；STA 未做"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.2, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "本 issue 的 f05fdaf 基线上，改动前 ref/varA/varB 三个顶层和 recip_unit 的 4 个控制块直接使用外部 rst_n；三块 qm/km/vm 装载数组无复位。综合 SDC 仍用 set_false_path -from [get_ports rst_n] 排除了整条复位路径，WNS=0 不能证明复位释放满足 recovery/removal。",
        "本分支新增两级 FF 的 attn_reset_sync（异步断言、同步释放），并已接入三个 core 顶层：外部 rst_n 只接同步器，内部状态机和 recip_unit 改用 rst_sync_n。VCS 单元测例验证了异步清零、两拍释放、事务中复位和短复位脉冲。",
        "2026-12-18 旧基线记录 varB full 616/616 PASS、三方案 smoke 各 12/12 PASS；2026-12-20 在 origin/main f05fdaf 上复跑：ref/varA/varB random/reset/cont 均 PASS、mismatch=0，ref ld=768/lat=9665，varA ld=768/lat=2855，varB ld=528/lat=1423；+MIDRESET PASS（lat=1423, mism=0），复位同步器单元测试 PASS。2026-12-22 rebase 到 main 062edd4 后仅重跑 Python 审计与报告构建，本机无 VCS，未重跑仿真；既有 VCS 日志保留为历史证据。仍缺 Genus recovery/removal STA，因此 #5 保持 open。",
    ]: bullet(doc, t)

    doc.add_heading("1. 当前复位结构", level=1)
    rows = []
    for name, r in d["per_file"].items():
        reset_blocks = (r.get("always_ff_negedge_rst_sync_n", 0) + r.get("always_ff_negedge_rst_n", 0)
                        + r.get("always_ff_negedge_s_axi_aresetn", 0) + r.get("always_ff_negedge_arst_n", 0))
        if reset_blocks == 0 and r["always_ff_posedge_clk_only"] == 0:
            continue
        if r["instantiates_reset_sync"]:
            sync_note = "是（u_rst_sync）"
        elif r.get("always_ff_negedge_s_axi_aresetn", 0):
            sync_note = "无（原始 s_axi_aresetn）"
        elif r.get("always_ff_negedge_arst_n", 0):
            sync_note = "同步器本体"
        else:
            sync_note = "由顶层生成"
        rows.append([name, str(reset_blocks), str(r["always_ff_posedge_clk_only"]), sync_note])
    add_table(doc, ["文件", "内部异步复位块", "posedge clk 无复位块", "同步器"], rows,
              widths=[4.2, 3.4, 3.4, 2.8], size=8.2)
    caption(doc, "表 1  reset_policy_audit.py 的 RTL 扫描结果：三个 core 顶层都已实例化 attn_reset_sync；AXI wrapper 自身仍使用原始 s_axi_aresetn。")
    para(doc, "sdc_blanket_false_path=true：hw/flow/synth/run_syn.sh 生成的 SDC 中有 set_false_path -from [get_ports rst_n]。"
              "当前 main 的 #16 审计确认 s_axi_aclk 与 core.clk 同源直连、仍为单时钟域；AXI wrapper 已合入 main，但其自身 always_ff 使用 posedge s_axi_aclk or negedge s_axi_aresetn，未接入 attn_reset_sync。")

    doc.add_heading("2. 复位契约与已实现的架构", level=1)
    para(doc, "三个 core 顶层的外部复位源为 rst_n（低有效），单一时钟 clk（100 MHz）；AXI wrapper 对外使用同源 s_axi_aclk 与 s_axi_aresetn。"
              "软件可见状态：复位期间 busy=0、done=0、o_vld=0；释放后从 IDLE 开始。三个 core 顶层各放一份 attn_reset_sync，"
              "外部 rst_n 只接同步器，内部状态机与 recip_unit 统一使用同步后的 rst_sync_n。")
    para(doc, "attn_reset_sync：always_ff @(posedge clk or negedge arst_n)；arst_n=0 时两个 FF 清零，"
              "释放后 sync_ff<={sync_ff[0],1'b1}，因此第二个上升沿后 rst_sync_n 才为 1。")
    doc.add_picture(str(p05), width=Cm(15.8))
    caption(doc, "图 1  异步断言、同步释放的时序示意；释放发生在沿间，rst_sync_n 经过两个上升沿才拉高。")
    para(doc, "装载数组 qm/km/vm 继续保持无复位以省面积，但必须遵守先写满再 start 的协议；事务中复位后若要直接开始新任务，需要重新装载，"
              "不能把复位前留下的数组内容当成本次输入。")

    doc.add_heading("3. VCS 单元验证", level=1)
    for t in [
        "上电 arst_n=0：rst_sync_n=0；在沿间释放后，rst_sync_n 等两个 posedge clk 才为 1。SVA p_async_clear 与 p_release_needs_two_edges 通过。",
        "正常事务（数据 0x5A）完成；事务进行中第 2 拍异步拉低 arst_n，rst_sync_n、busy_q、out_valid_q、out_data 立即清零；释放后旧事务没有重新出现。",
        "复位后新事务（数据 0x3C）完成，输出正确。",
        "两个时钟沿之间的 1 ns 短复位脉冲能清除同步链；释放后仍等两个上升沿。",
    ]: bullet(doc, t)
    para(doc, "日志（hw/results/issue05_reset/vcs_sim.log）：[TB PASS] attn_reset_sync release/async-clear/mid-txn reset checks, errors=0；"
              "compile_rc=0，sim_rc=0。单元测例只包含同步器和小事务引擎，不是完整 attention 流水。")
    para(doc, "接入三个顶层后的 VCS 回归：varB full 616/616 PASS（random 200、zero 4、extreme 200、cancel 200、reset 4、cont 8），"
              "worst RMSE 0.003400、max|e| 0.012006、mismatch=0；ref/varA/varB smoke 各 12/12 PASS。"
              "汇总在 hw/results/issue05_reset/regress/。do_reset 的时序不用改：释放后已等两个 posedge，随后先装载 768 拍再 start；只新增了默认不跑的 +MIDRESET=1 分支。"
              "VM 没有 python3，首次 make regress 的向量哈希步骤失败；向量已由 C 模型生成且 fsck 通过，第二次直接仿真成功。")
    para(doc, "顶层 +MIDRESET=1 测试：在首个 o_vld 出现时异步拉低 rst_n，busy/done/o_vld/o_addr/o_data 立即清零；"
              "释放后 5 拍内没有旧结果，随后不重新装载、直接用保留的 qm/km/vm 重跑，lat=1423、mismatch=0。"
              "日志：hw/results/issue05_reset/midreset_vcs.log。")

    doc.add_heading("4. 关闭 #5 的剩余条件", level=1)
    for t in [
        "AXI wrapper 已合入 main（PR #28），其自身寄存器仍由原始 s_axi_aresetn 异步复位，尚未接入 attn_reset_sync；core 内部复位经顶层同步器，但 AXI 事务中复位与协议测试未做，不能沿用本结论。",
        "SDC 需去掉覆盖整条复位路径的 false_path，并对同步器第一级异步复位和第二级到各寄存器的复位释放建立 recovery/removal 检查；需要 Genus 环境重跑。当前重建 VM 没装 Genus，这一步没做。",
        "在 STA 中确认复位树负载与恢复/移除时序；重新评估面积/时序（每个顶层多 2 个同步 FF）。",
    ]: bullet(doc, t)
    doc.add_heading("5. 复现", level=1)
    para(doc, "python hw/flow/collect/reset_policy_audit.py → hw/results/issue05_reset/reset_audit.json。"
              "VCS：vcs -full64 -sverilog -timescale=1ns/1ps attn_reset_sync.sv tb_attn_reset_sync.sv -o simv_rst；./simv_rst。"
              "代码：hw/rtl/common/attn_reset_sync.sv；tb：hw/tb/unit/tb_attn_reset_sync.sv；回归汇总：hw/results/issue05_reset/regress/；"
              "笔记：docs/engineering/20-复位与时钟策略.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("chart", p05)


if __name__ == "__main__":
    build()
