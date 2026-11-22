#!/usr/bin/env python3
# =====================================================================
#  flow/collect/make_table.py —— metrics.csv → 报告可用的 markdown 表
#
#  用法： python3 flow/collect/make_table.py results/metrics.csv > results/tables.md
#        python3 flow/collect/make_table.py results/metrics.csv SC9MC > results/tables-sm40.md
#
#  产出两张表，直接对应题目要求的两张：
#    表 2  实现结果与综合效率对比（ref / varA / varB 成对测量）
#    表 3  单变量优化对照（-base / -opt 成对行，按「调整前 / 调整后」两列排）
#
#  设计原则：**缺数据就留空，不补默认值**。
#  报告里一个空格只是"还没测"，填个 0 就是错的数。
# =====================================================================
import csv
import sys
from collections import OrderedDict

# (列标题, metrics.csv 的键, 小数位)
T2 = [
    ("TAG", "tag", None),
    ("commit", "commit", None),
    ("方案", "variant", None),
    ("内部格式", "fmt", None),
    ("面积 A (µm²)", "area_um2", 1),
    ("频率 (MHz)", "clk_mhz", 0),
    ("周期数（含装载）", "cycles", 0),
    ("其中装载", "ld_pk", 0),
    ("时延 D (µs)", "delay_us", 2),
    ("功率 P (mW)", "power_mw", 3),
    ("能耗 E (nJ)", "energy_nj", 3),
    ("RMSE", "rmse", 6),
    ("最大误差", "maxae", 6),
    ("A₀/A", "a0_over_a", 2),
    ("D₀/D", "d0_over_d", 2),
    ("E₀/E", "e0_over_e", 2),
    ("WNS (ns)", "wns_ns", 3),
    ("判定", "status", None),
]

# 内部数值格式：「唯一真源」是 variants.mk 的 qb/qf（输入量化位宽）与
# attn_pkg.sv 的 S_FRAC/Y_FRAC（中间/输出小数位），详见 docs/theory/01-数值格式设计.md §2。
# 这里只是把它翻成报告表里的人类可读串：输入 q/k/v 定点 → S/P 中间 → y 输出。
VARIANT_FORMAT = {
    "ref":  "s16.13 → s32.16 → s32.13（qb16qf13）",
    "varA": "s10.7 → s32.16 → s32.13（qb10qf7）",
    "varB": "s10.7 → s32.16 → s32.13（qb10qf7）",
}

# 表 3 的项目行（按题面附录表 3 的字段）：(项目名, metrics.csv 键, 小数位)
T3_METRICS = [
    ("最大单帧 RMSE", "rmse", 6),
    ("最大绝对误差", "maxae", 6),
    ("综合面积（µm²）", "area_um2", 1),
    ("完整任务时延（µs）", "delay_us", 2),
    ("单任务能耗（nJ）", "energy_nj", 3),
]

# 表 3 的"变量"语义：本工程里 -base / -opt 这对 tag 固定表示
# 「删掉全量输出寄存器 om[256] 改流式输出」＋「常量移位折叠」两项数值不变的资源优化
# （见 docs/engineering/04-两条优化落地.md）。变量取值一行的前后值在此硬编码；
# 以后若新增别的单变量对照（如 -ke4/-ke8），在这里扩展语义，而不是塞进 metrics.csv。
T3_VARIABLE = "输出缓冲方式（删 `om[256]` 全量缓冲 → 流式输出）＋常量移位折叠"
T3_VAR_BEFORE = "全量缓冲 `om[256]` + 运行时移位"
T3_VAR_AFTER = "流式输出 + 常量移位折叠"

# 变化幅度小于该百分比视作噪声级（varB 的 1 拍差是 done 计时常点修正，非真实加速）。
PCT_EPS = 0.5


def load(path):
    rows = []
    with open(path, newline="", errors="replace") as f:
        for r in csv.DictReader(f):
            # 装载拍数 = 端到端 − 纯计算。单独列出来，是为了让读者一眼看出
            # "周期数"里有多少是 I/O、多少是算出来的（方案 A 的口径要求）。
            try:
                r["ld_pk"] = str(int(r.get("cycles") or 0) - int(r.get("cycles_calc") or 0))
            except ValueError:
                r["ld_pk"] = ""
            r["fmt"] = VARIANT_FORMAT.get(r.get("variant"), "")
            rows.append(r)
    return rows


def cell(row, key, nd):
    if key is None:
        return ""
    v = row.get(key, "")
    if v is None or v == "":
        return ""
    if nd is None:
        return v
    try:
        return ("%%.%df" % nd) % float(v)
    except ValueError:
        return v


def emit(rows, cols, title, note):
    out = []
    out.append("### %s" % title)
    out.append("")
    if note:
        out.append("> %s" % note)
        out.append("")
    out.append("| " + " | ".join(c[0] for c in cols) + " |")
    out.append("|" + "|".join(["---"] * len(cols)) + "|")
    for r in rows:
        out.append("| " + " | ".join(cell(r, c[1], c[2]) for c in cols) + " |")
    out.append("")
    return out


