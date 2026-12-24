from collections import deque
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge


async def reset_dut(dut, cycles=3):
    dut.rst_n.value = 0
    dut.wr_en.value = 0
    dut.rd_en.value = 0
    dut.wr_data.value = 0
    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)


def _try_read_int(signal):
    try:
        return int(signal.value)
    except (AttributeError, ValueError, TypeError):
        return None


@cocotb.test()
async def reset_and_fifo_order(dut):
    """Verify reset flags, fill-to-full, overflow gating, and FIFO read order."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset_dut(dut)

    depth = 16
    assert int(dut.empty.value) == 1
    assert int(dut.full.value) == 0
    assert int(dut.count.value) == 0

    sent = [0xA000_0000 + i for i in range(depth)]

    # Fill to full (1 write per clock edge)
    for val in sent:
        dut.wr_data.value = val
        dut.wr_en.value = 1
        dut.rd_en.value = 0
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)

    dut.wr_en.value = 0
    dut.wr_data.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.full.value) == 1
    assert int(dut.count.value) == depth
    await FallingEdge(dut.clk)

    # Extra write while full must be gated/ignored
    dut.wr_data.value = 0xDEAD_BEEF
    dut.wr_en.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.wr_en.value = 0
    dut.wr_data.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.full.value) == 1
    assert int(dut.count.value) == depth
    await FallingEdge(dut.clk)

    # Drain: 1 RisingEdge per pop (1-cycle registered rd_data latency)
    received = []
    dut.rd_en.value = 1
    await RisingEdge(dut.clk)  # clocks sent[0] onto rd_data

    for _ in range(depth - 1):
        await ReadOnly()
        received.append(int(dut.rd_data.value))
        await FallingEdge(dut.clk)
        dut.rd_en.value = 1
        await RisingEdge(dut.clk)  # clocks next word onto rd_data

    await ReadOnly()
    received.append(int(dut.rd_data.value))
    await FallingEdge(dut.clk)

    dut.rd_en.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    # Only append a final word if count didn't already hit 0
    if len(received) < depth:
        received.append(int(dut.rd_data.value))

    assert received == sent, f"Mismatch: got {[hex(x) for x in received]}"
    assert int(dut.empty.value) == 1
    assert int(dut.count.value) == 0


@cocotb.test()
async def overflow_and_underflow_guards(dut):
    """Verify underflow/overflow protection and pointer equality at empty/full."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset_dut(dut)

    depth = 16
    wr_ptr_init = _try_read_int(getattr(dut, "wr_ptr", None))
    rd_ptr_init = _try_read_int(getattr(dut, "rd_ptr", None))

    assert int(dut.empty.value) == 1
    if wr_ptr_init is not None and rd_ptr_init is not None:
        assert wr_ptr_init == rd_ptr_init

    # Underflow check
    dut.rd_en.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rd_en.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.empty.value) == 1
    assert int(dut.count.value) == 0
    await FallingEdge(dut.clk)

    # Fill to full
    for i in range(depth):
        dut.wr_data.value = 0x100 + i
        dut.wr_en.value = 1
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
    dut.wr_en.value = 0
    dut.wr_data.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.full.value) == 1
    assert int(dut.count.value) == depth
    wr_ptr_full = _try_read_int(getattr(dut, "wr_ptr", None))
    rd_ptr_full = _try_read_int(getattr(dut, "rd_ptr", None))
    if wr_ptr_full is not None and rd_ptr_full is not None:
        assert wr_ptr_full == rd_ptr_full
    await FallingEdge(dut.clk)

    # Overflow check
    dut.wr_data.value = 0xDEAD_BEEF
    dut.wr_en.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.wr_en.value = 0
    dut.wr_data.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.full.value) == 1
    assert int(dut.count.value) == depth


@cocotb.test()
async def simultaneous_rw_and_wraparound(dut):
    """Scoreboard test with pointer wrap-around and simultaneous read/write."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset_dut(dut)

    depth = 16
    model = deque()
    rng = random.Random(42)
    expected_rd_data = 0  # reset value of rd_data

    for cycle in range(500):
        wr_en = rng.randint(0, 1)
        rd_en = rng.randint(0, 1)
        wr_data = rng.randint(0, 0xFFFF_FFFF)

        # Decide acceptance from the occupancy BEFORE the edge
        will_read = bool(rd_en and len(model) > 0)
        will_write = bool(wr_en and len(model) < depth)

        dut.wr_en.value = wr_en
        dut.rd_en.value = rd_en
        dut.wr_data.value = wr_data

        await RisingEdge(dut.clk)
        await ReadOnly()

        if will_read:
            expected_rd_data = model.popleft()
        if will_write:
            model.append(wr_data)

        got = int(dut.rd_data.value)
        assert got == expected_rd_data, (
            f"Cycle {cycle}: got {got:#x}, expected {expected_rd_data:#x}"
        )
        assert int(dut.count.value) == len(model), f"Cycle {cycle}: count mismatch"
        assert int(dut.empty.value) == (len(model) == 0)
        assert int(dut.full.value) == (len(model) == depth)

        await FallingEdge(dut.clk)