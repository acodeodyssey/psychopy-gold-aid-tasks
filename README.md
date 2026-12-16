# PsychoPy GOLD-AID Tasks

**Installation unter Windows (deutsch, Schritt für Schritt): [ANLEITUNG_WINDOWS.md](ANLEITUNG_WINDOWS.md)**

Four tasks in PsychoPy with a setup GUI: CPT (cued Go/NoGo with animals and plants, Münger et al.
2022), Sternberg (working memory), gap/overlap and antisaccade:

```
python run_gold_aid.py                          # the GUI
python run_gold_aid.py --run CONFIG [--dummy]   # run a configured task
```

Everything else: [gold_aid/README.md](gold_aid/README.md).

This repo is a fork of the base repo [windows-psychopy-tasks](https://gitlab.ub.uni-bielefeld.de/mas/projects/gaia/tasks/windows-psychopy-tasks) (shared history).
The base is a template, not an upstream: GOLD-AID's tasks don't share code with it, so nothing
is merged from there.