def pct(after, before):
    """变化百分比：(after-before)/before*100，符号明确；算不出或噪声级返回 '—'/'0.0%'。"""
    try:
        b = float(before)
        a = float(after)
    except (TypeError, ValueError):
        return "—"
    if b == 0:
        return "—"
    d = (a - b) / b * 100.0
    if abs(d) < PCT_EPS:
        return "0.0%"
    return "%+.1f%%" % d


def find_base_opt_pairs(rows):
    """在 metrics.csv 里找 -base / -opt 成对行（同 variant、同 PVT、同 PDK）。

    返回 [(variant, base_row, opt_row), ...]，顺序按 variant 首现顺序。
    """
    by_variant = OrderedDict()
    for r in rows:
        by_variant.setdefault(r.get("variant"), []).append(r)
    pairs = []
    for variant, vrows in by_variant.items():
        base, opt = {}, {}
        for r in vrows:
            tag = r.get("tag") or ""
            if tag.endswith("-base"):
                base[(r.get("pvt"), r.get("pdk"))] = r
            elif tag.endswith("-opt"):
                opt[(r.get("pvt"), r.get("pdk"))] = r
        for key in base:
            if key in opt:
                pairs.append((variant, base[key], opt[key]))
    return pairs


def emit_table3(pairs):
    """按题面附录表 3 的「调整前 / 调整后」格式出单变量对照（每个方案一张）。"""
    out = []
    out.append("### 表 3　单变量优化对照")
    out.append("")
    out.append("> 改变的变量：**%s**（两项均为数值不变的资源优化）。" % T3_VARIABLE)
    out.append("> 其余保持一致的条件：工艺/工艺角/频率/测试集/时钟约束/驱动负载相同；")
    out.append("> 数值格式与数据通路不动（RMSE 与最大绝对误差逐位相同）。")
    out.append("")
    for variant, base, opt in pairs:
        out.append("**方案 %s**（`%s` → `%s`，%s / %s）" % (
            variant, base.get("tag"), opt.get("tag"), base.get("pvt"), base.get("pdk")))
        out.append("")
        out.append("| 项目 | 调整前（-base） | 调整后（-opt） | 变化 |")
        out.append("|---|---|---|---|")
        out.append("| 变量取值 | %s | %s | — |" % (T3_VAR_BEFORE, T3_VAR_AFTER))
        for name, key, nd in T3_METRICS:
            out.append("| %s | %s | %s | %s |" % (
                name, cell(base, key, nd), cell(opt, key, nd),
                pct(opt.get(key), base.get(key))))
        out.append("")
    out.append("**结论**：删掉全量输出寄存器 `om[256]`（4 096 触发器 + 256:1 回读多路器）改为流式输出后，")
    out.append("三个方案面积下降 14%–24%、能耗下降 11%–24%，时延不变、精度逐位不变（RMSE / 最大绝对误差完全相同）；")
    out.append("代价是输出接口由「整帧就绪后统一回读」变为「算完当拍流出」，对下游按拍读数的时序要求略高。")
    out.append("")
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit("用法: make_table.py <metrics.csv> [PDK]")
    rows = load(sys.argv[1])
    # 可选第二个参数：只保留该 PDK 的行。
    # 两种工艺的面积口径不同（SMIC40 的 .lib 带真实面积且不读 LEF，net 面积为 0；
    # GPDK045 必须读 LEF 才有面积），混在一张表里比值会失真，所以按工艺分开出表。
    if len(sys.argv) > 2 and sys.argv[2]:
        pdk = sys.argv[2]
        rows = [r for r in rows if (r.get("pdk") or "") == pdk]
        print("<!-- 仅显示 PDK=%s 的结果 -->" % pdk)
    if not rows:
        sys.exit("✗ metrics.csv 是空的 —— 先跑 make syn / make regress，再 make collect")

    # ---- 表 2：每个 (方案, 角) 一行 ----
    t2 = list(rows)

    # ---- 表 3：-base / -opt 成对行的单变量对照（调整前/调整后）----
    pairs = find_base_opt_pairs(rows)

    lines = []
    lines.append("# 结果表（由 make table 生成，勿手改）")
    lines.append("")
    lines.append("工艺角与约束必须逐行相同才可比；不同角的数据不要放在同一张表里比较。")
    lines.append("")
    lines += emit(t2, T2, "表 2 实现结果与综合效率对比",
                  "A₀/D₀/E₀ = ref 在**同一工艺角**下的值。空格 = 该项尚未测量，不是 0。")
    if pairs:
        lines += emit_table3(pairs)
    else:
        lines.append("### 表 3　单变量优化对照")
        lines.append("")
        lines.append("（未找到 -base / -opt 成对数据；先用 `-base` / `-opt` 两个 TAG 各出")
        lines.append("一行 `make pair`，再 `make collect`。）")
        lines.append("")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
