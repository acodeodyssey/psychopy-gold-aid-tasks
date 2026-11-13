"""Markers for every onset: an LSL string stream (the event's message, its
placeholders filled), optionally a numeric stream with its code, and a TTL
pulse with its value (BIOPAC, ttl.py) — plus a log of everything sent, saved
with the results. send() is called on the flip that shows the onset."""

import time

from gold_aid.ttl import TtlOutput


class _Blank(dict):
    def __missing__(self, key):
        return ''


class EventSender:

    def __init__(self, lsl: dict, dummy: bool = False, ttl: dict | None = None):
        self.events = lsl['events']
        self.log = []                                   # (time, key, code, ttl, message)
        self._outlet = self._numeric = None
        self.ttl = TtlOutput(ttl if (ttl and not dummy) else {'backend': 'off'})
        if not dummy:
            import pylsl
            info = pylsl.StreamInfo(lsl['stream_name'], lsl['stream_type'], 1, pylsl.IRREGULAR_RATE,
                                    pylsl.cf_string, f"{lsl['stream_name']}_str")
            self._outlet = pylsl.StreamOutlet(info)
            if lsl.get('numeric_stream'):
                info = pylsl.StreamInfo(f"{lsl['stream_name']}_codes", lsl['stream_type'], 1,
                                        pylsl.IRREGULAR_RATE, pylsl.cf_int32, f"{lsl['stream_name']}_int")
                self._numeric = pylsl.StreamOutlet(info)

    def message(self, key: str, **fields) -> tuple:
        """(message, code) of an event, its placeholders filled ('' for one not given)."""
        ev = self.events[key]
        return ev['lsl'].format_map(_Blank({k: v for k, v in fields.items()})), ev['code']

    def send(self, key: str, **fields) -> None:
        msg, code = self.message(key, **fields)
        ttl = int(self.events[key].get('ttl', 0) or 0)
        self.ttl.pulse(ttl)                             # first: the most time-critical
        if self._outlet is not None:
            self._outlet.push_sample([msg])
        if self._numeric is not None:
            self._numeric.push_sample([int(code)])
        self.log.append((time.time(), key, code, ttl, msg))
        print(f'[EVENT] {code:>4} ttl {ttl:>3} {msg}', flush=True)

    def close(self):
        self.ttl.close()
