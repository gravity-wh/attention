# =====================================================================
#  hw/Makefile —— 本工程唯一的流程入口
#  规则：任何时候不要手敲 iverilog/vcs/dc_shell，一律 make <target>。
#        理由：报告要「原始结果 + 脚本 + 版本」，手敲的命令没法复现。
#
#  常用：
#    make vec  SEED=20260101
#    make sim  VARIANT=varA TAG=varA-ke8-w8
#    make pair VARIANT=varA TAG=varA-tt MODE=full   # 仿真+综合同一 TAG → A/D/E 齐全
#    make syn  VARIANT=varA TAG=varA-ke8-w8
#    make power VARIANT=varA TAG=varA-ke8-w8
#    make collect      # 扫 runs/ → results/metrics.csv
#    make table        # metrics.csv → 报告用 markdown 表格
# =====================================================================
SHELL := /bin/bash
include config/variants.mk
include config/pdk.mk

VARIANT ?= ref
TAG     ?= $(VARIANT)
SEED    ?= 20260101
SIM     ?= vcs
SYN     ?= genus
# 工艺标签：跨工艺的数据必须能在 tag 上分开。
# 否则 ref-tt 到底指 GPDK045 的 tt 还是 SMIC40 的 tt，谁也说不清 ——
# 而两个工艺的同名 tag 会落到同一个 runs/ 目录，后跑的覆盖先跑的。
# pairall 用它拼 tag（ref-sm40-tt / varB-g45-tt）。
PDKTAG  := $(if $(filter SC9MC,$(PDK)),sm40,g45)
# 综合并行映射进程数：按实测内存自动定档（实测 4 线程峰值仅 1.5 GB）。
#   7 GB 机器上 8 线程会在 technology mapping 阶段被 OOM killer SIGKILL
#   （日志停在 "Multi-threaded Technology Mapping"、无任何报告）；
#   16 GB 上 8 线程峰值约 4 GB，安全且快 30% 以上。
# 显式给 SYN_CPUS=... 可覆盖。Windows 侧没有 /proc/meminfo 时回落 4。
SYN_CPUS ?= $(shell awk '/^MemTotal:/{printf "%d", ($$2/1048576)>=14?8:4}' /proc/meminfo 2>/dev/null || echo 4)
PY      ?= python3

# ---- 仿真相关的默认档位 ------------------------------------------------
# CAT：六类激励之一；日常迭代用 random，看细节用 VERBOSE=1
CAT     ?= random
N       ?= 2
VERBOSE ?= 0
# MODE：smoke=每类 2 个任务（秒级）；full=每类按模型设定（分钟级）
MODE    ?= smoke

RUN     := runs/$(TAG)
FLIST   := rtl/$(VARIANT)/filelist.f
TOP     := $(top_$(VARIANT))
CLOCK   := $(clock_$(VARIANT))
VECDIR  := tb/vectors/s$(SEED)
# 向量目录后缀：smoke 无后缀，full 带 _full（与 genvec.sh / run.sh 同一套命名）
VECSUF  := $(if $(filter full,$(MODE)),_full,)

# 数值格式：从 config/variants.mk 按方案取，绝不在脚本里另写一份默认值。
# CFGTAG 同时决定三处：C 模型导出哪个黄金值、RTL 编译时的 Q_BITS/Q_FRAC、
# tb 读哪个 exp 文件。三者同源，才不会出现"向量按 16bit 生成、RTL 按 10bit 综合"。
QB      := $(qb_$(VARIANT))
QF      := $(qf_$(VARIANT))
LUT     := $(lut_$(VARIANT))
CFGTAG  := qb$(QB)qf$(QF)
# Q 预装载行数（#3 装载调度优化）：tb 用它决定启动前预装多少行 Q
QPRE    := $(qpre_$(VARIANT))

export VARIANT TAG SEED RUN FLIST TOP CLOCK PVT MODE CAT N VERBOSE QB QF LUT CFGTAG PY QPRE

