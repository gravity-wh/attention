// Issue #10: boundary output flow-control wrapper for the existing non-stallable cores.
// The core produces at most 256 results per task. This wrapper buffers a complete task,
// exposes valid/ready downstream, and drops the in-flight task on flush until core_done.
module attn_out_ctrl #(
  parameter int DEPTH = 256
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        user_start,
  output logic        core_start,
  input  logic        core_busy,
  input  logic        core_done,
  input  logic        core_o_vld,
  input  logic [7:0]  core_o_addr,
  input  logic [15:0] core_o_data,
  input  logic        flush,
  output logic        busy,
  output logic        done,
  output logic        out_vld,
  input  logic        out_ready,
  output logic [7:0]  out_addr,
  output logic [15:0] out_data
);
  localparam int AW = $clog2(DEPTH);
  logic [23:0] mem [0:DEPTH-1];
  logic [AW-1:0] wr_ptr, rd_ptr;
  logic [AW:0]   count;
  logic          kill_active;
  logic          done_r;

  wire push = core_o_vld && !flush && !kill_active;
  wire pop  = out_vld && out_ready;

  assign out_vld  = (count != 0) && !flush;
  assign out_addr = mem[rd_ptr][23:16];
  assign out_data = mem[rd_ptr][15:0];
  assign busy     = core_busy || (count != 0) || kill_active || flush;
  assign core_start = user_start && !busy;
  assign done = done_r;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wr_ptr <= '0;
      rd_ptr <= '0;
      count <= '0;
      kill_active <= 1'b0;
      done_r <= 1'b0;
    end else begin
      done_r <= 1'b0;
      if (flush) begin
        wr_ptr <= '0;
        rd_ptr <= '0;
        count <= '0;
        kill_active <= core_busy && !core_done;
        done_r <= 1'b0;
      end else begin
        if (kill_active && core_done) kill_active <= 1'b0;
        case ({push, pop})
          2'b10: begin
            mem[wr_ptr] <= {core_o_addr, core_o_data};
            wr_ptr <= wr_ptr + 1'b1;
            count <= count + 1'b1;
          end
          2'b01: begin
            rd_ptr <= rd_ptr + 1'b1;
            count <= count - 1'b1;
          end
          2'b11: begin
            mem[wr_ptr] <= {core_o_addr, core_o_data};
            wr_ptr <= wr_ptr + 1'b1;
            rd_ptr <= rd_ptr + 1'b1;
            count <= count;
          end
          default: ;
        endcase
        if (pop && out_addr == 8'hff) done_r <= 1'b1;
      end
    end
  end
endmodule
