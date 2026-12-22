# 22 ECC/parity 与 MBIST 前置条件审计（Issue #17）

> 日期：2026-12-18；2026-12-22 按 rebase 后 main 062edd4 与 #2 合并结论更新　基线：SMIC40 TT Liberty 数据采集于 98d6393　状态：**BLOCKED / 当前 DFF 架构不立项**（#2 已保持 DFF，无多 bit SRAM 宏）
> 脚本：`hw/flow/collect/ecc_mbist_audit.py`
> 数据：`hw/results/issue17_mbist_ecc/ecc_mbist_audit.json`

## 1. 结论

Issue #2（PR #32，merge `aa1c888`）已完成存储体系选型，结论是三个方案继续使用 **DFF 阵列**：latch 因缺少扫描引脚与单相时钟方案不采用，多 bit 1R1W SRAM 编译宏在 PDK 中不存在，也不采用单 bit RF1R1WS 自建阵列。`hw/rtl/common/attn_mem_1r1w.sv` 是 #2 的可仿真 1R1W wrapper，只做读写行为与单元验证，没有接入 top，当前 RTL 也没有硬件 valid 位。

因此当前 RTL 没有任何 SRAM 宏实例、ECC/parity 逻辑或 MBIST collar；`hw/rtl` 下搜索 `SRAM|MBIST|ECC|parity|RF1R1WS|BIST` 命中 0 条。存储器项仍是综合出来的 DFF 阵列：varB 共 9411 个寄存器，其中 qm/km/vm 7680 bit，s_row 512、pu_row 272、erow 544 bit（P4 综合面积 67,960.6 µm²）。

SMIC40 标准单元库里确实有 3 个单 bit 1R1W **寄存器文件单元**（不是编译宏）：

| Liberty 单元 | 面积 (µm²) | 端口 | 类型/属性 |
|---|---:|---|---|
| `RF1R1WS_X1M_A9TR40` | 3.1122 | RBL/RWL/WBL/WWL | latch（`enable=WWL`），`dont_use=true`、`dont_touch=true` |
| `RF1R1WS_X1P4M_A9TR40` | 3.8304 | 同上 | 同上 |
| `RF1R1WS_X2M_A9TR40` | 3.8304 | 同上 | 同上 |

这些单元只有逐 bit 的读写字线/位线接口，不能直接当作带 ECC/MBIST 的 SRAM 宏；`dont_use` 意味着综合不会自动映射。#2 已比较后决定不采用它们自建阵列；它们只保留为未来重新选型时的候选，当前没有已选定的宏或外围。因此 #17 在当前 DFF 架构下没有适用的 ECC/MBIST 对象，继续保持 OPEN/BLOCKED。

## 2. 核查结果

Liberty 来自 `D:\virtual machine\centos7-eda\sc9mc_tt.lib`（68,834,930 B，SHA256 `07cc4778…3b2b2f`；完整哈希在 JSON）。解析器只提取了 RF1R1WS_* 单元字段，不把 68 MB 库提交进仓库。PDK 里同时存在 RF1R1WS 的 OA/FRAM 视图（标准单元库中），不是独立的多 bit SRAM macro。

已知限制：

- 三个单元都是单 bit 1R1W 寄存器文件位单元，基于 latch；没有多 bit 字宽、地址译码或内置 ECC/MBIST。
- `dont_use=true`、`dont_touch=true`；如果自建阵列，需要明确是否取消 dont_use、如何映射/仿真，并给出读写外围与阵列面积。
- 当前 P4 综合结果没有实例化 RF1R1WS；已有面积/时序是 DFF 阵列的数据，不能用于推断 RF 阵列。

## 3. 如果未来改变 DFF 结论并采用 1R1W 阵列，ECC 的条件尺寸

以下按标准 Hamming SECDED 核算位数，尚未实现：

- 10-bit 数据字（varA/varB 的 QB=10 q/k/v）：需要 5 个校验位，字宽 15 bit，寄存器开销 +50%。若 768 个字分别保护 Q/K/V，需要额外 768×5 = 3840 个存储 bit。
- 16-bit 数据字（ref QB=16）：需要 6 个校验位，字宽 22 bit，开销 +37.5%。

代价还包括存储位之外的逻辑：读路径要在 QK/PV 之前加 ECC 解码（校验子 XOR + 纠错 mux），写路径加编码；当前 q/k/v 是 10 bit 定点阵列，但阵列很深，ECC 逻辑会进入关键路径。软错误率、双 bit 错误是否只检测不纠正、是否只对某一类存储保护，目前没有基线数据，不能给出面积/时序收益。

## 4. MBIST 与错误注入

按 issue 验收要求，需要 March 测试、BIST collar、错误注入覆盖可纠/不可纠场景，以及模式/复位/测试访问路径和测试时间。#2 已决定保持 DFF，当前没有 SRAM 宏的测试接口、没有 BIST 控制器，也没有可注入故障的 SRAM 模型；缺少这些对象时，编写 MBIST 只能验证虚构模型，不能产生可签核结论，本轮不实现。

将来启动条件：

1. 当前 #2 已决定保持 DFF，因此启动前提是未来重新选型：选定至少一个具体 SRAM 宏或自建 RF 阵列，给出位宽、深度、宏数量、读延迟和端口；
2. 有宏的 Liberty/LEF/GDS 或可仿真 Verilog（自建阵列则需完整读写外围与阵列模型）；
3. 明确 ECC/parity 是每字保护、每行保护还是只做检测，以及错误上报/中断路径；
4. 有 March 测试算法、BIST collar 的时钟/复位/测试模式定义，以及故障注入模型；
5. 工具环境允许综合、时序和故障仿真（当前重建 VM 只有 VCS/Verdi/SCL，没有 Genus/Innovus）。

## 5. 复现

```bash
python hw/flow/collect/ecc_mbist_audit.py
# -> hw/results/issue17_mbist_ecc/ecc_mbist_audit.json
```

脚本只读 Liberty 和 `hw/rtl`，不生成 RTL 或宏。
