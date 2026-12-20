`timescale 1ns/1ps

`ifndef ATTN_AXI_DUT
`define ATTN_AXI_DUT top_varB
`endif

// Issue #6: AXI4-Lite wrapper for the three attention tops.
// Register map (byte addresses, 32-bit aligned):
//   0x00 CTRL         bit0 START (W1P), bit1 SOFT_RST (W1P), bit2 CLEAR_DONE (W1P)
//   0x04 STATUS       bit0 busy, bit1 done_sticky, bit2 out_count!=0,
//                     bit3 core o_vld, bit4 core done
//   0x08 LOAD_ADDR    [7:0] address, [9:8] matrix select (0=Q,1=K,2=V)
//   0x0C LOAD_DATA    write triggers one ld_en pulse; [15:0] FP16
//   0x10 LAST_OUT_ADDR last core o_addr captured
//   0x14 LAST_OUT_DATA last core o_data captured
//   0x18 OUT_IDX      index for OUT_DATA / OUT_VALID, 0..255
//   0x1C OUT_DATA     outmem[OUT_IDX] (16-bit; 0 if not valid)
//   0x20 OUT_COUNT    number of o_vld captured since last accepted START
//   0x24 OUT_VALID    out_seen[OUT_IDX] (1-bit)
//   0x28 LOAD_COUNT   number of accepted LOAD_DATA writes since reset
// Any other address returns SLVERR. Writes to LOAD_ADDR/LOAD_DATA or START
// while busy return SLVERR and have no side effect.

