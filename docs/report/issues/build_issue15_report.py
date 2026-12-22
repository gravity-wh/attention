#!/usr/bin/env python3
"""Build the Issue #15 Word report from hw/results/issue15_backend_signoff/backend_signoff_audit.json."""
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
JSON = ROOT / "hw" / "results" / "issue15_backend_signoff" / "backend_signoff_audit.json"
OUT = ROOT / "deliverables" / "Issue15_后端签核闭环审计_报告.docx"
FONT = r"C:\Windows\Fonts\msyh.ttc"; FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def status_board():
    W, H = 1600, 900
    im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONT_BOLD, 38); fb = ImageFont.truetype(FONT_BOLD, 25); fa = ImageFont.truetype(FONT, 21); fs = ImageFont.truetype(FONT, 19)
    dr.text((70, 34), "Issue #15：后端签核闭环审计", font=ft, fill="#1F3864")
    dr.text((70, 88), "P4 有 post-route 报告，但基线、规则、违例和产物都不满足签核", font=fa, fill="#666666")
    cards = [
        ("P4 worktree", "9cdb03c", "当前 main 062edd4", "#C55A11"),
        ("tech LEF", "derived", "从 techfile 派生，非官方", "#C55A11"),
        ("SS setup WNS", "ref -0.699 / varB -0.875", "单位 ns，均有违例", "#C55A11"),
        ("FF hold WNS", "ref -0.431 / varB -0.421", "单位 ns，均有违例", "#C55A11"),
        ("nanoroute DRC", "ref 291435 / varB 115649", "geometry_limit_reached=True", "#C55A11"),
        ("签核产物", "0", "无 .v/.def/.gds/.sdf/.spef", "#C55A11"),
    ]
    for i, (title, val, sub, col) in enumerate(cards):
        r, c = divmod(i, 3)
        x = 65 + c * 500; y = 170 + r * 285
        dr.rounded_rectangle([x, y, x + 460, y + 245], radius=18, fill="#FFF5F2", outline=col, width=4)
        dr.text((x + 22, y + 24), title, font=fs, fill="#333333")
        dr.text((x + 22, y + 86), val, font=fb if len(val) > 12 else ft, fill=col)
        dr.text((x + 22, y + 185), sub, font=ImageFont.truetype(FONT, 18), fill="#777777")
    dr.rounded_rectangle([65, 760, 1535, 850], radius=16, fill="#F4F7FB", outline="#2F5597", width=3)
    dr.text((95, 783), "结论：BLOCKED。当前 VM 无 Genus/Innovus/Calibre，无官方 tech LEF；P4 结果不能签核。",
            font=fb, fill="#1F3864")
    p = ROOT / "docs" / "report" / "issues" / "assets" / "issue15_backend_status.png"
    p.parent.mkdir(parents=True, exist_ok=True); im.save(p); return p


