module fifo_sync #(
    parameter int DATA_WIDTH = 32,
    parameter int DEPTH      = 16,
    localparam int ADDR_WIDTH = (DEPTH <= 1) ? 1 : $clog2(DEPTH)
) (
    input  logic                  clk,
    input  logic                  rst_n,

    // Write side (e.g., AXI4 Read Engine)
    input  logic                  wr_en,
    input  logic [DATA_WIDTH-1:0] wr_data,
    output logic                  full,

    // Read side (e.g., AXI4 Write Engine)
    input  logic                  rd_en,
    output logic [DATA_WIDTH-1:0] rd_data,
    output logic                  empty,

    // Occupancy status
    output logic [ADDR_WIDTH:0]   count
);

    typedef logic [ADDR_WIDTH-1:0] ptr_t;
    typedef logic [ADDR_WIDTH:0]   cnt_t;

    localparam cnt_t DEPTH_COUNT = cnt_t'(DEPTH);
    localparam ptr_t PTR_LAST    = ptr_t'(DEPTH - 1);
    localparam ptr_t PTR_STEP    = ptr_t'(1);
    localparam cnt_t CNT_STEP    = cnt_t'(1);

    logic [DATA_WIDTH-1:0] mem [0:DEPTH-1];
    ptr_t wr_ptr, wr_ptr_next;
    ptr_t rd_ptr, rd_ptr_next;
    cnt_t count_next;

    logic do_write;
    logic do_read;

    assign full  = (count == DEPTH_COUNT);
    assign empty = (count == '0);

    // Guard writes/reads so invalid masters cannot corrupt state.
    // Note: when full && rd_en, do_write is 0 and do_read is 1 (count drops by 1).
    assign do_write = wr_en && !full;
    assign do_read  = rd_en && !empty;

    always_comb begin
        wr_ptr_next = wr_ptr;
        rd_ptr_next = rd_ptr;
        count_next  = count;

        if (do_write) begin
            wr_ptr_next = (wr_ptr == PTR_LAST) ? '0 : (wr_ptr + PTR_STEP);
        end

        if (do_read) begin
            rd_ptr_next = (rd_ptr == PTR_LAST) ? '0 : (rd_ptr + PTR_STEP);
        end

        unique case ({do_write, do_read})
            2'b10:   count_next = count + CNT_STEP;
            2'b01:   count_next = count - CNT_STEP;
            default: count_next = count;
        endcase
    end

    // Registered read output (1-cycle latency after accepted rd_en)
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wr_ptr  <= '0;
            rd_ptr  <= '0;
            count   <= '0;
            rd_data <= '0;
        end else begin
            if (do_write) begin
                mem[wr_ptr] <= wr_data;
            end
            if (do_read) begin
                rd_data <= mem[rd_ptr];
            end
            wr_ptr <= wr_ptr_next;
            rd_ptr <= rd_ptr_next;
            count  <= count_next;
        end
    end

endmodule
