// =====================================================================
//  attn_reset_sync.sv —— Issue #5 的两级复位同步器
//
//  异步断言、同步释放：
//    - arst_n=0 时两个触发器异步清零，rst_n_sync 立即变 0；
//    - arst_n 释放后，rst_n_sync 在第二个 clk 上升沿才变 1；
//    - 需要放在每个时钟域的入口（本设计只有 clk 一个域）。
//  该模块只做复位同步，不是数据通路的 CDC。
// =====================================================================
module attn_reset_sync (
  input  logic clk,
  input  logic arst_n,
  output logic rst_n_sync
);
  logic [1:0] sync_ff;

  always_ff @(posedge clk or negedge arst_n) begin
    if (!arst_n) begin
      sync_ff <= 2'b00;
    end else begin
      sync_ff <= {sync_ff[0], 1'b1};
    end
  end

  assign rst_n_sync = sync_ff[1];
endmodule