def build():
    d = json.loads(JSON.read_text(encoding="utf-8"))
    fig = status_board()
    doc = Document(); doc.core_properties.title = "Issue #15 后端签核闭环审计"; doc.core_properties.author = "attention team"
    for sec in doc.sections:
        sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)
        footer_page_field(sec, "Issue #15 · 后端签核闭环审计  ·  ")
    st = doc.styles["Normal"]; st.font.name = "Microsoft YaHei"; st.font.size = Pt(10.5); st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")

    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(70); set_font(p.add_run("数字集成电路设计 · 课程项目技术报告"), 14, True, ORANGE)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(25); set_font(p.add_run("Issue #15"), 24, True, GREY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); set_font(p.add_run("后端签核闭环审计"), 34, True, NAVY)
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); set_font(p.add_run("P4 报告不可签核；当前 RTL 未重跑"), 20, False, BLUE)
    rule(doc)
    for line in ["仓库：github.com/gravity-wh/attention", "对应 Issue：#15   ·   P0   ·   area:digital-ic",
                 "基线：main 062edd4（复核；P4 Innovus 25.12 归档采集于 98d6393）",
                 "日期：2026-12-18；2026-12-22 按 rebase 后 main 复核", "状态：BLOCKED / 未重跑综合、PnR、DRC/LVS"]:
        pp = doc.add_paragraph(); pp.paragraph_format.space_after = Pt(5); set_font(pp.add_run(line), 11.1, False, "333333")
    doc.add_page_break()

    doc.add_heading("结论", level=1)
    for t in [
        "最新后端证据是 P4 的 ref/varB post-route 文本报告（Innovus 25.12，SMIC40 TT，2026-11-20）。P4 复现说明锁定 worktree 9cdb03c，当前 main 是 062edd4，基线不同。",
        "P4 的 tech LEF 是由 techfile 派生的 derived_smic40_tech.lef，不是官方 tech LEF；docs/08 已确认本地 PDK 没有官方 tech LEF。",
        "即使按 P4 报告，setup、hold 和 DRC 也未收敛：ref SS setup -0.699 ns、FF hold -0.431 ns、DRC 291435；varB -0.875 ns、-0.421 ns、DRC 115649；两个方案 geometry_limit_reached=True。",
        "P4 只有 23 个报告/指纹文件，没有门级网表、DEF、GDS、SDF 或 SPEF；当前 host 与 VM 都没有 Genus/Innovus/Calibre。因此当前无法重跑或签核，Issue #15 保持 OPEN。",
    ]: bullet(doc, t)

    doc.add_heading("1. P4 post-route 结果", level=1)
    doc.add_picture(str(fig), width=Cm(16.0))
    caption(doc, "图 1  P4 报告、基线、规则、违例与缺失产物。")
    rows = []
    for v in ("ref", "varB"):
        s = d["p4_pnr_summary"][v]
        rows.append([v, f'{s["ss_setup_wns_ns"]:.3f}', f'{s["ss_setup_tns_ns"]:.3f} / {int(s["ss_setup_violations"])}',
                     f'{s["ff_hold_wns_ns"]:.3f}', f'{s["ff_hold_tns_ns"]:.3f} / {int(s["ff_hold_violations"])}',
                     str(int(s["nanoroute_drc_markers"])), "True" if str(s["geometry_limit_reached"]) == "True" else str(s["geometry_limit_reached"])])
    add_table(doc, ["方案", "SS setup WNS", "TNS / 违例", "FF hold WNS", "TNS / 违例", "DRC markers", "geometry limit"], rows,
              widths=[1.1, 1.8, 2.7, 1.8, 2.8, 2.2, 1.8], size=7.7)
    caption(doc, "表 1  P4 pnr/summary.csv；WNS/TNS 单位 ns。所有指标都没有达到签核门槛。")
    para(doc, "P4 汇总还记录：ref 56067 cells、cell area 175253.249 µm²、die 303103.886 µm²；"
              "varB 27797 cells、cell area 75162.024 µm²、die 130767.437 µm²。这些数据只能说明 P4 执行过流程，不能证明当前 RTL 可签核。")

    doc.add_heading("2. P4 报告不能作为签核证据的原因", level=1)
    for t in [
        "基线不同：P4 复现说明从 9cdb03c worktree 跑；当前 main 是 062edd4。当前 RTL 需要新的综合、PnR、提取和报告。",
        "规则不完整：输入指纹包含 derived_smic40_tech.lef，是 PDK techfile 派生的；docs/08 记录本地没有官方 tech LEF，Calibre rule deck 存在但当前 VM 无 Calibre。",
        "未完成布线后优化：报告显示 setup/hold 仍违例、DRC 未收敛，geometry_limit_reached=True；需要 timing-driven route、postRoute 优化、再提取、再报告。",
        "产物缺失：P4 PnR 归档只有 23 个文件（csv 1、rpt 12、txt 2、sha256 4、summary 4），没有 .v/.def/.gds/.sdf/.spef；不能独立复查网表/版图/寄生，也不能支撑 #7 的门级仿真。",
    ]: bullet(doc, t)
    add_table(doc, ["P4 输入/环境", "值"], [
        ["当前 main", "062edd4f17ec0fccfd9c739c69d2a2317f157cd3"],
        ["P4 worktree commit", "9cdb03cef13a7badc2fb8c88b0cba6bc96c4ab67"],
        ["P4 派生 tech LEF", "derived_smic40_tech.lef（输入指纹中）"],
        ["当前 host 工具", "genus / innovus / calibre 均不在 PATH"],
        ["当前 host hw/ 下 .lef 数量", "0"],
    ], widths=[4.5, 11.2], size=8.3)
    caption(doc, "表 2  baseline 与工具/规则来源核对；当前不具备重跑条件。")

    doc.add_heading("3. Issue #15 验收项状态", level=1)
    add_table(doc, ["验收项", "状态"], [
        ["锁定 RTL 的后端基线可复现", "未做：P4 是历史 worktree，当前环境和网表不在"],
        ["各角 post-route setup/hold 结果明确", "只有 P4 的 SS setup / FF hold 报告，均有违例；未重跑当前 RTL"],
        ["DRC/LVS 结果、工具版本、rule/tech LEF 来源可追溯", "部分：有 P4 Innovus 25.12 报告和派生 tech LEF 指纹；没有 LVS/官方 tech LEF；DRC 未收敛"],
        ["明确哪些结果可签核、哪些受非官方 tech LEF/PDK 限制", "当前都不能签核；P4 DRC 受派生 tech LEF 限制"],
        ["结论写入 docs/engineering，产物路径和运行条件可复查", "已写入工程笔记与 JSON；重跑条件尚不具备"],
    ], widths=[6.9, 8.8], size=8.0)
    caption(doc, "表 3  Issue #15 的验收项均未完成；本次交付是证据审计和阻塞记录。")

    doc.add_heading("4. 启动条件", level=1)
    for t in [
        "恢复 Genus/Innovus/Calibre 环境，并取得与当前 RTL 锁定版本匹配的官方 tech LEF；如果只能使用派生 LEF，要在报告里明确不可签核范围。",
        "从当前 main 的锁定 RTL 重新综合和 PnR，记录工具版本、输入/输出 SHA256、SDC、网表、布局和 DEF/GDS。",
        "开启 timing-driven route 与 optDesign -postRoute，修 setup/hold；之后做三角提取和 post-route STA。",
        "用可追溯的官方 rule/tech LEF 做 DRC/LVS，区分流程问题与 PDK 限制；至少报告 DRV/DRC/连通性和 LVS 结论。",
        "记录可签核项与受限项；保存日志、网表、DEF/GDS/SDF/SPEF，路径和运行条件可复查。",
    ]: bullet(doc, t)
    doc.add_heading("5. 环境与复现", level=1)
    para(doc, "本机 PATH 检查 genus、innovus、calibre 均为空。VM 检查结果：三者都不在 PATH；/usr/synopsys 下只有 installer、patch_log.txt、scl、vcs、verdi；"
              "/opt/cadence/PDK/smic40 下没有找到 *tech*.lef。")
    para(doc, "python hw/flow/collect/backend_signoff_audit.py → hw/results/issue15_backend_signoff/backend_signoff_audit.json。"
              "脚本只读 P4 报告与输入指纹，检查本机 PATH 和仓库内 .lef 数量，不重跑综合/布线/DRC。")
    para(doc, "相关文档：docs/engineering/07-后端PR结果.md（早期 Innovus 15.20 结果，已被 P4 的 Innovus 25.12 报告更新）、"
              "docs/engineering/08-L294-PDK后端可用性盘点.md、hw/results/p4-sm40-20261120/reproduce/README.md。")
    OUT.parent.mkdir(parents=True, exist_ok=True); doc.save(OUT); print("wrote", OUT); print("figure", fig)


if __name__ == "__main__":
    build()
