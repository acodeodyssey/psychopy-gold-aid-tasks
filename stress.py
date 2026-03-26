# -*- coding: utf-8 -*-
"""
Stress Experiment: Go/No-Go + Visual Scanning Tasks
4 blocks (10 min each): 2 tasks × 2 conditions (stress/no-stress)
Randomized block order with LSL integration

Changes:
- Fixation cross always visible except during stimulus or feedback
- No-stress ITI: 600-900ms; feedback always 1s
- Visual scanning: 5x5 grid, geometric shapes (target present/absent), Yes/No keys
- No-stress scanning: 5-8s per array; stress: 3s per array
- Audio feedback: positive sound for correct, negative sound for incorrect
"""

from psychopy import visual, monitors, core, event, sound, prefs
#prefs.hardware['audioLib'] = ['sounddevice', 'pygame', 'pyo']

import numpy as np
import sys
import argparse
import json
import random
import string
import socket
import os
import tkinter as tk
from tkinter import ttk, messagebox


# --- Argument parsing ---
parser = argparse.ArgumentParser(description='Experiment')
parser.add_argument('--dummy', action='store_true', help='Run in dummy mode (no eyetracker/LSL)')
parser.add_argument('--first-task', choices=['gonogo', 'scanning'], help='Choose which task comes first')
args, unknown = parser.parse_known_args()

dummy_mode = args.dummy or '--dummy' in sys.argv

if not dummy_mode:
    from titta import Titta, helpers_tobii as helpers
    from titta.TalkToProLab import TalkToProLab
    import TittaLSLPy_v2 as TittaLSLPy
    import pylsl
else:
    class DummyHelpers:
        class MyDot2:
            def __init__(self, win):
                from psychopy.visual import Circle
                self.dot = Circle(win, radius=10, fillColor='white', lineColor='white')
            def draw(self):
                self.dot.draw()
    helpers = DummyHelpers()

#%% Monitor/geometry
MY_MONITOR    = 'testMonitor'
FULLSCREEN    = True
SCREEN_RES    = [1920, 1080]
SCREEN_WIDTH  = 54   # cm
VIEWING_DIST  = 60     # cm

mon = monitors.Monitor(MY_MONITOR)
mon.setWidth(SCREEN_WIDTH)
mon.setDistance(VIEWING_DIST)
mon.setSizePix(SCREEN_RES)

# Notizen
#
#
#
#






#%% Experiment parameters
if dummy_mode:
    BLOCK_DURATION       = 60    # seconds
    STRESS_PROBE_INTERVAL = 30
    RELAXATION_DURATION   = 10
else:
    BLOCK_DURATION        = 600   # 10 minutes
    STRESS_PROBE_INTERVAL = 120   # 2 minutes
    RELAXATION_DURATION   = 300   # 5 minutes

FEEDBACK_DURATION = 1.0  # 1 second feedback for all conditions

# Go/No-Go parameters
GONOGO_GO_PROPORTION = 0.7
GONOGO_CROSS_SIZE    = 100
GONOGO_CROSS_WIDTH   = 20
GONOGO_GO_COLOR      = 'white'

# --- Go/No-Go timing (mean, jitter_range) ---
# STRESS condition
GONOGO_STRESS_FIXATION  = (0.6, 0.1)   # 0.5-0.7s
GONOGO_STRESS_STIMULUS  = (0.3, 0.2)   # 0.3-0.5s
GONOGO_STRESS_RESPONSE  = (0.4, 0.1)   # extra response window after stimulus
GONOGO_STRESS_ITI       = (0.2, 0.1)   # 0.1-0.3s  (fixation shown during ITI)

# NO STRESS condition
GONOGO_NOSTRESS_FIXATION = (0.5, 0.1)  # 0.4-0.6s
GONOGO_NOSTRESS_STIMULUS = (1.5, 0.3)  # 1.2-1.8s
GONOGO_NOSTRESS_RESPONSE = (0.9, 0.3)  # extra response window after stimulus
GONOGO_NOSTRESS_ITI_MIN  = 0.6         # 600ms
GONOGO_NOSTRESS_ITI_MAX  = 0.9         # 900ms



####
#
#
# Schwierigkeitslevel 20
# 5 level pro sitzung
# Am Anfang Kalibrierungssitzung, verschiedene Schwierigkeiten durchgehen 
# um die Startschwierigkeiten auszuwaehlen
# shared decisision making, patient*in, pc*in, und therapeutin*in
# welche parameter werden angepasst .. 
# array groesse, komplexitaet der stimuli -- am anfang nur dreieck, dimension aehnlichkeit distraktoren shape orientation gespiegelt farben filled, 
#
# level 1-5 
# 
# level 5-10
# level 10-15
# level 15-20

# --- Visual Scanning parameters ---
SCANNING_GRID_SIZE  = (5, 5)           # 5x5 = 25 positions
SCANNING_FIGURE_SIZE = 80              # pixels, bounding box for shapes

# YES/NO response keys
SCANNING_YES_KEY = 'y'   # target present
SCANNING_NO_KEY  = 'n'   # target absent

# Target presence: 50% of arrays contain the target figure
SCANNING_TARGET_PROBABILITY = 0.5

# Timing per array
SCANNING_STRESS_DURATION    = 3.0               # seconds (fixed)
SCANNING_NOSTRESS_DURATION  = (6.5, 1.5)        # jittered 5-8s  (mean ± range)

# Shapes used as distractors and target
ALL_SHAPES      = ['circle', 'triangle', 'square', 'diamond', 'pentagon', 'hexagon']
SCANNING_TARGET_SHAPE     = 'triangle'   # the target shape participants look for
SCANNING_DISTRACTOR_SHAPES = [s for s in ALL_SHAPES if s != SCANNING_TARGET_SHAPE]


