# Event Codes – Stress Experiment

All events are sent via three channels:
- **LSL** (`to_master`): comma-separated string, format `type,subtype,...`
- **Titta** (`tracker.send_message`): underscore-separated string
- **ProLab** (`ttl.send_custom_event`): numeric code (4th argument)

ProLab codes are structured by range so any single code uniquely identifies the event:

| Range | Domain |
|:-----:|--------|
| 10–13 | Go/No-Go block lifecycle |
| 20–23 | Scanning block lifecycle |
| 110–111 | Go/No-Go fixation onset – pre-stimulus (stress / nostress) |
| 120–123 | Go/No-Go stimulus onset (go/nogo × stress/nostress) |
| 130–131 | Go/No-Go response (correct / incorrect) |
| 140–141 | Go/No-Go ITI fixation onset – post-trial (stress / nostress) |
| 210–211 | Scanning fixation onset – pre-array (stress / nostress) |
| 220–223 | Scanning array onset (present/absent × stress/nostress) |
| 224 | Scanning array end |
| 230–232 | Scanning response (correct / incorrect / timeout) |
| 240–241 | Scanning ITI fixation onset – post-array (stress / nostress) |
| 300–305 | Arousal probe onset + ratings 1–5 |
| 400–401 | Relaxation phase start / end |
| 999 | Experiment aborted |

---

## Experiment Setup

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Participant ID | `participant_id,{pid}` | — | — | Sent at startup with the participant identifier |
| Eye tracker connected | `eye_tracker,{serial},{address}` | — | — | Serial number and network address of the tracker |
| Calibration done | `calibration_done,{dev_L:.2f},{dev_R:.2f}` | — | — | Calibration deviation for left and right eye (degrees) |
| Ready to start | `ready_to_go` | — | — | Setup complete, waiting for master start command |
| Block order | `experiment,block_order,["gonogo_stress",...]` | — | — | JSON array of all block names in randomised order |
| Task order | `experiment,task_order,["gonogo","scanning"]` | — | — | JSON array of task order |

---

## Go/No-Go Task

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Block start (stress) | `event,block_start,{block_name}` | `block_start_{block_name}` | **10** | Start of a Go/No-Go block under stress |
| Block start (nostress) | `event,block_start,{block_name}` | `block_start_{block_name}` | **11** | Start of a Go/No-Go block, no-stress |
| Fixation onset (stress) | `event,fixation_on,{block_name},trial_{n}` | `fixation_on_{block_name}_trial_{n}` | **110** | Fixation cross displayed; stress condition |
| Fixation onset (nostress) | `event,fixation_on,{block_name},trial_{n}` | `fixation_on_{block_name}_trial_{n}` | **111** | Fixation cross displayed; no-stress condition |
| Go stimulus (stress) | `event,stimulus,{block_name},{n},go` | `stimulus_go_{block_name}_trial_{n}` | **120** | Go stimulus shown; stress condition |
| NoGo stimulus (stress) | `event,stimulus,{block_name},{n},nogo` | `stimulus_nogo_{block_name}_trial_{n}` | **121** | NoGo stimulus shown; stress condition |
| Go stimulus (nostress) | `event,stimulus,{block_name},{n},go` | `stimulus_go_{block_name}_trial_{n}` | **122** | Go stimulus shown; no-stress condition |
| NoGo stimulus (nostress) | `event,stimulus,{block_name},{n},nogo` | `stimulus_nogo_{block_name}_trial_{n}` | **123** | NoGo stimulus shown; no-stress condition |
| Response correct | `event,response,{block_name},{n},correct` | `response_correct_{block_name}_trial_{n}` | **130** | Participant responded correctly |
| Response incorrect | `event,response,{block_name},{n},incorrect` | `response_incorrect_{block_name}_trial_{n}` | **131** | Participant responded incorrectly (commission or omission error) |
| ITI fixation (stress) | `event,iti_fixation_on,{block_name},trial_{n}` | `iti_fixation_on_{block_name}_trial_{n}` | **140** | Post-trial fixation cross onset; stress condition |
| ITI fixation (nostress) | `event,iti_fixation_on,{block_name},trial_{n}` | `iti_fixation_on_{block_name}_trial_{n}` | **141** | Post-trial fixation cross onset; no-stress condition |
| Block end | `event,block_end,{block_name}` | `block_end_{block_name}` | **12** | End of a Go/No-Go block (normal finish) |
| Block aborted | `event,block_aborted,{block_name}` | `block_aborted_{block_name}` | **13** | Block interrupted via Escape key |

