# GOLD-AID tasks

Tasks in PsychoPy with a setup GUI; for now one, the CPT (cued Go/NoGo).

```
python run_gold_aid.py                          # the GUI
python run_gold_aid.py --run CONFIG [--dummy]   # run a configured task (--dummy: no LSL, markers printed)
```

On Windows with PsychoPy's Python. On the Linux lab machine there is a venv of its own,
`/venv-psychopy` (Python 3.10, PsychoPy 2024.2.4 without its GUI dependencies such as wxPython):
`/venv-psychopy/bin/python run_gold_aid.py`. The window measures the screen's frame rate on
opening (the steps' frame rounding depends on it).

## The GUI

1. **Aufgabe** — which task, and the participant ID.
2. **Parameter** — the task's parameters (hover a label for its help).
3. **Stimulusbilder** — an image per stimulus slot (e.g. fixation, cue, target; empty = a plain
   shape), or a folder of pictures (the CPT's animals and plants; `*` = required).
4. **Bildschirm** — the screen to run on (PsychoPy's numbering) and full screen.
5. **Marker (LSL / TTL) …** — a window of its own: the LSL stream (name, type, optionally a second
   stream with the numeric codes), the TTL output for BIOPAC, and per event its LSL message, code
   and TTL value.

*Speichern / Laden* keep a configuration as JSON. *Starten* saves it as `gold_aid_last.json`
(the GUI opens with it next time) and runs the task in its own process. Results go to
`data/`: one CSV row per trial, every marker sent (`*_events.csv`) and the configuration used.

## TTL for BIOPAC

Every marker can also go out as a TTL pulse (8 bits, 1–255) to the BIOPAC MP150/MP160's digital
inputs, so the physiology recording carries the onsets itself. Each event has its own TTL value
(defaults 1, 2, … in the order of the event list; 0 = no pulse for that event). The pulse is set
on the flip that shows the onset, before the LSL sample, and back to 0 after *Pulsbreite*
(default 10 ms; AcqKnowledge must sample faster than that).

| Ausgang | what | settings |
|---|---|---|
| `parallel` | the PC's parallel port (`psychopy.parallel`), into the BIOPAC through the STP100D | address, e.g. `0x378` or a PCIe card's (Device Manager → resources) |
| `serial` | a USB TTL module that outputs one byte per value (e.g. a TriggerBox, an Arduino) | COM port, baud; *nach dem Puls 0 senden* for modules that hold the value |
| `off` | no TTL | |

*Testpuls (255)* sends one pulse with every line high, to see it in AcqKnowledge before a session.
`--dummy` (and *Testlauf ohne LSL*) never touches the TTL hardware. The event log (`*_events.csv`)
has the TTL value of every marker. The parallel port on Windows needs the inpout32/64 driver that
PsychoPy uses; the serial output needs pyserial (in PsychoPy's standalone).

**Not verified on hardware**: tested against fakes of the port and the module only. Check the
pulses in AcqKnowledge (values, width, one channel per bit) before the first session.

## Timing

Each step lasts the nearest whole number of frames: it ends on the flip that falls within half a
frame of its time, and a trial's steps run on one clock from its first flip (no drift within the
trial). Markers and TTL pulses are sent on the flip that shows the onset. At 60 Hz a 100 ms step
is 6 frames, at 144 Hz 14 or 15.

## CPT: cued Go/NoGo (Münger et al. 2022)

As set out in `CPT_Aufgabe.docx` (Gold-Aid documents). Each trial is a pair of pictures, S1 (cue)
and S2 (target), animals and plants:

| Condition | S1 | S2 | Right response | Trials |
|---|---|---|---|:-:|
| go | animal | animal | press the key | 100 |
| nogo | animal | plant | don't press | 100 |
| ignore | plant | plant | don't press | 100 |

A trial (3800 ms, "adapted for people with SIE"): blank 300 → S1 500 → blank (ISI) 1000 → S2 500 →
blank 1500. The response window is 200–1500 ms after S2's onset; a press before 200 ms is
*premature*. No feedback. All times, the window, the key and the trial count are parameters.

- **Order:** pseudorandom, no condition more than *Höchstens gleiche Bedingung hintereinander*
  times in a row (default 3; the document doesn't say which constraint, so this one is an
  assumption).
- **Pictures:** two folders, animals and plants. Every picture of a kind comes up equally often,
  as far as the numbers allow: 20 + 20 pictures and 300 trials → each picture exactly 15 times
  (300 animal and 300 plant presentations). A go or ignore pair shows two different pictures,
  unless *Paare aus demselben Bild* is on (the document doesn't say; check against the original
  task). The default pictures (`stimuli/cpt/`) are placeholders, see `stimuli/README.md`.
- **Practice:** optional, *Übungsdurchgänge* (default 0), the conditions mixed, not scored.
- **Duration:** 300 × 3.8 s = 19 min without the instructions. The document says "ca. 17 Minuten",
  which doesn't fit its own timings. Open question for the study team.

Outcomes per trial (first press after S2 within the window): go `hit` / `miss`, nogo `commission`
/ `correct_rejection`, ignore `ignore_press` / `ignore_correct`, any condition `premature`. The
results CSV has per trial the condition, the cue and target pictures, `rt` (s from S2's onset),
the outcome, all presses and how many came before S2.

Default events (all editable in the LSL window; placeholders `{trial}`, `{condition}`,
`{picture}`, `{rt}`):

| Event | LSL message | Code |
|---|---|:-:|
| task start / end / aborted | `event,task_start,cpt` … | 800 / 801 / 802 |
| practice start / end | `event,practice_start,cpt` … | 803 / 804 |
| trial start (blank) | `event,trial_start,{trial},{condition}` | 810 |
| S1 animal / plant | `event,cue_on,{trial},{condition},{picture}` | 820 / 821 |
| ISI | `event,isi_on,{trial}` | 830 |
| S2 go / nogo / ignore | `event,target_on,{trial},go,{picture}` … | 840 / 841 / 842 |
| blank after S2 | `event,post_on,{trial}` | 850 |
| press after S2 / before S2 | `event,press,{trial},{condition},{rt}` / `event,press_outside,…` | 860 / 861 |
| outcome hit / miss / commission / correct rejection | `event,outcome,{trial},hit,{rt}` … | 870 / 871 / 872 / 873 |
| outcome ignore press / ignore correct / premature | | 874 / 875 / 876 |

Onsets go out on the flip that shows them, a press on the frame it is seen (up to one frame
late), the outcome at the end of the trial. Escape aborts.

The antisaccade, gap/overlap and Sternberg tasks that were here before were removed on
2026-11-24 (git history: commit 44215df and earlier).

## A new task

A module in `gold_aid/tasks/` with `SPEC` (a `TaskSpec`: parameters, image slots, events) and
`run(win, params, images, events, rng)`, and a line in `gold_aid/tasks/__init__.py`'s `TASKS`.
The GUI builds itself from the `SPEC`.

## Tests

`python -m pytest tests/test_gold_aid.py` — without PsychoPy: the CPT's trials and timeline,
the configuration and its checks, the markers, the TTL output against a fake parallel port and
serial module, runs against a fake PsychoPy (incl. the times between onsets), and the GUI built
hidden.

Not covered here: the Tobii eye tracker / Pro Lab (the stress experiment's `EventSender`) and
the orchestrator's session protocol — only an LSL marker stream of its own so far.