def show_startup_gui(default_pid, is_dummy):
    """Tkinter GUI for participant ID entry and optional LSL connection test."""
    result = {'pid': default_pid, 'start': False}

    root = tk.Tk()
    root.title("Experiment – Start")
    root.geometry("440x230")
    root.resizable(False, False)
    root.attributes('-topmost', True)

    frame = ttk.Frame(root, padding=20)
    frame.pack(fill='both', expand=True)

    ttk.Label(frame, text="Experiment", font=('Helvetica', 14, 'bold')).grid(
        row=0, column=0, columnspan=2, pady=(0, 15))

    ttk.Label(frame, text="Participant ID:").grid(row=1, column=0, sticky='e', padx=(0, 8))
    pid_var = tk.StringVar(value=default_pid)
    pid_entry = ttk.Entry(frame, textvariable=pid_var, width=28)
    pid_entry.grid(row=1, column=1, sticky='w')

    status_var = tk.StringVar(value="")
    status_label = ttk.Label(frame, textvariable=status_var, foreground='gray')
    status_label.grid(row=2, column=0, columnspan=2, pady=8)

    def test_lsl():
        status_var.set("Suche LSL Master...")
        status_label.config(foreground='gray')
        root.update()
        try:
            import pylsl
            streams = pylsl.resolve_byprop('type', 'Experiment_master', timeout=5.0)
            if streams:
                status_var.set(f"✓ LSL Master gefunden: {streams[0].name()}")
                status_label.config(foreground='green')
            else:
                status_var.set("✗ Kein LSL Master gefunden")
                status_label.config(foreground='red')
        except Exception as e:
            status_var.set(f"✗ Fehler: {e}")
            status_label.config(foreground='red')

    btn_frame = ttk.Frame(frame)
    btn_frame.grid(row=3, column=0, columnspan=2, pady=(0, 0))

    if not is_dummy:
        ttk.Button(btn_frame, text="LSL testen", command=test_lsl).pack(side='left', padx=5)

    def start():
        pid_val = pid_var.get().strip()
        if not pid_val:
            messagebox.showwarning("Fehlende ID", "Bitte geben Sie eine Participant ID ein.")
            return
        result['pid'] = pid_val
        result['start'] = True
        root.destroy()

    def cancel():
        result['start'] = False
        root.destroy()

    ttk.Button(btn_frame, text="Start", command=start).pack(side='left', padx=5)
    ttk.Button(btn_frame, text="Abbrechen", command=cancel).pack(side='left', padx=5)

    root.protocol("WM_DELETE_WINDOW", cancel)
    pid_entry.focus()
    pid_entry.select_range(0, 'end')
    root.mainloop()
    return result


#%% ET settings
et_name      = 'Tobii Pro Spark'
project_name = None

if not dummy_mode:
    settings = Titta.get_defaults(et_name)
    base_filename = 'stress_exp'
    exp_num = 1
    while True:
        try:
            filename = f"{base_filename}_{exp_num:02d}"
            exists = any(fname.startswith(filename) for fname in os.listdir('.'))
            if not exists:
                break
            exp_num += 1
        except Exception:
            filename = f"{base_filename}_{exp_num:02d}"
            break
    default_pid = filename
else:
    settings = None
    default_pid = 'dummy_participant'

_gui = show_startup_gui(default_pid, dummy_mode)
if not _gui['start']:
    print("Experiment abgebrochen.")
    raise SystemExit(0)

pid = _gui['pid']
if not dummy_mode:
    settings.FILENAME = pid


#%% Audio feedback sounds
#def create_feedback_sounds():
  #  """Create simple beep sounds for positive and negative feedback."""
    #try:
    #    pos_sound = sound.Sound(value=880, secs=0.15, stereo=True)  # high-pitched ding
    #    neg_sound = sound.Sound(value=220, secs=0.3,  stereo=True)  # low buzz
    #    return pos_sound, neg_sound
    #except Exception as e:
    #    print(f"[AUDIO] Could not create sounds: {e}")
    #    class SilentSound:
    #        def play(self): pass
    #        def stop(self): pass
    #    return SilentSound(), SilentSound()


#%% Helper functions
def jitter(mean, range_val):
    return mean + random.uniform(-range_val, range_val)

def jitter_range(lo, hi):
    return random.uniform(lo, hi)


def warm_up_bidirectional_comms(outlet, inlet):
    remote_conn_est = False
    while not outlet.have_consumers():
        outlet.push_sample(['warm up'])
        sample, _ = inlet.pull_sample(timeout=0.1)
        if sample and sample[0] == 'connection established':
            remote_conn_est = True
    outlet.push_sample(['connection established'])
    if not remote_conn_est:
        sample, _ = inlet.pull_sample()

def wait_for_message(prefix, inlet, exit_key=None, is_json=False):
    while True:
        msg, _ = inlet.pull_sample(timeout=0.0)
        if msg and msg[0].startswith(prefix):
            the_msg = msg[0][len(prefix):]
            if not the_msg:
                return ''
            elif is_json:
                return json.loads(the_msg[1:])
            else:
                return the_msg[1:].split(',')
        if exit_key and exit_key in event.getKeys([exit_key]):
            return None
        core.wait(0.01)

def draw_circle_stim(win, color, size):
    return visual.Circle(win, radius=size/2, fillColor=color, lineColor=color, units='pix')

def draw_hollow_circle(win, color, size, width):
    return visual.Circle(win, radius=size/2, fillColor=None, lineColor=color, lineWidth=width, units='pix')


