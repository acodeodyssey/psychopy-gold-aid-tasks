# -*- coding: utf-8 -*-
# This file is kept for backwards compatibility.
# The experiment is now split into the stress_experiment/ package.
# Run via:  python run_stress.py [--dummy] [--first-task gonogo|scanning]

import runpy
runpy.run_path('run_stress.py', run_name='__main__')
