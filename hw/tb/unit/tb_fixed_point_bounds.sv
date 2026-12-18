// Issue #11: boundary checks for exp2_unit and recip_unit in VCS.
// The full arithmetic range proof is in hw/flow/collect/fixed_point_bounds_audit.py.
module tb_fixed_point_bounds;
  import attn_pkg::*;

  logic clk = 1'b0;
  always #5 clk = ~clk;

  // ---- exp2_unit ----
  logic signed [31:0] d_fx;
  logic [16:0] e_fx;
  exp2_unit u_exp (.d_fx(d_fx), .e_fx(e_fx));

  // ---- recip_unit ----
  logic rst_n;
  logic start;
  logic [20:0] t_sum;
  logic [24:0] r_out;
  logic busy, done;
  recip_unit u_rcp (
    .clk(clk), .rst_n(rst_n), .start(start), .t_sum(t_sum),
    .r_out(r_out), .busy(busy), .done(done)
  );

  int errors = 0;

  function automatic logic [24:0] rne_recip(input int T);
    longint q, r;
    if (T == 0) return 25'd0;
    q = (64'd1 << 40) / T;
    r = (64'd1 << 40) % T;
    if (2 * r > T || (2 * r == T && (q & 1))) q = q + 1;
    return q[24:0];
  endfunction

  task automatic run_recip(input int T);
    logic [24:0] exp;
    exp = rne_recip(T);
    @(negedge clk);
    t_sum = T[20:0];
    start = 1'b1;
    @(negedge clk);
    start = 1'b0;
    while (!done) @(negedge clk);
    if (r_out !== exp) begin
      errors = errors + 1;
      $display("[FAIL] recip T=%0d got=%0d exp=%0d", T, r_out, exp);
    end
    @(negedge clk);
  endtask

  initial begin
    int prev;
    int n_checked;
    int unsigned seed;
    d_fx = 0;
    start = 0; t_sum = 0; rst_n = 0;
    repeat (2) @(negedge clk);
    rst_n = 1;

    // exp2: boundary and legal d range; check range + monotonic + zero tail.
    #1;
    if (e_fx !== 17'd65536) begin errors++; $display("[FAIL] exp2 d=0 got=%0d", e_fx); end
    prev = 65536;
    n_checked = 0;
    for (int d = 1; d <= 726820; d++) begin
      d_fx = d; #1;
      if (e_fx > 65536 || e_fx > prev) begin
        errors++; $display("[FAIL] exp2 d=%0d e=%0d prev=%0d", d, e_fx, prev);
        if (errors > 20) $finish;
      end
      prev = e_fx;
      n_checked++;
    end
    d_fx = 726821; #1; if (e_fx !== 0) begin errors++; $display("[FAIL] exp2 d=726821 e=%0d", e_fx); end
    d_fx = 726920; #1; if (e_fx !== 0) begin errors++; $display("[FAIL] exp2 d=726920 e=%0d", e_fx); end
    d_fx = 1000000; #1; if (e_fx !== 0) begin errors++; $display("[FAIL] exp2 d=1000000 e=%0d", e_fx); end
    d_fx = 8388608; #1; if (e_fx !== 0) begin errors++; $display("[FAIL] exp2 d=8388608 e=%0d", e_fx); end
    d_fx = 33554432; #1; if (e_fx !== 0) begin errors++; $display("[FAIL] exp2 d=33554432 e=%0d", e_fx); end
    d_fx = -1; #1; if (e_fx !== 17'd65536) begin errors++; $display("[FAIL] exp2 d=-1 got=%0d", e_fx); end
    $display("[PASS] exp2 range/monotonic/tail: %0d d values checked", n_checked + 1);

    // recip: boundary T values and 2000 deterministic random T in the contract range.
    run_recip(65536);
    run_recip(65537);
    run_recip(131072);
    run_recip(524288);
    run_recip(1048576);
    seed = 32'hC0FFEE11;
    for (int k = 0; k < 2000; k++) begin
      int T;
      seed = seed * 32'd1664525 + 32'd1013904223;
      T = 65536 + (seed % (1048576 - 65536 + 1));
      run_recip(T);
    end
    run_recip(0); // defensive divide-by-zero guard: r_out must be 0 and not hang
    $display("[PASS] recip boundary + 2000 random T values (expect rne_recip)");

    if (errors == 0) $display("[TB PASS] fixed_point_bounds errors=0");
    else $display("[TB FAIL] fixed_point_bounds errors=%0d", errors);
    $finish;
  end
endmodule