#%% Geometric shape drawing helpers
def make_shape(win, shape_name, pos=(0, 0), size=80, color='white'):
    """Create a PsychoPy shape stimulus for the given shape name."""
    if shape_name == 'circle':
        return visual.Circle(win, radius=size/2, fillColor=color, lineColor=color,
                             pos=pos, units='pix')
    elif shape_name == 'square':
        return visual.Rect(win, width=size, height=size, fillColor=color, lineColor=color,
                           pos=pos, units='pix')
    elif shape_name == 'triangle':
        h = size * np.sqrt(3) / 2
        verts = [(0, h*2/3), (-size/2, -h/3), (size/2, -h/3)]
        return visual.ShapeStim(win, vertices=verts, fillColor=color, lineColor=color,
                                pos=pos, units='pix')
    elif shape_name == 'diamond':
        verts = [(0, size/2), (size/2, 0), (0, -size/2), (-size/2, 0)]
        return visual.ShapeStim(win, vertices=verts, fillColor=color, lineColor=color,
                                pos=pos, units='pix')
    elif shape_name == 'pentagon':
        angles = [np.pi/2 + 2*np.pi*k/5 for k in range(5)]
        verts = [(size/2*np.cos(a), size/2*np.sin(a)) for a in angles]
        return visual.ShapeStim(win, vertices=verts, fillColor=color, lineColor=color,
                                pos=pos, units='pix')
    elif shape_name == 'hexagon':
        angles = [np.pi/6 + np.pi*k/3 for k in range(6)]
        verts = [(size/2*np.cos(a), size/2*np.sin(a)) for a in angles]
        return visual.ShapeStim(win, vertices=verts, fillColor=color, lineColor=color,
                                pos=pos, units='pix')
    else:
        return visual.Circle(win, radius=size/2, fillColor=color, lineColor=color,
                             pos=pos, units='pix')


def generate_shape_array(win, grid_size, target_shape, distractor_shapes,
                         target_present, figure_size, spacing):
    """
    Generate a 5x5 grid of shape stimuli.
    Each shape may have a white dot to its left or right.
    The target shape always has a dot; ~50% of distractors also get a dot
    so the dot is not a reliable cue for the target.
    Returns (shape_stim_list, dot_stim_list, target_idx).
    """
    n_rows, n_cols = grid_size
    total = n_rows * n_cols

    # Build list of shape names
    shapes = [random.choice(distractor_shapes) for _ in range(total)]
    if target_present:
        target_idx = random.randint(0, total - 1)
        shapes[target_idx] = target_shape
    else:
        target_idx = None

    # Compute positions
    grid_w  = (n_cols - 1) * spacing
    grid_h  = (n_rows - 1) * spacing
    start_x = -grid_w / 2
    start_y =  grid_h / 2

    DOT_RADIUS = 6
    DOT_OFFSET = figure_size * 0.75  # horizontal distance from shape centre to dot

    stim_list = []
    dot_list  = []

    for k, shape_name in enumerate(shapes):
        row = k // n_cols
        col = k %  n_cols
        x   = start_x + col * spacing
        y   = start_y - row * spacing

        stim = make_shape(win, shape_name, pos=(x, y), size=figure_size, color='white')
        stim_list.append(stim)

        # Target always gets a dot; distractors get one ~50% of the time
        is_target_item = (k == target_idx)
        has_dot = is_target_item or (random.random() < 0.5)

        if has_dot:
            side  = random.choice([-1, 1])   # left or right
            dot_x = x + side * DOT_OFFSET
            dot   = visual.Circle(win, radius=DOT_RADIUS,
                                  fillColor='white', lineColor='white',
                                  pos=(dot_x, y), units='pix')
        else:
            dot = None

        dot_list.append(dot)

    return stim_list, dot_list, target_idx


def show_stress_probe(win, text_stim, tracker, to_master, ttl, rec):
    probe_text = """Wie gestresst fühlen Sie sich gerade?

1 = Gar nicht gestresst
2 = Leicht gestresst
3 = Mäßig gestresst
4 = Sehr gestresst
5 = Extrem gestresst

Drücken Sie 1, 2, 3, 4 oder 5"""
    text_stim.text = probe_text
    text_stim.draw()
    win.flip()

    tracker.send_message('stress_probe_on')
    to_master.push_sample(['event,stress_probe_on'])
    timestamp = ttl.get_time_stamp()
    t_probe = int(timestamp['timestamp'])

    event.clearEvents()
    stress_response = None
    response_timer = core.Clock()

    while stress_response is None:
        keys = event.getKeys(keyList=['1','2','3','4','5'], timeStamped=response_timer)
        if keys:
            stress_response = int(keys[0][0])
            rt = keys[0][1]

    tracker.send_message(f'stress_probe_response_{stress_response}_rt_{rt:.3f}')
    to_master.push_sample([f'event,stress_probe_response,{stress_response},{rt:.3f}'])
    ttl.send_custom_event(rec['recording_id'], str(t_probe),
                          f'stress_probe_response_{stress_response}', "101")

    text_stim.text = f"Sie haben gewählt: {stress_response}\n\nWeiter..."
    text_stim.draw()
    win.flip()
    core.wait(1.0)

    return stress_response, rt


def show_break_screen(win, text_stim, block_num, total_blocks):
    text_stim.text = (f"Pause!\n\n{block_num} von {total_blocks} Blöcken abgeschlossen\n\n"
                      "Nehmen Sie sich einen Moment Zeit, Ihre Augen zu entspannen\n\nDrücken Sie die LEERTASTE, um fortzufahren")
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])


