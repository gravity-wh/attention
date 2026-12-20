# 13 装载带宽与计算吞吐 roofline（Issue #3）

> 日期：2026-12-20　基线：origin/main f05fdaf（Q 流式装载已实施）　状态：审计与模型完成，未改 RTL
> 复现：`python hw/flow/collect/load_roofline.py`
> 数据：`hw/results/load_roofline.csv`、`hw/results/load_roofline_summary.json`、`hw/results/issue03_rebaseline/`

## 1. 结论

1. **当前主线的 varB 端到端为 1951 拍 = 1423 拍计算 + 528 拍预装载。** main `f05fdaf` 在 testbench 中实现 Q 流式重叠装载：启动前只预装 K（256 拍）、V（256 拍）和 Q 首行（16 拍），共 528 拍；剩余 15 行 Q（240 个元素）在 `run_task` 接收输出期间逐拍补装，不占端到端拍数。ref/varA 的 QK 阶段一次读取完整 Q，`Q_PRELOAD_ROWS=16`，仍预装 768 拍，时延不变。
2. **与旧基线相比节省 240 拍。** 旧基线（`metrics.csv` 中 a0e713a 的 2191 拍 = 1423 计算 + 768 装载）到当前 1951 拍，降幅 240/2191 = **10.95%**；`hw/results/issue03_rebaseline/` 的独立 VCS random N=1 实测为 `ref ld=768 lat=9665`、`varA ld=768 lat=2855`、`varB ld=528 lat=1423`，与 main 报告一致。
3. **宽度扩展的边际收益已下降。** 在当前 16 bit、Q 流式基线上，把接口加到 64 bit 只减少预装载（528→132 拍），端到端 1951→1555 拍（−20.30%），需额外 3 个 `fp16_quant`（约 966.7 µm²，按同轮 varB 面积 1.42% 的一阶下界，不含宽线和 pad）。32 bit 为 1687 拍（−13.53%），128 bit 为 1489 拍（−23.68%，但需再多 4 个量化器、112 根数据脚）。64 bit 仍是较合适的均衡点，但收益已小于旧 2191 基线下的估算。
4. **双缓冲不建议采用。** 当前 16 bit 基线单任务 1951 拍；双缓冲对单任务没有改善。对 N≥2 的背靠背任务，第二套 Q/K/V（varB 7680 bit，约为 9411 个寄存器的 81.6%）在 16 bit 下仅把 N=2 从 3902 拍到 3374 拍（省 528 拍、13.53%）；64 bit 时只省 132 拍（4.24%）。这需要额外的 7680 个触发器、bank mux 与控制，代价高于收益。只在稳定背靠背任务流、面积预算允许、且 64 bit 已实施时才重新评估。

## 2. 口径与实测证据

main `f05fdaf` 修改 `hw/tb/sys/tb_attn.sv`、`hw/config/variants.mk`、`hw/flow/sim/build.sh`、`hw/Makefile`（未改 RTL）。`variants.mk` 新增：

```text
qpre_ref  := 16
qpre_varA := 16
qpre_varB := 1
```

当前基线的公式（varB，16 bit，main f05fdaf）：

```text
预装载元素 = 2×NELEM + qpre_varB×N = 2×256 + 1×16 = 528
剩余 Q 元素 = (N - qpre_varB)×N = 15×16 = 240（在 run_task 中流式补装）
端到端 cycles = 预装载 528 + start→done 1423 = 1951
```

独立复跑命令与结果（VM，VCS V-2023.12-SP2，向量 `s20260101`，`+CAT=random +N=1`，日志在 `hw/results/issue03_rebaseline/`）：

| DUT | QPRE | [SUMMARY] ld | lat_max | 端到端（ld+lat） | 结果 |
|---|---:|---:|---:|---:|---|
| ref | 16 | 768 | 9665 | 10433 | PASS, rmse=0.000125, mism=0 |
| varA | 16 | 768 | 2855 | 3623 | PASS, rmse=0.001863, mism=0 |
| varB | 1 | 528 | 1423 | 1951 | PASS, rmse=0.001863, mism=0 |

main `f05fdaf` 的提交内报告另记录 varB 六类 full 回归 616/616 PASS、mismatch=0；本轮只独立复跑了上表 N=1 random 作为基线核对，未重复 616 例 full。

历史对比（`hw/results/metrics.csv` 中 a0e713a 的三条 varB-sm40-*，属于 f05fdaf 之前的归档值，不能当作当前端到端）：`cycles=2191`、`cycles_calc=1423`、差值 768。Q 流式装载节省 240 拍，即 10.95%。`load_roofline.py` 同时断言旧值 2191 与当前实测 1951，避免混用口径。

## 3. 接口宽度扫描（当前主线基线）

模型假设：外部仍传 FP16；宽接口每拍送 K=W/16 个连续元素，每个 lane 有独立 `fp16_quant`（或等价 K 路并行量化）；`ld_addr` 改为组地址；无 ready/backpressure；`ld_sel` 仍为 Q/K/V。varB 的流式 Q 仍可在计算窗口（1423 拍）内装完：16/32/64/128 bit 时剩余 240 个 Q 元素分别需要 240/120/60/30 拍，均小于 1423。面积只计额外量化器，来自同报告 `top_varB` 67,960.633 µm² / `u_quant` 322.232 µm²；不是综合签核值。

