# 18 反压、skid buffer 与同步 FIFO（Issue #9）

> 日期：2026-12-21　基线：main f05fdaf　状态：同步 FIFO 模块与 VCS 单测完成；wrapper 后由 PR #28 合入 main，FIFO 尚未接入
> 代码：`hw/rtl/common/attn_sync_fifo.sv`、`hw/tb/unit/tb_attn_sync_fifo.sv`
> 数据：`hw/results/issue09_sync_fifo/fifo_analysis.json`、`vcs_sim.log`、`vcs_compile.log`

## 1. 结论

本 issue 的 f05fdaf 基线上，core 没有反压：只输出 `o_vld`，顶层端口里没有 `o_ready`；`ld_en` 由装载方控制，也没有 ready。PR #28 后续合入的 `attn_axi4_lite_wrap.sv` 位于 core 外围，没有改变 core 接口，也没有接入本 FIFO。如果下游可能停顿，任何有限深度的缓冲都只能吸收有上限的停顿。

main `f05fdaf` 在测试平台加入 Q 流式重叠装载，没有改变 RTL 接口。VCS random N=1 实测：varB 启动前预装 K（256 拍）、V（256 拍）和 Q 首行（16 拍），共 528 拍；剩余 15 行 Q（240 个元素）在计算期间补装，不计入端到端拍数。纯计算仍为 1423 拍，因此当前基线是 **1951 = 528 + 1423**。ref/varA 仍需一次读全 Q，`Q_PRELOAD_ROWS=16`，实测 `ld=768`，时延不变。旧归档 `metrics.csv` 中 varB 的 2191 拍（1423 + 768）只作历史对照。

本分支交付一个参数化的同步 FIFO（FWFT，队头直接出），深度 2 和 4 均通过 VCS 验证：写满拒绝、读空、同时读写、4000 拍随机反压、运行中复位清空全部通过。深度 4、宽度 24 bit（8 bit 地址 + 16 bit 数据）的寄存器面积下限约 402.9 µm²，按 SMIC40 `DFFQ_X1M` 4.0698 µm² 计算，仅为纯寄存器下界，不含 mux、控制与布线。

建议：输出侧加一层深度 4 的同步 FIFO 吸收短停顿。如果 AXI 主机无限期不消费，深度 4 等小深度会溢出；通用持续流也没有有限深度方案，需要给核心增加 output stall（或让 FIFO 满时冻结 C 级）。本任务单次最多 256 个输出，D=256 可存完整结果，对无限期停顿是有限但高代价的备选：256×24 bit 需要 6144 bit，寄存器面积下限约 25,005 µm²，占 varB tt 面积 34.1%（仅触发器下界，未综合）。如果输出可超过 256 个或要求持续流，仍须 ready 反压或冻结。异步 FIFO 不在本轮范围，当前单时钟设计也不需要它（见 #16）。

## 2. 边界梳理

| 边界 | f05fdaf 基线 RTL | 存在的问题 | 建议 |
|---|---|---|---|
| 装载 → `qm/km/vm` | `ld_en`、`ld_sel`、`ld_addr`、`ld_data`；没有 `ld_ready` | 装载方若不能暂停，会丢数据；当前 tb/loader 自己控制 `ld_en`，所以功能用例正常 | loader 能暂停就不必加 FIFO；不能暂停则在装载口加同步 FIFO，用 `ld_ready` 反压 |
| 核心 → 输出 | `o_vld/o_addr/o_data`；无 `o_ready` | 下游不接收时没有停核心的路径；`done` 与最后一拍 `o_vld` 同拍 | 在核心与输出寄存器之间加 `out_ready`；FIFO 满时冻结 C 级或让核心暂停发射 |
| 输出 → AXI 寄存器 | 本 issue 基线 f05fdaf 没有 `hw/rtl/axi/attn_axi4_lite_wrap.sv`；PR #28 已把 wrapper 合入 main，但 FIFO 尚未接入 | 无法核对 FIFO 与 wrapper 的接受条件及 `aresetn`；集成与协议测试未做 | wrapper 已在 main；接入时用本 FIFO 的 `out_ready` 接其接受条件，再跑协议测试与六类回归 |
| 反压传播 | 无 | 只有 FIFO、没有上游 ready 时，只能靠“有界停顿”保证不溢出 | 将 `out_ready` 接到 `in_ready` 逻辑（满则停核心）；或者明确写下主机最大停顿拍数 |