# 综合相关的变量也导出：run_syn.sh / syn.tcl 只从环境读，不自己解释 config。
export PDK CORNER SYN_LIB SYN_LEF SYN_DRIVE_CELL SYN_LOAD_PF \
       SYN_CLK_UNCERT_PCT SYN_IO_DELAY_PCT SYN_TOGGLE_RATE SYN_STATIC_PROB \
       SYN_CPUS SYN_PHYS

.PHONY: all help check model modeltest err vec vecfsck vecfsck1 vechash cfgof sim regress flowtest unit unitall axi lint syn synall pair pairall power pdkcheck env collect roofline table table1 manifest preflight clean

# 说明：这里刻意不用 shell 循环做变量间接引用——
#       某些 Windows 环境下长命令行里的非 ASCII 会被截断，导致引号失配。
#       值仍然从 config/variants.mk 取，新增方案时在这里补一行即可。

help:
	@echo "-- targets ----------------------------------------------------"
	@echo "  make model                           编译数值模型（无 EDA 依赖）"
	@echo "  make modeltest                       模型单元自检（fp16/定点/exp2/端点）"
	@echo "  make err     SEED=...                误差基线 -> results/error_baseline.txt"
	@echo "  make vec     SEED=... MODE=smoke|full VARIANT=<v>  黄金模型导出 RTL 向量"
	@echo "  make vecfsck  SEED=...               回读校验：向量是否仍与模型一致"
	@echo "  make vechash  SEED=...               校验向量内容哈希（测试集版本）"
	@echo "  make flowtest                        自检流程本身（不需要 RTL）"
	@echo "  make unit     VARIANT=<v>            四个数值件的单元穷举对拍"
	@echo "  make unitall                         所有方案的单元对拍（验参数化）"
	@echo "  make axi                             AXI4-Lite wrapper 三方案回归（Issue #6）"
	@echo "  make sim     VARIANT=<v> CAT=<c>      编一个方案 + 跑一类激励"
	@echo "  make regress VARIANT=<v> MODE=full    一个方案跑完六类（回归）"
	@echo "  make lint    VARIANT=<v>             RTL 静态检查"
	@echo "  make syn     VARIANT=<v> TAG=<t>     ASIC 综合（面积 / 时序）"
	@echo "  make pair    VARIANT=<v> TAG=<t>     仿真+综合同一个 TAG，出完整的 A/D/E（表 2 用这个）"
	@echo "  make pairall TAG=<t>                 三个方案各跑一遍 pair"
	@echo "  make power   VARIANT=<v> TAG=<t>     看已跑综合的功耗（同一次综合，无独立功耗工具）"
	@echo "  make synall  VARIANT=<v> TAG=<t>     tt/ss/ff 三个角各综合一遍"
	@echo "  make pdkcheck                        打印工艺库/约束参数（综合前自检）"
	@echo "  make env                             采集环境清单 -> runs/env/ENV.md（工具版本/PDK文件/license）"
	@echo "  make collect                         汇总 runs/ -> results/metrics.csv"
	@echo "  make roofline                        装载带宽/计算 roofline -> results/load_roofline.csv"
	@echo "  make table                           生成报告用 markdown 表格"
	@echo "  make table1                          生成表 1（功能与精度验证）"
	@echo "  make manifest VARIANT=<v> TAG=<t>    写本次运行的可复现清单"
	@echo "  make clean                           清掉运行产物（保留 runs/ 里的报告）"
	@echo "-- variants ---------------------------------------------------"
	@echo "  ref    $(top_ref)     $(strip $(clock_ref)) MHz   $(desc_ref)"
	@echo "  varA   $(top_varA)    $(strip $(clock_varA)) MHz   $(desc_varA)"
	@echo "  varB   $(top_varB)    $(strip $(clock_varB)) MHz   $(desc_varB)"
	@echo "-- 变量 ------------------------------------------------------"
	@echo "  VARIANT=$(VARIANT)  TAG=$(TAG)  SEED=$(SEED)  CLOCK=$(CLOCK)  CFG=$(CFGTAG)  PVT=$(PVT)"

check:
	@test -f $(FLIST) || { echo "✗ 缺少 filelist: $(FLIST)"; exit 1; }
	@test -n "$(TOP)" || { echo "✗ config/variants.mk 里没有 top_$(VARIANT)"; exit 1; }
	@mkdir -p $(RUN)