def show_relaxation_phase(win, forest_image, text_stim, tracker, to_master, ttl, rec, duration):
    text_stim.text = ("Entspannungspause\n\nBitte entspannen Sie sich und schauen Sie auf das Waldbild\n\n"
                      "Die Pause dauert 5 Minuten\n\nDrücken Sie die LEERTASTE, um zu beginnen")
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])

    tracker.send_message('relaxation_phase_start')
    to_master.push_sample(['event,relaxation_phase_start'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                          'relaxation_phase_start', "201")

    relaxation_timer = core.Clock()
    while relaxation_timer.getTime() < duration:
        forest_image.draw()
        time_left = duration - relaxation_timer.getTime()
        text_stim.text  = f"Entspannen... noch {int(time_left)}s"
        text_stim.pos   = (0, -SCREEN_RES[1]/2 + 50)
        text_stim.height = 30
        text_stim.color  = 'white'
        text_stim.draw()
        win.flip()
        if 'escape' in event.getKeys(['escape']):
            break

    tracker.send_message('relaxation_phase_end')
    to_master.push_sample(['event,relaxation_phase_end'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                          'relaxation_phase_end', "202")

    text_stim.text   = "Entspannung abgeschlossen\n\nVorbereitung auf nächste Aufgabe...\n\nDrücken Sie die LEERTASTE, um fortzufahren"
    text_stim.pos    = (0, 0)
    text_stim.height = 40
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])


#%% ============================================================
#   GO / NO-GO BLOCK
#   Fixation always visible except during stimulus or feedback
#%% ============================================================
def run_gonogo_block(win, stimuli, tracker, to_master, ttl, rec,
                     is_stress, block_duration, block_name, instructions_needed):
    """Run one block of go/no-go task."""

    #pos_sound, neg_sound = sounds

    def _abort():
        tracker.send_message(f'block_aborted_{block_name}')
        to_master.push_sample([f'event,block_aborted,{block_name}'])
        return None, None

    if is_stress:
        fixation_params  = GONOGO_STRESS_FIXATION
        stimulus_params  = GONOGO_STRESS_STIMULUS
        response_params  = GONOGO_STRESS_RESPONSE
        iti_lo, iti_hi   = GONOGO_STRESS_ITI[0] - GONOGO_STRESS_ITI[1], \
                           GONOGO_STRESS_ITI[0] + GONOGO_STRESS_ITI[1]
        condition_text   = "Reagieren Sie genau"
    else:
        fixation_params  = GONOGO_NOSTRESS_FIXATION
        stimulus_params  = GONOGO_NOSTRESS_STIMULUS
        response_params  = GONOGO_NOSTRESS_RESPONSE
        iti_lo, iti_hi   = GONOGO_NOSTRESS_ITI_MIN, GONOGO_NOSTRESS_ITI_MAX
        condition_text   = "Reagieren Sie genau"

    if instructions_needed:
        instructions = (
            f"Go/No-Go Aufgabe – {condition_text}\n\n"
            "Drücken Sie die LEERTASTE, wenn Sie einen vollen Kreis sehen (GO)\n"
            "Drücken Sie NICHT, wenn Sie einen hohlen Kreis sehen (NO-GO)\n\n"
            "Reagieren Sie so genau wie möglich\n\n"
            "Drücken Sie die LEERTASTE, um zu beginnen"
        )
        stimuli['text'].text = instructions
        stimuli['text'].draw()
        win.flip()
        event.waitKeys(keyList=['space'])

    results       = {'trial': [], 'type': [], 'response': [], 'rt': [], 'correct': []}
    stress_probes = {'time': [], 'response': [], 'rt': []}

    block_timer    = core.Clock()
    last_probe_time = 0
    trial_num       = 0

    tracker.send_message(f'block_start_{block_name}')
    to_master.push_sample([f'event,block_start,{block_name}'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                          f'block_start_{block_name}', "1")

    while block_timer.getTime() < block_duration:
        # --- Quit check ---
        if event.getKeys(['escape']):
            return _abort()

        # --- Stress probe ---
        current_time = block_timer.getTime()
        if current_time - last_probe_time >= STRESS_PROBE_INTERVAL:
            stress_rating, stress_rt = show_stress_probe(win, stimuli['text'],
                                                         tracker, to_master, ttl, rec)
            stress_probes['time'].append(current_time)
            stress_probes['response'].append(stress_rating)
            stress_probes['rt'].append(stress_rt)
            last_probe_time = current_time

        # --- Check remaining time ---
        fixation_dur   = jitter(*fixation_params)
        stimulus_dur   = jitter(*stimulus_params)
        response_extra = jitter(*response_params)
        iti_dur        = jitter_range(iti_lo, iti_hi)

        max_trial_dur = fixation_dur + stimulus_dur + response_extra + FEEDBACK_DURATION + iti_dur
        if block_timer.getTime() + max_trial_dur > block_duration:
            break

        trial_type = 'go' if random.random() < GONOGO_GO_PROPORTION else 'nogo'

        # ---- FIXATION PHASE (fixation always shown) ----
        n_fix_frames = int(fixation_dur * 60)
        for frame in range(n_fix_frames):
            stimuli['fixation'].draw()
            win.flip()
            if frame == 0:
                tracker.send_message(f'fixation_on_{block_name}_trial_{trial_num}')

        # ---- STIMULUS PHASE ----
        stimulus_obj   = stimuli['go_circle'] if trial_type == 'go' else stimuli['nogo_circle']
        event.clearEvents()
        response       = None
        rt             = None
        stimulus_timer = core.Clock()

        # Display stimulus for stimulus_dur
        _esc = False
        for frame in range(int(stimulus_dur * 60)):
            stimulus_obj.draw()
            win.flip()
            if frame == 0:
                tracker.send_message(f'stimulus_{trial_type}_{block_name}_trial_{trial_num}')
                to_master.push_sample([f'event,stimulus,{block_name},{trial_num},{trial_type}'])
                timestamp = ttl.get_time_stamp()
                ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                                      f'stimulus_{trial_type}', f"{trial_num}")
            keys = event.getKeys(keyList=['space', 'escape'], timeStamped=stimulus_timer)
            for k, t in keys:
                if k == 'escape':
                    _esc = True
                elif response is None:
                    response = 'press'
                    rt = t
            if _esc:
                break
        if _esc:
            return _abort()

        # Extra response window (blank screen)
        for frame in range(int(response_extra * 60)):
            win.flip()
            keys = event.getKeys(keyList=['space', 'escape'], timeStamped=stimulus_timer)
            for k, t in keys:
                if k == 'escape':
                    return _abort()
                elif response is None:
                    response = 'press'
                    rt = t

        # ---- FEEDBACK PHASE (no fixation during feedback) ----
        correct = ((trial_type == 'go'   and response == 'press') or
                   (trial_type == 'nogo' and response is None))

        if correct:
            if not is_stress:
                stimuli['text'].text   = "✓ richtig"
                stimuli['text'].color  = 'green'
            else:
                stimuli['text'].text   = " "
                stimuli['text'].color  = ' '
            #pos_sound.play()
        else:
            stimuli['text'].text   = "✗ falsch"
            stimuli['text'].color  = 'red'
            #neg_sound.play()

        stimuli['text'].pos    = (0, 0)
        stimuli['text'].height = 80
        stimuli['text'].draw()
        win.flip()
        core.wait(FEEDBACK_DURATION)

        # Stop sound
        #pos_sound.stop()
        #neg_sound.stop()

        # Reset text
        stimuli['text'].color  = 'white'
        stimuli['text'].height = 40

        # Store results
        results['trial'].append(trial_num)
        results['type'].append(trial_type)
        results['response'].append(response if response else 'none')
        results['rt'].append(rt if rt else np.nan)
        results['correct'].append(correct)

        # ---- ITI PHASE (fixation shown again) ----
        n_iti_frames = int(iti_dur * 60)
        for frame in range(n_iti_frames):
            stimuli['fixation'].draw()
            win.flip()

        trial_num += 1

    tracker.send_message(f'block_end_{block_name}')
    to_master.push_sample([f'event,block_end,{block_name}'])

    return results, stress_probes


