# 23 AXI4-Lite 协议验证（Issue #6）

> 日期：2026-12-20　基线：main 98d6393　状态：**COMPLETE：wrapper、寄存器映射、定向+随机协议回归完成**
> 代码：`hw/rtl/axi/attn_axi4_lite_wrap.sv`、`hw/tb/sys/tb_axi_attn_wrap.sv`、`hw/flow/sim/axi_regress.sh`
> 数据：`hw/results/issue06_axi_verification/axi_wrap/`、`axi_verification_audit.json`

## 1. 结论

Issue #6 原先的两个参考对象不在 main：`hw/rtl/axi/attn_axi4_lite_wrap.sv` 和
`docs/engineering/axi4_lite_uvm_plan.md`。本轮在 issue 分支补齐了 AXI4-Lite wrapper、
寄存器映射和定向+随机协议测试，并在 VCS V-2023.12-SP2 上对 ref/varA/varB 三个方案
实际运行通过。

- `attn_axi4_lite_wrap` 实例化同一个 `ATTN_AXI_DUT`（默认 top_varB，可用宏选 ref/varA）。
- 测试完成 543 个检查/方案，`errors=0`、`sva_fail=0`，三方案 `status=PASS`。
- 覆盖 AW 先到、W 先到、同时到，B/R 反压，WSTRB 字节使能，非法地址 SLVERR，
  busy 期间读写，计算中读状态，流中异步复位和连续任务。
- 原仓库没有 UVM 文件或崩溃日志，本轮没有复现或定位 UVM 崩溃；交付的是替代的
  directed+random 协议测试。它覆盖 wrapper 的 AXI 协议接口，不等同于原 UVM 回归。

## 2. 寄存器映射

字节地址，32 位寄存器，`W1P` 表示写 1 产生单周期脉冲、读回 0。

| 地址 | 名称 | 说明 |
|---:|---|---|
| 0x00 | CTRL | bit0 START W1P；bit1 SOFT_RST W1P；bit2 CLEAR_DONE W1P |
| 0x04 | STATUS | bit0 busy；bit1 done_sticky；bit2 out_count!=0；bit3 core_o_vld；bit4 core_done |
| 0x08 | LOAD_ADDR | RW；[7:0] 地址；[9:8] 矩阵选择（0=Q，1=K，2=V） |
| 0x0C | LOAD_DATA | RW；写入触发一个 `ld_en` 脉冲，[15:0] FP16 |
| 0x10 | LAST_OUT_ADDR | RO；最近捕获的 core o_addr |
| 0x14 | LAST_OUT_DATA | RO；最近捕获的 core o_data |
| 0x18 | OUT_IDX | RW；OUT_DATA/OUT_VALID 的 0..255 下标 |
| 0x1C | OUT_DATA | RO；outmem[OUT_IDX]，未有效时为 0 |
| 0x20 | OUT_COUNT | RO；自最近一次被接受的 START 起捕获的 o_vld 数 |
| 0x24 | OUT_VALID | RO；out_seen[OUT_IDX] |
| 0x28 | LOAD_COUNT | RO；复位以来被接受的 LOAD_DATA 写入数 |

未列出的地址返回 SLVERR。LOAD_ADDR/LOAD_DATA 写入在 busy=1 时返回 SLVERR 且不改状态；
CTRL.start 在 busy=1 时也返回 SLVERR。读状态、读 OUT_COUNT 在 busy 期间正常；
SOFT_RST 在 busy 期间也可以使用。

## 3. 协议行为与断言

- AW 和 W 通道各自有 pending 寄存器：AW 先到、W 先到或同拍都接受，两个都到后执行
  一次写并产生单拍 BVALID。BVALID/BRESP 在 BREADY=0 时保持不变。
- AR 通道接受后产生 RVALID；RVALID/RDATA/RRESP 在 RREADY=0 时保持不变。
- 每次只有一个 outstanding 读或写；响应必须在双方握手之后出现。
- 每次 `core o_vld` 写入 outmem 并增加 out_count；`core done` 置 done_sticky，
  写 CTRL.CLEAR_DONE 清除。
