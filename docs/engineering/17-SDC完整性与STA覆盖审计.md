# 17 SDC 完整性与 STA 覆盖：先审计，后签核（Issue #4）

> 日期：2026-12-18；2026-12-22 按 rebase 后 main 062edd4 复核　基线：P4 SMIC40 varB 数据采集于 98d6393　状态：**BLOCKED / 不能签核**
> 数据：`hw/results/sdc_audit.json`；脚本：`hw/flow/collect/sdc_audit.py`

## 0. 结论

**当前 WNS=0 不能当成 SDC 完整或 STA 覆盖完整的证据。** 就现有已提交文件审计：
没有 `check_timing` 输出、没有 `report_analysis_coverage` 输出；`report_timing` 只报告
最差 1 条和 10 条路径，无法枚举未约束端点或给出全端点 setup/hold 覆盖表。
`metrics.csv` 只有 `wns_ns`，没有 hold、recovery/removal 或 endpoint coverage。

**状态：BLOCKED。** 不关闭 Issue #4。要补齐，需要在有 Genus 的环境重跑
`check_timing`/`report_analysis_coverage`，并先修 SDC 和复位路径；当前重建的 VM 只装
VCS/Verdi/SCL（未装 Genus），无法重跑，也不能把旧报告当作当前签核结果。

## 1. 实际读取的 SDC

`hw/results/p4-sm40-20261120/synthesis/varB/constraints.sdc` 全文（16 行）：

```tcl
create_clock -name clk -period 10.0000 [get_ports clk]
set_clock_uncertainty 0.5000 [get_clocks clk]
set_driving_cell -lib_cell BUFH_X4M_A9TR40 -pin Y \
    [remove_from_collection [all_inputs] [get_ports clk]]
set_input_delay 2.5000 -clock clk [remove_from_collection [all_inputs] [get_ports clk]]
set_input_transition 0.05 [all_inputs]
set_load 0.016 [all_outputs]
set_output_delay 2.5000 -clock clk [all_outputs]
set_false_path -from [get_ports rst_n]
```

命令计数：create_clock=1、set_clock_uncertainty=1、set_input_delay=1、
set_output_delay=1、set_false_path=1；**set_multicycle_path=0、
set_max_transition=0、set_max_capacitance=0、set_max_fanout=0**。

`hw/flow/synth/syn.tcl` 报告命令：有 `report_timing -max_paths 1`、
`report_timing -max_paths 10`、report_area/report_power/report_qor；
**没有 check_timing、没有 report_analysis_coverage、没有 report_constraint**。

## 2. Issue #4 验收逐条对照

| 验收项 | 当前状态 | 证据 / 阻塞 |
|---|---|---|
| `check_timing` 无未约束端点 | **未满足** | `syn.tcl` 从未调用 check_timing（grep=false），无输出可查 |
| setup/hold 覆盖全部端点并输出表 | **未满足** | 只有 `report_timing max 1/10`；无 `report_analysis_coverage`，metrics 无 hold 列 |
| 每条 false/multicycle 有 justification + 仿真/结构证据 | **未满足** | 唯一 `set_false_path -from [get_ports rst_n]` 只有注释“异步复位”；无仿真/结构证据；无 multicycle（count=0，但无 ledger） |
| 复位按同步器方案建模并检查 recovery/removal | **未满足** | 当前 main 的 8 个异步复位时序块（7 个 core/common 的 `negedge rst_n` + 1 个 AXI wrapper 的 `negedge s_axi_aresetn`）没有 reset synchronizer；P4 SDC 用 `set_false_path -from rst_n` 屏蔽路径，且未覆盖 wrapper 的 `s_axi_aclk`/`s_axi_aresetn` |
| 约束审计结论写入 docs，命令/报告可复现 | **部分** | 本文 + `sdc_audit.json` 已记录；完整的 STA 复跑被 Genus 缺失阻塞 |

## 3. 缺口与下一步（精确）

1. **在 `hw/flow/synth/syn.tcl` 的 report 段增加**（需 Genus 环境实测，不盲改）：
   `check_timing -verbose` → `check_timing.rpt`；`report_analysis_coverage` →
   `coverage.rpt`；并对输出做解析。当前命令链里没有这两项。
2. **setup/hold uncertainty 分开定义。** 现在一条 `set_clock_uncertainty 0.5000`
   不带 `-setup/-hold`，无法分别比较 setup 与 hold；需要配置两个独立参数并在
   constraints.sdc 生成 `-setup` / `-hold` 两条（同三角同一口径）。
3. **复位例外。** `set_false_path -from [get_ports rst_n]` 把所有从 rst_n 出发的路
   径都排除了；在没有 reset synchronizer 的情况下，recovery/removal 根本未检查。
   当前 main 已合入 AXI wrapper（`s_axi_aclk`/`s_axi_aresetn`），但 P4 SDC 只覆盖
   core 的 `clk`/`rst_n`；应先做 Issue #5 的 reset synchronizer，再对 core 与 wrapper
   输出建立普通时序约束，删掉这条 blanket false path；若保留，要求给出其覆盖范围
   和仿真证据（目前没有）。
4. **max transition/capacitance/fanout：** 生成 SDC 无显式 constraint；目前依赖库
   默认/工具 DRC 报告，不能据此认定审计通过。需要明确列进 SDC 或记录“库默认+报告
   位置”。
5. **覆盖表：** 用 `report_analysis_coverage` 的 checked/unchecked 结果做表，
   所有未约束端点逐条有名字/理由，不能只报告 WNS。
6. **重跑命令（有 Genus 时）**：在 VM 上 `cd /root/work/hw && make syn
   VARIANT=varB TAG=varB-sm40-tt CORNER=tt`，再将三个角的 `check_timing.rpt` 和
   `coverage.rpt` 一起入 `hw/results`；本环境无 Genus，不能执行，故保持 BLOCKED。

## 4. 复现与边界

```bash
python hw/flow/collect/sdc_audit.py
# -> hw/results/sdc_audit.json （静态源审计，不启动 EDA）
```

**当前 SDC 不是定稿，也不能作为签核依据。** 本轮不修改 `run_syn.sh`/`syn.tcl`：
没有工具验证就改脚本，无法确认新命令能被工具接受。先记录，交由有 Genus 的下一轮执行。
