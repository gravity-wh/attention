// Issue #2: 1R1W memory abstraction checks: partial load, reset valid,
// read-during-write (read-old), and continuous pipelined access.
module tb_attn_mem_1r1w;
  localparam int DEPTH = 256;
  localparam int WIDTH = 10;

  logic clk = 1'b0;
  always #5 clk = ~clk;

  logic rst_n, wr_en, rd_en;
  logic [7:0] wr_addr, rd_addr;
  logic [WIDTH-1:0] wr_data;
  logic [WIDTH-1:0] rd_data;
  logic rd_valid;

  attn_mem_1r1w #(.DEPTH(DEPTH), .WIDTH(WIDTH)) dut (
    .clk(clk), .rst_n(rst_n),
    .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data),
    .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data), .rd_valid(rd_valid)
  );

  int errors = 0;

  task automatic check(input bit exp_valid, input logic [WIDTH-1:0] exp_data, input string tag);
    if (rd_valid !== exp_valid || (exp_valid && rd_data !== exp_data)) begin
      errors++;
      $display("[FAIL] %s rd_valid=%b rd_data=%0d exp_valid=%b exp_data=%0d",
               tag, rd_valid, rd_data, exp_valid, exp_data);
    end
  endtask

  initial begin
    rst_n = 0; wr_en = 0; rd_en = 0; wr_addr = 0; rd_addr = 0; wr_data = 0;
    repeat (2) @(posedge clk);
    @(negedge clk); rst_n = 1;

    // 1) read before any write: valid must be 0
    @(negedge clk); rd_en = 1; rd_addr = 8'd5;
    @(negedge clk); rd_en = 0;
    check(1'b0, '0, "read-before-write");

    // 2) partial load: only addresses 0..3 are written
    for (int i = 0; i < 4; i++) begin
      @(negedge clk); wr_en = 1; wr_addr = i[7:0]; wr_data = 10'd100 + i[9:0];
      @(negedge clk); wr_en = 0;
    end
    for (int i = 0; i < 4; i++) begin
      @(negedge clk); rd_en = 1; rd_addr = i[7:0];
      @(negedge clk); rd_en = 0;
      check(1'b1, 10'd100 + i[9:0], $sformatf("partial-load-a%0d", i));
    end
    @(negedge clk); rd_en = 1; rd_addr = 8'd4;
    @(negedge clk); rd_en = 0;
    check(1'b0, '0, "partial-load-unwritten-a4");

    // 3) same-address read/write: read-old for this edge, new value next read
    @(negedge clk);
    wr_en = 1; wr_addr = 8'd0; wr_data = 10'd682;
    rd_en = 1; rd_addr = 8'd0;
    @(negedge clk);
    wr_en = 0; rd_en = 0;
    check(1'b1, 10'd100, "read-during-write-old");
    @(negedge clk); rd_en = 1; rd_addr = 8'd0;
    @(negedge clk); rd_en = 0;
    check(1'b1, 10'd682, "read-after-write-new");

    // 4) continuous back-to-back reads after a burst of writes
    for (int i = 0; i < 16; i++) begin
      @(negedge clk); wr_en = 1; wr_addr = 8'd16 + i[7:0]; wr_data = 10'd500 + i[9:0];
    end
    @(negedge clk); wr_en = 0; rd_en = 1; rd_addr = 8'd16;
    for (int i = 0; i < 16; i++) begin
      @(negedge clk);
      check(1'b1, 10'd500 + i[9:0], $sformatf("continuous-a%0d", 16 + i));
      rd_addr = (i == 15) ? 8'd0 : (8'd17 + i[7:0]);
      if (i == 15) rd_en = 0;
    end

    // 5) reset clears valid but not the array; read after reset is invalid
    @(negedge clk); rd_en = 1; rd_addr = 8'd0;
    @(negedge clk); rd_en = 0;
    check(1'b1, 10'd682, "pre-reset-valid");
    @(negedge clk); rst_n = 0;
    repeat (2) @(posedge clk);
    @(negedge clk); rst_n = 1;
    @(negedge clk); rd_en = 1; rd_addr = 8'd0;
    @(negedge clk); rd_en = 0;
    check(1'b0, '0, "post-reset-invalid");
    @(negedge clk); wr_en = 1; wr_addr = 8'd0; wr_data = 10'd77;
    @(negedge clk); wr_en = 0; rd_en = 1; rd_addr = 8'd0;
    @(negedge clk); rd_en = 0;
    check(1'b1, 10'd77, "post-reset-rewrite");

    if (errors == 0) $display("[TB PASS] attn_mem_1r1w partial-load/reset/read-old/continuous tests, errors=0");
    else $display("[TB FAIL] attn_mem_1r1w errors=%0d", errors);
    $finish;
  end
endmodule