# ---------------- 0. 数值模型（黄金模型，不依赖任何 EDA 工具）------------
# 顺序铁律：先模型后 RTL。模型跑不通，RTL 只是在翻译一个错误。
model:
	$(MAKE) -C model

modeltest: model
	$(MAKE) -C model test

err: model
	$(MAKE) -C model err SEED=$(SEED)

# ---------------- 1. 测试向量（黄金模型直接导出，种子必须记录）----------------
# 铁律：向量只能由 model/ 里的 C 模型产出。任何"另写一份生成器"的做法，
#       都会让"逐位一致"这件事变成两份代码互相对答案，验证就失去意义。
#
# 每个方案按自己的数值格式导出：qkv/ref 与格式无关（只与 seed 有关，共享），
# 黄金输出 exp 带格式标签，所以 ref(16bit) 与 varA(10bit) 不会互相覆盖。
vec:
	bash flow/sim/genvec.sh $(SEED) $(MODE)

# 回读校验：不重新生成，只把磁盘上的向量读回来与模型重算的结果逐值比对。
# 专抓两类事故：改了模型忘了 make vec（向量过期）、文件被截断/手工改过。
# 按「数值格式」去重而不是按方案：varA 与 varB 都是 10/7，校验内容完全相同，
# 逐个方案跑等于把同一件事做两遍（还要多编译两次模型）。
vecfsck:
	@seen=""; \
	for v in $(VARIANTS); do \
	  cfg=$$( $(MAKE) -s --no-print-directory cfgof VARIANT=$$v ); \
	  case " $$seen " in *" $$cfg "*) continue;; esac; \
	  seen="$$seen $$cfg"; \
	  echo "-- $$v -> $$cfg"; \
	  $(MAKE) --no-print-directory vecfsck1 VARIANT=$$v || exit 1; \
	done

# 打印某方案的数值格式标签（供脚本拼接，不写文件）
cfgof:
	@echo $(CFGTAG)

vecfsck1:
	bash flow/sim/genvec.sh $(SEED) $(MODE) check

# 校验向量内容哈希（轻量完整性检查，与 vecfsck 的模型重算互补）
vechash:
	$(PY) flow/sim/hashvec.py check tb/vectors/s$(SEED)$(VECSUF)

# 流程自检：不需要任何 RTL，验证 tb / 驱动 / 判据 / 退出码这条链路
flowtest:
	bash flow/sim/flowtest.sh $(SEED)

# ---------------- 1.5 单元验证（四个数值件，穷举对拍）----------------
# 与系统级仿真是互补关系，不是替代：
#   单元级回答"这个数值件单独看对不对"，用穷举覆盖输入空间；
#   系统级回答"连起来跑整道题对不对"，用六类激励 + 双判据。
# 只有系统级证据的话，一个失配要沿着 QK→softmax→PV 一路二分才能定位。
unit:
	bash flow/sim/unit.sh $(VARIANT) unit-$(VARIANT)

# 所有方案各跑一遍（验证 QB/QF/LUT 参数化在 10bit 工作点上也没问题）
unitall:
	@for v in $(VARIANTS); do \
	  $(MAKE) --no-print-directory unit VARIANT=$$v || exit 1; \
	done

# Issue #6: AXI4-Lite wrapper protocol test, one command for all three variants.
axi:
	bash flow/sim/axi_regress.sh

# ---------------- 2. 仿真（VCS）----------------
# 一次只跑一类激励。要跑全部六类用 make regress。
sim: check
	bash flow/sim/build.sh $(VARIANT) $(TAG) $(CLOCK)
	bash flow/sim/run.sh $(VARIANT) $(TAG) $(CAT) $(N) $(SEED) $(VERBOSE)
	@$(MAKE) --no-print-directory manifest

# 六类激励全跑。MODE=smoke 日常用，MODE=full 出报告数据用。
regress: check
	bash flow/sim/regress.sh $(VARIANT) $(TAG) $(SEED) $(MODE) $(CLOCK)
	@$(MAKE) --no-print-directory manifest

