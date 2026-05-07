#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Entry point for the stress experiment."""

import sys
import traceback
import argparse
from datetime import datetime
from pathlib import Path


# ── Tee stdout/stderr to a log file ────────────────────────────────────────
class _Tee:
    def __init__(self, stream, file):
        self._stream = stream
        self._file   = file
    def write(self, data):
        self._stream.write(data)
        self._file.write(data)
    def flush(self):
        self._stream.flush()
        self._file.flush()
    def __getattr__(self, name):
        return getattr(self._stream, name)

_log_path = Path(f'experiment_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
_log_file = open(_log_path, 'w', buffering=1, encoding='utf-8')
sys.stdout = _Tee(sys.stdout, _log_file)
sys.stderr = _Tee(sys.stderr, _log_file)

print(f"[LOG] Writing to {_log_path.resolve()}")

# ── Argument parsing ────────────────────────────────────────────────────────
parser = argparse.ArgumentParser(description='Stress Experiment')
parser.add_argument('--dummy',      action='store_true', help='Run without eye tracker / LSL')
parser.add_argument('--short',      action='store_true', help='3-minute blocks instead of 10')
parser.add_argument('--first-task', choices=['gonogo', 'scanning'])
args, _ = parser.parse_known_args()

dummy_mode = args.dummy or '--dummy' in sys.argv

if dummy_mode:
    from stress_experiment.config import apply_dummy_timings
    apply_dummy_timings()
elif args.short:
    from stress_experiment.config import apply_short_timings
    apply_short_timings()

from stress_experiment.experiment import Experiment

# ── Run ─────────────────────────────────────────────────────────────────────
try:
    exp = Experiment(dummy_mode, first_task=args.first_task)
    exp.setup()
    exp.run()
except SystemExit:
    pass  # normal exit via core.quit()
except Exception:
    print("\n[CRASH] Unhandled exception:")
    traceback.print_exc()
    input("\n[CRASH] Press Enter to close...")  # keep the window open
finally:
    _log_file.close()
