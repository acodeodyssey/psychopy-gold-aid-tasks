"""TTL pulses for BIOPAC (MP150/MP160 digital inputs, 8 bits): an event's value
is set at its onset and back to 0 after pulse_ms, in a thread so the frame
isn't held up.

  parallel   the PC's parallel port (psychopy.parallel; on BIOPAC through the STP100D)
  serial     a USB/serial TTL module that takes one byte per value (e.g. a TriggerBox
             or an Arduino); reset_byte: write 0 after the pulse (modules that hold the value)
  off        nothing
"""

import threading
import time


def default_ttl() -> dict:
    return {'backend': 'off', 'address': '0x378', 'port': 'COM3', 'baudrate': 115200,
            'pulse_ms': 10, 'reset_byte': True}


class TtlOutput:

    def __init__(self, cfg: dict):
        self.cfg = dict(default_ttl(), **(cfg or {}))
        self.backend = self.cfg['backend']
        self._port = None
        self._lock = threading.Lock()
        if self.backend == 'parallel':
            from psychopy import parallel
            self._port = parallel.ParallelPort(address=int(str(self.cfg['address']), 0))
            self._port.setData(0)
        elif self.backend == 'serial':
            import serial
            self._port = serial.Serial(self.cfg['port'], int(self.cfg['baudrate']), timeout=0)
        elif self.backend != 'off':
            raise ValueError(f'TTL backend {self.backend!r}: parallel, serial or off')

    def _write(self, value: int):
        if self.backend == 'parallel':
            self._port.setData(value)
        elif self.backend == 'serial':
            self._port.write(bytes([value]))

    def pulse(self, value: int):
        """Set value now, 0 after pulse_ms. A value of 0 sends nothing."""
        if self.backend == 'off' or not value:
            return
        with self._lock:
            self._write(int(value) & 0xFF)
        if self.backend == 'parallel' or self.cfg.get('reset_byte'):
            threading.Timer(float(self.cfg['pulse_ms']) / 1000.0, self._reset).start()

    def _reset(self):
        with self._lock:
            self._write(0)

    def close(self):
        if self._port is not None and self.backend == 'serial':
            time.sleep(float(self.cfg['pulse_ms']) / 1000.0 + 0.01)
            self._port.close()