lint: check
	@if command -v verilator >/dev/null; then \
	  verilator --lint-only -Wall --top-module $(TOP) -f $(FLIST); \
	else echo "· 未装 verilator，跳过 lint（VCS 编译本身就是最严的语法闸门）"; fi

# ---------------- 3. 综合 / 功耗 ----------------
# 为什么功耗不单独跑一次：VM 上只装了 Genus，没装 PrimeTime/PowerArtist。
# 单独的功耗工具不存在时硬造一个"power 目标"只会产出假数据；
# 功耗就在同一次综合里一并报告（set_switching_activity + report_power），
# 这样面积/时序/功耗出自同一次映射结果，三者天然自洽。
syn: check pdkcheck
	bash flow/synth/run_syn.sh $(VARIANT) $(RUN) $(CLOCK) $(PVT)
	@$(MAKE) --no-print-directory manifest

# 只看已跑过的那次综合的功耗数字与假设，不重新综合
power: check
	@test -f $(RUN)/syn/power.rpt || { \
	  echo "✗ $(RUN)/syn/power.rpt 不存在 —— 先 make syn VARIANT=$(VARIANT) TAG=$(TAG)"; exit 1; }
	@echo "== 功耗（来自 $(RUN)/syn/power.rpt，与面积时序同一次综合）=="
	@grep -iE "total power|leakage|switching|internal" $(RUN)/syn/power.rpt | head -12
	@echo "== 活动率假设 =="
	@echo "  toggle_rate=$(SYN_TOGGLE_RATE)  static_probability=$(SYN_STATIC_PROB)"
	@echo "  （改这两项必须重跑 syn，否则 mW 与前一次不可比）"

# 综合前的工具/库自检：库路径、工艺角、约束参数是否齐全且自洽。
# 除了"变量有没有定义"，还核对三类**文件是否真的在**（.lib × 三角 / LEF /
# qrc / 门级模型 / techfile）。原因：变量名对、路径错是换机器最典型的故障，
# 而它不报错，只在跑到一半时以 "lib not found" 或面积 0 的形式出现。
# 文件缺失只告警不中断 —— Windows 侧本来就没有这些库，要在 VM 上才有意义。
pdkcheck:
	@echo "== PDK =="
	@echo "  PDK      : $(PDK)"
	@echo "  CORNER   : $(CORNER)   PVT: $(PVT)"
	@echo "  时序库   : $(SYN_LIB)"
	@echo "  LEF      : $(SYN_LEF)"
	@echo "  qrc      : $(qrc_$(CORNER)_$(PDK))"
	@echo "  门级模型 : $(verilog_$(PDK))"
	@echo "  techfile : $(techfile_$(PDK))"
	@echo "  驱动单元 : $(SYN_DRIVE_CELL)   负载: $(SYN_LOAD_PF) pF"
	@echo "  不确定度 : $(SYN_CLK_UNCERT_PCT)% 周期   I/O 延迟: $(SYN_IO_DELAY_PCT)% 周期"
	@test -n "$(SYN_LIB)" || { echo "✗ SYN_LIB 为空 —— config/pdk.mk 里没有 lib_$(CORNER)_$(PDK)"; exit 1; }
	@if [ "$(SYN_PHYS)" = "1" ]; then \
	  test -n "$(SYN_LEF)" || { echo "✗ SYN_LEF 为空 —— phys=1 时面积只能来自 LEF"; exit 1; }; \
	else \
	  echo "  （SYN_PHYS=0：面积取自 .lib，LEF 不参与综合）"; \
	fi
	@echo "== 文件核对（VM 上应全部 ✓）=="
	@for f in "$(lib_tt_$(PDK))" "$(lib_ss_$(PDK))" "$(lib_ff_$(PDK))"; do \
	  if [ -f "$$f" ]; then echo "  ✓ $$f"; else echo "  ⚠ 缺失 $$f"; fi; \
	done
	@if [ "$(SYN_PHYS)" = "1" ]; then \
	  if [ -f "$(SYN_LEF)" ]; then echo "  ✓ $(SYN_LEF)"; else echo "  ⚠ 缺失 $(SYN_LEF)"; fi; \
	elif [ -f "$(SYN_LEF)" ]; then echo "  · $(SYN_LEF)（phys=0，不参与综合）"; \
	else echo "  · 无 LEF 文件（phys=0，面积全部来自 .lib，属正常）"; fi
	@if [ -n "$(qrc_tt_$(PDK))" ]; then \
	  for f in "$(qrc_tt_$(PDK))" "$(qrc_ss_$(PDK))" "$(qrc_ff_$(PDK))"; do \
	    if [ -f "$$f" ]; then echo "  ✓ $$f"; else echo "  ⚠ 缺失 $$f"; fi; done; \
	else echo "  · qrc 未定义：该 PDK 不支持寄生提取，make pnr 会拒绝执行"; fi
	@if [ -n "$(verilog_$(PDK))" ] && [ -f "$(verilog_$(PDK))" ]; then \
	  echo "  ✓ $(verilog_$(PDK))（门级仿真可用）"; \
	elif [ -n "$(verilog_$(PDK))" ]; then echo "  ⚠ 缺失 $(verilog_$(PDK))（门级仿真不可用）"; \
	else echo "  · 该 PDK 无门级模型（GPDK045 属于这类）"; fi
	@if [ -n "$(techfile_$(PDK))" ] && [ -f "$(techfile_$(PDK))" ]; then \
	  echo "  ✓ $(techfile_$(PDK))（tech LEF 的源，P&R 前先跑 gen_techlef.sh）"; \
	elif [ -n "$(techfile_$(PDK))" ]; then echo "  ⚠ 缺失 $(techfile_$(PDK))"; \
	else echo "  · 该 PDK 未登记 techfile（有官方 tech LEF 的库不需要）"; fi

