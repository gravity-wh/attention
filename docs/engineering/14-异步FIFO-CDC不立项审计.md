# 14 异步 FIFO/CDC：不立项审计（Issue #16）

> 日期：2026-12-18；2026-12-22 按 rebase 后 main c635d39 更新　状态：审计完成，不实现异步 FIFO
> 可复现：`python hw/flow/collect/clock_domain_audit.py`
> 数据：`hw/results/clock_domain_audit.json`

## 0. 结论

**当前 main 不存在独立时钟域，按 Issue #16 自己的第四个验收条件执行：
只保留 reset RDC 审计，不实现异步 FIFO。**

AXI4-Lite wrapper 已合入 main，但它的 `s_axi_aclk` 直接驱动 `u_core.clk`，wrapper 与 core
共用同一时钟；`attn_sync_fifo` 和 `attn_out_ctrl` 也都由单一时钟驱动。引入 Gray 指针、
2FF 同步或异步 FIFO 仍没有对应的 CDC 路径，只会增加面积和验证负担。重新立项前，
需要先出现第二个独立时钟域或真实 CDC 路径。

## 1. 时钟关系契约与源审计

审计范围：`hw/rtl/**/*.sv` 12 个文件 + `hw/rtl/common/attn_ports.svh` +
`hw/results/p4-sm40-20261120/synthesis/varB/constraints.sdc`。

| 项 | 审计值 | 结论 |
|---|---:|---|
| 顶层端口契约中的时钟名 | `clk`（唯一） | core 顶层仍为单时钟 |
| 含 `clk` 的 RTL 标识符 | `clk`、`s_axi_aclk` | `s_axi_aclk` 是 wrapper 端口时钟名，不是第二时钟域 |
| 含 `aclk` 的标识符与出现次数 | 仅 `s_axi_aclk`，3 次 | wrapper 与 core 共用 |
| 含 `aresetn` 的标识符与出现次数 | 仅 `s_axi_aresetn`，4 次 | wrapper 的异步复位输入 |
| 被追踪的 AXI RTL 文件 | 1 个：`hw/rtl/axi/attn_axi4_lite_wrap.sv` | 已合入 main |
| `always_ff` 总数 | 11 | 3 个 `posedge clk`、7 个 `posedge clk or negedge rst_n`、1 个 `posedge s_axi_aclk or negedge s_axi_aresetn` |
| SDC create_clock | 1 条：`create_clock -name clk -period 10.0000 [get_ports clk]` | 单时钟；无 clock group / 无双时钟约束 |

**契约：** core 顶层仍只接收单一时钟 `clk`，目标 100 MHz（周期 10 ns）。AXI4-Lite wrapper
对外使用 `s_axi_aclk`，并将同一信号直接接到 `u_core.clk`；wrapper 内部唯一时序块也由
`s_axi_aclk` 上升沿触发。全设计只有一个同步时钟域；没有 generated clock、门控时钟或
独立外部异步接口时钟。没有跨时钟域数据传递，异步 FIFO、Gray 指针或 2FF synchronizer
没有需要处理的对象。

附注：`s_axi_aclk` 与 core 的 `clk` 同源直连，`clock_domain_audit.json` 的
`axi_wrapper_connects_core_clk_to_s_axi_aclk=true` 记录了该连接。若后续把 wrapper 作为
独立顶层并给它接入与 core 不同源的时钟，需要重新评估；当前 main 不构成独立时钟域。

## 2. 保留的 reset RDC 审计

没有时钟 CDC 不等于没有 reset-domain 风险。审计到的事实：

1. **异步断言、未同步释放。** 7 个 core/common 状态或控制块使用
   `always_ff @(posedge clk or negedge rst_n)`，`rst_n` 直接作为异步复位；AXI wrapper
   另有 1 个块使用 `always_ff @(posedge s_axi_aclk or negedge s_axi_aresetn)`，并把
   `core_rst_n = s_axi_aresetn & ~soft_reset_q` 送入 `core.rst_n`。RTL 中没有 reset
   synchronizer（无 `rst_sync`/2FF 链）；复位在时钟沿附近释放会有 recovery/removal 风险。
2. **SDC 把复位路径排除出时序检查。** `hw/flow/synth/run_syn.sh:122` 生成
   `set_false_path -from [get_ports rst_n]`，所以当前 WNS 不能证明复位释放时序安全。
   这是 #4 SDC 完整性和 #5 复位策略的输入，不是本 issue 的“CDC 通过”。
3. **三块装载数组无复位。** `top_ref.sv:136`、`top_varA.sv:219`、`top_varB.sv:220`
   的 `always_ff @(posedge clk)` 只在 `ld_en` 时写 `qm/km/vm`，没有复位；
   `attn_ports.svh:18` 约定必须先装载再 start。上电未写就读会 X，属于 #5/#2 的
   启动装载协议与未初始化读防护议题。
4. **范围限制：** 这是源级审计（没有 CDC 综合/STA）。由于没有异步数据通路，
   没有可跑的 CDC 结构；唯一可留给后续的是 reset synchronizer 的 RTL 设计和
   recovery/removal 约束，已在 #5 的待办里。

## 3. Issue #16 验收对照

- [x] **时钟契约文档存在，不把同源时钟误判为 CDC。** 本文 §1；源审计
   `clock_domain_audit.json` 给出 `always_ff_posedge_clocks=["clk","s_axi_aclk"]`、
   `axi_wrapper_connects_core_clk_to_s_axi_aclk=true`、`single_clock_domain=true`。
- [x] **CDC 结构通过审查，约束与同步器位置一致。** 当前没有 CDC 结构、没有
  同步器、SDC 只有一条 create_clock；审查结论是 N/A（无对象），不是未审。
- [x] **异步读写、满/空、复位、指针回绕测试通过。** 无异步 FIFO 可测；按第 4 条
  不实现。未来若新增独立时钟域，再按 Gray 指针/2FF/满空/复位/回绕清单另开。
- [x] **无独立时钟时只保留 reset RDC 审计，不实现异步 FIFO。** 本文 §2 的 4 条
  已记录；本 issue 没有新增任何 RTL。

## 4. 复现与重开条件

```bash
python hw/flow/collect/clock_domain_audit.py
# -> hw/results/clock_domain_audit.json
```

审计结果关键行：`clock_names_from_port_contract=["clk"]`、
`always_ff_total=11`、`always_ff_posedge_clk_only=3`、
`always_ff_posedge_clk_or_negedge_rst_n=7`、
`always_ff_posedge_s_axi_aclk_or_negedge_s_axi_aresetn=1`、
`aclk_mentions=3`、`aresetn_mentions=4`、
`axi_rtl_files=["hw/rtl/axi/attn_axi4_lite_wrap.sv"]`、
`axi_wrapper_connects_core_clk_to_s_axi_aclk=true`、`single_clock_domain=true`。

**重开条件（任一）：** 顶层出现第二个时钟输入；出现异步跨域信号；
AXI wrapper 声明独立于 `core.clk` 的时钟域；有控制器要求跨时钟域。当前 AXI wrapper
已进入 main，但 `s_axi_aclk` 与 `core.clk` 直连共用。达到上述条件前，不实现异步 FIFO。
下一步只做 #5 的 reset synchronizer / recovery-removal 约束。
