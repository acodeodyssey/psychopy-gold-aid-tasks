#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""GOLD-AID tasks.

    python run_gold_aid.py                        the setup GUI
    python run_gold_aid.py --run CONFIG [--dummy] run a configured task (--dummy: no LSL)
"""

import argparse


def main():
    parser = argparse.ArgumentParser(description='GOLD-AID tasks')
    parser.add_argument('--run', metavar='CONFIG', help='run the task in this configuration (JSON)')
    parser.add_argument('--dummy', action='store_true', help='without LSL (markers only printed)')
    args = parser.parse_args()
    if args.run:
        from gold_aid.runner import run
        run(args.run, dummy=args.dummy)
    else:
        from gold_aid.gui import main as gui
        gui()


if __name__ == '__main__':
    main()
