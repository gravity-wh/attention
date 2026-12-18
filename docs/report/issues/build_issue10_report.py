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
    dr.text((70, 36), "Issue #10：现有 valid-only 协议与断言", font=ft, fill="#1F3864")
    dr.text((70, 90), "固定激励能验证现有契约；stall/flush/kill/ready 还没有结构", font=fa, fill="#666666")
    cards = [
        ("SVA", "8 条", "已加入 tb_attn.sv", "#2F5597"),
        ("类别覆盖", "18 / 18", "3 方案 × 6 类 smoke 均 [SVA PASS]", "#2F5597"),
        ("任务", "36 / 36", "三方案各 12 个任务 PASS", "#2F5597"),
        ("ready/stall/flush/kill", "0", "RTL 信号命中 0；main 无 FIFO", "#C55A11"),
    ]
    for i, (title, val, sub, col) in enumerate(cards):
        x = 65 + i * 375
        dr.rounded_rectangle([x, 190, x + 340, 430], radius=18, fill="#F4F7FB" if i < 3 else "#FFF5F2", outline=col, width=4)
        dr.text((x + 18, 220), title, font=fs, fill="#333333")
        dr.text((x + 18, 290), val, font=ft if len(val) < 8 else fb, fill=col)
        for j, part in enumerate(sub.split("；")):
            dr.text((x + 18, 360 + j * 28), part, font=ImageFont.truetype(FONT, 17), fill="#777777")
    dr.rounded_rectangle([65, 490, 1535, 785], radius=20, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((105, 518), "当前契约：valid-only，单拍采样", font=fb, fill="#1F3864")
    lines = [
        "start 只在 IDLE 被接受；busy 保持到任务结束；o_vld 是单拍脉冲，不是 valid-until-ready。",
        "o_addr 必须按 0..255 递增；done 与最后一拍 o_vld 同拍；输出数据只在该 o_vld 拍有效。",
        "8 条 SVA 只覆盖上述现有契约；当前没有 flush/kill、stall 或输出反压接口，无法测试这些场景。",
        "要关闭 #10，需先接入 ready/stall/flush/kill 或 FIFO 反压，再补逐级协议、随机组合测试和状态轨迹。",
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
        footer_page_field(sec)
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(65); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #10"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("流水线控制协议与断言"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("当前只有 valid-only 接口；stall/flush/反压尚无对象"), 19, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#10   ·   P1   ·   area:digital-ic",
                 "基线：main 98d6393   ·   VCS V-2023.12-SP2_Full64",
                 "日期：2026-12-18", "状态：PARTIAL / 无 stall/flush/kill 结构，保持 OPEN"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "当前 main 的 RTL 没有 ready/o_ready/in_ready/out_ready/stall/flush/kill/s_ready/m_ready 信号（扫描 0 条），也没有接入 attn_sync_fifo.sv。接口是 valid-only：start 启动，busy 期间按拍输出 o_vld/o_addr/o_data。",
        "本轮在 tb_attn.sv 增加 8 条 SVA，覆盖复位清零、o_vld 与 busy、输出无 X、o_addr 顺序、最后一拍 done 对齐、done 单拍和 start 后 busy。",
        "VM 上用 VCS 对 ref/varA/varB 各跑六类 smoke：每个方案 12/12 任务 PASS，18 个类别日志全部 [SVA PASS]。没有改 RTL 数据通路。",
        "没有 stall/flush/kill/ready 结构，无法断言暂停传播、清空范围、kill 后写回或随机反压；Issue #10 保持 OPEN。",
    ]: bullet(doc, t)

    doc.add_heading("1. 现有 valid-only 协议", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  当前输出协议与断言覆盖；红色卡片是没有对象的控制接口。")
    add_table(doc, ["信号/事件", "当前实现", "断言/检查"], [
        ["start", "只在 IDLE 被接受；下一拍 busy=1", "a_start_busy"],
        ["busy", "从任务开始保持到最后一拍输出后的 S_DONE；期间新 start 被忽略", "无单独 busy 保持断言，由状态机/任务完成判据验证"],
        ["o_vld", "每个元素一个采样拍；连续元素可背靠背", "a_o_vld_busy、a_o_vld_known"],
        ["o_addr", "0 到 255 严格递增", "a_order；tb run_task 同时检查 o_addr == recv"],
        ["o_data", "只在 o_vld 拍采样；非有限值由数值判据检查", "a_o_vld_known 检查 o_addr/o_data 无 X"],
        ["done", "与最后一拍（addr=255）o_vld 同拍，只保持一拍", "a_last_done、a_done_align、a_done_pulse"],
        ["rst_n=0", "busy/done/o_vld 清零", "a_reset_clears"],
        ["ready/stall/flush/kill", "无这些信号和路径", "无对象，未断言/未测试"],
    ], widths=[3.2, 7.2, 5.2], size=7.7)
    caption(doc, "表 1  当前接口不是 AXI 式 valid-until-ready；没有反压时消费者默认每拍可接收，o_data 只在 o_vld 拍有合约。")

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
              "未改 RTL，延迟与基线一致。")

    doc.add_heading("4. Issue #10 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["每条流水都有逐拍协议说明和断言", "部分：valid-only 输出有说明和 8 条断言；没有逐级 ready/stall 路径可画"],
        ["flush/kill 不会写回旧结果，输出顺序可验证", "顺序/最后一拍已断言；flush/kill 当前不存在，无法验证"],
        ["随机 stall、输入中断、输出反压、复位组合测试通过", "未做：没有 stall/ready/反压接口；本轮只有六类 smoke"],
        ["关键场景有波形或状态轨迹", "未提供：当前只保存日志和 summary，没有波形"],
    ], widths=[8.0, 7.7], size=8.0)
    caption(doc, "表 4  Issue #10 仍未满足 stall/flush/反压相关的验收项；本次是部分交付。")

    doc.add_heading("5. 启动条件", level=1)
    for t in [
        "先实现并接入 stall/ready、flush/kill 接口或 FIFO 反压（例如 #9 的同步 FIFO 进入 top），并写明丢弃/允许写回规则。",
        "为每一级新增逐拍 valid/ready 和 stall 传播协议；确定 flush/kill 作用范围与复位优先级。",
        "在 tb 中增加随机 stall、输出反压、输入中断、复位组合测试；当前只有六类固定激励。",
        "结构变化若影响延迟/顺序，更新断言、黄金输出，并保存关键场景波形或状态轨迹。",
    ]: bullet(doc, t)
    doc.add_heading("6. 复现", level=1)
    para(doc, "python hw/flow/collect/pipeline_control_audit.py → hw/results/issue10_pipeline_control/pipeline_control_audit.json。"
              "VCS 回归：make regress VARIANT=varB TAG=issue10-smoke MODE=smoke PY=python（ref/varA 同理）。"
              "脚本只读 RTL/TB 文本与保存的日志/summary，不重新跑仿真。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