| 接口 | K | 预装载拍 | 剩余 Q 流装拍 | 端到端 | 相对 16bit | 额外量化器 | 额外面积 µm² | 占 varB | 额外数据脚 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 bit | 1 | 528 | 240 | 1951 | — | 0 | 0 | 0% | 0 |
| 32 bit | 2 | 264 | 120 | 1687 | −13.53% | +1 | 322.2 | 0.47% | +16 |
| 64 bit | 4 | 132 | 60 | 1555 | −20.30% | +3 | 966.7 | 1.42% | +48 |
| 128 bit | 8 | 66 | 30 | 1489 | −23.68% | +7 | 2255.6 | 3.32% | +112 |

`32/64/128 bit` 的端到端分别为 1423+264、1423+132、1423+66。相对旧 2191 基线，64 bit 加流式装载的总降幅为 (2191−1555)/2191 = 29.03%；其中 10.95% 来自 main f05fdaf 的 Q 流式装载，其余来自宽度扩展。

时序代价：单 lane `ld_data→fp16_quant→qm/km/vm` 组合深度不变，但 `ld_en/ld_sel` fanout 变 K 倍，宽数据线负载、输入 capture 与 I/O pad 未计；改后必须用 `make syn VARIANT=varB` 在 tt/ss/ff 重新确认 WNS 与面积，本文不对改后 WNS 作保证。共享端口契约 `hw/rtl/common/attn_ports.svh` 需要三方案同步修改。

## 4. 双缓冲的代价与收益（当前基线）

完整双缓冲需要第二套 `qm/km/vm`：varB QB=10 时为 `3×256×10=7680 bit`（960 B），相当于当前 9411 个寄存器的 81.6%；尚未计 bank mux 和控制。

当前 16 bit 流式基线（L=528，C=1423）：

```text
T_single = L + C = 1951（双缓冲不改善第一笔预装载）
T_stream(N, DB) = L + N×C
N=2 无 DB: 2×(528+1423)=3902；有 DB: 528+2×1423=3374（省 528 拍，−13.53%）
```

| 接口 | 单任务无 DB | N=2 无 DB | N=2 有 DB | DB 节省（N=2） | 稳态每任务（DB） |
|---|---:|---:|---:|---:|---:|
| 16 bit | 1951 | 3902 | 3374 | 528（13.53%） | 1423 |
| 32 bit | 1687 | 3374 | 3110 | 264（7.82%） | 1423 |
| 64 bit | 1555 | 3110 | 2978 | 132（4.24%） | 1423 |
| 128 bit | 1489 | 2978 | 2912 | 66（2.22%） | 1423 |

结论：单任务评分下双缓冲没有收益；即使考虑吞吐，收益也只是每个后续任务隐藏剩余预装载，16 bit 为 528 拍、64 bit 仅 132 拍，而代价是 7680 个额外触发器及 mux/控制。当前不采用双缓冲。

## 5. 优先级与验证条件

1. **保留 main f05fdaf 的 Q 流式装载**：它已经以零 RTL 改动取得 10.95% 的周期下降（2191→1951），且不增加面积。
2. **若继续压缩装载时间，优先评估 64 bit 宽接口**：模型端到端 1951→1555（−20.30%），约 +3 个量化器（966.7 µm²，1.42% 一阶下界）；32 bit 改动更小但只到 1687 拍，128 bit 再增加 4 个量化器只多省 66 拍，不采用。
3. **不采用双缓冲**：按其代价和当前单任务 1951 拍口径，收益不足以抵消 7680 个额外触发器。
4. **实施前验证**：同步修改三方案端口和 `tb_attn.sv`；运行 `make regress VARIANT=varB MODE=full`（616 例）与 ref/varA smoke；三温 `make syn` 检查 WNS/面积。若宽接口使 WNS<0 或面积增幅超过量化器下界明显，应回退到 16 bit 当前主线。
5. **口径边界**：本文宽度扫描是控制级模型与一阶面积下界，不是 RTL 实测或综合签核；当前 1951 拍来自 f05fdaf 的 testbench 调度与 VCS 实测。综合数据仍沿用未改 RTL 的 P4 归档。

## 6. 复现

```bash
python hw/flow/collect/load_roofline.py
# -> hw/results/load_roofline.csv, load_roofline_summary.json
```

VCS 基线（见 `hw/results/issue03_rebaseline/`）：`ref/varA/varB` 的 `main_{variant}_random.log`、`build_*.log` 与 `summary.txt`；编译参数 `-pvalue+tb_attn.Q_PRELOAD_ROWS=<16|16|1>`，向量 `tb/vectors/s20260101`，`+CAT=random +N=1`。模型脚本断言当前日志 `varB ld=528/lat=1423`、ref/varA `ld=768`，并断言历史归档 2191 仅作旧基线。