## 3. 同步 FIFO 的 valid/ready 语义

模块端口：

```text
clk, rst_n
in_valid, in_ready, in_data[WIDTH-1:0]
out_valid, out_ready, out_data[WIDTH-1:0]
```

规则：

1. `in_valid && in_ready` 的上升沿写入一个元素；`in_ready = (count < DEPTH)`。
2. `out_valid && out_ready` 的上升沿消费队头；`out_valid = (count != 0)`。
3. 写满后 `in_ready=0`，上游必须保持 `in_valid` 与 `in_data` 稳定；下游停顿时 `out_data` 保持稳定。
4. 队空时写一个元素，下一拍 `out_valid` 拉高，`out_data` 就是该元素（1 拍写后可见，first-word fall-through）。
5. `rst_n` 异步低有效；复位后 `count=0`、`out_valid=0`，旧数据被清掉。本模块只用 `clk` 单时钟。

空 → 写 → 读的时序（每格 1 拍；`out_ready=1` 时在第 3 拍消费）：

```text
cycle      0    1    2    3    4
clk        _|‾|_|‾|_|‾|_|‾|_|‾|_
in_valid   ____/‾‾‾‾\__________
in_ready   ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾
in_data    ----[ D0 ]-----------
out_valid  _________/‾‾‾‾\______
out_ready  ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾
out_data   ---------[ D0 ]------
```

## 4. 深度计算

varB 纯计算 1423 拍输出 256 个元素，计算窗口平均 0.18 个/拍；按端到端 1951 拍计算平均为 0.13 个/拍。峰值取 1 个/拍（零组跳过的行会更密集）。设下游停顿 L 拍、上游无法停，FIFO 初态为空时最多积压 min(256, L) 个元素，所以需要 **D ≥ L** 才能不溢出。RTL 的 `DEPTH` 可为任意正整数，L≥1 时真实最小值为 D=L（如 L=3 时 D=3，L=5 时 D=5）；L=0 无需缓冲。下表是按 2 的幂向上取整后的建议深度，不是最小值：

| 主机最大停顿 L（拍） | 建议深度 D（向上取 2 的幂） | 说明 |
|---:|---:|---|
| 0–1 | 1 | 只吸收 1 拍寄存器反压 |
| 2 | 2 | 两拍停顿内不丢数据 |
| 3–4 | 4 | L=3、4 时真实最小值分别为 3、4；取 2 的幂后建议 4，可吸收 4 拍 |
| 5–256 | 8…256 | 真实最小值为 L；取 2 的幂后建议 8…256，256 深可存完整结果 |
| 无上限（单任务，最多 256 个输出） | 256（代价高） | 可存完整结果；寄存器下限约 25,005 µm²，占 varB tt 34.11%，未综合 |
| 无上限（持续流或输出超过 256） | 无有限解 | 任意有限深度都可能溢出；必须让 `ready` 传到核心/上游，或冻结计算 |

深度 4 是短停顿下的折中：能吸收 4 拍，数据位 24×4=96 bit，面积下限约 403 µm²。本任务单次最多 256 个输出；D=256（完整结果，24 bit）为 6144 bit，寄存器面积下限约 25,005 µm²（占 varB tt 34.11%，未综合），可在无上限停顿时存下整次结果，是有限但高代价的备选，不作为首选。输出可超过 256 个或要求持续流时，仍须 ready 或冻结。

## 5. 面积、延迟与吞吐

面积锚点取 SMIC40 TT 的 `DFFQ_X1M_A9TR40 = 4.0698 µm²`（来自 Liberty 的 `cell(DFFQ_X1M_A9TR40)`），只算数据寄存器和计数器，不含 mux/控制/扫描单元，**不是综合结果**：

| 深度 D | 位宽 W | 数据 bit | 计数器 bit | 寄存器面积下限 µm² | 占 varB tt 73,296.9 µm² |
|---:|---:|---:|---:|---:|---:|
| 1 | 16 | 16 | 1 | 69.19 | 0.094% |
| 2 | 16 | 32 | 2 | 138.37 | 0.189% |
| 2 | 24 | 48 | 2 | 203.49 | 0.278% |
| 4 | 16 | 64 | 3 | 272.68 | 0.372% |
| 4 | 24 | 96 | 3 | 402.91 | 0.550% |

延迟与吞吐：

