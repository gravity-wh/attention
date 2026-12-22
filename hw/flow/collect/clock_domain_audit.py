#!/usr/bin/env python3
"""Issue #16: enumerate clock/reset domains in the tracked RTL.

No simulator is needed. This is a source audit of the main-branch RTL at the
revision this script is part of; it does not replace CDC sign-off.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hw" / "results" / "clock_domain_audit.json"


def main():
    rtl = sorted((ROOT / "hw" / "rtl").rglob("*.sv"))
    text = "\n".join(p.read_text(encoding="utf-8") for p in rtl)
    always_events = re.findall(r"always_ff\s*@\s*\(([^)]*)\)", text)
    always = [f"always_ff @({event})" for event in always_events]
    posedge_clocks = sorted({name for event in always_events
                             for name in re.findall(r"posedge\s+([A-Za-z_]\w*)", event)})
    negedge_resets = sorted({name for event in always_events
                             for name in re.findall(r"negedge\s+([A-Za-z_]\w*)", event)})
    only_clk = sum(1 for x in always if "posedge clk" in x and "negedge rst_n" not in x)
    async_reset = sum(1 for x in always if "posedge clk" in x and "negedge rst_n" in x)
    axi_async_reset = sum(1 for x in always if "posedge s_axi_aclk" in x
                          and "negedge s_axi_aresetn" in x)
    clk_tokens = sorted(set(re.findall(r"\b[A-Za-z0-9_]*clk[A-Za-z0-9_]*\b", text, re.I)))
    aclk_identifiers = sorted(set(re.findall(r"\b[A-Za-z0-9_]*aclk[A-Za-z0-9_]*\b", text, re.I)))
    aresetn_identifiers = sorted(set(re.findall(r"\b[A-Za-z0-9_]*aresetn[A-Za-z0-9_]*\b", text, re.I)))
    aclk = len(re.findall(r"\b[A-Za-z0-9_]*aclk[A-Za-z0-9_]*\b", text, re.I))
    aresetn = len(re.findall(r"\b[A-Za-z0-9_]*aresetn[A-Za-z0-9_]*\b", text, re.I))
    axi_files = sorted(p.relative_to(ROOT).as_posix() for p in rtl if "axi" in p.name.lower())
    axi_text = "\n".join(p.read_text(encoding="utf-8") for p in rtl if "axi" in p.name.lower())
    core_clk_from_axi = bool(re.search(r"\.clk\s*\(\s*s_axi_aclk\s*\)", axi_text))
    ports = ROOT / "hw" / "rtl" / "common" / "attn_ports.svh"
    port_text = ports.read_text(encoding="utf-8")
    port_clk = sorted(set(re.findall(r"input\s+logic\s+(?:\[[^\]]+\]\s*)?([A-Za-z0-9_]*clk[A-Za-z0-9_]*)", port_text, re.I)))
    sdc = ROOT / "hw" / "results" / "p4-sm40-20261120" / "synthesis" / "varB" / "constraints.sdc"
    sdc_text = sdc.read_text(encoding="utf-8", errors="ignore")
    create_clocks = [x.strip() for x in re.findall(r"^\s*create_clock\b.*$", sdc_text, re.M)]

    data = {
        "issue": "#16",
        "scope": "hw/rtl/**/*.sv + hw/rtl/common/attn_ports.svh + one tracked SMIC40 varB constraints.sdc",
        "source_files": [p.relative_to(ROOT).as_posix() for p in rtl],
        "clock_names_from_port_contract": port_clk,
        "identifiers_containing_clk": clk_tokens,
        "always_ff_posedge_clocks": posedge_clocks,
        "always_ff_negedge_resets": negedge_resets,
        "aclk_mentions": aclk,
        "aresetn_mentions": aresetn,
        "aclk_identifiers": aclk_identifiers,
        "aresetn_identifiers": aresetn_identifiers,
        "always_ff_total": len(always),
        "always_ff_posedge_clk_only": only_clk,
        "always_ff_posedge_clk_or_negedge_rst_n": async_reset,
        "always_ff_posedge_s_axi_aclk_or_negedge_s_axi_aresetn": axi_async_reset,
        "axi_rtl_files": axi_files,
        "axi_wrapper_connects_core_clk_to_s_axi_aclk": core_clk_from_axi,
        "sdc_create_clock": create_clocks,
        "single_clock_domain": (
            len(port_clk) == 1
            and set(posedge_clocks) <= {"clk", "s_axi_aclk"}
            and (not axi_files or core_clk_from_axi)
        ),
        "decision": "no independent clock: do not implement async FIFO; keep only reset RDC audit",
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: data[k] for k in ("clock_names_from_port_contract", "identifiers_containing_clk",
                                           "aclk_mentions", "aresetn_mentions", "always_ff_total",
                                           "always_ff_posedge_clk_only", "always_ff_posedge_clk_or_negedge_rst_n",
                                           "always_ff_posedge_s_axi_aclk_or_negedge_s_axi_aresetn",
                                           "axi_rtl_files", "axi_wrapper_connects_core_clk_to_s_axi_aclk",
                                           "sdc_create_clock", "single_clock_domain")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