# 环境清单：现场采集机器 / 工具版本 / PDK 文件 / license -> runs/env/ENV.md。
# 回答"报告里那张环境表的值是哪台机器、哪个版本上读来的"。
# 报告引用 docs/engineering/11-环境与工具链清单.md，具体数值以本目标输出为准。
env:
	PDK=$(PDK) CORNER=$(CORNER) PVT=$(PVT) \
	SYN_LIB=$(SYN_LIB) SYN_LEF=$(SYN_LEF) \
	ENV_QRC=$(qrc_$(CORNER)_$(PDK)) ENV_VERILOG=$(verilog_$(PDK)) \
	ENV_TECHFILE=$(techfile_$(PDK)) \
	bash flow/env.sh

# 三个角都综合一遍（签核用：tt 看典型、ss 看 setup、ff 看短路功耗）
synall:
	@for c in tt ss ff; do \
	  echo "======== corner $$c ========"; \
	  $(MAKE) --no-print-directory syn VARIANT=$(VARIANT) TAG=$(TAG)-$$c CORNER=$$c || exit 1; \
	done

# ---------------- 3.4 成对测量：仿真与综合落在同一个 TAG 下 ----------------
# 为什么要有这条命令（2026-11 补，起因是 metrics.csv 的 delay/energy 长期为空）：
#   表 2 的一个格子由两次测量拼成 —— 周期数来自仿真，面积与功耗来自综合。
#   分两次跑、各给一个 TAG（历史做法：regress 用 TAG=varA，syn 用 TAG=varA-tt），
#   两半就落进两个目录；collect 按 TAG 配对时找不到对方，D 与 E 只能空着。
#   更糟的是当时 status 仍写 PASS，看上去像"测过了"。
#   这条命令把两半固定写进 runs/<TAG>/，跑完立刻自校验配对是否齐。
#
# 用法：make pair VARIANT=varB TAG=varB-tt MODE=full [CORNER=tt]
pair: check pdkcheck
	@case "$(TAG)" in $(VARIANT)*) ;; \
	  *) echo "⚠ TAG=$(TAG) 不以 $(VARIANT) 开头 —— 能跑，但表里容易与别的方案混";; esac
	bash flow/sim/regress.sh $(VARIANT) $(TAG) $(SEED) $(MODE) $(CLOCK)
	@$(MAKE) --no-print-directory manifest
	bash flow/synth/run_syn.sh $(VARIANT) $(RUN) $(CLOCK) $(PVT)
	@$(MAKE) --no-print-directory manifest
	PYTHONIOENCODING=utf-8 $(PY) flow/collect/collect.py runs/ results/metrics.csv --expect $(TAG)

