# Event Codes – Stress Experiment

All events are sent via three channels:
- **LSL** (`to_master`): comma-separated string, format `type,subtype,...`
- **Titta** (`tracker.send_message`): underscore-separated string
- **ProLab** (`ttl.send_custom_event`): numeric code (4th argument)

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
| Block start | `event,block_start,{block_name}` | `block_start_{block_name}` | **1** | Start of a Go/No-Go block |
| Fixation on | — | `fixation_on_{block_name}_trial_{n}` | — | Fixation cross displayed at trial onset |
| Stimulus | `event,stimulus,{block_name},{n},{type}` | `stimulus_{type}_{block_name}_trial_{n}` | `{n}` *(trial number)* | Stimulus shown; `type` = `go` or `nogo` |
| Block end | `event,block_end,{block_name}` | `block_end_{block_name}` | — | End of a Go/No-Go block (normal finish) |
| Block aborted | `event,block_aborted,{block_name}` | `block_aborted_{block_name}` | — | Block interrupted via Escape key |

**`block_name`** format: `gonogo_stress` or `gonogo_nostress`

### Stored trial data (Go/No-Go)

The following fields are recorded per trial in the results dictionary:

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
| Block start | `event,block_start,{block_name}` | `block_start_{block_name}` | **11** | Start of a scanning block |
| Search hint | `event,search_hint,{block_name},{hint}` | `search_hint_{block_name},{hint}` | — | Search strategy hint shown at block start (no-stress only); `hint` = full hint text or `none` |
| Array start | `event,array_start,{block_name},{n},{target_present}` | `array_start_{block_name}_array_{n}_target_{present}` | **11** | Shape array displayed; `present` = `True`/`False` |
| Array end | `event,array_end,{block_name},{n},{response},{correct}` | `array_end_{block_name}_array_{n}_resp_{response}_correct_{correct}` | — | Array trial finished; `response` = `y`/`n`/`none`, `correct` = `True`/`False` |
| Block end | `event,block_end,{block_name}` | `block_end_{block_name}` | — | End of a scanning block (normal finish) |
| Block aborted | `event,block_aborted,{block_name}` | `block_aborted_{block_name}` | — | Block interrupted via Escape key |

**`block_name`** format: `scanning_stress` or `scanning_nostress`

### Stored trial data (Visual Scanning)

The following fields are recorded per array in the results dictionary:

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
| Probe onset | `event,stress_probe_on` | `stress_probe_on` | — | Rating scale displayed to participant |
| Probe response | `event,stress_probe_response,{rating},{rt:.3f}` | `stress_probe_response_{rating}_rt_{rt:.3f}` | **101** | Participant's rating (1–5) and reaction time in seconds |

Probes appear every 2 minutes (120 s) within each block, or every 30 s in dummy mode.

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
| Relaxation start | `event,relaxation_phase_start` | `relaxation_phase_start` | **201** | Forest image shown; occurs between block 1 and block 2 |
| Relaxation end | `event,relaxation_phase_end` | `relaxation_phase_end` | **202** | Relaxation phase complete |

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
| 1 | Go/No-Go block start |
| `{n}` | Go/No-Go stimulus (trial number as code) |
| 11 | Scanning block start / array start |
| 101 | Arousal probe response |
| 201 | Relaxation phase start |
| 202 | Relaxation phase end |
| 999 | Experiment aborted |