- 写握手到 `out_valid`：1 拍（队空时写入，下一拍可见）。
- 空 → 首个输出：1 拍；`out_ready=1` 时 `out_valid` 与 `out_data` 同拍可用。
- 稳态吞吐：每拍 1 个 FIFO 字（24 bit：8 bit 地址 + 16 bit 数据）。100 MHz 下按 24-bit FIFO 字计峰值 300 MB/s，其中 16-bit 数据载荷为 200 MB/s；峰值样本率为 100 M 样本/s。varB 计算窗口内平均输出 0.18 个样本/拍（约 17.99 M 样本/s），端到端 1951 拍平均 0.13 个样本/拍（约 13.12 M 样本/s），均远低于 100 M 样本/s 的峰值样本率。
- 满时 `in_ready=0`；若下游在满时消费一拍，下一拍 `in_ready` 恢复，之后可连续 1 拍/元素，没有额外吞吐损失。

## 6. 仿真与断言

环境：VCS V-2023.12-SP2_Full64（VM），命令：

```bash
vcs -full64 -sverilog -timescale=1ns/1ps attn_sync_fifo.sv tb_attn_sync_fifo.sv -o simv_fifo
./simv_fifo
```

testbench 对 DEPTH=2 和 DEPTH=4 各跑：

- 复位后 `out_valid=0, in_ready=1`；
- 连续写满、满时再写被 `in_ready=0` 拒绝、按序读出 DEPTH 个；
- 不为空且未满时连续 4 组同时 push/pop，检查顺序和 count；
- 4000 拍随机 `in_valid` / `out_ready`（约 55% / 60%），用 SystemVerilog queue 做 scoreboard，逐拍比较输出顺序；
- 队列满时异步复位，`out_valid/count` 立即清零，释放后能再做一次完整写读。

断言（对两个深度都启用）：

```systemverilog
property p_out_stable; @(posedge clk) disable iff (!rst_n)
  (out_valid && !out_ready) |=> (out_valid && $stable(out_data)); endproperty
property p_count_range; @(posedge clk) disable iff (!rst_n) (dut.count <= DEPTH); endproperty
property p_flags; @(posedge clk) disable iff (!rst_n)
  (in_ready == (dut.count < DEPTH)) && (out_valid == (dut.count != 0)); endproperty
```

实测输出（`hw/results/issue09_sync_fifo/vcs_sim.log`）：

```text
[PASS] fifo_harness DEPTH=2 WIDTH=16 errors=0
[PASS] fifo_harness DEPTH=4 WIDTH=16 errors=0
[TB PASS] attn_sync_fifo DEPTH=2 and DEPTH=4, all checks passed
```

编译日志 `vcs_compile.log` 末尾为 `compile_rc=0`；仿真日志末尾 `sim_rc=0`。

## 7. 范围与尚未完成的部分

- 本分支交付同步 FIFO 模块和单元验证，**没有把 FIFO 接到 top_varB 或 AXI wrapper**。本 issue 的基线 `f05fdaf` 只改测试平台的 Q 装载调度，core 仍没有 `o_ready` 端口，当时 main 也没有 AXI wrapper；PR #28 后续已把 `hw/rtl/axi/attn_axi4_lite_wrap.sv` 合入 main，但 FIFO 仍未接入，集成测试未做。
- 接入前置条件：给核心加输出停顿（或明确主机最大停顿不超过 4 拍并留足余量）；wrapper 已在 main，接入时用 `out_ready` 接它的寄存器接受条件；再跑协议测试与六类回归。
- 面积是寄存器下限估算，不是 Genus 综合；若综合后 mux/控制使面积明显增长，以真实报告为准。
- 异步 FIFO、CDC 不在本 issue 范围，且当前是单时钟域（#16 已审计）。

## 8. 复现

```bash
python hw/flow/collect/fifo_analysis.py
# -> hw/results/issue09_sync_fifo/fifo_analysis.json；断言 1951=528+1423，2191 仅作旧归档
```

脚本读取 `hw/config/variants.mk` 的 `qpre_varB=1`、`hw/results/metrics.csv` 的 `cycles_calc=1423` 与面积，并校验旧 `cycles=2191` 未被当作当前值。它不启动 EDA；VCS FIFO 单测结果见同目录日志，1951 拍的 varB VCS 实测记录在 `issue-03-load-roofline` 分支的 `hw/results/issue03_rebaseline/`。
