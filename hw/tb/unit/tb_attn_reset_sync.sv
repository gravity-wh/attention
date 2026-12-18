// Issue #5: two-flop reset synchronizer checks and in-transaction reset demo.
// Run with VCS: vcs -full64 -sverilog attn_reset_sync.sv tb_attn_reset_sync.sv
module tb_attn_reset_sync;
  logic clk = 1'b0;
  always #5 clk = ~clk;

  logic arst_n;
  logic rst_sync_n;
  attn_reset_sync u_sync (.clk(clk), .arst_n(arst_n), .rst_n_sync(rst_sync_n));

  // A tiny transaction engine in the synchronized reset domain.
  logic start;
  logic [7:0] in_data;
  logic busy_q, done_q, out_valid_q;
  logic [7:0] out_data;
  logic [2:0] age;
  int errors = 0;

  always_ff @(posedge clk or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      busy_q <= 1'b0;
      done_q <= 1'b0;
      out_valid_q <= 1'b0;
      out_data <= 8'd0;
      age <= 3'd0;
    end else begin
      done_q <= 1'b0;
      out_valid_q <= 1'b0;
      if (start && !busy_q) begin
        busy_q <= 1'b1;
        age <= 3'd0;
      end else if (busy_q) begin
        if (age == 3'd3) begin
          busy_q <= 1'b0;
          done_q <= 1'b1;
          out_valid_q <= 1'b1;
          out_data <= in_data;
        end else begin
          age <= age + 3'd1;
        end
      end
    end
  end

  property p_async_clear;
    @(posedge clk) !arst_n |-> !rst_sync_n;
  endproperty
  a_async_clear: assert property (p_async_clear)
    else begin errors++; $display("[ASSERT FAIL] arst_n low but rst_sync_n high at %0t", $time); end

  property p_release_needs_two_edges;
    @(posedge clk) disable iff (!arst_n) rst_sync_n |-> ($past(arst_n, 1) && $past(arst_n, 2));
  endproperty
  a_release: assert property (p_release_needs_two_edges)
    else begin errors++; $display("[ASSERT FAIL] rst_sync_n rose without two clean clocks at %0t", $time); end

  task automatic check_rst(input bit exp, input string msg);
    #1;
    if (rst_sync_n !== exp) begin
      errors++; $display("[FAIL] %s: rst_sync_n=%b expected %b at %0t", msg, rst_sync_n, exp, $time);
    end
  endtask

  task automatic start_txn(input logic [7:0] d);
    @(negedge clk);
    in_data = d; start = 1'b1;
    @(negedge clk);
    start = 1'b0;
  endtask

  initial begin
    arst_n = 1'b0; start = 1'b0; in_data = 8'd0;
    #1;
    if (rst_sync_n !== 1'b0) begin errors++; $display("[FAIL] init async reset output not low"); end
    repeat (2) @(negedge clk);

    // release away from an edge; must stay low for two rising edges
    arst_n = 1'b1;
    check_rst(1'b0, "first edge after release");
    @(posedge clk); check_rst(1'b0, "after 1st posedge");
    @(posedge clk); check_rst(1'b1, "after 2nd posedge");

    // run a transaction to completion
    start_txn(8'h5A);
    while (!done_q) @(negedge clk);
    if (out_data !== 8'h5A) begin errors++; $display("[FAIL] normal txn out_data=%h", out_data); end

    // start a second transaction then assert async reset mid-transaction
    start_txn(8'hA5);
    repeat (2) @(posedge clk);
    #2; arst_n = 1'b0; #1;
    if (rst_sync_n !== 1'b0 || busy_q !== 1'b0 || out_valid_q !== 1'b0 || out_data !== 8'd0) begin
      errors++; $display("[FAIL] mid-txn reset did not clear: sync=%b busy=%b ov=%b data=%h",
                         rst_sync_n, busy_q, out_valid_q, out_data);
    end
    // keep reset low across one clock, then release
    @(negedge clk);
    arst_n = 1'b1;
    check_rst(1'b0, "after mid-txn reset release, before 1st edge");
    @(posedge clk); check_rst(1'b0, "mid-txn release 1st posedge");
    @(posedge clk); check_rst(1'b1, "mid-txn release 2nd posedge");
    // old transaction must not reappear; new transaction uses new data
    repeat (2) @(posedge clk);
    if (out_valid_q !== 1'b0 || done_q !== 1'b0) begin
      errors++; $display("[FAIL] stale output appeared after reset");
    end
    start_txn(8'h3C);
    while (!done_q) @(negedge clk);
    if (out_data !== 8'h3C) begin errors++; $display("[FAIL] post-reset txn out_data=%h", out_data); end

    // short asynchronous reset pulse between clock edges must still reset the chain
    @(negedge clk);
    #2; arst_n = 1'b0; #1;
    if (rst_sync_n !== 1'b0) begin errors++; $display("[FAIL] short pulse did not clear"); end
    #1; arst_n = 1'b1; // release before next posedge
    @(posedge clk); check_rst(1'b0, "short pulse release 1st posedge");
    @(posedge clk); check_rst(1'b1, "short pulse release 2nd posedge");

    if (errors == 0) $display("[TB PASS] attn_reset_sync release/async-clear/mid-txn reset checks, errors=0");
    else $display("[TB FAIL] attn_reset_sync errors=%0d", errors);
    $finish;
  end
endmodule
