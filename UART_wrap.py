from UART_mod import *
from litex.gen import *
from litex.soc.interconnect.csr import *
from litex.soc.interconnect.csr_eventmanager import *
from migen import *
from litex.build.amaranth2v_converter import Amaranth2VConverter

class UART_wrap(LiteXModule):
    def __init__(self,platform,uart_pads,phy=None,tx_fifo_depth=16,rx_fifo_depth=16,rx_fifo_rx_we=False,phy_cd='sys'):
        self.platform = platform
        
        self._rxtx = CSR(8, name="rxtx")
        self._txfull = CSRStatus(name="txfull")
        self._rxempty = CSRStatus(name="rxempty")
        
        self.ev = EventManager()
        self.ev.tx = EventSourceLevel()
        self.ev.rx = EventSourceLevel()
        self.ev.finalize()
        
        self._txempty = CSRStatus(name="txempty")
        self._rxfull = CSRStatus(name="rxfull")

        self._divisor = CSRStorage(16,reset=234)
        self._parity = CSRStorage(1)

        self.core_params = {
            "i_sync_clk": ClockSignal("sys"),
            "i_sync_rst": ResetSignal("sys"),
            "i_divisor_reg": self._divisor.storage,
            "i_parity_reg": self._parity.storage,

            "i_tx_fifo_w_data": self._rxtx.r,
            "i_tx_fifo_w_en":   self._rxtx.re,
            "o_tx_full": self._txfull.status,
            "o_tx_empty": self._txempty.status,

            "o_rx_fifo_r_data": self._rxtx.w,
            "i_rx_fifo_r_en":   self._rxtx.we,
            "o_rx_full": self._rxfull.status,
            "o_rx_empty": self._rxempty.status,

            "o_tx_pad": uart_pads.tx,
            "i_rx_pad": uart_pads.rx,
        }

        #tx buff is not full
        self.comb += self.ev.tx.trigger.eq(~self._txfull.status)
        #rx buff is not empty
        self.comb += self.ev.rx.trigger.eq(~self._rxempty.status)

        from UART_mod import UART_mod
        self.uart_core = UART_mod(tx_fifo_depth, rx_fifo_depth)

    def do_finalize(self):
        self.converter = Amaranth2VConverter(
            self.platform,
            name="uart_amar",
            module=self.uart_core,
            core_params=self.core_params,
            clock_domains=["sync"],
            output_dir=None
        )