#%% ============================================================
#   VISUAL SCANNING BLOCK
#   5×5 geometric shapes, YES/NO keys, no mouse clicking
#%% ============================================================
def run_visual_scanning_block(win, stimuli,  tracker, to_master, ttl, rec,
                              is_stress, block_duration, block_name, instructions_needed):
    """Run one block of visual scanning task (geometric shapes, yes/no response)."""

    #pos_sound, neg_sound = sounds

    def _abort():
        tracker.send_message(f'block_aborted_{block_name}')
        to_master.push_sample([f'event,block_aborted,{block_name}'])
        return None, None

    if is_stress:
        array_dur_fn = lambda: SCANNING_STRESS_DURATION
        condition_text = "Arbeiten Sie schnell!"
    else:
        array_dur_fn = lambda: jitter(*SCANNING_NOSTRESS_DURATION)
        condition_text = "Nehmen Sie sich Zeit"

    scanning_spacing = int(SCREEN_RES[0] * 0.12)  # ~230px gap for 5x5 grid

    if instructions_needed:
        # --- Page 1: text instructions ---
        if is_stress:
            search_hint = ""
            chosen_hint = "none"
        else:
            _hints = [
                "Suchtipp: Suchen Sie zeilenweise von links nach rechts.",
                "Suchtipp: Suchen Sie zeilenweise von rechts nach links.",
                "Suchtipp: Suchen Sie spaltenweise von oben nach unten.",
                "Suchtipp: Suchen Sie spaltenweise von unten nach oben.",
                "Suchtipp: Beginnen Sie in der Mitte und arbeiten Sie sich nach außen vor.",
                "Suchtipp: Beginnen Sie an den Ecken und arbeiten Sie sich zur Mitte vor.",
            ]
            chosen_hint = random.choice(_hints)
            search_hint = chosen_hint + "\n\n"
        instructions = (
            f"Visuelle Such-Aufgabe – {condition_text}\n\n"
            f"Ein 5×5 Raster mit Formen wird erscheinen.\n"
            f"Entscheiden Sie, ob die ZIELFORM vorhanden ist.\n\n"
            f"Drücken Sie  [{SCANNING_YES_KEY.upper()}]  = JA, Zielform IST vorhanden\n"
            f"Drücken Sie  [{SCANNING_NO_KEY.upper()}]   = NEIN, Zielform ist NICHT vorhanden\n\n"
            f"{search_hint}"
            "Drücken Sie die LEERTASTE, um die Zielform zu sehen"
        )
        stimuli['text'].text = instructions
        stimuli['text'].draw()
        win.flip()
        tracker.send_message(f'search_hint_{block_name},{chosen_hint}')
        to_master.push_sample([f'event,search_hint,{block_name},{chosen_hint}'])
        event.waitKeys(keyList=['space'])

        # --- Page 2: show the target shape with dot as a demonstration ---
        # Label above
        label_top = visual.TextStim(win, text="Dies ist die ZIELFORM, nach der Sie suchen:",
                                    height=38, pos=(0, 220), units='pix', color='white',
                                    wrapWidth=SCREEN_RES[0] - 200)
        label_top.draw()

        # Draw the target shape centred on screen
        demo_shape = make_shape(win, SCANNING_TARGET_SHAPE, pos=(0, 60),
                                size=SCANNING_FIGURE_SIZE * 1.6, color='white')
        demo_shape.draw()

        # White dot to the right of the demo shape
        dot_offset = SCANNING_FIGURE_SIZE * 1.6 * 0.75
        demo_dot = visual.Circle(win, radius=9, fillColor='white', lineColor='white',
                                 pos=(dot_offset, 60), units='pix')
        demo_dot.draw()

        # Note that dots also appear next to other shapes
        label_dot = visual.TextStim(win,
                                    text="Hinweis: Ein weißer Punkt kann neben jeder Form erscheinen,\nnicht nur neben der Zielform.",
                                    height=30, pos=(0, -80), units='pix', color='lightgrey',
                                    wrapWidth=SCREEN_RES[0] - 300)
        label_dot.draw()

        label_bottom = visual.TextStim(win, text="Drücken Sie die LEERTASTE, um zu beginnen",
                                       height=34, pos=(0, -200), units='pix', color='white')
        label_bottom.draw()

        win.flip()
        event.waitKeys(keyList=['space'])

    results = {'array': [], 'target_present': [], 'response': [],
               'correct': [], 'rt': [], 'timed_out': []}
    stress_probes = {'time': [], 'response': [], 'rt': []}

    block_timer     = core.Clock()
    last_probe_time = 0
    array_num       = 0

    tracker.send_message(f'block_start_{block_name}')
    to_master.push_sample([f'event,block_start,{block_name}'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                          f'block_start_{block_name}', "11")

    while block_timer.getTime() < block_duration:
        # --- Quit check ---
        if event.getKeys(['escape']):
            return _abort()

        # --- Stress probe ---
        current_time = block_timer.getTime()
        if current_time - last_probe_time >= STRESS_PROBE_INTERVAL:
            stress_rating, stress_rt = show_stress_probe(win, stimuli['text'],
                                                         tracker, to_master, ttl, rec)
            stress_probes['time'].append(current_time)
            stress_probes['response'].append(stress_rating)
            stress_probes['rt'].append(stress_rt)
            last_probe_time = current_time

        array_duration = array_dur_fn()
        if block_timer.getTime() + array_duration + FEEDBACK_DURATION > block_duration:
            break

        # Decide target presence
        target_present = random.random() < SCANNING_TARGET_PROBABILITY

        # Generate shape array
        shape_stims, dot_stims, target_idx = generate_shape_array(
            win, SCANNING_GRID_SIZE, SCANNING_TARGET_SHAPE,
            SCANNING_DISTRACTOR_SHAPES, target_present,
            SCANNING_FIGURE_SIZE, scanning_spacing
        )

        # --- FIXATION before array ---
        for frame in range(int(0.5 * 60)):   # 500ms fixation
            stimuli['fixation'].draw()
            win.flip()

        # --- ARRAY DISPLAY ---
        tracker.send_message(
            f'array_start_{block_name}_array_{array_num}_target_{target_present}'
        )
        to_master.push_sample([
            f'event,array_start,{block_name},{array_num},{target_present}'
        ])
        timestamp = ttl.get_time_stamp()
        ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                              f'array_{array_num}', "11")

        event.clearEvents()
        array_timer = core.Clock()
        user_response = None
        rt            = None
        timed_out     = False

        while array_timer.getTime() < array_duration and user_response is None:
            # Draw all shapes
            for s in shape_stims:
                s.draw()
            for d in dot_stims:
                if d is not None:
                    d.draw()

            # Instruction reminder
            stimuli['text'].text   = f"[{SCANNING_YES_KEY.upper()}] Vorhanden  |  [{SCANNING_NO_KEY.upper()}] Nicht vorhanden"
            stimuli['text'].pos    = (0, -SCREEN_RES[1]/2 + 50)
            stimuli['text'].height = 30
            stimuli['text'].draw()

            win.flip()

            keys = event.getKeys(keyList=[SCANNING_YES_KEY, SCANNING_NO_KEY, 'escape'],
                                 timeStamped=array_timer)
            for k, t in keys:
                if k == 'escape':
                    return _abort()
                elif user_response is None:
                    user_response = k
                    rt = t

        if user_response is None:
            timed_out = True
            rt        = array_duration

        # ---- FEEDBACK PHASE ----
        if user_response is not None:
            correct = ((user_response == SCANNING_YES_KEY and     target_present) or
                       (user_response == SCANNING_NO_KEY  and not target_present))
        else:
            correct = False  # timed out


        if correct:
            if not is_stress:
                stimuli['text'].text   = "✓ richtig"
                stimuli['text'].color  = 'green'
            else:
                stimuli['text'].text   = " "
                stimuli['text'].color  = ' '
            #pos_sound.play()
        else:
            if timed_out:
                stimuli['text'].text  = "⏱ zu langsam!"
                stimuli['text'].color = 'orange'
            else:
                stimuli['text'].text  = "✗ falsch"
                stimuli['text'].color = 'red'
            #neg_sound.play()

        stimuli['text'].pos    = (0, 0)
        stimuli['text'].height = 70
        stimuli['text'].draw()
        win.flip()
        core.wait(FEEDBACK_DURATION)

        #pos_sound.stop()
        #neg_sound.stop()

        # Reset text
        stimuli['text'].color  = 'white'
        stimuli['text'].height = 40
        stimuli['text'].pos    = (0, 0)

        tracker.send_message(
            f'array_end_{block_name}_array_{array_num}_resp_{user_response}_correct_{correct}'
        )
        to_master.push_sample([
            f'event,array_end,{block_name},{array_num},{user_response},{correct}'
        ])

        results['array'].append(array_num)
        results['target_present'].append(target_present)
        results['response'].append(user_response if user_response else 'none')
        results['correct'].append(correct)
        results['rt'].append(rt)
        results['timed_out'].append(timed_out)

        array_num += 1

        # Brief ITI (fixation)
        for frame in range(int(0.5 * 60)):
            stimuli['fixation'].draw()
            win.flip()

    tracker.send_message(f'block_end_{block_name}')
    to_master.push_sample([f'event,block_end,{block_name}'])

    return results, stress_probes


