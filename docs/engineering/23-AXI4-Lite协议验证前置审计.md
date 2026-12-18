# 23 AXI4-Lite 协议验证前置审计（Issue #6）

> 日期：2026-12-18　基线：main 98d6393　状态：**BLOCKED / 验证对象缺失**
> 脚本：`hw/flow/collect/axi_verification_audit.py`
> 数据：`hw/results/issue06_axi_verification/axi_verification_audit.json`

## 1. 结论

Issue #6 的两个参考对象都不在 main：

- `hw/rtl/axi/attn_axi4_lite_wrap.sv`：不存在；`hw/rtl/` 下没有 `axi/` 目录，也没有任何文件名含 `axi` 的 RTL。
- `docs/engineering/axi4_lite_uvm_plan.md`：不存在。

在 `hw/rtl` 与 `hw/tb` 中检索 `awvalid/wvalid/wstrb/bready/arvalid/rvalid/uvm/aclk/aresetn`，全部 0 条命中；也没有文件名含 `uvm` 的 testbench。当前没有 wrapper、寄存器映射、UVM agent/sequence 或崩溃日志，因此无法定位 UVM 崩溃，也无法运行 AW/W 顺序、B/R 反压、WSTRB、非法地址、busy 期间访问和复位中断测试。

VCS V-2023.12-SP2 在 VM 中可用（Issue #9/#11/#5 已用）；阻塞原因是当前仓库没有可测对象。UVM 库和许可证本轮未验证，因为连 UVM 测试文件都没有。

## 2. 盘点结果

| 检查项 | 结果 |
|---|---:|
| `hw/rtl/axi/attn_axi4_lite_wrap.sv` 存在 | 0 |
| `docs/engineering/axi4_lite_uvm_plan.md` 存在 | 0 |
| `hw/rtl`、`hw/tb` 中文件名含 `axi` | 0 |
| `hw/tb` 中文件名含 `uvm` | 0 |
| RTL/TB 中 AXI 握手信号命中（awvalid/wvalid/wstrb/bready/arvalid/rvalid） | 0 |
| RTL/TB 中 `aclk` / `aresetn` 命中 | 0 / 0 |
| RTL/TB 中 `uvm` 文本命中 | 0 |

现有三个方案使用原生 `ld_en/ld_sel/ld_addr/ld_data/start/busy/done/o_vld/o_addr/o_data` 端口，单时钟 `clk`；没有 AXI4-Lite 地址译码、写选通、读数据通道或响应通道。此前 #16 的时钟域审计同样记录了 `aclk=0`、AXI RTL 文件=0。

## 3. Issue #6 验收项与当前状态

| 验收项 | 状态 |
|---|---|
| 测试可在当前 VCS 环境一键运行 | 阻塞：没有 testbench |
| AW 先到、W 先到、同时到、B/R 反压、WSTRB、非法地址均有通过记录 | 未开始：没有 wrapper/寄存器映射 |
| busy 期间读写、读计算中寄存器、复位中断和连续事务 | 未开始：没有 wrapper/测试 |
| AXI 握手稳定性、响应顺序、寄存器副作用断言 | 未开始：没有 AXI 信号 |
| UVM 崩溃是否有许可证/工具限制的说明 | 无法判断：仓库内无 UVM 文件，也没有崩溃日志 |

## 4. 启动条件

1. 提供或先实现 `hw/rtl/axi/attn_axi4_lite_wrap.sv`，或明确一个可用的 AXI4-Lite 包装层；要有完整端口和复位语义。
2. 恢复 `docs/engineering/axi4_lite_uvm_plan.md` 或同等文档：寄存器/地址映射、写通道行为、busy 期间访问规则、读出计算中寄存器的规则、错误响应规则。
3. 提供原始 UVM testbench/sequence/agent 或最小复现和崩溃日志；若要记录 UVM 工具限制，需实际在当前 VCS 上尝试加载 UVM 库，而不是推测。
4. 确认 `aclk`/`aresetn` 是否存在及与 `clk` 同步关系；当前 RTL/TB 未检索到这些信号。
5. 再按 issue 要求补 AW/W 先后、WSTRB、非法地址、B/R 反压、busy 访问、复位中断和连续事务的定向+随机测试及断言。

## 5. 复现

```bash
python hw/flow/collect/axi_verification_audit.py
# -> hw/results/issue06_axi_verification/axi_verification_audit.json
```

脚本只读文件系统与 RTL/TB 文本，不生成 AXI RTL，不运行 UVM 或 VCS。
