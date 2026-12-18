# 16 Fmax、setup/hold 余量与多角 sweep（Issue #13）

> 日期：2026-12-18　基线：main 98d6393　状态：已有数据审计，不把 pre-place 估算当签核 Fmax
> 数据：`hw/results/fmax_sweep_audit.json`；脚本：`hw/flow/collect/fmax_sweep_audit.py`

## 0. 结论

1. **100 MHz pre-place WNS=0 不能作为 100 MHz 签核依据。** P4 的 `varB` post-route 报告在
   SS setup WNS = **−0.875 ns**（TNS −183.698，582 条违例）、FF hold WNS = **−0.421 ns**
   （TNS −4044.4，11353 条违例）。**当前 routed netlist 在 100 MHz 已不通过，不能宣称有正的
   签核 Fmax。**
2. **固定网表、pre-place 的扫频仅能给出“约 122–123 MHz”的估算，不能替代目标频率签核。**
   varB 的 `preplace_setup_wns_ns`：80 MHz +4.097、100 +1.722、120 +0.139、150 −1.444。
   零点在 120–150 之间；线性插值 122.63 MHz，按 120 的 period 估算 122.04 MHz，报成
   **约 122–123 MHz（仅 TT pre-place 估算）**。ref 对应约 123–124 MHz；varA 只有 100 点。
3. **hold/短路径需要修复。** FF hold 11353 条违例、最差 −0.421 ns，TNS −4044.4 ns；
   这些违例不能由 setup 的 WNS=0 覆盖。DRC 还有 115,649 个 NanoRoute 标记，说明 routed
   结果尚未收敛；现有数据不足以把它归为器件结构极限。
4. **下一步先完成 #15 的 post-route 工作：** 开 timing-driven route + postRoute 优化、
   修 hold/short path、用正式 rule/tech LEF 收敛 DRC。完成前不把 122 MHz 当作目标频率；
   当前可报告的结论是“100 MHz 综合收敛，post-route 失败，无签核 Fmax”。

## 1. 扫频数据（同一 random_0、固定网表、pre-place）

来源：`hw/results/p4-sm40-20261120/power/summary.csv`（`preplace_setup_wns_ns`）。

| f (MHz) | ref setup WNS (ns) | varB setup WNS (ns) | varB total (mW) | varB E (nJ) |
|---:|---:|---:|---:|---:|
| 80 | 4.184 | 4.097 | 4.482 | 122.742 |
| 100 | 1.809 | 1.722 | 5.601 | 122.711 |
| 120 | 0.226 | 0.139 | 6.719 | 122.691 |
| 150 | −1.357 | −1.444 | 8.399 | 122.670 |

结果解释：

- 120 MHz 仍过（varB +0.139 ns），150 MHz 失败（−1.444 ns）；只有这两个点夹出零交越。
- 用 120/150 的 WNS 线性插值得 122.63 MHz；按“120 MHz 的周期 −0.139 ns”换算得到
  122.04 MHz。两者差 0.6 MHz，故只报区间“约 122–123 MHz”，不给单点小数当签核。
- 这就是 **pre-place、同一网表、TT（`preplace_setup_wns_ns` 列）** 的估算；不是每个目标
  周期都重新综合，也没有 post-route 寄生。固定网表下 energy（nJ）随频率变化 <0.06%，
  total mW 随频率上升——功耗随频率上升、单任务能量基本不变，符合固定任务 CPU 功耗模型。
- `varA` 只有 100 MHz 一行（WNS1.719），不能构成扫频；单点不能作为 Fmax 证据。

## 2. 四类证据必须分开

| 证据层 | 值 | 支持的解释 | 不支持的解释 |
|---|---:|---|---|
| 综合后 pre-layout，100 MHz（05-SMIC40，三个角） | ref/varA/varB WNS：tt 0/0/0，ss 0/0/0，ff +0.005/+0/+0.001 | 100 MHz 综合约束下 timing-clean | 无 hold、无布线寄生、无 postroute |
| 固定网表 pre-place 扫频 TT | varB 120 +0.139 →150 −1.444；约122–123 MHz | 粗估当前 netlist 在理想时钟下的 setup 零交越 | 不是 signoff Fmax，不是每频点重综合 |
| P4 post-route varB（SS setup / FF hold） | setup −0.875 ns/582违例；hold −0.421 ns/11353违例 | routed netlist 100 MHz 在 SS/FF 下都失败 | 不是 final signoff；DRC 也未收敛 |
| P4 post-route ref（SS setup / FF hold） | setup −0.699 ns；hold −0.431 ns | 同流程 ref 也失败，不是 varB 独有 | — |

**结构极限与约束/流程的区分：** 当前数据只能说明“固定网表 pre-place 的 TT 零交越约
122–123 MHz”；post-route SS/FF 在 100 MHz 均已失败，且 DRC 巨大，因此可归因的
更可能是 **流程/布线/寄生未收敛**，不能据此认定“器件只能到 100 MHz”。要区分这两种
原因，需要做 #15 的 postRoute 优化和 signoff 提取；现有 pre-place 表不足以判断。

## 3. setup/hold 覆盖与缺口

- `pnr/summary.csv` 只有两组 signoff view：`ss_setup_wns_ns` 与 `ff_hold_wns_ns`；
  `mmmc.tcl:56` 设 `set_analysis_view -setup {view_ss} -hold {view_ff}`。这能回答最差
  setup 与 hold，但不是 six-corner 全表（缺 FF setup、SS hold、TT 的 setup/hold 余量）。
- `metrics.csv` 的 `wns_ns` 是综合后 setup 值；没有 hold 列，也没有显示全端点覆盖。
- `timing.rpt` 只 `report_timing -max_paths 1 -nworst 1`；`timing_10.rpt` 10 条；
  `syn.tcl` 没有 `check_timing`/`report_analysis_coverage`。因此“无未约束端点”没有证据，
  不能从 WNS=0 推导；这条已在 #4 SDC 审计中列为缺口。
- **hold/短路径结论：** FF hold WNS −0.421 ns、TNS −4044.4、11353 违例（全部 reg2reg），
  需要修复；当前没有 hold 修复或 post-route 优化，不能签核。

## 4. 复现与决定

```bash
python hw/flow/collect/fmax_sweep_audit.py
# -> hw/results/fmax_sweep_audit.json
```

脚本只读已提交 `power/summary.csv`、`pnr/summary.csv`，不启动工具。
`linear_interp_zero_slack_mhz`：ref 124.28、varB 122.63；`period_based_estimate_mhz`：
ref 123.35、varB 122.04。

**决定：** 不能报告“已签核 Fmax=122.x MHz”。当前可写的唯一 Fmax 结论是：
100 MHz 综合通过；固定网表 pre-place TT 的零交越粗估约 122–123 MHz；
100 MHz post-route SS setup/FF hold 均失败，**无签核 Fmax**。技术动作交给 #15：
postRoute 优化 + hold 修复 + DRC 收敛后再重扫。