# 三个方案各来一遍（报告表 2 用的那一套）。
# TAG 里带工艺标签（ref-sm40-tt），这样 GPDK045 与 SMIC40 的同名角不会互相覆盖。
pairall:
	@for v in $(VARIANTS); do \
	  $(MAKE) --no-print-directory pair VARIANT=$$v TAG=$$v-$(PDKTAG)-$(CORNER) MODE=$(MODE) || exit 1; \
	done

# ---------------- 3.5 布局布线（Innovus）----------------
# tech LEF 不是 PDK 交付物，要从 ASCII techfile 生成（见 flow/pnr/gen_techlef.sh），
# 生成物受 PDK 授权约束、不进库，所以路径可覆盖。
TECH_LEF ?= $(PWD)/work_techlef/smic40_tech.lef
PNR_OUT  ?= runs/$(TAG)/pnr

pnr: check
	@test -n "$(qrc_tt_$(PDK))" || { \
	  echo "✗ PDK=$(PDK) 没有 qrc_tt_ 定义 —— 该工艺不支持寄生提取，P&R 无意义"; exit 1; }
	@test -f $(TECH_LEF) || { \
	  echo "✗ 缺 tech LEF: $(TECH_LEF)"; \
	  echo "  先跑： bash flow/pnr/gen_techlef.sh $(dir $(TECH_LEF))"; exit 1; }
	@test -f $(RUN)/syn/netlist.v || { \
	  echo "✗ 缺综合网表: $(RUN)/syn/netlist.v —— 先 make syn VARIANT=$(VARIANT) TAG=$(TAG) PDK=$(PDK)"; exit 1; }
	@test -f $(RUN)/syn/netlist.sdc || { \
	  echo "✗ 缺约束: $(RUN)/syn/netlist.sdc —— 综合必须成功导出 sdc"; exit 1; }
	PNR_TECH_LEF=$(TECH_LEF) PNR_CELL_LEF=$(SYN_LEF) \
	PNR_NETLIST=$(RUN)/syn/netlist.v PNR_TOP=$(TOP) PNR_OUT=$(PNR_OUT) \
	PNR_MMMC=$(PWD)/flow/pnr/mmmc.tcl \
	PNR_LIB_TT=$(lib_tt_$(PDK)) PNR_LIB_SS=$(lib_ss_$(PDK)) PNR_LIB_FF=$(lib_ff_$(PDK)) \
	PNR_QRC_TT=$(qrc_tt_$(PDK)) PNR_QRC_SS=$(qrc_ss_$(PDK)) PNR_QRC_FF=$(qrc_ff_$(PDK)) \
	PNR_SDC=$(RUN)/syn/netlist.sdc \
	bash flow/pnr/run_pnr.sh
	@$(MAKE) --no-print-directory manifest

# 从 CTS checkpoint 续跑布线（pnr 在多线程下被 OOM 杀掉时用）
pnr-resume: check
	@test -e $(PNR_OUT)/after_cts.enc.dat || { \
	  echo "✗ 缺 CTS checkpoint: $(PNR_OUT)/after_cts.enc.dat"; \
	  echo "  先跑 make pnr VARIANT=$(VARIANT) TAG=$(TAG) PDK=$(PDK)"; exit 1; }
	PNR_OUT=$(PNR_OUT) PNR_TOP=$(TOP) bash flow/pnr/run_resume.sh

# ---------------- 4. 结果汇总（复现分的关键）----------------
# PYTHONIOENCODING：客户机 locale 是 C 时 Python3 的 stdout 是 ASCII 编码，
# 脚本里任何一句中文 print 都抛 UnicodeEncodeError —— 而且是在写完 csv 之后的
# 最后一句 print 上炸，表现为"数据其实是好的，但 make 返回 Error 1"。
# run_syn.sh 里已经 export 过一次，这里再对 collect/table 各自兜一次。
collect:
	PYTHONIOENCODING=utf-8 $(PY) flow/collect/collect.py runs/ results/metrics.csv