**`block_name`** format: `gonogo_stress` or `gonogo_nostress`

### Stored trial data (Go/No-Go)

| Field | Type | Description |
|-------|------|-------------|
| `trial` | int | Trial index within the block (0-based) |
| `type` | str | `go` or `nogo` |
| `response` | str | `press` or `none` |
| `rt` | float | Reaction time in seconds from stimulus onset; `NaN` if no response |
| `correct` | bool | Whether the response was correct |
| `trial_onset` | float | Time (s) from block start when the trial began (fixation onset) |
| `fixation_dur` | float | Actual jittered fixation duration (s) |
| `stimulus_dur` | float | Actual jittered stimulus display duration (s) |
| `response_window` | float | Actual jittered extra response window after stimulus offset (s) |
| `iti_dur` | float | Actual jittered inter-trial interval duration (s) |
| `feedback_dur` | float | Feedback display duration (s); constant = `FEEDBACK_DURATION` |

---

## Visual Scanning Task

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Block start (stress) | `event,block_start,{block_name}` | `block_start_{block_name}` | **20** | Start of a scanning block under stress |
| Block start (nostress) | `event,block_start,{block_name}` | `block_start_{block_name}` | **21** | Start of a scanning block, no-stress |
| Search hint | `event,search_hint,{block_name},{hint}` | `search_hint_{block_name},{hint}` | — | Search strategy hint shown at block start (no-stress only); `hint` = full hint text or `none` |
| Fixation onset (stress) | `event,fixation_on,{block_name},array_{n}` | `fixation_on_{block_name}_array_{n}` | **210** | Pre-array fixation cross; stress condition |
| Fixation onset (nostress) | `event,fixation_on,{block_name},array_{n}` | `fixation_on_{block_name}_array_{n}` | **211** | Pre-array fixation cross; no-stress condition |
| Array onset – present (stress) | `event,array_start,{block_name},{n},True` | `array_start_{block_name}_array_{n}_target_True` | **220** | Shape array shown, target present; stress |
| Array onset – absent (stress) | `event,array_start,{block_name},{n},False` | `array_start_{block_name}_array_{n}_target_False` | **221** | Shape array shown, target absent; stress |
| Array onset – present (nostress) | `event,array_start,{block_name},{n},True` | `array_start_{block_name}_array_{n}_target_True` | **222** | Shape array shown, target present; no-stress |
| Array onset – absent (nostress) | `event,array_start,{block_name},{n},False` | `array_start_{block_name}_array_{n}_target_False` | **223** | Shape array shown, target absent; no-stress |
| Response correct | `event,response,{block_name},{n},correct` | `response_correct_{block_name}_array_{n}` | **230** | Participant responded correctly |
| Response incorrect | `event,response,{block_name},{n},incorrect` | `response_incorrect_{block_name}_array_{n}` | **231** | Participant responded incorrectly |
| Response timeout | `event,response,{block_name},{n},timeout` | `response_timeout_{block_name}_array_{n}` | **232** | Participant did not respond within the time limit |
| Array end | `event,array_end,{block_name},{n},{response},{correct}` | `array_end_{block_name}_array_{n}_resp_{response}_correct_{correct}` | **224** | Array taken off screen (fires before feedback flip, after response is recorded) |
| ITI fixation (stress) | `event,iti_fixation_on,{block_name},post_array_{n}` | `iti_fixation_on_{block_name}_post_array_{n}` | **240** | Post-array fixation cross onset; stress condition |
| ITI fixation (nostress) | `event,iti_fixation_on,{block_name},post_array_{n}` | `iti_fixation_on_{block_name}_post_array_{n}` | **241** | Post-array fixation cross onset; no-stress condition |
| Block end | `event,block_end,{block_name}` | `block_end_{block_name}` | **22** | End of a scanning block (normal finish) |
| Block aborted | `event,block_aborted,{block_name}` | `block_aborted_{block_name}` | **23** | Block interrupted via Escape key |

**`block_name`** format: `scanning_stress` or `scanning_nostress`

### Stored trial data (Visual Scanning)

