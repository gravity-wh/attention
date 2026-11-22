#!/usr/bin/env python3
# =====================================================================
#  flow/collect/make_table1.py —— summary.csv + INFO.txt → 报告表 1
#
#  用法： python3 flow/collect/make_table1.py runs/ results/table1.md
#
#  表 1（功能与精度验证）每个方案填写一份，表头要「方案名称 + 测试集版本及随机种子」。
#  原料：
#    runs/<tag>/summary.csv   仿真六类明细：每类一行
#      TAG,VARIANT,CAT,TASKS,PASS,FAIL,LMIN,LAVG,LMAX,RMSE,MAXAE,MIS,STATUS
#    runs/<tag>/INFO.txt      本次运行的 variant / seed / vec_sha256
#
#  设计原则同 make_table.py：缺数据就留空，不补默认值。
#  同一方案可能有多个 tag（smoke / full），这里取任务数最多的那个（full 优先），
#  并在表头标注来源 tag，保证每个数字能追回 runs/。
# =====================================================================
import csv
import os
import sys

# 表 1 的类别顺序按题面模板固定；summary.csv 里的 CAT 是英文短名
CATS = [
    ("random",  "随机数据"),
    ("zero",    "全零"),
    ("extreme", "规定范围的正负极值"),
    ("cancel",  "相消数据"),
    ("reset",   "复位及恢复"),
    ("cont",    "连续任务"),
]


def read_info(path):
    d = {}
    if os.path.exists(path):
        with open(path, errors="replace") as f:
            for line in f:
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                d[k.strip()] = v.strip()
    return d


def read_summary(path):
    rows = []
    if os.path.exists(path):
        with open(path, newline="", errors="replace") as f:
            for r in csv.reader(f):
                if len(r) >= 13:
                    rows.append(r)
    return rows


def main():
    if len(sys.argv) < 3:
        sys.exit("用法: make_table1.py <runs_dir> <out_md>")
    runs, out = sys.argv[1], sys.argv[2]

    by_variant = {}
    if os.path.isdir(runs):
        for tag in sorted(os.listdir(runs)):
            rd = os.path.join(runs, tag)
            summ = read_summary(os.path.join(rd, "summary.csv"))
            if not summ:
                continue
            info = read_info(os.path.join(rd, "INFO.txt"))
            variant = info.get("variant", "?")
            by_variant.setdefault(variant, []).append((tag, info, summ))

    lines = ["# 表 1　功能与精度验证（由 make table1 生成，勿手改）", ""]
    for variant in sorted(by_variant):
        cands = by_variant[variant]
        # full 优先于 smoke：取任务总数最多的那个 tag 作为该方案的代表
        def ntask(c):
            return sum(int(r[3]) for r in c[2] if r[3].isdigit())
        tag, info, summ = max(cands, key=ntask)

        seed = info.get("seed", "?")
        sha = info.get("vec_sha256", "")
        vers = "seed=%s" % seed
        if sha and sha != "NO-VEC-HASH":
            vers += "　sha256=%s" % sha[:12]

        lines.append("## 方案名称：%s" % variant)
        lines.append("")
        lines.append("> 测试集版本及随机种子：%s　（来源 tag：`%s`）" % (vers, tag))
        lines.append("")
        lines.append("| 测试类别 | 测试组数 | 与自身软件模型逐位一致（是/否） | 最大单帧 RMSE | 最大绝对误差 | 是否通过 |")
        lines.append("|---|---|---|---|---|---|")

        by_cat = {r[2]: r for r in summ}
        for slug, cn in CATS:
            r = by_cat.get(slug)
            if not r:
                lines.append("| %s |  |  |  |  |  |" % cn)
                continue
            tasks, rmse, maxae, mism, status = r[3], r[9], r[10], r[11], r[12]
            bitexact = "是" if mism == "0" else "否"
            lines.append("| %s | %s | %s | %s | %s | %s |"
                         % (cn, tasks, bitexact, rmse, maxae, status))
        lines.append("")

    with open(out, "w", newline="\n", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("[table1] %d 个方案 -> %s" % (len(by_variant), out))


if __name__ == "__main__":
    main()
