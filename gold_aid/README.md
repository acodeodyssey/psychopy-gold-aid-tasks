# GOLD-AID tasks

Eye-movement tasks in PsychoPy with a setup GUI. Branch `gold-aid`.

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
   shape), or a folder of pictures (Sternberg; `*` = required).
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

## Saccades: gap / overlap (Kleberg)

As in "Neuropsych. Testungen" (13.11.2026), after Kleberg, Frick & Brocki (2020): 60 trials in
random order, 20 *gap still*, 20 *overlap still*, 20 *overlap with tone*, the target 10× left and
10× right in each, practice trials first (default 6, at least 5). A crab in the middle, the target
(a turtle) at the left or right edge of the screen (*Abstand Ziel vom Rand*).

| condition | 0 – 1100 | 1100 – 1200 | 1200 – 1400 | 1400 – 2400 | 2400 – 3400 |
|---|---|---|---|---|---|
| gap still | crab | crab | blank | turtle (crab gone) | blank |
| overlap still | crab | crab | crab | crab + turtle | blank |
| overlap with tone | crab | crab + **beep** | crab | crab + turtle | blank |

The durations are fixed as the document has them (instead of Kleberg's random 800–1700 ms) and are
parameters. The beep is a sine tone (default 1000 Hz, 100 ms — the document's row says
"1100 – 1200 ms" and "200 ms" side by side; 100 ms is what fits the window). Its loudness (65–75 dB
in Kleberg) is set on the playback device and checked with a sound level meter, *Ton-Lautstärke*
only scales it. PsychoPy's sound latency depends on its audio library (PTB is the most precise);
the `tone_on` marker is sent with the flip, check the offset to the actual sound once.

Events: task start / end / aborted 600 / 601 / 602, practice start / end 603 / 604, crab
(per condition) 610 / 611 / 612, gap 615, tone 616, target (per condition × side) 620 – 625,
blank 630. Placeholders `{trial}`, `{condition}`, `{side}`.

## Working memory: Sternberg (Wainstein et al. 2017)

As in "Neuropsych. Testungen": fixation 500 → stage 1 1500 → delay 500 → stage 2 1500 → delay
500 → stage 3 1500 → delay 1500 → probe until the answer → feedback 1500 (✓ / ✗). One stage shows
the picture to remember (its place 1/2/3), the other two a pattern; the probe is that picture
(yes trial) or another one (no trial), answered with J (ja) / N (nein) (parameters). 40 trials,
half yes half no, the places as even as possible, shuffled.

- **Pictures**: a folder for the test and one for practice (*Bilder (Test)* / *Bilder (Übung)*).
  Every picture is the picture to remember once at most and a no trial's probe is a picture used
  nowhere else, so the test folder needs 1.5 × trials + 2 pictures (62 for 40); the practice
  folder may not share a file name with it. Choosing suitable pictures (familiar objects, one
  style, no related ones such as cup / plate, a no probe unlike the picture) is the picture set's
  job — PNGs on a transparent background look as in the document, a white background stays a
  white square.
- **Patterns** are made when the task starts: a picture that isn't in the trial, cut into
  6 × 6 tiles, shuffled and turned. Of 8 random candidates, the two whose colour differs most from
  the trial's pictures are used (the document: no shared colours between pattern and picture).
- **The probe's onset** has its own marker per condition (pupil dilation after it).
- Results: one row per trial with the pictures, the patterns' sources, the answer, RT and outcome.

Events: task start / end / aborted 700 / 701 / 702, practice start / end 703 / 704, fixation 710,
picture 711, pattern 712, delay 720, probe yes / no 730 / 731, response correct / incorrect /
none 740 / 741 / 742, feedback ✓ / ✗ 750 / 751. Placeholders `{trial}`, `{condition}`,
`{position}`, `{stage}`, `{picture}`, `{probe}`, `{answer}`, `{rt}`.

## CPT (Go/NoGo)

Not implemented: the document has only its heading so far, no trials or timings.

## A new task

A module in `gold_aid/tasks/` with `SPEC` (a `TaskSpec`: parameters, image slots, events) and
`run(win, params, images, events, rng)`, and a line in `gold_aid/tasks/__init__.py`'s `TASKS`.
The GUI builds itself from the `SPEC`.

## Tests

`python -m pytest tests/test_gold_aid.py` — without PsychoPy: every task's trials and timeline,
the configuration and its checks, the markers, the TTL output against a fake parallel port and
serial module, runs against a fake PsychoPy (incl. the times between onsets), and the GUI built
hidden.

Not covered here: the Tobii eye tracker / Pro Lab (the stress experiment's `EventSender`) and
the orchestrator's session protocol — only an LSL marker stream of its own so far.
