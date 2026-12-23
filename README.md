# AXI4 DMA Controller — Open-Source RTL-to-GDSII

Incremental AXI4 DMA design built one sub-block at a time:
- `rtl/subblocks/` — small learning blocks (FIFO, AXI4-Lite regs)
- `tb/cocotb/` — Python verification with `cocotbext-axi`
- `formal/` — SymbiYosys (`sby`) checks
- `synth/` — Yosys synthesis (physical design / GDSII deferred to final phase)
