#!/usr/bin/env python3
# =====================================================================
#  flow/sim/hashvec.py —— 测试集内容哈希（sha256）
#
#  用法：
#    python3 flow/sim/hashvec.py write <outdir>    生成 <outdir>/vectors.sha256
#    python3 flow/sim/hashvec.py check <outdir>    回读校验，退出码 0=一致
#
#  为什么用 python3 hashlib 而不是 sha256sum：
#    向量常在 Windows 上出（gcc 交叉编译跑 dumpvec），sha256sum 不是处处都有，
#    而 python3 是本工程已经依赖的（collect/table 都在用）。
#
#  哈希范围：目录内所有确定性向量文件
#      *_qkv.hex / *_exp_*.hex / *_ref.hex / manifest_*.txt
#    按文件名排序；geninfo_*.txt 含时间戳、vectors.sha256 是自身，都不参与。
#  输出 vectors.sha256：每文件一行，末尾一行 TOTAL 为总摘要。
#    TOTAL = sha256( name + '\0' + bytes ) 按排序拼接，'\0' 分隔避免拼接歧义。
#    报告表 1 的「测试集版本及随机种子」= seed + TOTAL 前若干位。
# =====================================================================
import fnmatch
import hashlib
import os
import sys

GLOBS = ("*_qkv.hex", "*_exp_*.hex", "*_ref.hex", "manifest_*.txt")


def list_files(outdir):
    names = set()
    for pat in GLOBS:
        for fn in os.listdir(outdir):
            if fnmatch.fnmatch(fn, pat):
                names.add(fn)
    return sorted(names)


def compute(outdir):
    names = list_files(outdir)
    per = []
    stream = bytearray()
    for n in names:
        with open(os.path.join(outdir, n), "rb") as f:
            b = f.read()
        per.append((n, hashlib.sha256(b).hexdigest()))
        stream += n.encode("ascii") + b"\0" + b
    total = hashlib.sha256(bytes(stream)).hexdigest()
    return per, total


def cmd_write(outdir):
    per, total = compute(outdir)
    path = os.path.join(outdir, "vectors.sha256")
    with open(path, "w", newline="\n") as f:
        f.write("# test-set content hash (sha256, sorted by filename)\n")
        for n, h in per:
            f.write("%s  %s\n" % (h, n))
        f.write("%s  TOTAL\n" % total)
    print("[hash] wrote %s (%d files, total %s)" % (path, len(per), total))
    return 0


def cmd_check(outdir):
    path = os.path.join(outdir, "vectors.sha256")
    if not os.path.exists(path):
        print("[hash] MISSING %s -- run make vec first" % path)
        return 1
    want = {}
    total_want = None
    with open(path, errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2:
                continue
            h, n = parts
            if n == "TOTAL":
                total_want = h
            else:
                want[n] = h

    per, total_got = compute(outdir)
    got = dict(per)
    bad = 0
    for n in sorted(set(want) | set(got)):
        wh, gh = want.get(n), got.get(n)
        if wh is None:
            print("[hash] NEW %s (not in vectors.sha256)" % n)
            bad += 1
        elif gh is None:
            print("[hash] MISSING %s (listed but absent)" % n)
            bad += 1
        elif wh != gh:
            print("[hash] DIFF %s" % n)
            bad += 1
    if total_want != total_got:
        print("[hash] TOTAL DIFF (file %s vs recomputed %s)" % (total_want, total_got))
        bad += 1

    if bad == 0:
        print("[hash] OK %s (%d files, total %s)" % (outdir, len(per), total_got))
        return 0
    print("[hash] FAIL %d mismatch(es)" % bad)
    return 1


def cmd_total(outdir):
    if not os.path.isdir(outdir):
        sys.stderr.write("[hash] missing dir %s\n" % outdir)
        return 1
    _, total = compute(outdir)
    print(total)
    return 0


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("write", "check", "total"):
        sys.exit("用法: hashvec.py write|check|total <outdir>")
    cmd, outdir = sys.argv[1], sys.argv[2]
    if cmd == "write":
        return cmd_write(outdir)
    if cmd == "check":
        return cmd_check(outdir)
    return cmd_total(outdir)


if __name__ == "__main__":
    sys.exit(main())
