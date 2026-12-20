`timescale 1ns/1ps

module tb_axi_attn_wrap;
  import attn_pkg::*;
  localparam int NE = attn_pkg::NELEM;

  logic aclk = 1'b0;
  always #5 aclk = ~aclk;

  logic        aresetn;
  logic [7:0]  awaddr;
  logic        awvalid;
  wire         awready;
  logic [31:0] wdata;
  logic [3:0]  wstrb;
  logic        wvalid;
  wire         wready;
  wire  [1:0]  bresp;
  wire         bvalid;
  logic        bready;
  logic [7:0]  araddr;
  logic        arvalid;
  wire         arready;
  wire  [31:0] rdata;
  wire  [1:0]  rresp;
  wire         rvalid;
  logic        rready;

  logic [15:0] qkv [0:3*NE-1];
  logic [15:0] expv[0:NE-1];

  int n_err = 0;
  int n_checks = 0;
  int n_sva_fail = 0;
  int n_sva_checks = 0;
  int n_aw_first = 0, n_w_first = 0, n_simul = 0;
  int n_b_backpressure = 0, n_r_backpressure = 0;
  int n_wstrb = 0, n_illegal = 0;
  int aw_accepts = 0, w_accepts = 0, b_accepts = 0;
  int ar_accepts = 0, r_accepts = 0;

  string vecdir;
  string cfgtag;

  `ifndef DUT_NAME
  `define DUT_NAME "top_varB"
  `endif

  attn_axi4_lite_wrap #(.AXI_ADDR_W(8)) u_axi (
    .s_axi_aclk   (aclk),
    .s_axi_aresetn(aresetn),
    .s_axi_awaddr (awaddr),
    .s_axi_awvalid(awvalid),
    .s_axi_awready(awready),
    .s_axi_wdata  (wdata),
    .s_axi_wstrb  (wstrb),
    .s_axi_wvalid (wvalid),
    .s_axi_wready (wready),
    .s_axi_bresp  (bresp),
    .s_axi_bvalid (bvalid),
    .s_axi_bready (bready),
    .s_axi_araddr (araddr),
    .s_axi_arvalid(arvalid),
    .s_axi_arready(arready),
    .s_axi_rdata  (rdata),
    .s_axi_rresp  (rresp),
    .s_axi_rvalid (rvalid),
    .s_axi_rready (rready)
  );

  task automatic fail(input string m);
    n_err++;
    if (n_err <= 30) $display("[AXI-ERR] t=%0t %s", $time, m);
  endtask

  task automatic chk(input bit cond, input string m);
    n_checks++;
    if (!cond) fail(m);
  endtask

  task automatic sva_fail(input string m);
    n_sva_fail++;
    if (n_sva_fail <= 20) $display("[AXI-SVA-FAIL] t=%0t %s", $time, m);
  endtask

  // AXI master: one outstanding transfer; AW and W may arrive in either order.
  task automatic axi_write(input logic [7:0] a, input logic [31:0] d,
                            input logic [3:0] s, input int order,
                            input int bdelay, output logic [1:0] resp);
    int g;
    bit aw_done, w_done;
    aw_done = 0; w_done = 0;

    if (order == 2) begin
      @(negedge aclk);
      awaddr = a; awvalid = 1'b1; wdata = d; wstrb = s; wvalid = 1'b1;
      g = 0;
      while ((!aw_done || !w_done) && g < 100) begin
        @(posedge aclk); g++;
        if (awvalid && awready) aw_done = 1;
        if (wvalid && wready) w_done = 1;
      end
      @(negedge aclk); awvalid = 1'b0; wvalid = 1'b0;
    end else if (order == 0) begin
      @(negedge aclk); awaddr = a; awvalid = 1'b1;
      g = 0;
      while (!aw_done && g < 100) begin
        @(posedge aclk); g++;
        if (awready) aw_done = 1;
      end
      @(negedge aclk); awvalid = 1'b0; wdata = d; wstrb = s; wvalid = 1'b1;
      g = 0;
      while (!w_done && g < 100) begin
        @(posedge aclk); g++;
        if (wready) w_done = 1;
      end
      @(negedge aclk); wvalid = 1'b0;
    end else begin
      @(negedge aclk); wdata = d; wstrb = s; wvalid = 1'b1;
      g = 0;
      while (!w_done && g < 100) begin
        @(posedge aclk); g++;
        if (wready) w_done = 1;
      end
      @(negedge aclk); wvalid = 1'b0; awaddr = a; awvalid = 1'b1;
      g = 0;
      while (!aw_done && g < 100) begin
        @(posedge aclk); g++;
        if (awready) aw_done = 1;
      end
      @(negedge aclk); awvalid = 1'b0;
    end

    if (!aw_done || !w_done) begin
      fail("AW/W handshake timeout");
      resp = 2'bxx;
      return;
    end

    g = 0;
    while (bvalid !== 1'b1 && g < 100) begin @(negedge aclk); g++; end
    if (bvalid !== 1'b1) begin fail("BVALID timeout"); resp = 2'bxx; return; end
    resp = bresp;

    if (bdelay > 0) begin
      n_b_backpressure++;
      repeat (bdelay) begin
        @(negedge aclk);
        if (bvalid !== 1'b1 || bresp !== resp) fail("BVALID/BRESP not held while BREADY=0");
      end
    end

    @(negedge aclk); bready = 1'b1;
    @(posedge aclk);
    @(negedge aclk); bready = 1'b0;
    if (bvalid !== 1'b0) fail("BVALID did not clear after BREADY handshake");

    if (order == 0) n_aw_first++;
    else if (order == 1) n_w_first++;
    else n_simul++;
  endtask

  task automatic axi_read(input logic [7:0] a, input int rdelay,
                          output logic [31:0] d, output logic [1:0] resp);
    int g;
    bit ar_done;
    ar_done = 0;
    @(negedge aclk); araddr = a; arvalid = 1'b1;
    g = 0;
    while (!ar_done && g < 100) begin
      @(posedge aclk); g++;
      if (arready) ar_done = 1;
    end
    @(negedge aclk); arvalid = 1'b0;
    if (!ar_done) begin fail("AR handshake timeout"); d = 32'd0; resp = 2'bxx; return; end

    g = 0;
    while (rvalid !== 1'b1 && g < 100) begin @(negedge aclk); g++; end
    if (rvalid !== 1'b1) begin fail("RVALID timeout"); d = 32'd0; resp = 2'bxx; return; end
    d = rdata; resp = rresp;

    if (rdelay > 0) begin
      n_r_backpressure++;
      repeat (rdelay) begin
        @(negedge aclk);
        if (rvalid !== 1'b1 || rdata !== d || rresp !== resp)
          fail("RVALID/RDATA not held while RREADY=0");
      end
    end
    @(negedge aclk); rready = 1'b1;
    @(posedge aclk);
    @(negedge aclk); rready = 1'b0;
    if (rvalid !== 1'b0) fail("RVALID did not clear after RREADY handshake");
  endtask

  // AXI stability monitor: the master side holds valid until ready;
  // the slave must hold B/R payload while the consumer stalls.
  logic prev_bvalid, prev_bready, prev_rvalid, prev_rready;
  logic prev_awvalid, prev_awready, prev_wvalid, prev_wready, prev_arvalid, prev_arready;
  logic [1:0] prev_bresp, prev_rresp;
  logic [31:0] prev_rdata;
  logic [7:0] prev_awaddr, prev_araddr;
  logic [31:0] prev_wdata;
  logic [3:0] prev_wstrb;

  always @(posedge aclk) begin
    if (aresetn === 1'b1) begin
      if (awvalid && awready) aw_accepts++;
      if (wvalid && wready) w_accepts++;
      if (bvalid && (b_accepts >= aw_accepts || b_accepts >= w_accepts))
        sva_fail("BVALID before both AW and W accepted");
      if (bvalid && bvalid && bready) b_accepts++;
      if (arvalid && arready) ar_accepts++;
      if (rvalid && r_accepts >= ar_accepts) sva_fail("RVALID before AR accepted");
      if (rvalid && rready) r_accepts++;

      if (prev_bvalid && !prev_bready) begin
        n_sva_checks++;
        if (bvalid !== 1'b1 || bresp !== prev_bresp)
          sva_fail("BVALID or BRESP changed while BREADY=0");
      end
      if (prev_rvalid && !prev_rready) begin
        n_sva_checks++;
        if (rvalid !== 1'b1 || rdata !== prev_rdata || rresp !== prev_rresp)
          sva_fail("RVALID/RDATA/RRESP changed while RREADY=0");
      end
      if (prev_awvalid && !prev_awready) begin
        n_sva_checks++;
        if (awvalid !== 1'b1 || awaddr !== prev_awaddr)
          sva_fail("AWVALID or AWADDR changed before AWREADY");
      end
      if (prev_wvalid && !prev_wready) begin
        n_sva_checks++;
        if (wvalid !== 1'b1 || wdata !== prev_wdata || wstrb !== prev_wstrb)
          sva_fail("WVALID or WDATA/WSTRB changed before WREADY");
      end
      if (prev_arvalid && !prev_arready) begin
        n_sva_checks++;
        if (arvalid !== 1'b1 || araddr !== prev_araddr)
          sva_fail("ARVALID or ARADDR changed before ARREADY");
      end
      if (bvalid && !(bresp === 2'b00 || bresp === 2'b10)) sva_fail("BRESP not OKAY/SLVERR");
      if (rvalid && !(rresp === 2'b00 || rresp === 2'b10)) sva_fail("RRESP not OKAY/SLVERR");
    end
    prev_bvalid <= bvalid; prev_bready <= bready; prev_bresp <= bresp;
    prev_rvalid <= rvalid; prev_rready <= rready; prev_rdata <= rdata; prev_rresp <= rresp;
    prev_awvalid <= awvalid; prev_awready <= awready; prev_awaddr <= awaddr;
    prev_wvalid <= wvalid; prev_wready <= wready; prev_wdata <= wdata; prev_wstrb <= wstrb;
    prev_arvalid <= arvalid; prev_arready <= arready; prev_araddr <= araddr;
  end

  task automatic do_reset;
    aresetn = 1'b0;
    awvalid = 1'b0; wvalid = 1'b0; bready = 1'b0; arvalid = 1'b0; rready = 1'b0;
    awaddr = 8'd0; wdata = 32'd0; wstrb = 4'd0; araddr = 8'd0;
    repeat (5) @(posedge aclk);
    @(negedge aclk); aresetn = 1'b1;
    repeat (3) @(posedge aclk);
  endtask

  initial begin
    int i, j, sel, addr, k;
    int tries, base_lc, expect_lc;
    int seed;
    logic [1:0] resp;
    logic [31:0] rd, exp32;

    vecdir = "tb/vectors/s20260101";
    cfgtag = "qb10qf7";
    if ($value$plusargs("VECDIR=%s", vecdir)) ;
    if ($value$plusargs("CFG=%s", cfgtag)) ;
    seed = 20261220;
    if ($value$plusargs("SEED=%d", seed)) ;
    void'($urandom(seed));

    $readmemh({vecdir, "/random_0_qkv.hex"}, qkv);
    $readmemh({vecdir, "/random_0_exp_", cfgtag, ".hex"}, expv);

    do_reset();
    $display("[AXI] dut=%0s vec=%0s cfg=%0s", `DUT_NAME, vecdir, cfgtag);

    // 1) reset status and WSTRB byte-lane behavior.
    axi_read(8'h04, 0, rd, resp);
    chk(resp === 2'b00 && rd[4:0] === 5'd0, "STATUS after reset");

    axi_write(8'h08, 32'h0000_0000, 4'hf, 2, 2, resp);
    chk(resp === 2'b00, "LOAD_ADDR full write response");
    axi_write(8'h08, 32'h0000_0055, 4'b0001, 1, 0, resp); n_wstrb++; n_w_first++;
    chk(resp === 2'b00, "LOAD_ADDR low-byte WSTRB response");
    axi_read(8'h08, 3, rd, resp); chk(rd === 32'h55, "WSTRB low byte readback");
    axi_write(8'h08, 32'h0000_0100, 4'b0010, 2, 0, resp); n_wstrb++;
    chk(resp === 2'b00, "LOAD_ADDR high-byte WSTRB response");
    axi_read(8'h08, 0, rd, resp); chk(rd === 32'h155, "WSTRB high byte readback");

    axi_write(8'h0c, 32'h0000_1234, 4'b0011, 0, 0, resp);
    chk(resp === 2'b00, "LOAD_DATA low-half write");
    axi_read(8'h0c, 0, rd, resp); chk(rd[15:0] === 16'h1234, "LOAD_DATA readback 1234");
    axi_write(8'h0c, 32'h0000_AB00, 4'b0010, 2, 0, resp); n_wstrb++;
    chk(resp === 2'b00, "LOAD_DATA WSTRB byte write");
    axi_read(8'h0c, 0, rd, resp); chk(rd[15:0] === 16'hAB34, "WSTRB merged into LOAD_DATA");

    axi_read(8'h28, 0, rd, resp); base_lc = rd;
    chk(base_lc === 2, "LOAD_COUNT after two LOAD_DATA writes");

    // 2) load Q/K/V over AXI with random AW/W order and occasional B backpressure.
    for (sel = 0; sel < 3; sel++) begin
      for (addr = 0; addr < NE; addr++) begin
        i = $urandom_range(0, 2);
        k = ($urandom_range(0, 9) == 0) ? 2 : 0;
        axi_write(8'h08, {22'b0, sel[1:0], addr[7:0]}, 4'b0011, i, k, resp);
        i = $urandom_range(0, 2);
        k = ($urandom_range(0, 9) == 0) ? 2 : 0;
        axi_write(8'h0c, {16'b0, qkv[sel*NE + addr]}, 4'b0011, i, k, resp);
      end
    end
    axi_read(8'h28, 0, rd, resp);
    expect_lc = base_lc + 3*NE;
    chk(rd === expect_lc, "LOAD_COUNT after 768 loads");

    // 3) start, read STATUS while busy, reject busy writes, wait for done.
    axi_write(8'h00, 32'h0000_0001, 4'b0001, 2, 0, resp);
    chk(resp === 2'b00, "CTRL start response");
    tries = 0;
    do begin axi_read(8'h04, 0, rd, resp); tries++; end
    while (rd[0] !== 1'b1 && tries < 50);
    chk(rd[0] === 1'b1, "busy after CTRL.start");

    axi_read(8'h20, 0, rd, resp);   // OUT_COUNT readable while busy
    axi_write(8'h08, 32'h0000_00aa, 4'b0011, 0, 0, resp); n_illegal++;
    chk(resp === 2'b10, "busy LOAD_ADDR write returns SLVERR");
    axi_write(8'h00, 32'h0000_0001, 4'b0001, 2, 0, resp); n_illegal++;
    chk(resp === 2'b10, "busy CTRL.start returns SLVERR");
    axi_read(8'h04, 0, rd, resp); chk(rd[0] === 1'b1, "still busy after rejected writes");

    tries = 0;
    do begin axi_read(8'h04, 0, rd, resp); tries++; end
    while ((rd[0] !== 1'b0 || rd[1] !== 1'b1) && tries < 10000);
    chk(rd[0] === 1'b0 && rd[1] === 1'b1, "done sticky after busy clears");

    axi_read(8'h20, 0, rd, resp); chk(rd === 32'd256, "OUT_COUNT == 256");
    axi_read(8'h10, 0, rd, resp); chk(rd[7:0] === 8'd255, "LAST_OUT_ADDR == 255");
    axi_read(8'h14, 0, rd, resp); chk(rd[15:0] === expv[255], "LAST_OUT_DATA == expv[255]");

    for (i = 0; i < NE; i++) begin
      axi_write(8'h18, i, 4'b0001, 0, 0, resp);
      axi_read(8'h1c, 0, rd, resp);
      chk(rd[15:0] === expv[i], "OUT_DATA == expv[i]");
      axi_read(8'h24, 0, rd, resp); chk(rd[0] === 1'b1, "OUT_VALID == 1");
    end

    // 4) clear_done has an observable side effect.
    axi_write(8'h00, 32'h0000_0004, 4'b0001, 0, 0, resp);
    chk(resp === 2'b00, "CTRL.clear_done response");
    axi_read(8'h04, 0, rd, resp); chk(rd[1] === 1'b0, "done sticky cleared by CTRL bit2");

    // 5) illegal address responses.
    axi_write(8'hfc, 32'hdead_beef, 4'hf, 0, 0, resp); n_illegal++;
    chk(resp === 2'b10, "illegal write returns SLVERR");
    axi_read(8'hfc, 0, rd, resp); n_illegal++;
    chk(resp === 2'b10, "illegal read returns SLVERR");

    // 6) reset during a compute: AXI state and core busy clear, then restart.
    axi_write(8'h00, 32'h0000_0001, 4'b0001, 2, 0, resp);
    tries = 0;
    do begin axi_read(8'h04, 0, rd, resp); tries++; end
    while (rd[0] !== 1'b1 && tries < 50);
    chk(rd[0] === 1'b1, "busy before mid-stream reset");
    repeat (50) @(posedge aclk);
    @(negedge aclk); aresetn = 1'b0;
    repeat (3) @(posedge aclk);
    @(negedge aclk); aresetn = 1'b1;
    repeat (2) @(posedge aclk);
    axi_read(8'h04, 0, rd, resp); chk(rd[4:0] === 5'd0, "STATUS clear after mid-stream reset");
    axi_read(8'h20, 0, rd, resp); chk(rd === 32'd0, "OUT_COUNT clear after mid-stream reset");

    // Arrays were not reset: restart without reloading.
    axi_write(8'h00, 32'h0000_0001, 4'b0001, 2, 0, resp);
    tries = 0;
    do begin axi_read(8'h04, 0, rd, resp); tries++; end
    while ((rd[0] !== 1'b0 || rd[1] !== 1'b1) && tries < 10000);
    chk(rd[0] === 1'b0 && rd[1] === 1'b1, "restart without reload completes");
    axi_read(8'h20, 0, rd, resp); chk(rd === 32'd256, "OUT_COUNT 256 after restart");
    axi_write(8'h18, 32'd0, 4'b0001, 0, 0, resp);
    axi_read(8'h1c, 0, rd, resp); chk(rd[15:0] === expv[0], "first output after restart");

    $display("[AXI-SUMMARY] dut=%0s checks=%0d errors=%0d sva_checks=%0d sva_fail=%0d aw_first=%0d w_first=%0d simul=%0d b_backpressure=%0d r_backpressure=%0d wstrb=%0d illegal=%0d status=%0s",
             `DUT_NAME, n_checks, n_err, n_sva_checks, n_sva_fail,
             n_aw_first, n_w_first, n_simul, n_b_backpressure, n_r_backpressure,
             n_wstrb, n_illegal, (n_err == 0 && n_sva_fail == 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
