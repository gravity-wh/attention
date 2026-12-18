`timescale 1ns/1ps
`include "attn_ports.svh"

module tb_attn_ctrl;
  import attn_pkg::*;
  localparam int NE = attn_pkg::NELEM;
  localparam int TIMEOUT = 200000;

`ifndef DUT
  `define DUT top_ref
`endif
`ifndef DUT_NAME
  `define DUT_NAME "unknown"
`endif

  logic clk = 1'b0;
  always #5 clk = ~clk;

  logic rst_n, ld_en, user_start, flush, out_ready;
  logic [1:0] ld_sel;
  logic [7:0] ld_addr;
  logic [15:0] ld_data;
  logic core_start, core_busy, core_done, core_o_vld;
  logic [7:0] core_o_addr, out_addr;
  logic [15:0] core_o_data, out_data;
  logic busy, done, out_vld;

  logic [15:0] qkv [0:3*NE-1];
  logic [15:0] expv[0:NE-1];
  string vecdir, cfgtag;
  int n_sva_fail = 0;
  int n_sva_checks = 0;
  logic prev_stall, prev_done;
  logic [23:0] prev_word;

  `DUT u_core (
    .clk(clk), .rst_n(rst_n), .ld_en(ld_en), .ld_sel(ld_sel),
    .ld_addr(ld_addr), .ld_data(ld_data), .start(core_start),
    .busy(core_busy), .done(core_done), .o_vld(core_o_vld),
    .o_addr(core_o_addr), .o_data(core_o_data)
  );

  attn_out_ctrl u_ctrl (
    .clk(clk), .rst_n(rst_n), .user_start(user_start), .core_start(core_start),
    .core_busy(core_busy), .core_done(core_done), .core_o_vld(core_o_vld),
    .core_o_addr(core_o_addr), .core_o_data(core_o_data), .flush(flush),
    .busy(busy), .done(done), .out_vld(out_vld), .out_ready(out_ready),
    .out_addr(out_addr), .out_data(out_data)
  );

  task automatic sva_fail(input string name);
    n_sva_fail++;
    if (n_sva_fail <= 12) $display("[SVA FAIL] %0s time=%0t", name, $time);
  endtask

  // Output valid/ready hold, one-cycle done pulse, and X-free sampled outputs.
  always @(posedge clk) begin
    if (rst_n === 1'b1) begin
      if (out_vld === 1'b1) begin
        n_sva_checks += 2;
        a_out_known: assert (!$isunknown(out_addr) && !$isunknown(out_data))
          else sva_fail("a_out_known");
        a_out_addr_range: assert (out_addr < NE) else sva_fail("a_out_addr_range");
      end
      if (prev_stall && !flush) begin
        n_sva_checks += 1;
        a_out_hold: assert (out_vld === 1'b1 && {out_addr, out_data} === prev_word)
          else sva_fail("a_out_hold");
      end
      if (done) begin
        n_sva_checks += 1;
        a_done_pulse: assert (!prev_done) else sva_fail("a_done_pulse");
      end
      if (!rst_n) ;
    end else begin
      n_sva_checks += 1;
      a_reset_quiet: assert (busy === 1'b0 && out_vld === 1'b0 && done === 1'b0)
        else sva_fail("a_reset_quiet");
    end
    prev_stall <= (rst_n === 1'b1) ? (out_vld && !out_ready && !flush) : 1'b0;
    prev_word  <= {out_addr, out_data};
    prev_done  <= (rst_n === 1'b1) ? done : 1'b0;
  end

  task automatic do_reset(input int cycles);
    rst_n = 1'b0;
    ld_en = 1'b0; ld_sel = 2'd0; ld_addr = 8'd0; ld_data = 16'd0;
    user_start = 1'b0; flush = 1'b0; out_ready = 1'b1;
    repeat (cycles) @(posedge clk);
    @(negedge clk);
    rst_n = 1'b1;
    repeat (2) @(posedge clk);
  endtask

  task automatic load_files();
    string fn;
    fn = {vecdir, "/random_0_qkv.hex"}; $readmemh(fn, qkv);
    fn = {vecdir, "/random_0_exp_", cfgtag, ".hex"}; $readmemh(fn, expv);
  endtask

  task automatic drive_load();
    for (int sel = 0; sel < 3; sel++) begin
      for (int a = 0; a < NE; a++) begin
        @(negedge clk);
        ld_en = 1'b1; ld_sel = sel[1:0]; ld_addr = a[7:0];
        ld_data = qkv[sel*NE + a];
      end
    end
    @(negedge clk);
    ld_en = 1'b0; ld_data = 16'd0;
  endtask

  task automatic run_one(input int ready_pct, input bit chatter,
                         output int errs, output int got);
    int n;
    errs = 0; got = 0; n = 0;
    while (busy === 1'b1 && n < TIMEOUT) begin @(posedge clk); n++; end
    @(negedge clk); user_start = 1'b1;
    @(negedge clk); user_start = 1'b0;
    n = 0;
    while (got < NE && n < TIMEOUT) begin
      @(negedge clk);
      out_ready = ($urandom_range(0, 99) < ready_pct);
      if (chatter) begin
        user_start = 1'b0;
        if (busy === 1'b1 && $urandom_range(0, 4) == 0) user_start = 1'b1;
      end
      @(posedge clk); n++;
      if (out_vld === 1'b1 && out_ready === 1'b1) begin
        if (out_addr !== got[7:0]) errs++;
        if (out_data !== expv[got]) errs++;
        got++;
      end
    end
    @(negedge clk); user_start = 1'b0; out_ready = 1'b1;
    @(posedge clk);
    if (done !== 1'b1) begin errs++; $display("[CTRL] done missing after last pop"); end
    @(posedge clk);
    if (done !== 1'b0) begin errs++; $display("[CTRL] done wider than one cycle"); end
    if (got != NE) errs++;
  endtask

  task automatic start_and_wait_output();
    int n;
    @(negedge clk); out_ready = 1'b0; user_start = 1'b1;
    @(negedge clk); user_start = 1'b0;
    n = 0;
    while (out_vld !== 1'b1 && n < TIMEOUT) begin @(posedge clk); n++; end
    if (out_vld !== 1'b1) begin $display("[CTRL] no buffered output"); n_sva_fail++; end
  endtask

  initial begin
    int e1, g1, e2, g2, e3, g3, e4, g4;
    int n, kerr;
    bit seen;
    if (!$value$plusargs("VECDIR=%s", vecdir)) vecdir = "tb/vectors/s20260101";
    if (!$value$plusargs("CFG=%s", cfgtag)) cfgtag = "qb10qf7";
    $dumpfile("tb_attn_ctrl.vcd");
    $dumpvars(0, tb_attn_ctrl);
    do_reset(5);
    load_files();
    drive_load();

    // 1) random backpressure + spurious start pulses while busy
    run_one(55, 1'b1, e1, g1);
    $display("[CTRL] backpressure+chatter errs=%0d got=%0d", e1, g1);

    // 2) continuous second task, no reset, heavier backpressure
    run_one(25, 1'b0, e2, g2);
    $display("[CTRL] consecutive errs=%0d got=%0d", e2, g2);

    // 3) flush after a partial result is buffered, then fresh task
    start_and_wait_output();
    @(negedge clk); flush = 1'b1;
    @(negedge clk); flush = 1'b0; out_ready = 1'b1;
    kerr = 0; n = 0;
    while (busy === 1'b1 && n < TIMEOUT) begin
      @(posedge clk); n++;
      if (out_vld !== 1'b0) kerr++;
      if (done !== 1'b0) kerr++;
    end
    repeat (2) @(posedge clk);
    if (busy !== 1'b0) kerr++;
    run_one(45, 1'b1, e3, g3);
    $display("[CTRL] flush_errors=%0d after_flush errs=%0d got=%0d", kerr, e3, g3);

    // 4) reset mid-stream, no reload; arrays persist while control/FIFO reset
    seen = 1'b0;
    @(negedge clk); out_ready = 1'b1; user_start = 1'b1;
    @(negedge clk); user_start = 1'b0;
    n = 0;
    while (!seen && n < TIMEOUT) begin
      @(posedge clk); n++;
      if (out_vld === 1'b1) seen = 1'b1;
    end
    @(negedge clk); rst_n = 1'b0;
    repeat (3) @(posedge clk);
    if (busy !== 1'b0 || out_vld !== 1'b0 || done !== 1'b0) n_sva_fail++;
    @(negedge clk); rst_n = 1'b1;
    repeat (2) @(posedge clk);
    run_one(70, 1'b1, e4, g4);
    $display("[CTRL] reset_mid_stream seen=%0d after_reset errs=%0d got=%0d", seen, e4, g4);

    $display("[SUMMARY] dut=%0s backpressure_errs=%0d consecutive_errs=%0d flush_errs=%0d after_flush_errs=%0d after_reset_errs=%0d sva_checks=%0d sva_fail=%0d status=%0s",
             `DUT_NAME, e1, e2, kerr, e3, e4, n_sva_checks, n_sva_fail,
             (e1 + e2 + kerr + e3 + e4 + n_sva_fail == 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
