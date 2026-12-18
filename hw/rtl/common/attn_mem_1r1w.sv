// =====================================================================
//  attn_mem_1r1w.sv —— Issue #2 的 1R1W 存储抽象
//
//  契约：
//    - 同步写：wr_en 在 posedge clk 写入 wr_data；
//    - 同步读：rd_en 在 posedge clk 锁存 rd_addr，下一拍 rd_data 可用；
//    - 同拍同地址读写：返回写前旧值（read-old），下一拍再读得到新值；
//    - 每个字有 valid 位，复位清零；未写过的地址 rd_valid=0；
//    - 存储阵列本身不复位，复位只清 valid/读输出。
//  该模块用于抽象和仿真；当前 top 仍直接使用 DFF 数组。
// =====================================================================
module attn_mem_1r1w #(
  parameter int DEPTH  = 256,
  parameter int WIDTH  = 10
) (
  input  logic                       clk,
  input  logic                       rst_n,
  input  logic                       wr_en,
  input  logic [$clog2(DEPTH)-1:0]   wr_addr,
  input  logic [WIDTH-1:0]           wr_data,
  input  logic                       rd_en,
  input  logic [$clog2(DEPTH)-1:0]   rd_addr,
  output logic [WIDTH-1:0]           rd_data,
  output logic                       rd_valid
);
  logic [WIDTH-1:0] mem    [0:DEPTH-1];
  logic [DEPTH-1:0] valid;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      valid   <= '0;
      rd_data <= '0;
      rd_valid <= 1'b0;
    end else begin
      rd_valid <= 1'b0;
      if (rd_en) begin
        rd_data  <= mem[rd_addr];
        rd_valid <= valid[rd_addr];
      end
      if (wr_en) begin
        mem[wr_addr]   <= wr_data;
        valid[wr_addr] <= 1'b1;
      end
    end
  end
endmodule
