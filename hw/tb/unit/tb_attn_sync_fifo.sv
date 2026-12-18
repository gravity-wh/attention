// =====================================================================
//  tb_attn_sync_fifo.sv —— Issue #9 的同步 FIFO 自检 testbench
//
//  验证深度 2 与 4（参数化）：
//    - 复位后空标志、满标志；
//    - 连续写满、满时拒绝写入、连续读空；
//    - 同时 push/pop 的顺序；
//    - 4000 拍随机 valid/ready 反压，带队列 scoreboard 对比；
//    - 运行中异步复位清空，之后还能正常收新数据。
//  用法（VM 的 VCS）：vcs -full64 -sverilog attn_sync_fifo.sv tb_attn_sync_fifo.sv
// =====================================================================
module fifo_harness #(
  parameter int DEPTH = 4,
  parameter int WIDTH = 16
) (
  output logic done,
  output int   errors
);
  logic clk = 1'b0;
  logic rst_n;
  logic in_valid;
  logic in_ready;
  logic [WIDTH-1:0] in_data;
  logic out_valid;
  logic out_ready;
  logic [WIDTH-1:0] out_data;

  logic [WIDTH-1:0] q[$];
  int i;
  logic [WIDTH-1:0] exp;

  always #5 clk = ~clk;

  attn_sync_fifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (
    .clk(clk), .rst_n(rst_n),
    .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
    .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data)
  );

  // ---- 协议断言 --------------------------------------------------
  property p_out_stable;
    @(posedge clk) disable iff (!rst_n)
      (out_valid && !out_ready) |=> (out_valid && $stable(out_data));
  endproperty
  a_out_stable: assert property (p_out_stable)
    else begin errors = errors + 1; $display("[ASSERT FAIL] depth=%0d out_valid/data changed under stall at %0t", DEPTH, $time); end

  property p_count_range;
    @(posedge clk) disable iff (!rst_n) (dut.count <= DEPTH);
  endproperty
  a_count_range: assert property (p_count_range)
    else begin errors = errors + 1; $display("[ASSERT FAIL] depth=%0d count overflow at %0t", DEPTH, $time); end

  property p_flags;
    @(posedge clk) disable iff (!rst_n)
      (in_ready == (dut.count < DEPTH)) && (out_valid == (dut.count != 0));
  endproperty
  a_flags: assert property (p_flags)
    else begin errors = errors + 1; $display("[ASSERT FAIL] depth=%0d flags/count mismatch at %0t", DEPTH, $time); end

  task automatic check(input bit c, input string msg);
    if (!c) begin
      errors = errors + 1;
      $display("[FAIL] depth=%0d t=%0t %s (count=%0d out_valid=%b out_data=%h)",
               DEPTH, $time, msg, dut.count, out_valid, out_data);
    end
  endtask

  task automatic fill(input int n, input logic [WIDTH-1:0] base);
    for (int k = 0; k < n; k++) begin
      @(negedge clk);
      in_valid = 1'b1;
      out_ready = 1'b0;
      in_data = base + k[WIDTH-1:0];
      #1;
      check(in_ready === 1'b1, "fill: in_ready should be 1");
      check(out_valid === 1'b0 || dut.count != 0, "fill: out_valid flag");
      @(posedge clk); #1;
    end
    @(negedge clk);
    in_valid = 1'b0;
  endtask

  task automatic drain(input int n, input logic [WIDTH-1:0] base);
    for (int k = 0; k < n; k++) begin
      @(negedge clk);
      in_valid = 1'b0;
      out_ready = 1'b1;
      #1;
      check(out_valid === 1'b1, "drain: out_valid should be 1");
      check(out_data === (base + k[WIDTH-1:0]), "drain: data order");
      @(posedge clk); #1;
    end
    @(negedge clk);
    out_ready = 1'b0;
    #1;
    check(out_valid === 1'b0, "drain: should be empty");
  endtask

  initial begin
    done = 1'b0;
    errors = 0;
    rst_n = 1'b0;
    in_valid = 1'b0;
    out_ready = 1'b0;
    in_data = '0;
    q.delete();

    repeat (2) @(negedge clk);
    #1;
    check(out_valid === 1'b0, "reset: out_valid must be 0");
    check(dut.count == 0, "reset: count must be 0");
    rst_n = 1'b1;
    @(posedge clk); #1;
    check(in_ready === 1'b1, "reset: in_ready must be 1");

    // ---- 1. fill to full, reject extra write, drain in order ----
    fill(DEPTH, 16'h0100);
    #1;
    check(dut.count == DEPTH, "fill: count == DEPTH");
    check(in_ready === 1'b0, "full: in_ready must be 0");
    @(negedge clk);
    in_valid = 1'b1; in_data = 16'h00EE; out_ready = 1'b0;
    #1;
    check(in_ready === 1'b0, "full: extra write must be refused");
    repeat (2) @(posedge clk);
    @(negedge clk); in_valid = 1'b0;
    check(dut.count == DEPTH, "full: count must stay DEPTH");
    drain(DEPTH, 16'h0100);

    // ---- 2. simultaneous push/pop while non-empty and not full ----
    // DEPTH=2 must start at 1 (2 is full -> in_ready=0); DEPTH=4 can start at 2.
    q.delete();
    for (int s = 0; s < DEPTH/2; s++) q.push_back(16'h0200 + s[WIDTH-1:0]);
    fill(DEPTH/2, 16'h0200);
    for (int k = 0; k < 4; k++) begin
      @(negedge clk);
      in_valid = 1'b1; in_data = 16'h0300 + k[WIDTH-1:0]; out_ready = 1'b1;
      #1;
      check(out_valid === 1'b1, "sim: out_valid");
      exp = q.pop_front();
      check(out_data === exp, "sim: head order");
      q.push_back(in_data);
      @(posedge clk); #1;
    end
    @(negedge clk); in_valid = 1'b0;
    check(dut.count == DEPTH/2, "sim: count should remain DEPTH/2 after 4 push+pop pairs");
    out_ready = 1'b0; // the last cycle left out_ready=1; stop popping before the next posedge
    while (q.size() > 0) begin
      @(negedge clk); out_ready = 1'b1;
      #1;
      exp = q.pop_front();
      check(out_valid === 1'b1 && out_data === exp, "sim: tail drain order");
      @(posedge clk); #1;
      @(negedge clk); out_ready = 1'b0;
    end
    #1; check(dut.count == 0, "sim: empty after tail drain");

    // ---- 3. randomized valid/ready with backpressure ----
    q.delete();
    for (int k = 0; k < 4000; k++) begin
      @(negedge clk);
      if (!(in_valid && !in_ready)) begin
        in_valid = ($urandom_range(0, 99) < 55);
        in_data  = $urandom;
      end
      out_ready = ($urandom_range(0, 99) < 60);
      #1;
      if (in_valid && in_ready) q.push_back(in_data);
      if (out_valid && out_ready) begin
        check(q.size() > 0, "rand: output without expected item");
        if (q.size() > 0) begin
          exp = q.pop_front();
          check(out_data === exp, "rand: output order");
        end
      end
      @(posedge clk); #1;
    end
    @(negedge clk); in_valid = 1'b0; out_ready = 1'b1;
    while (q.size() > 0) begin
      #1;
      check(out_valid === 1'b1, "rand drain: out_valid");
      exp = q.pop_front();
      check(out_data === exp, "rand drain: order");
      @(posedge clk); #1;
      @(negedge clk);
    end
    #1; check(out_valid === 1'b0, "rand drain: must be empty");

    // ---- 4. async reset in the middle of a full queue ----
    fill(DEPTH, 16'h0400);
    @(negedge clk);
    #2; rst_n = 1'b0; #1;
    check(out_valid === 1'b0, "mid-reset: out_valid must clear immediately");
    check(dut.count == 0, "mid-reset: count must clear immediately");
    in_valid = 1'b0; out_ready = 1'b0;
    repeat (2) @(negedge clk);
    rst_n = 1'b1;
    @(posedge clk); #1;
    check(in_ready === 1'b1 && out_valid === 1'b0, "post-reset: empty and ready");
    fill(1, 16'h0500);
    drain(1, 16'h0500);

    done = 1'b1;
    if (errors == 0) $display("[PASS] fifo_harness DEPTH=%0d WIDTH=%0d errors=0", DEPTH, WIDTH);
    else             $display("[FAIL] fifo_harness DEPTH=%0d WIDTH=%0d errors=%0d", DEPTH, WIDTH, errors);
  end
endmodule

module tb_attn_sync_fifo;
  logic done2, done4;
  int err2, err4;

  fifo_harness #(.DEPTH(2), .WIDTH(16)) h2 (.done(done2), .errors(err2));
  fifo_harness #(.DEPTH(4), .WIDTH(16)) h4 (.done(done4), .errors(err4));

  initial begin
    wait (done2 && done4);
    #20;
    if (err2 == 0 && err4 == 0) $display("[TB PASS] attn_sync_fifo DEPTH=2 and DEPTH=4, all checks passed");
    else $display("[TB FAIL] errors: DEPTH2=%0d DEPTH4=%0d", err2, err4);
    $finish;
  end
endmodule
