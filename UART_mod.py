from amaranth import *
from amaranth.lib.fifo import SyncFIFO

class UART_tx(Elaboratable):
    def __init__(self):
        self.divisor_reg = Signal(16)
        self.parity_reg = Signal()


        self.tx_req = Signal()
        self.tx_data = Signal(8)
        self.tx_rdy = Signal() 
        self.tx = Signal()

    def elaborate(self,platform):
        m = Module()
        
        parity = Signal()
        tx_buff = Signal(8)
        tx_data_counter = Signal(4)
        tx_clk_counter = Signal(16)
        
        with m.If(tx_clk_counter+1 == self.divisor_reg):
            m.d.sync += tx_clk_counter.eq(0)
        with m.Else():
            m.d.sync += tx_clk_counter.eq(tx_clk_counter+1)
        
        with m.FSM(name='tx_FSM'):

            with m.State("WAIT"):
                m.d.sync += self.tx_rdy.eq(1)
                m.d.comb += self.tx.eq(1)
                with m.If(self.tx_req):
                    m.d.sync += [
                        self.tx_rdy.eq(0),
                        tx_clk_counter.eq(1),
                        parity.eq(self.tx_data.xor()),
                        tx_buff.eq(self.tx_data)
                    ]
                    m.d.comb += self.tx.eq(1)
                    m.next = "START"

            with m.State("START"):
                m.d.comb += self.tx.eq(0)
                with m.If(tx_clk_counter == 0):
                    m.next = "DATA"

            with m.State("DATA"):
                m.d.comb += self.tx.eq(tx_buff[0])
                with m.If(tx_clk_counter == 0):
                    m.d.sync += [
                        tx_buff.eq(tx_buff>>1),
                        tx_data_counter.eq(tx_data_counter+1)
                    ]
                    with m.If(tx_data_counter == 7):
                        with m.If(self.parity_reg == 1):
                            m.next=("PARITY")
                        with m.Else():
                            m.next=("STOP")

            with m.State("PARITY"):
                m.d.comb += self.tx.eq(parity)
                with m.If(tx_clk_counter == 0):
                    m.next="STOP"

            with m.State("STOP"):
                m.d.comb += self.tx.eq(1)
                with m.If(tx_clk_counter == 0):
                    m.d.sync += tx_data_counter.eq(0)
                    m.next="WAIT"
        
        return m


