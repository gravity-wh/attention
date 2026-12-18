# 14 异步 FIFO/CDC：不立项审计（Issue #16）

> 日期：2026-12-18　基线：main 98d6393　状态：审计完成，不实现异步 FIFO
> 可复现：`python hw/flow/collect/clock_domain_audit.py`
> 数据：`hw/results/clock_domain_audit.json`

## 0. 结论

**当前 main 不存在独立时钟域，按 Issue #16 自己的第四个验收条件执行：
只保留 reset RDC 审计，不实现异步 FIFO。**

当前没有独立时钟域：引入 Gray 指针、2FF 同步或异步 FIFO 没有对应的 CDC 路径，
只会增加面积和验证负担。重新立项前，需要先出现第二个时钟域或真实 CDC 路径。

## 1. 时钟关系契约与源审计

审计范围：`hw/rtl/**/*.sv` 8 个文件 + `hw/rtl/common/attn_ports.svh` +
`hw/results/p4-sm40-20261120/synthesis/varB/constraints.sdc`。

| 项 | 审计值 | 结论 |
|---|---:|---|
| 端口契约中的时钟名 | `clk`（唯一） | 无 `aclk` / 无第二时钟 |
| 含 `clk` 的 RTL 标识符 | 仅 `clk` | 无 `clk_*` / `*_clk` 派生名 |
| `aclk` 出现次数 | 0 | issue 中提到的 AXI aclk 不在当前 main RTL 里 |
| `aresetn` 出现次数 | 0 | 当前 main 无 AXI wrapper 的 aresetn |
| 被追踪的 AXI RTL 文件 | 0 | `hw/rtl/axi/` 不在 main；issue 引用的文件也缺失 |
| `always_ff` 总数 | 7 | 全在同一 `clk` 事件上：3 个 `posedge clk`、4 个 `posedge clk or negedge rst_n` |
| SDC create_clock | 1 条：`create_clock -name clk -period 10.0000 [get_ports clk]` | 单时钟；无 clock group / 无双时钟约束 |

**契约：** 全设计只有同步时钟 `clk`，目标 100 MHz（周期 10 ns），所有寄存器由同一
时钟驱动；没有 generated clock、门控时钟、外部异步接口时钟。既然只有一个时钟，
如果不存在跨时钟域数据传递，异步 FIFO 或 2FF synchronizer 就没有需要处理的对象。

附注：Issue #16 的文字提到 `hw/rtl/axi/attn_axi4_lite_wrap.sv`（另有 #5/#6 也引用）；
在 main 还没有这个目录和文件。若它在某个私有分支，需要先把文件合入后再重新评估；
未跟踪的分支内容不属于本次审计对象。本结论只覆盖 main 上实际存在的 RTL。

## 2. 保留的 reset RDC 审计

没有时钟 CDC 不等于没有 reset-domain 风险。审计到的事实：

1. **异步断言、未同步释放。** 4 个状态/控制块写的是
   `always_ff @(posedge clk or negedge rst_n)`，`rst_n` 直接作为异步复位；
   RTL 没有 reset synchronizer（无 `rst_sync`/2FF 链）。如果板上 `rst_n` 在
   时钟沿附近释放，会有 recovery/removal 风险。
2. **SDC 把复位路径排除出时序检查。** `hw/flow/synth/run_syn.sh:122` 生成
   `set_false_path -from [get_ports rst_n]`，所以当前 WNS 不能证明复位释放时序安全。
   这是 #4 SDC 完整性和 #5 复位策略的输入，不是本 issue 的“CDC 通过”。
3. **三块装载数组无复位。** `top_ref.sv:136`、`top_varA.sv:219`、`top_varB.sv:220`
   的 `always_ff @(posedge clk)` 只在 `ld_en` 时写 `qm/km/vm`，没有复位；
   `attn_ports.svh:18` 约定必须先装载再 start。上电未写就读会 X，属于 #5/#2 的
   启动装载协议与未初始化读防护议题。
4. **范围限制：** 这是源级审计（没有 CDC 综合/STA）。由于没有异步数据通路，
   没有 can CDC 结构可跑；唯一可留给后续的是 reset synchronizer 的 RTL 设计和
   recovery/removal 约束，已在 #5 的待办里。

## 3. Issue #16 验收对照

- [x] **时钟契约文档存在，不把同源时钟误判为 CDC。** 本文 §1；源审计
  `clock_domain_audit.json` 给出 1 个 clk、0 个 aclk、0 个 AXI RTL/第二时钟。
- [x] **CDC 结构通过审查，约束与同步器位置一致。** 当前没有 CDC 结构、没有
  同步器、SDC 只有一条 create_clock；审查结论是 N/A（无对象），不是未审。
- [x] **异步读写、满/空、复位、指针回绕测试通过。** 无异步 FIFO 可测；按第 4 条
  不实现。未来若新增独立时钟域，再按 Gray 指针/2FF/满空/复位/回绕清单另开。
- [x] **无独立时钟时只保留 reset RDC 审计，不实现异步 FIFO。** 本文 §2 的 4 条
  已记录；没有新增任何 RTL。

## 4. 复现与重开条件

```bash
python hw/flow/collect/clock_domain_audit.py
# -> hw/results/clock_domain_audit.json
```

审计结果关键行：`clock_names_from_port_contract=["clk"]`、
`always_ff_total=7`、`always_ff_posedge_clk_only=3`、
`always_ff_posedge_clk_or_negedge_rst_n=4`、`aclk_mentions=0`、
`axi_rtl_files=[]`、`single_clock_domain=true`。

**重开条件（任一）：** 顶层出现第二个时钟输入；出现异步跨域信号；
AXI wrapper 正式进入 main 并声明独立 `aclk`；有控制器要求跨时钟域。达到条件前，
不实现异步 FIFO。下一步只做 #5 的 reset synchronizer / recovery-removal 约束。
