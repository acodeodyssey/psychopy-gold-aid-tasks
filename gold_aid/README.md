# GOLD-AID tasks

Eye-movement tasks in PsychoPy with a setup GUI. Branch `gold-aid`.

```
python run_gold_aid.py                          # the GUI
python run_gold_aid.py --run CONFIG [--dummy]   # run a configured task (--dummy: no LSL, markers printed)
```

## The GUI

1. **Aufgabe** — which task, and the participant ID.
2. **Parameter** — the task's parameters (hover a label for its help).
3. **Stimulusbilder** — an image per stimulus slot (fixation, cue, target); empty = a plain shape.
4. **Bildschirm** — the screen to run on (PsychoPy's numbering) and full screen.
5. **LSL-Codes …** — a window of its own: the LSL stream (name, type, optionally a second stream
   with the numeric codes) and, per event, its message and code.

*Speichern / Laden* keep a configuration as JSON. *Starten* saves it as `gold_aid_last.json`
(the GUI opens with it next time) and runs the task in its own process. Results go to
`data/`: one CSV row per trial, every marker sent (`*_events.csv`) and the configuration used.

## Anti-saccades

A trial: fixation (jittered) → gap (blank, 0 = none) → cue left or right at the eccentricity →
optional target at the answer position → pause (jittered). In an anti trial the answer is the
mirrored position, in a pro trial the cue's. Modes: only anti, only pro, or mixed (then the
fixation's colour says which). Practice trials first. The saccade is measured by the eye tracker
from the markers; for testing without one, a keyboard answer (← / →) can be switched on.
Escape aborts.

Default events (all editable in the LSL window; placeholders `{trial}`, `{condition}`, `{side}`,
`{rt}`):

| Event | LSL message | Code |
|---|---|:-:|
| task start / end / aborted | `event,task_start,antisaccade` … | 500 / 501 / 502 |
| practice start / end | `event,practice_start,antisaccade` … | 503 / 504 |
| fixation | `event,fixation_on,{trial},{condition}` | 510 |
| gap | `event,gap_on,{trial}` | 511 |
| cue pro left / right | `event,cue_on,{trial},pro,left` … | 520 / 521 |
| cue anti left / right | `event,cue_on,{trial},anti,left` … | 522 / 523 |
| target | `event,target_on,{trial},{side}` | 530 |
| response correct / incorrect / none (keyboard) | `event,response,{trial},correct,{rt}` … | 540 / 541 / 542 |
| pause | `event,iti_on,{trial}` | 550 |

## A new task

A module in `gold_aid/tasks/` with `SPEC` (a `TaskSpec`: parameters, image slots, events) and
`run(win, params, images, events, rng)`, and a line in `gold_aid/tasks/__init__.py`'s `TASKS`.
The GUI builds itself from the `SPEC`.

## Tests

`python -m pytest tests/test_gold_aid.py` — without PsychoPy: the trials, the configuration and
its checks, the markers, a run against a fake PsychoPy, and the GUI built hidden.

Not covered here: the Tobii eye tracker / Pro Lab (the stress experiment's `EventSender`) and
the orchestrator's session protocol — only an LSL marker stream of its own so far.
