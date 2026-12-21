// Gate-level Verilator harness for top_varB, equivalent to hw/results/p4-sm40-20261120/reproduce/tb_power.sv
// but without --timing: clock edges and the bounded VCD window are driven from C++.
#include "Vtop_varB.h"
#include "verilated.h"
#include "verilated_vcd_c.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

static std::string getarg(int argc, char** argv, const char* key, const std::string& def = "") {
    size_t n = std::strlen(key);
    for (int i = 1; i < argc; ++i) {
        if (std::strncmp(argv[i], key, n) == 0 && argv[i][n] == '=') return std::string(argv[i] + n + 1);
    }
    return def;
}

static std::vector<uint16_t> read_hex(const std::string& path) {
    std::ifstream in(path);
    if (!in) { std::cerr << "cannot open " << path << "\n"; std::exit(2); }
    std::vector<uint16_t> v;
    std::string s;
    while (in >> s) v.push_back(static_cast<uint16_t>(std::stoul(s, nullptr, 16)));
    return v;
}

int main(int argc, char** argv) {
    const std::string input_file = getarg(argc, argv, "+INPUT");
    const std::string expected_file = getarg(argc, argv, "+EXPECTED");
    const std::string vcd_file = getarg(argc, argv, "+VCD");
    int clock_mhz = std::atoi(getarg(argc, argv, "+CLK_MHZ", "100").c_str());
    if (input_file.empty() || expected_file.empty() || vcd_file.empty() || clock_mhz <= 0) {
        std::cerr << "Specify +INPUT, +EXPECTED, +VCD and positive +CLK_MHZ\n";
        return 2;
    }
    std::vector<uint16_t> inputs = read_hex(input_file);
    std::vector<uint16_t> expected = read_hex(expected_file);
    if (inputs.size() != 768 || expected.size() != 256) {
        std::cerr << "unexpected vector sizes: inputs=" << inputs.size() << " expected=" << expected.size() << "\n";
        return 2;
    }
    const uint64_t half_ps = 500000ULL / static_cast<uint64_t>(clock_mhz);  // half period in ps

    VerilatedContext* contextp = new VerilatedContext;
    contextp->commandArgs(argc, argv);
    contextp->timeunit(-9);       // 1 ns
    contextp->timeprecision(-12); // 1 ps
    contextp->traceEverOn(true);
    Vtop_varB* top = new Vtop_varB{contextp};
    VerilatedVcdC* tfp = new VerilatedVcdC;
    top->clk = 0; top->rst_n = 1; top->start = 0; top->ld_en = 0;
    top->ld_sel = 0; top->ld_addr = 0; top->ld_data = 0;
    uint64_t t = 0;
    contextp->time(t); top->eval();
    // #1 rst_n = 0
    t = 1000; contextp->time(t); top->rst_n = 0; top->eval();
    auto posedge = [&](uint64_t ts) { contextp->time(ts); top->clk = 1; top->eval(); };
    auto negedge = [&](uint64_t ts) { contextp->time(ts); top->clk = 0; top->eval(); };
    // repeat (5) @(posedge clk); @(negedge clk); rst_n = 1; repeat (2) @(posedge clk); @(negedge clk);
    for (int i = 1; i <= 5; ++i) { posedge((2ULL * i - 1) * half_ps); negedge(2ULL * i * half_ps); }
    top->rst_n = 1; top->eval();
    for (int i = 6; i <= 7; ++i) { posedge((2ULL * i - 1) * half_ps); negedge(2ULL * i * half_ps); }
    t = 14ULL * half_ps;
    contextp->time(t);
    const uint64_t window_start_ps = t + half_ps;
    top->trace(tfp, 1);
    tfp->open(vcd_file.c_str());
    if (!tfp->isOpen()) { std::cerr << "cannot open VCD " << vcd_file << "\n"; return 2; }
    auto dump = [&](uint64_t ts) { contextp->time(ts); tfp->dump(ts); };
    bool dumped_at_t = false;
    for (int index = 0; index < 768; ++index) {
        top->ld_en = 1;
        top->ld_sel = static_cast<uint8_t>(index / 256);
        top->ld_addr = static_cast<uint8_t>(index % 256);
        top->ld_data = inputs[index];
        contextp->time(t); top->eval();
        dump(t);
        posedge(t + half_ps); dump(t + half_ps);
        negedge(t + 2 * half_ps);
        t += 2 * half_ps;
    }
    top->ld_en = 0; contextp->time(t); top->eval(); dump(t);
    posedge(t + half_ps); dump(t + half_ps);
    negedge(t + 2 * half_ps); t += 2 * half_ps; dump(t);
    top->start = 1; contextp->time(t); top->eval(); dump(t);
    posedge(t + half_ps); dump(t + half_ps);
    negedge(t + 2 * half_ps); t += 2 * half_ps; dump(t);
    top->start = 0; contextp->time(t); top->eval(); dump(t);

    int received = 0, cycles = 0; bool saw_done = false;
    uint64_t last_sample_ps = t;
    while (received < 256 && cycles < 30000) {
        posedge(t + half_ps);
        last_sample_ps = t + half_ps;
        dump(last_sample_ps);
        ++cycles;
        if (top->done == 1) saw_done = true;
        if (top->o_vld == 1) {
            if (top->o_addr != static_cast<uint8_t>(received) || top->o_data != expected[received]) {
                std::cerr << "Output " << received << ": address=" << static_cast<int>(top->o_addr)
                          << " output=" << std::hex << top->o_data << " expected=" << expected[received] << std::dec << "\n";
                tfp->close();
                return 1;
            }
            ++received;
            if (received == 256) break;
        }
        negedge(t + 2 * half_ps); dump(t + 2 * half_ps);
        t += 2 * half_ps;
    }
    tfp->close();
    if (!saw_done || received != 256) {
        std::cerr << "Incomplete task: received=" << received << " done=" << saw_done << "\n";
        return 1;
    }
    double start_ns = static_cast<double>(window_start_ps) / 1000.0;
    double end_ns = static_cast<double>(last_sample_ps) / 1000.0;
    std::printf("P4_WINDOW PASS start_ns=%.3f end_ns=%.3f duration_ns=%.3f outputs=%d cycles=%d\n",
                start_ns, end_ns, end_ns - start_ns, received, cycles);
    delete tfp; delete top; delete contextp;
    return 0;
}