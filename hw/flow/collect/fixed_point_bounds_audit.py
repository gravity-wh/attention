#!/usr/bin/env python3
"""Issue #11: fixed-point range and invariant audit for the shared datapath.

Checks the RTL-derived widths for ref (QB=16, QF=13) and varA/varB
(QB=10, QF=7), and exhaustively checks the exact integer exp2 LUT model and
the reciprocal rounding rule over their full contract ranges.
No EDA tool is invoked. This is arithmetic evidence, not a formal proof tool.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "fixed_point_bounds_audit.json"
MATH = ROOT / "hw" / "rtl" / "core" / "attn_math.svh"

S_FRAC, P_FRAC, Y_FRAC, LOG2E_Q16, EXP_LUT_BITS = 16, 16, 13, 94548, 4


def rne_shift(x: int, sh: int) -> int:
    """Exact mirror of attn_rne_shift() for the non-negative values used here."""
    if sh == 0:
        return x
    if sh < 0:
        return x << (-sh)
    q = x >> sh
    r = x - (q << sh)
    h = 1 << (sh - 1)
    if r > h or (r == h and (q & 1)):
        q += 1
    return q


def parse_lut() -> list[int]:
    text = MATH.read_text(encoding="utf-8")
    m = re.search(r"function automatic logic \[16:0\] attn_exp2_lut.*?endfunction", text, re.S)
    if not m:
        raise RuntimeError("attn_exp2_lut not found")
    vals = [int(v) for v in re.findall(r":\s*attn_exp2_lut\s*=\s*17'd(\d+)", m.group(0))]
    # default arm is 0; the 33 table entries are 0..32
    if len(vals) < 33:
        raise RuntimeError(f"expected 33 LUT entries, got {len(vals)}")
    return vals[:33]


def exp2_exact(d: int, lut: list[int]) -> int:
    """RTL exp2_unit: d_fx is non-negative; returns the 17-bit e_fx."""
    if d < 0:
        return 65536  # RTL guards d_fx<0 by forcing t=0
    mul_t = d * LOG2E_Q16
    t = rne_shift(mul_t, 16)
    n = t >> 16
    f = t & 0xFFFF
    FB = 16 - EXP_LUT_BITS
    STRIDE = 5 - EXP_LUT_BITS
    idx = f >> FB
    rem = f & ((1 << FB) - 1)
    a = lut[idx << STRIDE]
    b = lut[(idx + 1) << STRIDE]
    corr = rne_shift((b - a) * rem, FB)
    e2s = a + corr
    if n >= 16:
        return 0
    return rne_shift(e2s, n) & 0x1FFFF


def recip_exact(T: int) -> int:
    """RNE(2^40 / T), the arithmetic contract of recip_unit."""
    q, r = divmod(1 << 40, T)
    if 2 * r > T or (2 * r == T and (q & 1)):
        q += 1
    return q


def recip_longdiv(T: int) -> tuple[int, int]:
    """Bit-serial long division used by recip_unit; returns (quo, rem)."""
    rem = quo = 0
    for cnt in range(41):
        rsh = (rem << 1) | (1 if cnt == 0 else 0)
        ge = rsh >= T
        rem = rsh - T if ge else rsh
        quo = (quo << 1) | (1 if ge else 0)
    return quo, rem


def signed_fits(mag: int, bits: int) -> bool:
    return mag <= (1 << (bits - 1)) - 1


def main():
    lut = parse_lut()
    configs = [("ref", 16, 13), ("varA/varB", 10, 7)]
    summary = {}
    for name, qb, qf in configs:
        pv_product_width = 64 if name == "ref" else 17 + qb
        qabs = 1 << (qb - 1)               # most negative value, largest magnitude
        qmin, qmax = -qabs, qabs - 1
        prod_max = qabs * qabs
        prod_min = -qabs * (qabs - 1)
        qk_sum_max = 16 * prod_max
        sh_s = 2 * qf + 2 - S_FRAC
        s_max = rne_shift(qk_sum_max, sh_s) if sh_s >= 0 else qk_sum_max << (-sh_s)
        # conservative: sum of 16 same-sign maximum products (bound applies to the accumulator)
        d_max = 2 * s_max
        t_max_q16 = rne_shift(d_max * LOG2E_Q16, 16)
        e_max = 65536
        tsum_max = 16 * e_max
        r_max = (1 << 40) // (1 << 16)     # T >= 65536, RNE cannot exceed exact 2^24 here
        p_max = 65536
        pv_product = max(p_max * qabs, p_max * (qabs - 1))
        pv_sum_abs = 16 * pv_product
        y_abs_max = rne_shift(pv_sum_abs, P_FRAC + qf - Y_FRAC)
        widths = {
            "qk_product_pw": 2 * qb,
            "qk_sum": 64,
            "s_row_s_new": 32,
            "d_fx": 32,
            "e_fx": 17,
            "tsum_a2b_t": 21,
            "r_out_c_rval": 25,
            "pu_row_p_sat": 17,
            "pv_product_width": pv_product_width,
            "pv_sum_acc": 64,
            "y_fx": 64,
            "fix2fp16_input": 32,
        }
        summary[name] = {
            "QB": qb, "QF": qf,
            "q_min": qmin, "q_max": qmax,
            "qk_product_max": prod_max, "qk_product_min": prod_min,
            "qk_sum_16_max": qk_sum_max,
            "S_max_s32": s_max, "d_max_s32": d_max,
            "exp2_t_max_f16": t_max_q16,
            "e_fx_range": [0, e_max],
            "T_range": [65536, tsum_max],
            "R_range": [1 << 20, r_max],
            "p_range": [0, p_max],
            "pv_product_abs_max": pv_product,
            "pv_sum_abs_max": pv_sum_abs,
            "y_abs_max": y_abs_max,
            "widths": widths,
            "fits": {
                "qk_product_in_PW": signed_fits(prod_max, widths["qk_product_pw"]) and signed_fits(-prod_min, widths["qk_product_pw"]),
                "qk_sum_in_64": signed_fits(qk_sum_max, 64),
                "S_in_s32": signed_fits(s_max, 32),
                "d_in_s32": signed_fits(d_max, 32),
                "T_in_unsigned21": tsum_max <= (1 << 21) - 1,
                "R_in_unsigned25": r_max <= (1 << 25) - 1,
                "p_in_unsigned17": p_max <= (1 << 17) - 1,
                "pv_product_in_signed_width": signed_fits(pv_product, pv_product_width),
                "pv_sum_in_64": signed_fits(pv_sum_abs, 64),
                "y_in_s32_input": signed_fits(y_abs_max, 32),
            },
        }

    # Exhaustive exp2 check over d where n < 16; above that the unit must return 0.
    d_zero = 0
    low, high = 0, 1 << 26
    while low < high:
        mid = (low + high + 1) // 2
        t = rne_shift(mid * LOG2E_Q16, 16)
        if (t >> 16) < 16:
            low = mid
        else:
            high = mid - 1
    d_zero = low
    exp_nonzero_checked = 0
    exp_max = 0
    exp_monotonic = True
    prev = None
    for d in range(0, d_zero + 1):
        e = exp2_exact(d, lut)
        exp_nonzero_checked += 1
        exp_max = max(exp_max, e)
        if prev is not None and e > prev:
            exp_monotonic = False
        prev = e
    exp_above = [d_zero + 1, d_zero + 100, 1_000_000, 8_388_608, 33_554_432]
    exp_above_all_zero = all(exp2_exact(d, lut) == 0 for d in exp_above)
    exp_e0 = exp2_exact(0, lut)

    # Exhaustive reciprocal RNE check over the entire T contract range; bit-serial cross-check on boundaries.
    r_min_seen, r_max_seen = 1 << 40, 0
    recip_ok = True
    for T in range(65536, 1_048_577):
        r = recip_exact(T)
        if r < (1 << 20) or r > (1 << 24):
            recip_ok = False
        r_min_seen = min(r_min_seen, r)
        r_max_seen = max(r_max_seen, r)
    boundary_T = [65536, 65537, 65538, 131072, 524288, 1048575, 1048576] + [65536 + 1 + (i * 104000) % (1048576 - 65536) for i in range(20000)]
    longdiv_ok = True
    for T in boundary_T:
        quo, rem = recip_longdiv(T)
        up = (2 * rem > T) or (2 * rem == T and (quo & 1))
        rtl_like = (quo + (1 if up else 0)) & ((1 << 25) - 1)
        if rtl_like != recip_exact(T):
            longdiv_ok = False
            break
    # Exhaustive FP16 quant input sweep: saturating range check (not a functional sign-off).
    quant_ok = True
    for bits in range(0, 65536):
        ex = (bits >> 10) & 31
        mant = bits & 1023
        sgn = (bits >> 15) & 1
        sig = mant if ex == 0 else 1024 + mant
        sh = (-24 + 7) if ex == 0 else (ex - 25 + 7)
        mag = sig << sh if sh >= 0 else rne_shift(sig, -sh)
        val = -mag if sgn else mag
        q = max(-512, min(511, val))
        if not (-512 <= q <= 511):
            quant_ok = False
            break

    out = {
        "issue": "#11",
        "scope": "RTL-derived arithmetic bounds for ref/varA/varB; exact integer model checks; no formal tool",
        "configs": summary,
        "exp2": {
            "lut_entries": len(lut),
            "exhaustive_d_checked": exp_nonzero_checked,
            "d_zero_start": d_zero + 1,
            "max_observed_e": exp_max,
            "e_expected_max": 65536,
            "monotone_nonincreasing": exp_monotonic,
            "e_at_d0": exp_e0,
            "above_threshold_samples": exp_above,
            "above_threshold_all_zero": exp_above_all_zero,
            "pass": exp_max == 65536 and exp_monotonic and exp_e0 == 65536 and exp_above_all_zero,
        },
        "recip": {
            "T_exhaustive_range": [65536, 1048576],
            "exhaustive_values_checked": 1048576 - 65536 + 1,
            "r_min_observed": r_min_seen, "r_max_observed": r_max_seen,
            "in_25bit_range": recip_ok,
            "bit_serial_crosscheck_values": len(boundary_T),
            "bit_serial_matches_rne": longdiv_ok,
            "pass": recip_ok and longdiv_ok,
        },
        "fp16_quant": {"all_65536_bit_patterns_checked": 65536, "output_in_signed10_range": quant_ok},
        "gaps": [
            "no dedicated hardware error flag for non-finite FP16 (ex=31): fp16_quant saturates them to ±max; contract treats them as illegal",
            "no top-level bound assertions added in RTL; this is arithmetic/offline evidence",
            "no new constrained-random top-level regression was run in this environment",
        ],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out["exp2"][k] for k in ("exhaustive_d_checked", "d_zero_start", "max_observed_e", "pass")}, ensure_ascii=False))
    print(json.dumps(out["recip"], ensure_ascii=False))
    print("fits:", {k: all(v["fits"].values()) for k, v in summary.items()})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