#%% ============================================================
#   CONNECT / SETUP
#%% ============================================================
if not dummy_mode:
    hostname = socket.gethostname()
    print("Looking for LSL master...")
    streams = pylsl.resolve_byprop('type', 'Experiment_master', timeout=10.0)
    if len(streams) == 0:
        raise RuntimeError('No LSL master found on the network')
    if len(streams) > 1:
        raise RuntimeError('More than one LSL master found')
    from_master = pylsl.StreamInlet(streams[0])
    info = pylsl.StreamInfo('Stress_Experiment', 'Tobii_client', 1,
                            pylsl.IRREGULAR_RATE, pylsl.cf_string,
                            f'{hostname}_{et_name}')
    to_master = pylsl.StreamOutlet(info, 1)
    print("Establishing LSL connection with master...")
    warm_up_bidirectional_comms(to_master, from_master)

    print("Connecting to eye tracker...")
    tracker = Titta.Connect(settings)
    tracker.init()
    et_name    = tracker.buffer.serial_number
    et_address = tracker.buffer.address
    wait_for_message('get_eye_tracker', from_master)
    to_master.push_sample([f'eye_tracker,{et_name},{et_address}'])
    print(f"Connected: {et_name}")

    print("Connecting to Tobii Pro Lab...")
    ttl              = TalkToProLab(project_name=project_name, dummy_mode=dummy_mode)
    participant_info = ttl.add_participant(pid)