#misalignment with outer generator
class UART_rx(Elaboratable):
    def __init__(self):
        self.divisor_reg = Signal(16)
        self.parity_reg = Signal()

        self.rx_rdy = Signal()
        self.rx_buff = Signal(8)
        self.rx_error = Signal()
        self.rx = Signal()
    
    def elaborate(self,platform):
        m = Module()
        
        #RX
        #clk_counter assumes 16x oversampling, so needs only 12 bits
        rx_clk_counter = Signal(12)
        rx_data_counter = Signal(4)
        rx_oversample_counter = Signal(4)
        rx_sync = Signal(3)
        
        with m.If(rx_clk_counter+1 == self.divisor_reg>>4):
            m.d.sync += rx_clk_counter.eq(0)
        with m.Else():
            m.d.sync += rx_clk_counter.eq(rx_clk_counter+1)
            
        with m.FSM(name='rx_FSM'):
            with m.State("WAIT"):
                m.d.sync += self.rx_rdy.eq(0)
                with m.If(~self.rx):
                    m.d.sync += [
                        rx_sync.eq(self.rx),
                        rx_clk_counter.eq(0),
                        self.rx_error.eq(0)
                    ]
                    m.next="START"
            with m.State("START"):
                with m.If(rx_clk_counter == 0):
                    with m.If(rx_oversample_counter == 7):
                        m.d.sync += [
                            rx_sync[0].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 8):
                        m.d.sync += [
                            rx_sync[1].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 9):
                        m.d.sync += [
                            rx_sync[2].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 15):
                        with m.If(((rx_sync[0]&rx_sync[1])|(rx_sync[1]&rx_sync[2])|(rx_sync[0]&rx_sync[2])) == 0):
                            m.next=("DATA")
                            m.d.sync += rx_oversample_counter.eq(0)
                        with m.Else():
                            m.next=("WAIT")
                    with m.Else():
                        m.d.sync += rx_oversample_counter.eq(rx_oversample_counter+1)
            with m.State("DATA"):
                with m.If(rx_clk_counter == 0):
                    with m.If(rx_data_counter==8):
                        with m.If(self.parity_reg):
                            m.next=("PARITY")
                        with m.Else():
                            m.next=("STOP")
                    with m.Elif(rx_oversample_counter == 7):
                        m.d.sync += [
                            rx_sync[0].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 8):
                        m.d.sync += [
                            rx_sync[1].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 9):
                        m.d.sync += [
                            rx_sync[2].eq(self.rx),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Elif(rx_oversample_counter == 15):
                        m.d.sync += [
                            self.rx_buff.eq(Cat(self.rx_buff[1:8],(rx_sync[0]&rx_sync[1])|(rx_sync[1]&rx_sync[2])|(rx_sync[0]&rx_sync[2]))),
                            rx_data_counter.eq(rx_data_counter+1),
                            rx_oversample_counter.eq(rx_oversample_counter+1)
                        ]
                    with m.Else():
                        m.d.sync += rx_oversample_counter.eq(rx_oversample_counter+1)
            with m.State("PARITY"):
                with m.If(rx_clk_counter == 0):
                    with m.If(rx_oversample_counter == 7):
                        m.d.sync += [
                            rx_sync[0].eq(self.rx)
                        ]
                    with m.Elif(rx_oversample_counter == 8):
                        m.d.sync += [
                            rx_sync[1].eq(self.rx),
                        ]
                    with m.Elif(rx_oversample_counter == 9):
                        m.d.sync += [
                            rx_sync[2].eq(self.rx)
                        ]
                    with m.Elif(rx_oversample_counter == 15):
                        parity = (rx_sync[0]&rx_sync[1])|(rx_sync[1]&rx_sync[2])|(rx_sync[0]&rx_sync[2])
                        m.d.sync += [
                            self.rx_error.eq(self.rx_buff.xor() ^ parity),
                            self.rx_buff.eq(self.rx_buff),
                            rx_oversample_counter.eq(0)
                        ]
                        m.next=("STOP")
                    
                    m.d.sync += rx_oversample_counter.eq(rx_oversample_counter+1)
            with m.State("STOP"):
                with m.If(rx_clk_counter == 0):
                    with m.If(rx_oversample_counter == 7):
                        m.d.sync += [
                            rx_sync[0].eq(self.rx)
                        ]
                    with m.Elif(rx_oversample_counter == 8):
                        m.d.sync += [
                            rx_sync[1].eq(self.rx)
                        ]
                    with m.Elif(rx_oversample_counter == 9):
                        m.d.sync += [
                            rx_sync[2].eq(self.rx)
                        ]
                    with m.Elif(rx_oversample_counter == 15):
                        m.d.sync += [
                            self.rx_error.eq(~(((rx_sync[0]&rx_sync[1])|(rx_sync[1]&rx_sync[2])|(rx_sync[0]&rx_sync[2]))==1)|self.rx_error),
                            self.rx_rdy.eq(1),
                            rx_data_counter.eq(0),
                            rx_oversample_counter.eq(0)
                        ]
                        m.next=("WAIT")

                    m.d.sync += rx_oversample_counter.eq(rx_oversample_counter+1)
        return m

class UART_mod(Elaboratable):
    def __init__(self,tx_fifo_depth=16,rx_fifo_depth=16):

        self.divisor_reg = Signal(16,reset=234)
        self.parity_reg = Signal(reset=0)

        self.tx_fifo = SyncFIFO(width=8,depth=tx_fifo_depth)
        self.rx_fifo = SyncFIFO(width=8,depth=rx_fifo_depth)
        self.rx_error = Signal()

        self.rx = UART_rx()
        self.tx = UART_tx()

        self.tx_pad = self.tx.tx
        self.rx_pad = self.rx.rx

        self.tx_full = Signal()
        self.tx_empty = Signal()
        self.rx_full = Signal()
        self.rx_empty = Signal()

        self.tx_fifo_w_data = self.tx_fifo.w_data
        self.tx_fifo_w_en   = self.tx_fifo.w_en
        self.rx_fifo_r_data = self.rx_fifo.r_data
        self.rx_fifo_r_en   = self.rx_fifo.r_en

    def elaborate(self,platform):

        m=Module()

        m.submodules.rx = self.rx
        m.submodules.tx = self.tx
        m.submodules.tx_fifo = self.tx_fifo
        m.submodules.rx_fifo = self.rx_fifo

        m.d.sync += [
            self.tx.divisor_reg.eq(self.divisor_reg),
            self.tx.parity_reg.eq(self.parity_reg),
            self.rx.divisor_reg.eq(self.divisor_reg),
            self.rx.parity_reg.eq(self.parity_reg),
        ]

        #for flags
        m.d.comb += [
            self.tx_full.eq(~self.tx_fifo.w_rdy),
            self.tx_empty.eq(~self.tx_fifo.r_rdy),
            self.rx_full.eq(~self.rx_fifo.w_rdy),
            self.rx_empty.eq(~self.rx_fifo.r_rdy),
        ]

        #TX
        m.d.comb += [
            self.tx.tx_data.eq(self.tx_fifo.r_data),
            self.tx.tx_req.eq(self.tx_fifo.r_rdy & self.tx.tx_rdy),
            self.tx_fifo.r_en.eq(self.tx.tx_req)
        ]

        #RX
        with m.If(self.rx_fifo.w_rdy & self.rx.rx_rdy):
            m.d.comb += [
                self.rx_fifo.w_en.eq(1),
                self.rx_fifo.w_data.eq(self.rx.rx_buff)
            ]
            m.d.sync += self.rx_error.eq(self.rx.rx_error)
        with m.Else():
            m.d.comb += self.rx_fifo.w_en.eq(0)
        
        return m