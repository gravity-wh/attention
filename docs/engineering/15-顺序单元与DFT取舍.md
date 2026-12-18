# 15 顺序单元与 DFT 取舍：latch 只解决哪类问题（Issue #14）

> 日期：2026-12-18　基线：main 98d6393 / varB SMIC40　状态：审计完成，不改 RTL
> 数据：`hw/results/stdcell_dft_audit.json`；脚本：`hw/flow/collect/stdcell_dft_audit.py`

## 0. 结论

**当前不把 DFF 换成 latch，不采用 latch-based time borrowing。**
库里 latch 的单元面积较小，但使用时需要处理额外的时序与 DFT 代价：

- 同驱动 `LATNQ_X1M` 2.394 µm² vs `DFFQ_X1M` 4.0698 µm²（−41.18%）；
  相对扫描 DFF `SDFFQ_X1M` 5.2668 µm² 小 54.5%。
  **但 54 个 LAT 单元里 0 个有 SE/SI 扫描引脚**；用 latch 必须自己加 scan test mux。
- 当前设计是**单相边沿触发**：7 个 always_ff 全在同一个 `clk`，没有两相非交叠时钟/
  脉宽发生器。latch 的时间借用要求透明期间/关闭沿配套的相位预算；直接替换会
  引入 race、hold 和透明穿透风险，不能依赖综合器自动修复。
- 当前综合功耗分组 `latch = 0.000%`、`register = 68.70%`，说明全部是边沿触发器；
  没有 latch 存量可回收。`SDFF` 被工具用来当 load-enable mux 也不等于 DFT 已签核。
- **采用条件：** 只有在得到一个两相（或 pulse-latch）时钟方案、逐条路径的借时预算、
  完整 hold/时序签核、同面积/覆盖率的 scan 替代方案后，才讨论 latch 存储；当前不满足。
- **不采用条件：** 单相 `always_ff` 架构、无 scan 插入/ATPG、无 hold 约束、无 post-route
  反标时，不把 DFF 改为 latch，也不把 latch 作为默认的面积优化手段。

## 1. 数据：SMIC40 TT 库的 cell 级锚点

解析 `sc9mc_logic0040ll_base_rvt_c40_tt_typical_max_1p10v_25c.lib`：

| Cell | 类型 | 面积 µm² | 引脚 | 备注 |
|---|---|---:|---|---|
| `LATNQ_X1M_A9TR40` | latch | 2.394 | D, GN, Q | `enable : "(!GN)"`，低电平透明；无 scan 引脚 |
| `DFFQ_X1M_A9TR40` | DFF | 4.0698 | CK, D, Q | 边沿触发，无使能/复位 |
| `SDFFQ_X1M_A9TR40` | scan DFF | 5.2668 | CK,D,Q,SE,SI... | 有 SE/SI；比 DFFQ_X1M **+29.41%** |
| 全部 LAT* | 54 个 | — | 仅 D/G/Q/复位/置位 | **带 SE/SI 的 0 个** |

从这些锚点得到的**面积上限敏感性**（仅用于估计面积差异，不代表推荐的网表）：

```
varB 寄存器 9411（metrics.csv varB-sm40-tt）
全部按 DFFQ_X1M 估：9411×4.0698 = 38,300.9 µm²
全部按 LATNQ_X1M 估：9411×2.394 = 22,529.9 µm²
面积差 15,771.0 µm² = varB tt 面积 73,296.9 的 21.52%
```

这是“把所有顺序位都当作同一种单元”的敏感性分析，不代表可实现预测：实际混有复位/扫描/
多驱动 flop，latch 还需要额外 scan mux、相位生成与 hold 缓冲。`stdcell_dft_audit.py`
把同一个库的原始 area/pins 解析到 JSON，方便复核。

## 2. latch 只解决哪类问题

