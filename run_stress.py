#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Entry point for the stress experiment."""

import sys
import argparse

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

exp = Experiment(dummy_mode, first_task=args.first_task)
exp.setup()
exp.run()
