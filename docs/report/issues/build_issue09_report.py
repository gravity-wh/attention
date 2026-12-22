#!/usr/bin/env python3
"""Build the Issue #9 Word report from hw/results/issue09_sync_fifo/fifo_analysis.json."""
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
JSON = ROOT / "hw" / "results" / "issue09_sync_fifo" / "fifo_analysis.json"
OUT = ROOT / "deliverables" / "Issue09_反压与同步FIFO_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def chart(d):
    rows = [r for r in d["depth_table"] if r["width_bits"] == 24]
    W, H = 1500, 760
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 36); fa = ImageFont.truetype(FONT, 24); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 35), "同步 FIFO 的寄存器面积下限（WIDTH=24）", font=ft, fill="#1F3864")
    dr.text((70, 90), "SMIC40 TT DFFQ_X1M 4.0698 µm²；仅数据+计数器，不含 mux/控制", font=fs, fill="#666666")
    dr.text((70, 120), "varB 口径：main f05fdaf，1951 拍 = 预装载 528 + 计算 1423；百分比沿用 varB tt 面积", font=fs, fill="#666666")
    left, right, top, bottom = 150, 1400, 170, 610
    maxv = 450.0
    for tick in [0, 100, 200, 300, 400]:
        yy = bottom - (bottom - top) * tick / maxv
        dr.line((left, yy, right, yy), fill="#D9D9D9", width=2)
        dr.text((70, yy - 14), str(tick), font=fs, fill="#666666")
    dr.line((left, top, left, bottom), fill="#555", width=3); dr.line((left, bottom, right, bottom), fill="#555", width=3)
    for i, r in enumerate(rows):
        x0 = left + 130 + i * 380
        y0 = bottom - (bottom - top) * r["dff_area_lower_bound_um2"] / maxv
        dr.rectangle([x0, y0, x0 + 220, bottom], fill="#2F5597")
        dr.text((x0 + 45, y0 - 44), f'{r["dff_area_lower_bound_um2"]:.2f}', font=fa, fill="#1F3864")
        dr.text((x0 + 30, bottom + 20), f'DEPTH={r["depth"]}', font=fa, fill="#222")
        dr.text((x0 + 10, bottom + 52), f'{r["dff_area_lower_bound_pct_varB_tt"]:.3f}% varB', font=fs, fill="#666666")
    dr.text((70, H - 45), "完整结果缓存 256×24 bit：6144 bit，面积下限 25,004.85 µm²（34.11%），未画入图中", font=fs, fill="#C55A11")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue09_fifo_area.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    p09 = chart(d)
    doc = Document(); doc.core_properties.title = "Issue #9 反压与同步 FIFO"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec)
        sec.footer.paragraphs[0].runs[0].text = "Issue #9 · 反压、skid buffer 与同步 FIFO  ·  "
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(80); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #9"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("反压、skid buffer 与同步 FIFO"), 32, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("补齐 valid/ready 语义，并用 VCS 覆盖随机停顿"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#9   ·   P1   ·   area:digital-ic",
                 "基线：main f05fdaf（varB 1951 = 528 预装载 + 1423 计算）   ·   VCS V-2023.12-SP2_Full64",
                 "日期：2026-12-21", "范围：同步 FIFO 模块与单元验证；wrapper 后由 PR #28 合入 main，FIFO 尚未接入 top/AXI"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.2, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "本 issue 的 f05fdaf 基线上，core 没有反压：核心只有 o_vld，没有 o_ready；ld_en 由装载方控制，也没有 ready。main f05fdaf 只在测试平台实现 Q 流式重叠装载，没有改变这个接口边界。PR #28 后续已把 attn_axi4_lite_wrap.sv 合入 main，但它位于 core 外围，没有接入本 FIFO；集成测试未做。如果下游可能停顿，有限 FIFO 只能吸收有上限的停顿。",
        "main f05fdaf 的 VCS random N=1 实测：varB 预装载 528 拍（K、V 各 256 拍，Q 首行 16 拍），纯计算 1423 拍，端到端 1951 拍；其余 15 行 Q（240 个元素）在计算期间流式补装。ref/varA 仍预装 16 行 Q，实测 ld=768；旧归档 2191 拍不再作为当前口径。",
        "本分支交付参数化同步 FIFO（WIDTH/DEPTH），队头直接输出。VCS 对 DEPTH=2 和 4 运行了定向用例与 4000 拍随机反压，带 scoreboard 与 SVA；两个深度均 PASS、errors=0。",
        "深度规则：下游最多停 L 拍、上游不停时，至少需要 D ≥ L。深度 4 能吸收 4 拍突发；24 bit 宽时寄存器面积下限约 402.9 µm²（varB tt 的 0.550%，不含 mux/控制）。",
        "若 AXI 主机无限期不消费，深度 4 等小深度会溢出；通用持续流也没有有限深度方案，必须把 out_ready 传回核心或冻结 C 级。本任务单次最多 256 个输出，D=256 可存完整结果，是有限但高代价的备选：256×24 bit 的寄存器面积下限约 25,005 µm²，占 varB tt 面积的 34.11%（未综合）。若输出可超过 256 个或要求持续流，仍须 ready 反压或冻结。",
    ]: bullet(doc, t)

    doc.add_heading("1. valid/ready 边界", level=1)
    add_table(doc, ["边界", "f05fdaf 基线 RTL", "问题", "建议"], [
        ["装载 → qm/km/vm", "ld_en/ld_sel/ld_addr/ld_data；无 ld_ready", "装载方不能暂停时会丢数据；当前 loader 自己控制 ld_en", "loader 可停则不加 FIFO；否则装载口加 FIFO 并由 ld_ready 反压"],
        ["核心 → 输出", "o_vld/o_addr/o_data；无 o_ready", "下游不接收时无法停核心；done 与最后一拍 o_vld 同拍", "加 out_ready；FIFO 满时冻结 C 级或让核心暂停发射"],
        ["输出 → AXI 寄存器", "本 issue 基线 f05fdaf 没有 AXI wrapper；PR #28 已合入 attn_axi4_lite_wrap.sv", "FIFO 尚未接入 wrapper；接受条件与 aresetn 的集成测试未做", "用 out_ready 接 wrapper 的接受条件，再跑协议测试与六类回归"],
        ["反压传播", "没有", "只有 FIFO 而没有上游 ready 时，只能保证有界停顿", "把 ready 传回核心，或明确写下主机最大停顿拍数"],
    ], widths=[2.9, 3.6, 4.5, 5.5], size=7.8)
    caption(doc, "表 1  本 issue 基线 f05fdaf 的三段边界与建议。AXI wrapper 后由 PR #28 合入 main，但 FIFO 尚未接入，集成项没有验证结论。")

    doc.add_heading("2. 同步 FIFO 语义与时序", level=1)
    para(doc, "端口：clk、rst_n；in_valid/in_ready/in_data；out_valid/out_ready/out_data。"
              "in_ready=(count<DEPTH)，out_valid=(count!=0)；仅在 in_valid&&in_ready 的上升沿写入，"
              "仅在 out_valid&&out_ready 的上升沿消费。队满时 in_ready=0，上游保持 in_valid/data 稳定；"
              "下游停顿时 out_data 保持稳定。")
    para(doc, "实现是移位寄存器 FIFO：mem[0] 为队头，pop 时余下元素前移；深度小（2~4）时逻辑简单，"
              "没有环形指针回绕的角落。写空 FIFO 后下一拍 out_valid 拉高，out_data 即该元素；"
              "写握手到 out_valid 为 1 拍，空到首字为 1 拍，稳态吞吐 1 元素/拍。rst_n 异步低有效，"
              "复位时 count=0、out_valid=0，并清空 mem。")
    para(doc, "逐拍语义（每格 1 拍；第 1 拍写入 D0，第 2 拍可见，第 3 拍 out_ready 消费）：", size=9.5)
    add_table(doc, ["拍", "in_valid", "in_ready", "out_valid", "out_ready", "事件"], [
        ["0", "0", "1", "0", "–", "复位释放，空"],
        ["1", "1", "1", "0", "–", "写入 D0（握手）"],
        ["2", "0", "1", "1", "0", "out_data=D0，下游停顿，保持"],
        ["3", "0", "1", "1", "1", "消费 D0（握手），下一拍空"],
    ], widths=[1.1, 1.8, 1.8, 1.9, 1.9, 4.0], size=7.8)
    caption(doc, "表 2  空→写→停→读的逐拍语义；stall 时 out_valid/out_data 不变。")

    doc.add_heading("3. 深度计算", level=1)
    para(doc, "varB 纯计算 1423 拍输出 256 个元素，计算窗口平均 0.18 个/拍；按端到端 1951 拍计算平均为 0.13 个/拍。"
              "峰值取 1 个/拍（零组跳过的行更密集）。"
              "下游停 L 拍、上游无法暂停、FIFO 初态为空时，最多积压 min(256, L) 个元素，因此 D ≥ L。"
              "这是按峰值算的最坏情况，不用平均值。RTL 的 DEPTH 可为任意正整数，L≥1 时真实最小值为 D=L"
              "（如 L=3 时 D=3，L=5 时 D=5）；L=0 无需缓冲。表 3 给出按 2 的幂向上取整后的建议深度，不是最小值。")
    add_table(doc, ["主机最大停顿 L（拍）", "建议深度 D（向上取 2 的幂）", "说明"], [
        ["0–1", "1", "吸收 1 拍寄存器反压"],
        ["2", "2", "两拍停顿内不丢"],
        ["3–4", "4", "L=3、4 时真实最小值分别为 3、4；取 2 的幂后建议 4，可吸收 4 拍"],
        ["5–256", "8…256", "真实最小值为 L；取 2 的幂后建议 8…256，256 深可存完整结果"],
        ["无上限（单任务，最多 256 个输出）", "256（代价高）", "可存完整结果；寄存器下限约 25,005 µm²，占 varB tt 34.11%，未综合"],
        ["无上限（持续流或输出超过 256）", "无有限解", "任意有限深度都可能溢出；必须把 ready 传回核心/上游，或冻结计算"],
    ], widths=[3.2, 4.4, 8.4], size=8.2)
    caption(doc, "表 3  深度规则 D≥L；表中建议深度在 D≥L 后向上取 2 的幂，真实最小值为 L；深度 4 是短停顿的折中。")

    doc.add_heading("4. 面积、延迟与吞吐", level=1)
    doc.add_picture(str(p09), width=Cm(15.8))
    caption(doc, "图 1  WIDTH=24 时同步 FIFO 的寄存器面积下限：D=1/2/4 为 101.74/203.49/402.91 µm²；完整 256 深未画入（25,004.85 µm²）。")
    para(doc, "面积下限取 SMIC40 TT 的 DFFQ_X1M_A9TR40 = 4.0698 µm²（Liberty），只算数据寄存器与计数器："
              "D=4、W=16 为 67 bit → 272.68 µm²；D=4、W=24 为 99 bit → 402.91 µm²。"
              "没有综合，不含 mux、控制、复位缓冲或扫描单元，实际面积会更高。")
    add_table(doc, ["D", "W", "数据 bit", "计数 bit", "面积下限 µm²", "占 varB tt"], [
        ["1", "16", "16", "1", "69.19", "0.094%"],
        ["2", "16", "32", "2", "138.37", "0.189%"],
        ["2", "24", "48", "2", "203.49", "0.278%"],
        ["4", "16", "64", "3", "272.68", "0.372%"],
        ["4", "24", "96", "3", "402.91", "0.550%"],
    ], widths=[1.2, 1.2, 2.3, 2.2, 3.2, 2.5], size=8.2)
    caption(doc, "表 4  寄存器面积下限（不含 mux/控制）；varB tt 73,296.9 µm²。")
    para(doc, "延迟与吞吐：写握手到 out_valid 1 拍；空到首字 1 拍；稳态每拍 1 个 FIFO 字（24 bit：8 bit 地址 + 16 bit 数据）。"
              "100 MHz 下按 24-bit FIFO 字计峰值 300 MB/s，其中 16-bit 数据载荷为 200 MB/s；峰值样本率为 100 M 样本/s。"
              "varB 计算窗口内平均输出 0.18 个样本/拍（约 17.99 M 样本/s），端到端 1951 拍平均 0.13 个样本/拍（约 13.12 M 样本/s），"
              "均远低于 100 M 样本/s 的峰值样本率。"
              "满时 in_ready=0；下游消费一拍后下一拍恢复 in_ready，之后持续 1 拍/元素。")

    doc.add_heading("5. 仿真与断言", level=1)
    para(doc, "环境 VCS V-2023.12-SP2_Full64。命令：vcs -full64 -sverilog -timescale=1ns/1ps "
              "attn_sync_fifo.sv tb_attn_sync_fifo.sv -o simv_fifo；./simv_fifo。")
    for t in [
        "复位后 out_valid=0、in_ready=1；连续写满、满时再写被拒绝、按序读出 DEPTH 个。",
        "非空未满时连续 4 组同时 push/pop；检查输出顺序和 count 保持。",
        "DEPTH=2 与 DEPTH=4 各 4000 拍随机 in_valid/out_ready（约 55%/60%），用 SystemVerilog queue 做 scoreboard 逐拍比对。",
        "队列满时异步复位，out_valid/count 立即清零；释放后可再次完整写读。",
        "SVA：stall 时 out_valid/data 稳定；count≤DEPTH；in_ready/out_valid 与 count 一致。",
    ]: bullet(doc, t)
    para(doc, "实测日志（hw/results/issue09_sync_fifo/vcs_sim.log）：[PASS] fifo_harness DEPTH=2 WIDTH=16 errors=0；"
              "[PASS] fifo_harness DEPTH=4 WIDTH=16 errors=0；[TB PASS] attn_sync_fifo DEPTH=2 and DEPTH=4, all checks passed。"
              "编译日志 compile_rc=0，仿真 sim_rc=0。")

    doc.add_heading("6. 交付范围与未完成部分", level=1)
    para(doc, "本分支的同步 FIFO 模块与单元验证已完成，符合 Issue #9 的“本轮只做同步 FIFO”。"
              "尚未把 FIFO 接入 top_varB 或 AXI wrapper。本 issue 的基线 f05fdaf 只改测试平台的 Q 装载调度，"
              "核心仍没有 o_ready 端口，当时 main 也没有 AXI wrapper；PR #28 后续已把 hw/rtl/axi/attn_axi4_lite_wrap.sv 合入 main，"
              "但 FIFO 仍未接入，集成测试未做。接入还需要给核心加输出停顿，或用明确的有限停顿契约；"
              "接入 wrapper 后跑协议测试与六类回归。")
    para(doc, "六类回归、综合、面积签核不在本轮结果中；面积只有寄存器下限估算。"
              "复现：python hw/flow/collect/fifo_analysis.py → hw/results/issue09_sync_fifo/fifo_analysis.json；"
              "RTL：hw/rtl/common/attn_sync_fifo.sv；tb：hw/tb/unit/tb_attn_sync_fifo.sv；笔记：docs/engineering/18-反压与同步FIFO.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("chart", p09)


if __name__ == "__main__":
    build()
