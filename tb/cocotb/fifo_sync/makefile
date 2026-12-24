SIM ?= verilator
TOPLEVEL_LANG ?= verilog

REPO_ROOT := $(abspath $(PWD)/../../..)
VERILOG_SOURCES += $(REPO_ROOT)/rtl/subblocks/fifo_sync.sv

TOPLEVEL = fifo_sync
MODULE   = test_fifo_sync

EXTRA_ARGS += --timing --assert -Wall

unexport VERILATOR_RUNNING VERILATOR_BIN VERILATOR_GDB VERILATOR_VALGRIND

include $(shell cocotb-config --makefiles)/Makefile.sim