| Field | Type | Description |
|-------|------|-------------|
| `array` | int | Array index within the block (0-based) |
| `target_present` | bool | Whether the target shape was present in the array |
| `response` | str | `y` (yes), `n` (no), or `none` (timed out) |
| `correct` | bool | Whether the response was correct |
| `rt` | float | Reaction time in seconds from array onset; equals `array_duration` if timed out |
| `timed_out` | bool | Whether the participant failed to respond within the time limit |
| `array_onset` | float | Time (s) from block start when the array appeared (after fixation) |
| `array_duration` | float | Actual maximum display duration for this array (s); jittered in no-stress |
| `fixation_dur` | float | Pre-array fixation duration (s); always 0.5 s |
| `feedback_dur` | float | Feedback display duration (s); constant = `FEEDBACK_DURATION` |

---

## Arousal Probe

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Probe onset | `event,stress_probe_on` | `stress_probe_on` | **300** | Rating scale displayed to participant |
| Probe response 1 | `event,stress_probe_response,1,{rt:.3f}` | `stress_probe_response_1_rt_{rt:.3f}` | **301** | Rating = 1 (very calm) |
| Probe response 2 | `event,stress_probe_response,2,{rt:.3f}` | `stress_probe_response_2_rt_{rt:.3f}` | **302** | Rating = 2 |
| Probe response 3 | `event,stress_probe_response,3,{rt:.3f}` | `stress_probe_response_3_rt_{rt:.3f}` | **303** | Rating = 3 |
| Probe response 4 | `event,stress_probe_response,4,{rt:.3f}` | `stress_probe_response_4_rt_{rt:.3f}` | **304** | Rating = 4 |
| Probe response 5 | `event,stress_probe_response,5,{rt:.3f}` | `stress_probe_response_5_rt_{rt:.3f}` | **305** | Rating = 5 (very tense) |

Probes appear every 2 minutes (120 s) within each block, or every 30 s in dummy mode.
The ProLab timestamp for probe response is the probe *onset* time (not the response time); RT is encoded in the label and LSL/Titta strings.

### Stored probe data

| Field | Type | Description |
|-------|------|-------------|
| `time` | float | Time (s) from block start when the probe was triggered |
| `response` | int | Rating given by participant (1–5) |
| `rt` | float | Reaction time in seconds from probe onset |

---

## Relaxation Phase

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Relaxation start | `event,relaxation_phase_start` | `relaxation_phase_start` | **400** | Forest image shown; occurs between block 1 and block 2 |
| Relaxation end | `event,relaxation_phase_end` | `relaxation_phase_end` | **401** | Relaxation phase complete |

---

## Experiment End

| Event | LSL | Titta | ProLab Code | Description |
|-------|-----|-------|:-----------:|-------------|
| Complete | `experiment_complete,{json_summary}` | — | — | Experiment finished normally; JSON contains per-block accuracy, mean RT, and timeout counts |
| Aborted | `experiment_aborted` | `experiment_aborted` | **999** | Experiment terminated early via Escape key |

---

## ProLab Numeric Code Summary

| Code | Meaning |
|:----:|---------|
| **10** | Go/No-Go block start – stress |
| **11** | Go/No-Go block start – nostress |
| **12** | Go/No-Go block end |
| **13** | Go/No-Go block aborted |
| **20** | Scanning block start – stress |
| **21** | Scanning block start – nostress |
| **22** | Scanning block end |
| **23** | Scanning block aborted |
| **110** | Go/No-Go fixation onset – stress |
| **111** | Go/No-Go fixation onset – nostress |
| **120** | Go stimulus – stress |
| **121** | NoGo stimulus – stress |
| **122** | Go stimulus – nostress |
| **123** | NoGo stimulus – nostress |
| **130** | Go/No-Go response correct |
| **131** | Go/No-Go response incorrect |
| **140** | Go/No-Go ITI fixation onset – stress |
| **141** | Go/No-Go ITI fixation onset – nostress |
| **210** | Scanning fixation onset (pre-array) – stress |
| **211** | Scanning fixation onset (pre-array) – nostress |
| **220** | Array onset, target present – stress |
| **221** | Array onset, target absent – stress |
| **222** | Array onset, target present – nostress |
| **223** | Array onset, target absent – nostress |
| **224** | Array end (fires before feedback, after response recorded) |
| **230** | Scanning response correct |
| **231** | Scanning response incorrect |
| **232** | Scanning response timeout |
| **240** | Scanning ITI fixation onset (post-array) – stress |
| **241** | Scanning ITI fixation onset (post-array) – nostress |
| **300** | Arousal probe onset |
| **301–305** | Arousal probe rating (1 = very calm … 5 = very tense) |
| **400** | Relaxation phase start |
| **401** | Relaxation phase end |
| **999** | Experiment aborted |