else:
    class DummyTracker:
        def __init__(self):
            self.deviations = [(0.0, 0.0)]
            self.buffer = type('buf', (), {
                'serial_number': 'DUMMY_SN', 'address': 'DUMMY_ADDR'
            })()
        def calibrate(self, win):      print("[DUMMY] Calibrating (skipped)")
        def send_message(self, msg):   print(f"[DUMMY] Tracker: {msg}")
        def start_recording(self, **kw): print("[DUMMY] Start recording")
        def stop_recording(self, **kw):  print("[DUMMY] Stop recording")
        def save_data(self):             print("[DUMMY] Save data")

    class DummyTTL:
        def add_participant(self, pid):
            return {'participant_id': pid, 'recording_id': 'dummy_rec'}
        def get_state(self):
            return {'state': 'ready'}
        def start_recording(self, *a, **kw):
            return {'recording_id': 'dummy_rec'}
        def send_custom_event(self, *a, **kw):
            print(f"[DUMMY] Event: {a}")
        def stop_recording(self):       print("[DUMMY] Stop recording")
        def finalize_recording(self, r): print(f"[DUMMY] Finalize {r}")
        def disconnect(self):           print("[DUMMY] Disconnect")
        def get_time_stamp(self):
            import time
            return {'timestamp': int(time.time() * 1000)}

    class DummyLSL:
        def push_sample(self, msg): print(f"[DUMMY] LSL: {msg}")
        def pull_sample(self, timeout=0.0): return (['dummy'], None)

    tracker          = DummyTracker()
    ttl              = DummyTTL()
    from_master      = DummyLSL()
    to_master        = DummyLSL()
    et_name          = 'DUMMY_ET'
    et_address       = 'DUMMY_ADDR'
    participant_info = {'participant_id': pid, 'recording_id': 'dummy_rec'}


#%% Fixation cross helper
class FixationCross:
    """Simple + fixation cross drawn with two lines."""
    def __init__(self, win, size=20, width=3, color='white'):
        self.h = visual.Line(win, start=(-size, 0), end=(size, 0),
                             lineColor=color, lineWidth=width, units='pix')
        self.v = visual.Line(win, start=(0, -size), end=(0, size),
                             lineColor=color, lineWidth=width, units='pix')
    def draw(self):
        self.h.draw()
        self.v.draw()

#%% Window and stimuli
win = visual.Window(monitor=MY_MONITOR, fullscr=FULLSCREEN,
                    screen=1, size=SCREEN_RES, units='pix',
                    multiSample=True, numSamples=4, checkTiming=False)

stimuli = {
    'fixation':    FixationCross(win),
    'go_circle':   draw_circle_stim(win, GONOGO_GO_COLOR, GONOGO_CROSS_SIZE),
    'nogo_circle': draw_hollow_circle(win, 'white', GONOGO_CROSS_SIZE, GONOGO_CROSS_WIDTH),
    'text':        visual.TextStim(win, height=40, units='pix',
                                   wrapWidth=SCREEN_RES[0] - 200),
    'timer':       visual.TextStim(win, height=50, units='pix', color='white'),
}

# Audio feedback
#sounds = create_feedback_sounds()

# Forest image for relaxation
try:
    forest_image = visual.ImageStim(win, image='forest.jpg', units='norm', size=(2, 2))
    print("Forest image loaded.")
except Exception:
    print("Warning: forest.jpg not found. Using green placeholder.")
    forest_image = visual.Rect(win, width=SCREEN_RES[0], height=SCREEN_RES[1],
                               fillColor='darkgreen', units='pix')
    placeholder_text = visual.TextStim(win, text='Forest Scene\n(Calming Nature Image)',
                                       height=60, color='white')
    _orig_draw = forest_image.draw
    def _placeholder_draw():
        _orig_draw()
        placeholder_text.draw()
    forest_image.draw = _placeholder_draw


#%% Calibrate
print("Starting calibration...")
tracker.calibrate(win)
win.flip()

if len(tracker.deviations) >= 1:
    dev_L, dev_R = tracker.deviations[0][0], tracker.deviations[0][1]
else:
    dev_L, dev_R = np.nan, np.nan
to_master.push_sample([f'calibration_done,{dev_L:.2f},{dev_R:.2f}'])
print(f"Calibration complete. L={dev_L:.2f}, R={dev_R:.2f}")


#%% Start recording
print("Starting eye tracker recording...")
tracker.start_recording(gaze=True)

if not dummy_mode:
    sender = TittaLSLPy.Sender(et_address)
    sender.create('gaze')
else:
    class DummySender:
        def create(self, w):  print(f"[DUMMY] Create stream: {w}")
        def destroy(self, w): print(f"[DUMMY] Destroy stream: {w}")
    sender = DummySender()