module attn_axi4_lite_wrap #(
  parameter int AXI_ADDR_W = 8
) (
  input  logic                  s_axi_aclk,
  input  logic                  s_axi_aresetn,
  input  logic [AXI_ADDR_W-1:0] s_axi_awaddr,
  input  logic                  s_axi_awvalid,
  output logic                  s_axi_awready,
  input  logic [31:0]           s_axi_wdata,
  input  logic [3:0]            s_axi_wstrb,
  input  logic                  s_axi_wvalid,
  output logic                  s_axi_wready,
  output logic [1:0]            s_axi_bresp,
  output logic                  s_axi_bvalid,
  input  logic                  s_axi_bready,
  input  logic [AXI_ADDR_W-1:0] s_axi_araddr,
  input  logic                  s_axi_arvalid,
  output logic                  s_axi_arready,
  output logic [31:0]           s_axi_rdata,
  output logic [1:0]            s_axi_rresp,
  output logic                  s_axi_rvalid,
  input  logic                  s_axi_rready
);
  localparam logic [1:0] RESP_OKAY   = 2'b00;
  localparam logic [1:0] RESP_SLVERR = 2'b10;

  logic [31:0] load_addr_q;
  logic [31:0] load_data_q;
  logic [31:0] out_idx_q;
  logic [15:0] outmem [0:255];
  logic [255:0] out_seen;
  logic [8:0]  out_count_q;
  logic [7:0]  last_o_addr_q;
  logic [15:0] last_o_data_q;
  logic [31:0] load_count_q;
  logic        done_sticky_q;
  logic        start_q;
  logic        load_q;
  logic        soft_reset_q;

  logic        aw_pending_q;
  logic        w_pending_q;
  logic [7:0]  awaddr_q;
  logic [31:0] wdata_q;
  logic [3:0]  wstrb_q;

  logic        core_busy;
  logic        core_done;
  logic        core_o_vld;
  logic [7:0]  core_o_addr;
  logic [15:0] core_o_data;
  logic        core_rst_n;

  logic [31:0] rd_mux;
  logic [1:0]  rresp_mux;

  assign s_axi_awready = !aw_pending_q && !s_axi_bvalid;
  assign s_axi_wready  = !w_pending_q  && !s_axi_bvalid;
  assign s_axi_arready = !s_axi_rvalid;

  assign core_rst_n = s_axi_aresetn & ~soft_reset_q;

  function automatic logic [31:0] merge_wstrb(
    input logic [31:0] oldv,
    input logic [31:0] newv,
    input logic [3:0]  strb
  );
    logic [31:0] v;
    for (int k = 0; k < 4; k++)
      v[8*k +: 8] = strb[k] ? newv[8*k +: 8] : oldv[8*k +: 8];
    return v;
  endfunction

  `ATTN_AXI_DUT u_core (
    .clk    (s_axi_aclk),
    .rst_n  (core_rst_n),
    .ld_en  (load_q),
    .ld_sel (load_addr_q[9:8]),
    .ld_addr(load_addr_q[7:0]),
    .ld_data(load_data_q[15:0]),
    .start  (start_q),
    .busy   (core_busy),
    .done   (core_done),
    .o_vld  (core_o_vld),
    .o_addr (core_o_addr),
    .o_data (core_o_data)
  );

  // Read mux: combinational from the current register state.
  always_comb begin
    rd_mux    = 32'd0;
    rresp_mux = RESP_OKAY;
    case (s_axi_araddr)
      8'h00: rd_mux = 32'd0;
      8'h04: rd_mux = {27'b0, core_done, core_o_vld,
                        (out_count_q != 9'd0), done_sticky_q, core_busy};
      8'h08: rd_mux = load_addr_q;
      8'h0c: rd_mux = load_data_q;
      8'h10: rd_mux = {24'b0, last_o_addr_q};
      8'h14: rd_mux = {16'b0, last_o_data_q};
      8'h18: rd_mux = out_idx_q;
      8'h1c: rd_mux = (out_idx_q[31:8] == 24'd0 && out_seen[out_idx_q[7:0]])
                     ? {16'b0, outmem[out_idx_q[7:0]]} : 32'd0;
      8'h20: rd_mux = {23'b0, out_count_q};
      8'h24: rd_mux = (out_idx_q[31:8] == 24'd0 && out_seen[out_idx_q[7:0]])
                     ? 32'd1 : 32'd0;
      8'h28: rd_mux = load_count_q;
      default: begin
        rd_mux    = 32'd0;
        rresp_mux = RESP_SLVERR;
      end
    endcase
  end

  always_ff @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
    if (!s_axi_aresetn) begin
      load_addr_q    <= 32'd0;
      load_data_q    <= 32'd0;
      out_idx_q      <= 32'd0;
      out_count_q    <= 9'd0;
      last_o_addr_q  <= 8'd0;
      last_o_data_q  <= 16'd0;
      load_count_q   <= 32'd0;
      done_sticky_q  <= 1'b0;
      start_q        <= 1'b0;
      load_q         <= 1'b0;
      soft_reset_q   <= 1'b0;
      aw_pending_q   <= 1'b0;
      w_pending_q    <= 1'b0;
      awaddr_q       <= 8'd0;
      wdata_q        <= 32'd0;
      wstrb_q        <= 4'd0;
      s_axi_bresp    <= RESP_OKAY;
      s_axi_bvalid   <= 1'b0;
      s_axi_rdata    <= 32'd0;
      s_axi_rresp    <= RESP_OKAY;
      s_axi_rvalid   <= 1'b0;
      out_seen       <= '0;
    end else begin
      start_q      <= 1'b0;
      load_q       <= 1'b0;
      soft_reset_q <= 1'b0;

      if (s_axi_bvalid && s_axi_bready) s_axi_bvalid <= 1'b0;
      if (s_axi_rvalid && s_axi_rready) s_axi_rvalid <= 1'b0;

      // Independent AW/W acceptance; either order is legal.
      if (s_axi_awvalid && s_axi_awready) begin
        aw_pending_q <= 1'b1;
        awaddr_q     <= s_axi_awaddr[7:0];
      end
      if (s_axi_wvalid && s_axi_wready) begin
        w_pending_q <= 1'b1;
        wdata_q     <= s_axi_wdata;
        wstrb_q     <= s_axi_wstrb;
      end

      // Capture core output stream into readable storage.
      if (core_o_vld) begin
        outmem[core_o_addr] <= core_o_data;
        out_seen[core_o_addr] <= 1'b1;
        out_count_q <= out_count_q + 1'b1;
        last_o_addr_q <= core_o_addr;
        last_o_data_q <= core_o_data;
      end
      if (core_done) done_sticky_q <= 1'b1;

      // Execute the write once both channels are present.
      if (aw_pending_q && w_pending_q && !s_axi_bvalid) begin
        aw_pending_q <= 1'b0;
        w_pending_q  <= 1'b0;
        s_axi_bvalid <= 1'b1;
        s_axi_bresp  <= RESP_OKAY;
        case (awaddr_q)
          8'h00: begin
            if (wstrb_q[0] && wdata_q[0] && core_busy) begin
              s_axi_bresp <= RESP_SLVERR;
            end else begin
              if (wstrb_q[0] && wdata_q[0]) begin
                start_q     <= 1'b1;
                out_count_q <= 9'd0;
                out_seen    <= '0;
              end
              if (wstrb_q[0] && wdata_q[1]) begin
                soft_reset_q <= 1'b1;
                out_count_q  <= 9'd0;
                out_seen     <= '0;
                done_sticky_q <= 1'b0;
              end
              if (wstrb_q[0] && wdata_q[2]) done_sticky_q <= 1'b0;
            end
          end
          8'h08: begin
            if (core_busy) s_axi_bresp <= RESP_SLVERR;
            else load_addr_q <= merge_wstrb(load_addr_q, wdata_q, wstrb_q);
          end
          8'h0c: begin
            if (core_busy) s_axi_bresp <= RESP_SLVERR;
            else begin
              load_data_q <= merge_wstrb(load_data_q, wdata_q, wstrb_q);
              load_q      <= 1'b1;
              load_count_q <= load_count_q + 32'd1;
            end
          end
          8'h18: out_idx_q <= merge_wstrb(out_idx_q, wdata_q, wstrb_q);
          default: s_axi_bresp <= RESP_SLVERR;
        endcase
      end

      // Read channel: one outstanding read; hold data until rready.
      if (s_axi_arvalid && s_axi_arready) begin
        s_axi_rdata  <= rd_mux;
        s_axi_rresp  <= rresp_mux;
        s_axi_rvalid <= 1'b1;
      end
    end
  end
endmodule
