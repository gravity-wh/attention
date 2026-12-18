// =====================================================================
//  attn_sync_fifo.sv —— Issue #9 的同步 FIFO（first-word fall-through）
//
//  单时钟、寄存器实现、无异步 FIFO / Gray 指针（设计只有 clk 一个时钟域）。
//  in_* 与 out_* 都遵守标准 valid/ready：
//    - in_valid 且 in_ready 的上升沿才写入 in_data；
//    - out_valid 且 out_ready 的上升沿才消费 out_data；
//    - 队列空时 out_valid=0；队满时 in_ready=0，上游必须保持 in_valid/in_data。
//  写法是移位寄存器（mem[0] 为队头），深度小（预计 2~4）时比环形指针
//  更简单、无指针回绕角落；代价是每个 pop 要把其余数据前移。
// =====================================================================
module attn_sync_fifo #(
  parameter int WIDTH = 16,
  parameter int DEPTH = 4
) (
  input  logic             clk,
  input  logic             rst_n,
  input  logic             in_valid,
  output logic             in_ready,
  input  logic [WIDTH-1:0] in_data,
  output logic             out_valid,
  input  logic             out_ready,
  output logic [WIDTH-1:0] out_data
);
  localparam int CW = $clog2(DEPTH + 1);
  logic [WIDTH-1:0] mem [0:DEPTH-1];
  logic [CW-1:0]    count;

  wire do_push = in_valid && in_ready;
  wire do_pop  = out_valid && out_ready;

  assign in_ready  = (count < DEPTH);
  assign out_valid = (count != 0);
  assign out_data  = mem[0];

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      count <= '0;
      for (int i = 0; i < DEPTH; i++) mem[i] <= '0;
    end else begin
      case ({do_push, do_pop})
        2'b10: begin
          mem[count] <= in_data;
          count      <= count + 1'b1;
        end
        2'b01: begin
          for (int i = 0; i < DEPTH-1; i++) mem[i] <= mem[i+1];
          mem[DEPTH-1] <= '0;
          count        <= count - 1'b1;
        end
        2'b11: begin
          // 仅在 0 < count < DEPTH 时同时 push/pop；新数据落在旧队尾位置。
          for (int i = 0; i < DEPTH-1; i++) mem[i] <= mem[i+1];
          mem[count-1] <= in_data;
          mem[DEPTH-1] <= '0;
          count        <= count;
        end
        default: begin
          count <= count;
        end
      endcase
    end
  end
endmodule