state = ttl.get_state()
assert state['state'] == 'ready', f"Pro Lab not ready: {state['state']}"

rec = ttl.start_recording("stress_experiment",
                           participant_info['participant_id'],
                           screen_width=SCREEN_RES[0],
                           screen_height=SCREEN_RES[1])

to_master.push_sample([f'participant_id,{pid}'])
to_master.push_sample(['ready_to_go'])
print("Waiting for start command...")
if not dummy_mode:
    wait_for_message('start_exp', from_master)
print("Starting experiment...")


#%% Block order
if args.first_task:
    task_order = ['gonogo', 'scanning'] if args.first_task == 'gonogo' else ['scanning', 'gonogo']
else:
    task_order = ['gonogo', 'scanning']
    random.shuffle(task_order)

blocks = []
for task in task_order:
    stress_conditions = [True, False]
    random.shuffle(stress_conditions)
    for is_stress in stress_conditions:
        condition_name = 'stress' if is_stress else 'nostress'
        blocks.append({'task': task, 'stress': is_stress, 'name': f'{task}_{condition_name}'})

print(f"Block order: {[b['name'] for b in blocks]}")
to_master.push_sample([f'experiment,block_order,{json.dumps([b["name"] for b in blocks])}'])
to_master.push_sample([f'experiment,task_order,{json.dumps(task_order)}'])


# Welcome screen
stimuli['text'].text = (
    "Willkommen zum Stress-Experiment!\n\n"
    "Sie werden 2 Aufgaben absolvieren:\n"
    " - Go/No-Go Aufgabe (auf Kreise reagieren)\n"
    " - Visuelle Such-Aufgabe (Dreieck finden)\n\n"
    "Sie werden zwischendurch nach Ihrem Stressniveau gefragt.\n\n"
    "Drücken Sie die LEERTASTE, um zu beginnen"
)
stimuli['text'].draw()
win.flip()
event.waitKeys(keyList=['space'])


#%% Quit handler (closure over all runtime objects)
def do_quit():
    """Send abort messages over LSL, stop recording, save data, and exit."""
    print("\n[QUIT] Experiment abgebrochen.")
    try:
        tracker.send_message('experiment_aborted')
    except Exception:
        pass
    try:
        to_master.push_sample(['experiment_aborted'])
    except Exception:
        pass
    try:
        timestamp = ttl.get_time_stamp()
        ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                              'experiment_aborted', "999")
    except Exception:
        pass
    try:
        sender.destroy('gaze')
    except Exception:
        pass
    try:
        tracker.stop_recording(gaze=True)
        tracker.save_data()
    except Exception:
        pass
    try:
        ttl.stop_recording()
        ttl.finalize_recording(rec['recording_id'])
        ttl.disconnect()
    except Exception:
        pass
    win.close()
    core.quit()


#%% Run blocks
all_results      = {}
all_stress_probes = {}

for block_idx, block in enumerate(blocks):
    print(f"\nStarting block {block_idx+1}/4: {block['name']}")
    instructions_needed = (block_idx % 2 == 0)  # first of each task pair gets instructions

    if block['task'] == 'gonogo':
        results, stress_probes = run_gonogo_block(
            win, stimuli,  tracker, to_master, ttl, rec,
            block['stress'], BLOCK_DURATION, block['name'], instructions_needed
        )
    else:
        results, stress_probes = run_visual_scanning_block(
            win, stimuli, tracker, to_master, ttl, rec,
            block['stress'], BLOCK_DURATION, block['name'], instructions_needed
        )

    if results is None:
        do_quit()

    all_results[block['name']]       = results
    all_stress_probes[block['name']] = stress_probes

    # After block index 1 (both conditions of first task): relaxation
    if block_idx == 1:
        print(f"\nCompleted {blocks[0]['task']} – relaxation phase")
        show_relaxation_phase(win, forest_image, stimuli['text'],
                              tracker, to_master, ttl, rec, RELAXATION_DURATION)


#%% Summary statistics
print("\n=== Experiment Summary ===")
summary = {}

for block_name, results in all_results.items():
    if 'gonogo' in block_name:
        accuracy = np.mean(results['correct']) * 100 if results['correct'] else 0
        rts      = [r for r in results['rt'] if not np.isnan(r)]
        mean_rt  = np.mean(rts) if rts else np.nan
        summary[block_name] = {'accuracy': accuracy, 'mean_rt': mean_rt}
        print(f"{block_name}: Accuracy={accuracy:.1f}%, RT={mean_rt:.3f}s")
    else:
        acc      = np.mean(results['correct']) * 100 if results['correct'] else 0
        mean_rt  = np.mean(results['rt']) if results['rt'] else np.nan
        n_to     = sum(results['timed_out'])
        summary[block_name] = {'accuracy': acc, 'mean_rt': mean_rt, 'timeouts': n_to}
        print(f"{block_name}: Accuracy={acc:.1f}%, RT={mean_rt:.3f}s, Timeouts={n_to}")

for block_name, probes in all_stress_probes.items():
    if probes['response']:
        print(f"{block_name} mean stress: {np.mean(probes['response']):.2f}")

to_master.push_sample([f'experiment_complete,{json.dumps(summary)}'])

stimuli['text'].text = "Experiment abgeschlossen!\n\nVielen Dank für Ihre Teilnahme!"
stimuli['text'].draw()
win.flip()
core.wait(5.0)


#%% Cleanup
print("\nCleaning up...")
if hasattr(sender, 'destroy'):
    sender.destroy('gaze')
tracker.stop_recording(gaze=True)
tracker.save_data()
ttl.stop_recording()
ttl.finalize_recording(rec['recording_id'])
ttl.disconnect()
win.close()
print("Experiment complete!")