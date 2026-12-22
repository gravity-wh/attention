#!/usr/bin/env python3
"""Build the Issue #10 Word report from hw/results/issue10_pipeline_control/pipeline_control_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue10_pipeline_control" / "pipeline_control_audit.json"
OUT = ROOT / "deliverables" / "Issue10_流水线控制协议与断言_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board():
    W, H = 1600, 860
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 25); fa = ImageFont.truetype(FONT, 21); fs = ImageFont.truetype(FONT, 20)
    dr.text((70, 36), "Issue #10：valid-only core + 输出流控 wrapper", font=ft, fill="#1F3864")
    dr.text((70, 90), "core 8 条 SVA；wrapper 提供 ready/反压/flush；三方案组合测试通过", font=fa, fill="#666666")
    cards = [
        ("core SVA", "8 条", "tb_attn.sv；旧六类 18/18 PASS", "#2F5597"),
        ("wrapper 场景", "4 类", "反压、连续、flush、流中复位", "#2F5597"),
        ("SVA checks", "6105–6321", "三方案 sva_fail=0", "#2F5597"),
        ("结果", "PASS", "ref/varA/varB 全部通过", "#548235"),
    ]
    for i, (title, val, sub, col) in enumerate(cards):
        x = 65 + i * 375
        dr.rounded_rectangle([x, 190, x + 340, 430], radius=18, fill="#F4F7FB" if i < 3 else "#FFF5F2", outline=col, width=4)
        dr.text((x + 18, 220), title, font=fs, fill="#333333")
        dr.text((x + 18, 290), val, font=ft if len(val) < 8 else fb, fill=col)
        for j, part in enumerate(sub.split("；")):
            dr.text((x + 18, 360 + j * 28), part, font=ImageFont.truetype(FONT, 17), fill="#777777")
    dr.rounded_rectangle([65, 490, 1535, 785], radius=20, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((105, 518), "组合架构：core 保持 valid-only；wrapper 输出 FIFO + ready/flush", font=fb, fill="#1F3864")
    lines = [
        "attn_out_ctrl：256x24 bit 完整任务 FIFO；out_vld 保持到 out_ready；done 在最后元素握手后单拍。",
        "flush：清空 FIFO；core 仍忙时 kill_active 丢弃其输出直到 core_done；新任务等 busy=0。",
        "组合测试：随机 ready 25%–70%，busy 中随机 user_start 干扰，部分结果后 flush，流中异步复位后重启。",
        "三方案 all errors=0、sva_fail=0；关键场景 VCD 已归档（varB_ctrl.vcd.gz）。",
    ]
    for i, line in enumerate(lines):
        dr.text((105, 580 + i * 40), line, font=fs, fill="#333333")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue10_pipeline_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board()
    doc = Document(); doc.core_properties.title = "Issue #10 流水线控制协议与断言"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #10 · 流水线控制协议与断言  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #10"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("流水线控制协议与断言"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("core valid-only 断言 + attn_out_ctrl 输出反压/flush"), 19, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#10   ·   P1   ·   area:digital-ic",
                 "基线：origin/main f05fdaf（Q 流式装载）+ issue 分支   ·   VCS V-2023.12-SP2_Full64",
                 "日期：2026-12-20", "状态：COMPLETE；已 rebase 到 f05fdaf，SVA smoke 与 wrapper 组合测试重跑 PASS"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "审计基线 f05fdaf 的 core RTL 没有 ready/o_ready/in_ready/out_ready/stall/flush/kill/s_ready/m_ready 信号（当时扫描 0 条），也没有接入 attn_sync_fifo.sv。core 接口是 valid-only：start 启动，busy 期间按拍输出 o_vld/o_addr/o_data。当前 main 的 17 条命中来自输出边界 wrapper attn_out_ctrl.sv（8 条）与同步 FIFO attn_sync_fifo.sv（9 条），sync_fifo_module_in_current_main=true；core 内部仍保持 valid-only，FIFO 尚未接入 top。",
        "本轮在 tb_attn.sv 增加 8 条 SVA，覆盖复位清零、o_vld 与 busy、输出无 X、o_addr 顺序、最后一拍 done 对齐、done 单拍和 start 后 busy。",
        "VM 上用 VCS 对 ref/varA/varB 各跑六类 smoke：每个方案 12/12 任务 PASS，18 个类别日志全部 [SVA PASS]。没有改 RTL 数据通路。",
        "追加结构：attn_out_ctrl 输出流控 wrapper，以 256x24 bit FIFO 吸收任意输出反压并暴露 out_vld/out_ready；flush 清空队列且 core 仍忙时丢弃其输出至 core_done。三方案 VCS 四场景全部 errors=0、sva_fail=0，VCD 已归档。",
    ]: bullet(doc, t)

    doc.add_heading("1. core 现有 valid-only 协议", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  core 现有输出协议与断言覆盖；红色卡片表示 core 内部没有这些控制接口，wrapper/FIFO 边界见 §8。")
    add_table(doc, ["信号/事件", "core/边界实现", "断言/检查"], [
        ["start", "只在 IDLE 被接受；下一拍 busy=1", "a_start_busy"],
        ["busy", "从任务开始保持到最后一拍输出后的 S_DONE；期间新 start 被忽略", "无单独 busy 保持断言，由状态机/任务完成判据验证"],
        ["o_vld", "每个元素一个采样拍；连续元素可背靠背", "a_o_vld_busy、a_o_vld_known"],
        ["o_addr", "0 到 255 严格递增", "a_order；tb run_task 同时检查 o_addr == recv"],
        ["o_data", "只在 o_vld 拍采样；非有限值由数值判据检查", "a_o_vld_known 检查 o_addr/o_data 无 X"],
        ["done", "与最后一拍（addr=255）o_vld 同拍，只保持一拍", "a_last_done、a_done_align、a_done_pulse"],
        ["rst_n=0", "busy/done/o_vld 清零", "a_reset_clears"],
        ["ready/stall/flush/kill（core 内部）", "core 无这些信号和路径；当前 main 命中位于 wrapper/FIFO 边界", "对 core 内部无对象，未做逐级断言；wrapper 边界见 §8"],
        ["main 扫描命中（边界模块）", "17 条：attn_out_ctrl.sv 8 条、attn_sync_fifo.sv 9 条；core 内部仍 valid-only", "wrapper/FIFO 边界，见 §8；FIFO 尚未接入 top"],
    ], widths=[3.2, 7.2, 5.2], size=7.7)
    caption(doc, "表 1  core 接口不是 AXI 式 valid-until-ready；没有反压时消费者默认每拍可接收，o_data 只在 o_vld 拍有合约。wrapper 的 out_vld/out_ready 契约见 §8。")

    doc.add_heading("2. 新增的 8 条 SVA", level=1)
    add_table(doc, ["断言", "检查内容"], [
        ["a_reset_clears", "!rst_n 时 busy/done/o_vld 都为 0"],
        ["a_o_vld_busy", "o_vld 时 busy 为 1"],
        ["a_o_vld_known", "o_vld 时 o_addr/o_data 不含 X"],
        ["a_order", "o_vld 时 o_addr == sva_exp_addr"],
        ["a_last_done", "序号 255 的输出拍有 done"],
        ["a_done_align", "done 时 o_vld && o_addr==255"],
        ["a_done_pulse", "done 下一拍不为 1"],
        ["a_start_busy", "start && !busy 下一拍 busy 为 1"],
    ], widths=[4.5, 11.2], size=8.4)
    caption(doc, "表 2  断言位于 tb_attn.sv；sva_exp_addr 在 start&&!busy 时归零、每个 o_vld 加一。")
    para(doc, "断言失败会累计 n_sva_fail，并把 n_task_fail 加一，使 SUMMARY 的 status 变为 FAIL，不会只打印 warning。"
              "启动时 sva_enable 等两个时钟，避开时间 0 的 X。RTL 未改动，只改了 testbench。")

    doc.add_heading("3. VCS smoke 结果", level=1)
    rows = []
    for name, s in d["regressions"].items():
        rows.append([name, str(s["tasks"]), str(s["pass"]), str(s["fail"]), "PASS" if s["all_pass"] else "FAIL", ", ".join(s["categories"])])
    add_table(doc, ["回归", "任务", "通过", "失败", "状态", "类别"], rows, widths=[2.9, 1.2, 1.2, 1.2, 1.3, 7.6], size=7.7)
    caption(doc, "表 3  三方案六类 smoke 全部 PASS；sva_pass.log 中有 18 条 [SVA PASS] 记录。")
    para(doc, "varB 延迟仍为 1423（cancel 类 1375/1399/1423）；ref 9665；varA random/zero/reset/cont 2855，extreme/cancel 有少于 2855 的拍数。"
              "未改 RTL。2026-12-20 已 rebase 到 origin/main f05fdaf 并重跑：ref/varA QPRE=16、ld=768；varB QPRE=1、ld=528、lat=1423，端到端 1951；三方案六类 smoke 18/18 PASS（mism=0），wrapper 组合测试仍为三方案全 0 errors、0 sva_fail（checks 6321/6279/6105）。")

    doc.add_heading("4. Issue #10 验收项状态（追加后）", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["每条流水都有逐拍协议说明和断言", "已完成：core valid-only 契约 8 条 SVA；wrapper 的 out_vld/out_ready、队头保持、done、reset/flush 断言"],
        ["flush/kill 不会写回旧结果，输出顺序可验证", "已完成：flush 清空 FIFO；core 忙时 kill_active 丢弃输出直到 core_done；新任务 256 个结果逐位、顺序正确"],
        ["随机 stall、输入中断、输出反压、复位组合测试通过", "已完成：三方案随机 ready 25%–70%、busy 中随机 start 干扰、连续任务、部分结果后 flush、流中异步复位后重启全部通过"],
        ["关键场景有波形或状态轨迹", "已完成：varB 四场景 VCD 已归档（varB_ctrl.vcd.gz）"],
    ], widths=[8.0, 7.7], size=8.0)
    caption(doc, "表 4  core 内部仍不接收 stall；wrapper 在边界用完整任务 FIFO 提供反压与 flush，验收针对该组合架构。")

    doc.add_heading("5. 追加实现：attn_out_ctrl", level=1)
    for t in [
        "core 保持 valid-only，不修改内部流水；wrapper 在 core 与外部之间缓冲单任务最多 256 个 {addr,data}。out_vld=队列非空且无 flush；out_ready=0 时队头 addr/data 保持不变。",
        "user_start 仅当 busy=0 时变成 core_start；busy 期间 start 被忽略。busy=core_busy 或 FIFO非空 或 kill_active 或 flush；不会在前一任务结果未排空时接受新任务。",
        "flush 清空指针/count/done；若 core 仍忙则 kill_active=1，core 后续输出全部丢弃直到 core_done；之后 busy 才释放。done 在 addr=255 被下游握手后的下一拍单拍输出。",
        "边界：这是输出边界流控方案，不是 core 内部三级流水的逐级 stall；256x24 bit FIFO 的综合面积/时序未测，不计入已有 P4 结果。",
    ]: bullet(doc, t)
    add_table(doc, ["DUT", "反压 errs", "连续 errs", "flush errs", "flush后 errs", "复位后 errs", "SVA checks", "SVA fail", "状态"], [
        ["top_ref", "0", "0", "0", "0", "0", "6321", "0", "PASS"],
        ["top_varA", "0", "0", "0", "0", "0", "6279", "0", "PASS"],
        ["top_varB", "0", "0", "0", "0", "0", "6105", "0", "PASS"],
    ], widths=[1.7, 1.5, 1.5, 1.3, 1.6, 1.6, 1.7, 1.3, 1.3], size=7.4)
    caption(doc, "表 5  VCS V-2023.12-SP2 wrapper 组合测试；日志在 hw/results/issue10_pipeline_control/ctrl/。")
    doc.add_heading("6. 复现", level=1)
    para(doc, "python hw/flow/collect/pipeline_control_audit.py → hw/results/issue10_pipeline_control/pipeline_control_audit.json。"
              "VCS 回归：make regress VARIANT=varB TAG=issue10-smoke MODE=smoke PY=python（ref/varA 同理）。"
              "wrapper 复现：按对应 variant 编译 rtl filelist + rtl/common/attn_out_ctrl.sv + tb/sys/tb_attn_ctrl.sv，"
              "再运行 +VECDIR=tb/vectors/s20260101 +CFG=<qb16qf13|qb10qf7>。日志与 VCD：hw/results/issue10_pipeline_control/ctrl/。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
