# 24 门级 SDF 与时序/X 传播前置审计（Issue #7）

> 日期：2026-12-18；2026-12-22 按 rebase 后 main 062edd4 复核　状态：**BLOCKED / 门级网表与 SDF 缺失**
> 脚本：`hw/flow/collect/gate_sdf_audit.py`
> 数据：`hw/results/issue07_gate_sdf/gate_sdf_audit.json`

## 1. 结论

`hw/` 下没有 `.sdf`、`.spef`、`.v`、`.vg`、`.def` 或 `.gds` 文件，也没有 `netlist.v` 或 `pnr_netlist.v`；`hw/flow` 的脚本中没有 `sdf_annotate`/`$sdf_annotate` 或 SDF 参数处理。P4 归档里只有 23 个 post-route 文本报告（`ref`、`varB` 的 setup/hold、DRC、面积、功耗等），不是门级仿真输入。

因此无法运行门级网表 + SDF 反标仿真，也没有样本可比较门级与 RTL 的逐位输出。X/unknown 传播、上电、复位中断和复位释放时序都还没有门级结论；综合 STA 的 WNS/TNS 不能替代这些验证。Issue #7 保持 OPEN，等待网表和 SDF。

## 2. 盘点结果

| 对象 | `hw/` 中数量 |
|---|---:|
| `.sdf` | 0 |
| `.spef` | 0 |
| 门级 `.v` / `.vg` | 0 / 0 |
| `.def` / `.gds` | 0 / 0 |
| `netlist.v` / `pnr_netlist.v` | 0 / 0 |
| `hw/flow` 中 SDF 反标引用（脚本自身除外） | 0 |
| P4 post-route 文本报告 | 23 个文件 |

P4 的 23 个文件包括 `pnr/ref` 与 `pnr/varB` 的 `postroute-setup.summary`、`postroute-hold.summary`、`routing-drc.rpt` 等。这些报告说明 P4 执行过 PnR，但没有把网表、SDF、SPEF 或 DEF 带进仓库。

`hw/results/p4-sm40-20261120/reproduce/gate-vcd.sh` 用 Yosys 从 Liberty 生成零延迟单元模型，再用 Verilator 对映射网表运行仿真产生 VCD，用于活动率功耗；该流程不是 SDF 时序仿真，仓库里也没有它所需的映射网表。

## 3. Issue #7 验收项状态

| 验收项 | 状态 |
|---|---|
| 门级仿真命令、网表版本和 SDF 版本可复现 | 阻塞：没有网表或 SDF |
| 代表性向量通过，且与 RTL 逐位一致 | 未开始：没有门级仿真实体 |
| X/unknown 传播场景有明确结论 | 未做：没有门级模型和反标时序 |
| 记录仿真时间预算和判定标准 | 未定义：先要确认工具和模型可运行，再定预算 |

## 4. 启动条件

1. 提交锁定 RTL 对应的门级网表（综合或 post-route）和 SDF；角覆盖至少 TT/SS/FF，或明确说明只有部分角。
2. 提交单元 Verilog 行为模型和 SDF 反标脚本（例如 VCS 的 `$sdf_annotate` / `+sdfverbose`），并在日志中记录网表、SDF、库版本或 SHA256。
3. 确认代表性向量和 RTL 黄金输出；定义“逐位一致”和 X/unknown 判据，不能把仿真完成本身作为通过。
4. 明确仿真时间预算和超时处理。
5. 准备上电、复位中断、连续任务和部分装载场景，检查 X 不写回输出、不污染后续状态。

## 5. 复现

```bash
python hw/flow/collect/gate_sdf_audit.py
# -> hw/results/issue07_gate_sdf/gate_sdf_audit.json
```

脚本只读文件系统与流程脚本文本，不运行 VCS、Genus 或 Innovus。

2026-12-22 在 rebase 后 main 062edd4 上复跑：`.sdf/.spef/.v/.vg/.def/.gds` 仍均为 0，P4 文本报告仍为 23 个，流程 SDF 反标命中 0。扫描排除 `__pycache__` 与 `hw/flow/collect/` 下的静态审计辅助脚本，避免把字节码或 `stdcell_dft_audit.py` 的局部变量名误计为反标流程；Issue #7 仍因缺少门级网表与 SDF 阻塞。