| 候选用途 | latch 能解决 | 不能解决 / 会引入 |
|---|---|---|
| 带使能的存储阵列（qm/km/vm、erow） | latch 天然“不透明保持”，可省一个 load-enable mux 的深度；理论单 bit 面积小 | 当前已是单相边沿；必须改两相/脉冲控制，且 54 个 latch 无 scan 引脚，scan mux 会把面积优势吃掉一部分 |
| 关键路径的时间借用 | 透明窗口允许数据在关闭前沿前到达，可能把 1 拍变“借到下一相” | 不增加平均吞吐；借来的时间要从下一相还；会改变 hold/最短路径分析。当前单时钟 SDC 没有两相约束体系 |
| 缩短 fix2fp16 路径 | 仅在存在两个相位、且后级有空闲 slack 时才有意义 | 当前问题是单相 100 MHz 的 setup 路径；没有 phase budget 与 hold 签核就不能宣称收益 |

**判定：** latch 主要适用于带使能/透明保持的电路形态，或有明确相位预算的跨相借时。
对于单相边沿触发设计，它不构成无条件降低面积的方案；本设计不满足使用前提。

## 3. DFT 风险清单（当前没有扫描测试链）

1. **扫描替代**：54 个 LAT 单元无 SE/SI；若改用 latch，必须加 scan mux/scan cell，
   面积不再等于裸 latch 的 2.394 µm²。`SDFFQ_X1M` 已比 DFFQ_X1M 贵 29.41%。
2. **无 scan chain/test mode/ATPG**：RTL 没有 scan_in/scan_en 端口，flow 也未见
   scan stitch 产物；当前 `SDFF` 被综合器用于 load-enable mux（docs/03 §5），
   不能视为已完成 DFT 覆盖。
3. **复位可控性**：控制状态为 `negedge rst_n` 异步复位，且 `run_syn.sh:122`
   把它 set_false_path；测试模式下如何复位/清链、recovery/removal 没有定义。
4. **no at-speed test**：没有时钟/复位/存储器的测试模式，也没有 at-speed 捕获方案；
   latch 引入多相时钟后 at-speed 测试更复杂。
5. **未初始化存储**：qm/km/vm 与 erow 的装载/复位协议在 docs/12 和 RTL 中是读写约束；
   scan 模式下这些无复位阵列可能 X 传播。
6. **clock gating**：当前综合明确禁用 ICG（docs/11），latch 若被当门控会产生
   非预期时钟；不能碰现有门控口径。

## 4. 采用/禁止条件（给后续决定的 checklist）

**采用 latch 必须同时满足：**（a）有两相非交叠时钟或自定时 pulse-latch 方案，并在
SDC 中显式建模；（b）逐路径有借时预算，setup+hold 在三角完成；（c）同覆盖率 scan
替代、scan mux 面积计入后仍净省；（d）复位、上电、未初始化读、at-speed test 有方案；
（e）有 RTL/test case 和回退版本。

**任一成立即禁止：** 只有单相 clk（当前就是这样）；无 hold 签核；无 scan/ATPG；
以 latch 替代 DFF 只为了省面积；无 post-route 反标；没有可回退版本。

本轮不跑 latch 网表综合（没有两相方案与 test 计划，跑出来的数没有意义）；所有
面积锚点来自库文件和已提交 metrics，不是拿自造的 latch 网表当结果。

## 5. 复现

```bash
python hw/flow/collect/stdcell_dft_audit.py --lib <smc40_tt.lib>
# 本机运行用的 lib: /opt/cadence/PDK/smic40/.../sc9mc_logic0040ll_base_rvt_c40_tt_typical_max_1p10v_25c.lib
```

输出 `hw/results/stdcell_dft_audit.json` 的关键行：
`latch_family_count=54`, `latch_scan_capable_count=0`,
`latch_vs_dff_x1_area_delta_pct=-41.18`,
`scan_dff_vs_dff_x1_area_delta_pct=29.41`,
`if_all_regs_gap_pct_of_tt_area=21.52`。