- 写 CTRL.start 后下一 cycle 产生 start_q 脉冲；写 LOAD_DATA 后下一 cycle 产生
  `ld_en` 脉冲并把 LOAD_COUNT 加一。
- s_axi_aresetn=0 同时复位 wrapper 和 core（core 的数组不受复位影响）。

测试台 `tb_axi_attn_wrap.sv` 中的断言与监视：
`BVALID/BRESP held`、`RVALID/RDATA/RRESP held`、`AWVALID/AWADDR held`、
`WVALID/WDATA/WSTRB held`、`ARVALID/ARADDR held`、`BVALID before both AW and W accepted`、
`RVALID before AR accepted`、BRESP/RRESP 只允许 OKAY/SLVERR。

## 4. VCS 结果

运行：`cd hw && bash flow/sim/axi_regress.sh`（或 `make axi`）。脚本从 config 读
q/QF/LUT，编译三个方案并跑 `tb_axi_attn_wrap.sv`；seed=20261220，向量 `s20260101`。

| DUT | checks | errors | sva_checks | sva_fail | aw_first | w_first | simul | b_backpressure | r_backpressure | wstrb | illegal | status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| top_ref | 543 | 0 | 7464 | 0 | 785 | 504 | 517 | 148 | 1 | 3 | 4 | PASS |
| top_varA | 543 | 0 | 4060 | 0 | 785 | 504 | 517 | 148 | 1 | 3 | 4 | PASS |
| top_varB | 543 | 0 | 3344 | 0 | 785 | 504 | 517 | 148 | 1 | 3 | 4 | PASS |

`aw_first`/`w_first`/`simul` 是 1806 次写入的协议顺序计数（768 次装载×2 + 定向写入）。
`b_backpressure=148` 来自随机 10% 的 BREADY 延迟；`r_backpressure=1` 来自一次 3 拍
RREADY 延迟。`wstrb=3` 为三次部分字节写入，读回值分别为 0x55、0x155、0xAB34；
`illegal=4` 对应对非法地址/忙时写入的 SLVERR 检查。全部通过。

结果验证的副作用链：LOAD_COUNT 从 0 到 770（2 次 WSTRB 写入 + 768 次装载）；
CTRL.start 后 STATUS.busy=1；完成后 done_sticky=1，写 CLEAR_DONE 后回 0；
完成时 OUT_COUNT=256，OUT_DATA[0..255] 与黄金 expv 逐项一致。

VCS 日志在 `hw/results/issue06_axi_verification/axi_wrap/`：`axi_{ref,varA,varB}.log`、
build_*.log、summary.txt；一次性脚本运行记录在 `script_run.txt`。

## 5. UVM 的替代边界

仓库内没有 `docs/engineering/axi4_lite_uvm_plan.md`，也没有 UVM agent/sequence、
UVM 崩溃日志或 UVM 测试文件。本轮没有运行 UVM，也没有据此判断崩溃来自许可证或工具。
交付的 directed+random 测试覆盖：

- AXI4-Lite 五个通道的 valid/ready 握手和 backpressure；
- AW/W 任意顺序、WSTRB、SLVERR、寄存器读写与副作用；
- busy 期间访问、计算中状态读取、流中异步复位、连续任务与结果数据读取。

未覆盖：UVM sequence/scoreboard/coverage 语义、原 UVM 回归可能暴露的仿真器崩溃。
确认或排除 UVM 崩溃仍需原始 UVM 文件与日志。

## 6. 复现

```bash
cd hw
bash flow/sim/axi_regress.sh     # 或 make axi
python flow/collect/axi_verification_audit.py
```

`axi_regress.sh` 需要 VCS；若 PATH 中没有 VCS，会尝试
`/usr/synopsys/vcs/V-2023.12-SP2`。结果写到 `runs/axi_wrap/`。
`axi_verification_audit.py` 读取 wrapper、测试台和日志，生成
`hw/results/issue06_axi_verification/axi_verification_audit.json`。