# Issue #3: pure-compute (cycle_model) + measured load split + width/double-buffer model.
roofline:
	PYTHONIOENCODING=utf-8 $(PY) flow/collect/load_roofline.py

# TABLE_PDK=SC9MC 可只出单一工艺的表；TABLE_OUT 可换输出文件。
TABLE_OUT ?= results/tables.md
TABLE_PDK ?=
table:
	PYTHONIOENCODING=utf-8 $(PY) flow/collect/make_table.py results/metrics.csv $(TABLE_PDK) > $(TABLE_OUT)
	@echo "-> $(TABLE_OUT)"

# 表 1（功能与精度验证）：summary.csv 的六类明细 + INFO.txt 的 seed/hash
table1:
	PYTHONIOENCODING=utf-8 $(PY) flow/collect/make_table1.py runs/ results/table1.md
	@echo "-> results/table1.md"

# ---------------- 5. 可复现清单 ----------------
# commit 的取法有三档，按顺序退：
#   1) git rev-parse —— 在 NAS 工作区里跑当然有；
#   2) hw/.commit —— **VM 上的情况**。VM 里那份是拷贝，没有 .git，
#      以前这里直接写 NOT-A-REPO，于是表 2 的 commit 列整列作废，
#      复现分那 10 分就成了一句空话。同步脚本写一行 sha 到这里即可；
#   3) NOT-A-REPO —— 真的绑不上，下面会吼一声。
manifest: check
	@{ \
	  echo "variant  : $(VARIANT)"; \
	  echo "desc     : $(desc_$(VARIANT))"; \
	  echo "top      : $(TOP)"; \
	  echo "tag      : $(TAG)"; \
	  echo "seed     : $(SEED)"; \
	  echo "vec_sha256: $$($(PY) flow/sim/hashvec.py total tb/vectors/s$(SEED)$(VECSUF) 2>/dev/null || echo NO-VEC-HASH)"; \
	  echo "clock    : $(CLOCK) MHz"; \
	  echo "pvt      : $(PVT)"; \
	  echo "pdk      : $(PDK)"; \
	  echo "sim      : $(SIM)"; \
	  echo "syn      : $(SYN)"; \
	  echo "commit   : $$(git rev-parse --short HEAD 2>/dev/null || cat .commit 2>/dev/null || echo 'NOT-A-REPO')"; \
	  echo "dirty    : $$(git diff --name-only HEAD 2>/dev/null | wc -l) 个文件未提交"; \
	  echo "host     : $$(hostname)"; \
	  echo "time     : $$(date -Iseconds)"; \
	} > $(RUN)/INFO.txt
	@echo "-> $(RUN)/INFO.txt"
	@test -n "$$(git rev-parse --short HEAD 2>/dev/null)" -o -f .commit || \
	  echo "⚠ 没有 git、也没有 hw/.commit 戳 —— 这次结果绑不到 commit，表 2 的 commit 列会是 NOT-A-REPO"
	@test "$$(git diff --name-only HEAD 2>/dev/null | wc -l)" -eq 0 || \
	  echo "⚠ 工作区有未提交改动 —— 这次结果绑不到某个 commit，别急着写进报告"

# ---------------- 6. 提交前自检（docs/engineering/01 §9）----------------
# 目的只有一个：确认仓库没有自相矛盾。任何一项红了都别提交。
# 刻意不检查"代码写得好不好"——那是 review 的事，机器管不了。
#
# 逻辑放在 flow/preflight.sh 而不是内联在配方里：这段有十几个 shell 变量
# 与引号嵌套，内联在 make 里一处引号错就只报 "unexpected EOF"，查起来极慢。
preflight:
	bash flow/preflight.sh

clean:
	rm -rf runs/*/simv runs/*/simv.daidir runs/*/csrc runs/*/*.vcd runs/*/*.fsdb
