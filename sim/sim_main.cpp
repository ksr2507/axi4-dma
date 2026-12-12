#include "Vsmoke.h"
#include "verilated.h"
#include "verilated_vcd_c.h"

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    Verilated::traceEverOn(true);

    auto* top = new Vsmoke;
    auto* tfp = new VerilatedVcdC;
    top->trace(tfp, 99);
    tfp->open("sim/smoke.vcd");

    top->clk = 0;
    top->rst_n = 0;
    vluint64_t sim_time = 0;

    for (int i = 0; i < 40; ++i) {
        if (i == 4) top->rst_n = 1;
        top->clk = !top->clk;
        top->eval();
        tfp->dump(sim_time++);
    }

    tfp->close();
    top->final();
    delete top;
    delete tfp;
    return 0;
}