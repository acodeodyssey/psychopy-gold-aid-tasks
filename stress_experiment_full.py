# -*- coding: utf-8 -*-
"""
Stress Experiment: Go/No-Go + Visual Scanning Tasks
4 blocks (10 min each): 2 tasks × 2 conditions (stress/no-stress)
Randomized block order with LSL integration
"""

from psychopy import visual, monitors, core, event
import numpy as np

import sys
import argparse
import json
import random
import string
import socket


# --- Argument parsing ---
parser = argparse.ArgumentParser(description='Stress Experiment')
parser.add_argument('--dummy', action='store_true', help='Run in dummy mode (no eyetracker/LSL)')
parser.add_argument('--first-task', choices=['gonogo', 'scanning'], help='Choose which task comes first')
args, unknown = parser.parse_known_args()

# Dummy mode: set True to run without Tobii/LSL, or use --dummy on command line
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
MY_MONITOR = 'testMonitor'
FULLSCREEN = True
SCREEN_RES = [1920, 1080]
SCREEN_WIDTH = 52.7  # cm
VIEWING_DIST = 63  # cm

mon = monitors.Monitor(MY_MONITOR)
mon.setWidth(SCREEN_WIDTH)
mon.setDistance(VIEWING_DIST)
mon.setSizePix(SCREEN_RES)


#%% Experiment parameters
if dummy_mode:
    BLOCK_DURATION = 60  # 4 minutes in seconds for dummy mode
    STRESS_PROBE_INTERVAL = 30  # 2 minutes
    RELAXATION_DURATION = 10  # 5 minutes relaxation between task 1 and 2
else:
    BLOCK_DURATION = 600  # 10 minutes in seconds
    STRESS_PROBE_INTERVAL = 120  # 2 minutes
    RELAXATION_DURATION = 300  # 5 minutes relaxation between task 1 and 2
BREAK_DURATION = 60  # 1 minute break between blocks

# Go/No-Go parameters
GONOGO_GO_PROPORTION = 0.7
GONOGO_CROSS_SIZE = 100
GONOGO_CROSS_WIDTH = 20
GONOGO_GO_COLOR = 'blue'
GONOGO_NOGO_COLOR = 'blue'

# Timing - STRESS condition (mean ± range for jitter)
GONOGO_STRESS_FIXATION = (0.6, 0.1)  # 0.1-0.3s
GONOGO_STRESS_STIMULUS = (0.4, 0.1)  # 0.3-0.5s
GONOGO_STRESS_RESPONSE = (0.4, 0.1)  # 0.3-0.5s
GONOGO_STRESS_ITI = (0.2, 0.1)  # 0.1-0.3s

# Timing - NO STRESS condition (mean ± range for jitter)
GONOGO_NOSTRESS_FIXATION = (0.5, 0.2)  # 0.3-0.7s
GONOGO_NOSTRESS_STIMULUS = (1.5, 0.3)  # 1.2-1.8s
GONOGO_NOSTRESS_RESPONSE = (0.9, 0.3)  # 1.6-2.4s
GONOGO_NOSTRESS_ITI = (0.7, 0.2)  # 0.5-1.1s

# Visual Scanning parameters
SCANNING_GRID_SIZE = (8, 10)  # 8 rows × 10 columns = 80 letters
SCANNING_LETTER_SIZE = 60  # pixels
SCANNING_SPACING = 100  # pixels between letters
SCANNING_TARGET_LETTER = 'X'
SCANNING_DISTRACTOR_LETTERS = 'ABCDEFGHKLMNOPQRSTUVWYZ'  # Exclude X, I, J, O, Q for clarity
SCANNING_N_TARGETS_MIN = 8
SCANNING_N_TARGETS_MAX = 12

# Timing - STRESS condition (mean ± range for jitter)
SCANNING_STRESS_DURATION = (9, 2)  # 7-11 seconds per array
SCANNING_STRESS_FEEDBACK = True

# Timing - NO STRESS condition (mean ± range for jitter)
SCANNING_NOSTRESS_DURATION = (90, 15)  # 75-105 seconds per array
SCANNING_NOSTRESS_FEEDBACK = True

#%% ET settings
et_name = 'Tobii Pro Spark'

project_name = None


import os


if not dummy_mode:
    settings = Titta.get_defaults(et_name)
    # Generate unique filename with incremented experiment number if needed
    base_filename = 'stress_exp'
    exp_num = 1
    while True:
        try:
            filename = f"{base_filename}_{exp_num:02d}"
            exists = any(
                fname.startswith(filename)
                for fname in os.listdir('.')
            )
            if not exists:
                break
            exp_num += 1
        except Exception as e:
            print(f"Error checking filename: {e}")
            filename = f"{base_filename}_{exp_num:02d}"
            break
    settings.FILENAME = filename
    pid = settings.FILENAME
else:
    settings = None
    pid = 'dummy_participant'

#%% Helper functions
def jitter(mean, range_val):
    """Generate a jittered timing value around a mean"""
    return mean + random.uniform(-range_val, range_val)

def warm_up_bidirectional_comms(outlet, inlet):
    """Establish bidirectional LSL communication"""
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
    """Wait for specific message from LSL inlet"""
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

def draw_cross(win, color, size, width):
    """Draw a cross stimulus"""
    line1 = visual.Line(win, start=(-size/2, -size/2), end=(size/2, size/2),
                       lineColor=color, lineWidth=width, units='pix')
    line2 = visual.Line(win, start=(-size/2, size/2), end=(size/2, -size/2),
                       lineColor=color, lineWidth=width, units='pix')
    return line1, line2

# --- New functions for Go/No-Go circles ---
def draw_circle(win, color, size):
    """Draw a filled circle stimulus"""
    return visual.Circle(win, radius=size/2, fillColor=color, lineColor=color, units='pix')

def draw_hollow_circle(win, color, size, width):
    """Draw a hollow circle stimulus"""
    return visual.Circle(win, radius=size/2, fillColor=None, lineColor=color, lineWidth=width, units='pix')

def show_stress_probe(win, text_stim, tracker, to_master, ttl, rec):
    """Display stress probe and collect response"""
    probe_text = """How stressed do you feel right now?

1 = Not stressed at all
2 = Slightly stressed
3 = Moderately stressed
4 = Very stressed
5 = Extremely stressed

Press 1, 2, 3, 4, or 5"""
    
    text_stim.text = probe_text
    text_stim.draw()
    win.flip()
    
    # Send probe onset markers
    tracker.send_message('stress_probe_on')
    to_master.push_sample(['event,stress_probe_on'])
    
    timestamp = ttl.get_time_stamp()
    t_probe = int(timestamp['timestamp'])
    
    # Wait for response
    event.clearEvents()
    stress_response = None
    response_timer = core.Clock()
    
    while stress_response is None:
        keys = event.getKeys(keyList=['1', '2', '3', '4', '5'], timeStamped=response_timer)
        if keys:
            stress_response = int(keys[0][0])
            rt = keys[0][1]
    
    # Send probe response markers
    tracker.send_message(f'stress_probe_response_{stress_response}_rt_{rt:.3f}')
    to_master.push_sample([f'event,stress_probe_response,{stress_response},{rt:.3f}'])
    
    # Send to Pro Lab
    ttl.send_custom_event(rec['recording_id'], str(t_probe), 
                         f'stress_probe_response_{stress_response}',"101")
    
    # Brief feedback
    text_stim.text = f"You selected: {stress_response}\n\nContinuing..."
    text_stim.draw()
    win.flip()
    core.wait(1.0)
    
    return stress_response, rt

def generate_letter_array(grid_size, target_letter, distractor_letters, n_targets):
    """Generate array of letters with targets and distractors"""
    n_rows, n_cols = grid_size
    total_positions = n_rows * n_cols
    
    # Create array with targets and distractors
    letters = [target_letter] * n_targets
    letters += random.choices(distractor_letters, k=total_positions - n_targets)
    random.shuffle(letters)
    
    # Reshape into grid
    array = np.array(letters).reshape(grid_size)
    return array

def show_break_screen(win, text_stim, block_num, total_blocks):
    """Show break screen between blocks"""
    text_stim.text = f"""Break Time!

Completed {block_num} of {total_blocks} blocks

Take a moment to rest your eyes

Press SPACEBAR when ready to continue"""
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])

def show_relaxation_phase(win, forest_image, text_stim, tracker, to_master, ttl, rec, duration):
    """Show 5-minute relaxation phase with forest image"""
    
    # Instructions
    text_stim.text = """Relaxation Break

Please relax and look at the calming forest scene

The break will last 5 minutes

Press SPACEBAR to begin"""
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])
    
    # Send relaxation start marker
    tracker.send_message('relaxation_phase_start')
    to_master.push_sample(['event,relaxation_phase_start'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                         'relaxation_phase_start',"201")
    
    # Show forest image for duration
    relaxation_timer = core.Clock()
    
    while relaxation_timer.getTime() < duration:
        forest_image.draw()
        
        # Show remaining time
        time_left = duration - relaxation_timer.getTime()
        text_stim.text = f"Relax... {int(time_left)}s remaining"
        text_stim.pos = (0, -SCREEN_RES[1]/2 + 50)
        text_stim.height = 30
        text_stim.color = 'white'
        text_stim.draw()
        
        win.flip()
        
        # Allow early exit with 'escape' key (optional)
        if 'escape' in event.getKeys(['escape']):
            break
    
    # Send relaxation end marker
    tracker.send_message('relaxation_phase_end')
    to_master.push_sample(['event,relaxation_phase_end'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                         'relaxation_phase_end',"202")
    
    # Transition message
    text_stim.text = """Relaxation complete

Preparing for next task...

Press SPACEBAR to continue"""
    text_stim.pos = (0, 0)
    text_stim.height = 40
    text_stim.draw()
    win.flip()
    event.waitKeys(keyList=['space'])

#%% Task functions
def run_gonogo_block(win, stimuli, tracker, to_master, ttl, rec, 
                     is_stress, block_duration, block_name,instructions_needed):
    """Run one block of go/no-go task"""
    
    # Set timing based on condition (extract mean and jitter range)
    if is_stress:
        fixation_params = GONOGO_STRESS_FIXATION
        stimulus_params = GONOGO_STRESS_STIMULUS
        response_params = GONOGO_STRESS_RESPONSE
        iti_params = GONOGO_STRESS_ITI
        show_timer = False  # Timer disabled in stress condition
        condition_text = "Respond accurately"
    else:
        fixation_params = GONOGO_NOSTRESS_FIXATION
        stimulus_params = GONOGO_NOSTRESS_STIMULUS
        response_params = GONOGO_NOSTRESS_RESPONSE
        iti_params = GONOGO_NOSTRESS_ITI
        show_timer = False
        condition_text = "Respond accurately"
    
    # Instructions
    if instructions_needed:
        instructions = f"""Go/No-Go Task - {condition_text}

        Press SPACEBAR when you see a BLUE filled circle (GO)
        Do NOT press when you see an ORANGE hollow circle (NO-GO)

        Take your time and respond accurately

        Press SPACEBAR to begin"""
        
        stimuli['text'].text = instructions
        stimuli['text'].draw()
        win.flip()
        event.waitKeys(keyList=['space'])
    
    # Initialize
    results = {'trial': [], 'type': [], 'response': [], 'rt': [], 'correct': []}
    stress_probes = {'time': [], 'response': [], 'rt': []}
    
    block_timer = core.Clock()
    last_probe_time = 0
    trial_num = 0
    
    # Send block start marker
    tracker.send_message(f'block_start_{block_name}')
    to_master.push_sample([f'event,block_start,{block_name}'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])), 
                         f'block_start_{block_name}', "1")
    
    # Run trials until time is up
    while block_timer.getTime() < block_duration:
        # Check for stress probe
        current_time = block_timer.getTime()
        if current_time - last_probe_time >= STRESS_PROBE_INTERVAL:
            stress_rating, stress_rt = show_stress_probe(win, stimuli['text'], 
                                                         tracker, to_master, ttl, rec)
            stress_probes['time'].append(current_time)
            stress_probes['response'].append(stress_rating)
            stress_probes['rt'].append(stress_rt)
            last_probe_time = current_time
        
        # Check if we have time for another trial (use max possible duration)
        max_trial_duration = (fixation_params[0] + fixation_params[1] + 
                             response_params[0] + response_params[1] + 
                             iti_params[0] + iti_params[1])
        if block_timer.getTime() + max_trial_duration > block_duration:
            break
        
        # Generate jittered timing for this trial
        fixation_dur = jitter(*fixation_params)
        stimulus_dur = jitter(*stimulus_params)
        response_window = jitter(*response_params)
        iti_dur = jitter(*iti_params)
        
        # Determine trial type
        trial_type = 'go' if random.random() < GONOGO_GO_PROPORTION else 'nogo'
        
        # Fixation
        for frame in range(int(fixation_dur * 60)):
            stimuli['fixation'].draw()
            win.flip()
            if frame == 0:
                tracker.send_message(f'fixation_on_{block_name}_trial_{trial_num}')
        
        # Stimulus - show for stimulus_dur, then blank screen for remaining response window
        stimulus_obj = stimuli['go_circle'] if trial_type == 'go' else stimuli['nogo_circle']
        event.clearEvents()
        response = None
        rt = None
        stimulus_timer = core.Clock()

        # Display phase - show circle for stimulus_dur
        for frame in range(int(stimulus_dur * 60)):
            # Draw stimulus
            stimulus_obj.draw()

            # Show timer if stress condition
            if show_timer:
                time_left = stimulus_dur - stimulus_timer.getTime()
                if time_left > 0:
                    stimuli['timer'].text = f"{time_left:.1f}s"
                    stimuli['timer'].pos = (0, 200)
                    stimuli['timer'].draw()

            win.flip()
            
            if frame == 0:
                t_onset = core.getTime()
                tracker.send_message(f'stimulus_{trial_type}_{block_name}_trial_{trial_num}')
                to_master.push_sample([f'event,stimulus,{block_name},{trial_num},{trial_type}'])
                timestamp = ttl.get_time_stamp()
                ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                                    f'stimulus_{trial_type}',f"{trial_num}")
            
            # Check for response during stimulus presentation
            if response is None:
                keys = event.getKeys(keyList=['space'], timeStamped=stimulus_timer)
                if keys:
                    response = 'press'
                    rt = keys[0][1]
                    tracker.send_message(f'response_{block_name}_trial_{trial_num}_rt_{rt:.3f}')
                    to_master.push_sample([f'event,response,{block_name},{trial_num},{rt:.3f}'])
        
        # Response window after stimulus disappears (if response_window > stimulus_dur)
        remaining_time = response_window - stimulus_dur
        if remaining_time > 0:
            for frame in range(int(remaining_time * 60)):
                win.flip()  # Blank screen
                
                # Check for response during blank period
                if response is None:
                    keys = event.getKeys(keyList=['space'], timeStamped=stimulus_timer)
                    if keys:
                        response = 'press'
                        rt = keys[0][1]
                        tracker.send_message(f'response_{block_name}_trial_{trial_num}_rt_{rt:.3f}')
                        to_master.push_sample([f'event,response,{block_name},{trial_num},{rt:.3f}'])
        
        # Determine correctness
        correct = (trial_type == 'go' and response == 'press') or \
                 (trial_type == 'nogo' and response is None)
        
        # Show feedback for all trials
        if correct:
            stimuli['text'].text = "✓ correct"
            stimuli['text'].color = 'green'
        else:
            stimuli['text'].text = "✗ incorrect"
            stimuli['text'].color = 'red'
        
        stimuli['text'].pos = (0, 0)
        stimuli['text'].height = 80
        stimuli['text'].draw()
        win.flip()
        core.wait(0.3)
        
        # Reset text formatting
        stimuli['text'].color = 'white'
        stimuli['text'].height = 40
        
        # Store results
        results['trial'].append(trial_num)
        results['type'].append(trial_type)
        results['response'].append(response if response else 'none')
        results['rt'].append(rt if rt else np.nan)
        results['correct'].append(correct)
        
        # ITI
        win.flip()
        core.wait(iti_dur)
        
        trial_num += 1
    
    # Block end marker
    tracker.send_message(f'block_end_{block_name}')
    to_master.push_sample([f'event,block_end,{block_name}'])
    
    return results, stress_probes

def run_visual_scanning_block(win, stimuli, tracker, to_master, ttl, rec,
                              is_stress, block_duration, block_name,instructions_needed):
    """Run one block of visual scanning task"""
    
    # Set parameters based on condition
    if is_stress:
        array_duration_params = SCANNING_STRESS_DURATION
        show_feedback = SCANNING_STRESS_FEEDBACK
        show_timer = False
    else:
        array_duration_params = SCANNING_NOSTRESS_DURATION
        show_feedback = SCANNING_NOSTRESS_FEEDBACK
        show_timer = False
    
    # Instructions
    if instructions_needed:
        condition_text = "Find all targets carefully"
        instructions = f"""Visual Scanning Task - {condition_text}

        Find and click all letter '{SCANNING_TARGET_LETTER}' targets

        Click on each '{SCANNING_TARGET_LETTER}' you find
        Press SPACEBAR to move to the next array

        {'Be accurate!'}

        Press SPACEBAR to begin"""
        
        stimuli['text'].text = instructions
        stimuli['text'].draw()
        win.flip()
        event.waitKeys(keyList=['space'])
    
    # Initialize
    results = {'array': [], 'n_targets': [], 'n_found': [], 'n_errors': [], 
              'completion_time': [], 'timed_out': []}
    stress_probes = {'time': [], 'response': [], 'rt': []}
    
    # Initialize block timer and probe timing
    block_timer = core.Clock()
    last_probe_time = 0
    array_num = 0
    
    # Send block start marker
    tracker.send_message(f'block_start_{block_name}')
    to_master.push_sample([f'event,block_start,{block_name}'])
    timestamp = ttl.get_time_stamp()
    ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                         f'block_start_{block_name}',"11")
    
    # Run arrays until time is up
    while block_timer.getTime() < block_duration:
        # Check for stress probe before starting new array
        current_time = block_timer.getTime()
        if current_time - last_probe_time >= STRESS_PROBE_INTERVAL:
            stress_rating, stress_rt = show_stress_probe(win, stimuli['text'],
                                                         tracker, to_master, ttl, rec)
            stress_probes['time'].append(current_time)
            stress_probes['response'].append(stress_rating)
            stress_probes['rt'].append(stress_rt)
            last_probe_time = current_time
        
        # Check if we have time for another array (use max possible duration)
        max_array_duration = array_duration_params[0] + array_duration_params[1]
        if block_timer.getTime() + max_array_duration > block_duration:
            break
        
        # Generate jittered duration for this array
        array_duration = jitter(*array_duration_params)
        
        # Generate letter array
        n_targets = random.randint(SCANNING_N_TARGETS_MIN, SCANNING_N_TARGETS_MAX)
        letter_array = generate_letter_array(SCANNING_GRID_SIZE, SCANNING_TARGET_LETTER,
                                             SCANNING_DISTRACTOR_LETTERS, n_targets)
        
        # Create letter stimuli
        letter_stims = []
        target_positions = []
        n_rows, n_cols = SCANNING_GRID_SIZE
        
        # Calculate grid centering
        grid_width = (n_cols - 1) * SCANNING_SPACING
        grid_height = (n_rows - 1) * SCANNING_SPACING
        start_x = -grid_width / 2
        start_y = grid_height / 2
        
        for i in range(n_rows):
            for j in range(n_cols):
                letter = letter_array[i, j]
                x = start_x + j * SCANNING_SPACING
                y = start_y - i * SCANNING_SPACING
                
                letter_stim = visual.TextStim(win, text=letter, height=SCANNING_LETTER_SIZE,
                                             pos=(x, y), units='pix', color='white')
                letter_stims.append(letter_stim)
                
                if letter == SCANNING_TARGET_LETTER:
                    target_positions.append((x, y, i, j))
        
        # Show array
        found_targets = []
        mouse = event.Mouse(win=win)
        mouse.setVisible(True)
        array_timer = core.Clock()
        completed = False
        timed_out = False
        
        tracker.send_message(f'array_start_{block_name}_array_{array_num}_targets_{n_targets}')
        to_master.push_sample([f'event,array_start,{block_name},{array_num},{n_targets}'])
        timestamp = ttl.get_time_stamp()
        ttl.send_custom_event(rec['recording_id'], str(int(timestamp['timestamp'])),
                             f'array_{array_num}_targets_{n_targets}',"11")
        
        # Track previous mouse state to detect new clicks
        prev_mouse_pressed = False
        
        while array_timer.getTime() < array_duration and not completed:
            # Draw letters
            for idx, letter_stim in enumerate(letter_stims):
                # Grey out found targets
                if idx in found_targets:
                    letter_stim.color = 'grey'
                else:
                    letter_stim.color = 'white'
                letter_stim.draw()
            
            # Show timer if stress condition
            if show_timer:
                time_left = array_duration - array_timer.getTime()
                stimuli['timer'].text = f"Time: {time_left:.0f}s"
                stimuli['timer'].pos = (0, SCREEN_RES[1]/2 - 50)
                stimuli['timer'].color = 'red' if time_left < 10 else 'white'
                stimuli['timer'].draw()
            
            # Show found count
            stimuli['text'].text = f"Found: {len(found_targets)} / {n_targets}"
            stimuli['text'].pos = (0, -SCREEN_RES[1]/2 + 50)
            stimuli['text'].height = 30
            stimuli['text'].draw()
            
            win.flip()
            
            # Check for clicks - only register on new press (transition from not pressed to pressed)
            buttons = mouse.getPressed()
            if buttons[0] and not prev_mouse_pressed:  # New click detected
                mouse_pos = mouse.getPos()
                
                # Check if clicked near a letter
                for idx, letter_stim in enumerate(letter_stims):
                    if idx not in found_targets:
                        dist = np.sqrt((mouse_pos[0] - letter_stim.pos[0])**2 + 
                                      (mouse_pos[1] - letter_stim.pos[1])**2)
                        # Use 1.5x letter size for easier clicking
                        if dist < SCANNING_LETTER_SIZE * 1.5:
                            found_targets.append(idx)
                            click_time = array_timer.getTime()
                            is_target = letter_stims[idx].text == SCANNING_TARGET_LETTER
                            tracker.send_message(f'click_{block_name}_array_{array_num}_pos_{idx}_letter_{letter_stims[idx].text}_target_{is_target}_time_{click_time:.3f}')
                            break
            
            # Update previous mouse state
            prev_mouse_pressed = buttons[0]
            
            # Count how many actual targets (X's) have been found
            n_found_x = len([idx for idx in found_targets if letter_stims[idx].text == SCANNING_TARGET_LETTER])
            
            # In no-stress condition: auto-complete if all X's found
            if not is_stress and n_found_x == n_targets:
                completed = True
                completion_time = array_timer.getTime()
            
            # In both conditions: allow spacebar to advance to next array at any time
            keys = event.getKeys(['space'])
            if keys:
                completed = True
                completion_time = array_timer.getTime()
        
        if not completed:
            timed_out = True
            completion_time = array_duration
        
        mouse.setVisible(False)
        
        # Calculate accuracy
        n_found = len([idx for idx in found_targets 
                      if letter_stims[idx].text == SCANNING_TARGET_LETTER])
        n_errors = len(found_targets) - n_found
        
        tracker.send_message(f'array_end_{block_name}_array_{array_num}_found_{n_found}_errors_{n_errors}')
        to_master.push_sample([f'event,array_end,{block_name},{array_num},{n_found},{n_errors}'])
        
        # Show feedback if enabled
        if show_feedback:
            accuracy = (n_found / n_targets) * 100
            feedback_text = f"Found: {n_found}/{n_targets}\nErrors: {n_errors}\n"
            if n_found/n_targets != 1:
                feedback_text += "Wrong, not correctly identfied X"
            if timed_out:
                feedback_text += "TIME'S UP!"
            stimuli['text'].text = feedback_text
            stimuli['text'].pos = (0, 0)
            stimuli['text'].height = 40
            stimuli['text'].draw()
            win.flip()
            core.wait(2.0)
        
        # Store results
        results['array'].append(array_num)
        results['n_targets'].append(n_targets)
        results['n_found'].append(n_found)
        results['n_errors'].append(n_errors)
        results['completion_time'].append(completion_time)
        results['timed_out'].append(timed_out)
        
        array_num += 1
        
        # Brief ITI
        win.flip()
        core.wait(1.0)
    
    # Block end marker
    tracker.send_message(f'block_end_{block_name}')
    to_master.push_sample([f'event,block_end,{block_name}'])
    
    return results, stress_probes


if not dummy_mode:
    #%% Connect to LSL Master
    hostname = socket.gethostname()
    print("Looking for LSL master...")
    streams = pylsl.resolve_byprop('type', 'Experiment_master', timeout=10.0)
    if len(streams) == 0:
        raise RuntimeError('No LSL master found on the network')
    if len(streams) > 1:
        raise RuntimeError('More than one LSL master found, cannot continue')
    from_master = pylsl.StreamInlet(streams[0])
    info = pylsl.StreamInfo('Stress_Experiment', 'Tobii_client', 1,
                           pylsl.IRREGULAR_RATE, pylsl.cf_string,
                           f'{hostname}_{et_name}')
    to_master = pylsl.StreamOutlet(info, 1)
    print("Establishing LSL connection with master...")
    warm_up_bidirectional_comms(to_master, from_master)

    #%% Connect to eye tracker
    print("Connecting to eye tracker...")
    tracker = Titta.Connect(settings)
    tracker.init()
    et_name = tracker.buffer.serial_number
    et_address = tracker.buffer.address
    wait_for_message('get_eye_tracker', from_master)
    msg = f'eye_tracker,{et_name},{et_address}'
    to_master.push_sample([msg])
    print(f"Connected to eye tracker: {et_name}")

    #%% Connect to Pro Lab
    print("Connecting to Tobii Pro Lab...")
    ttl = TalkToProLab(project_name=project_name, dummy_mode=dummy_mode)
    participant_info = ttl.add_participant(pid)
    print(f"Added participant: {pid}")
else:
    # Dummy classes for tracker, ttl, and LSL
    class DummyTracker:
        def __init__(self):
            self.deviations = [(0.0, 0.0)]
            self.buffer = type('buf', (), {'serial_number': 'DUMMY_SN', 'address': 'DUMMY_ADDR'})()
        def calibrate(self, win):
            print("[DUMMY] Calibrating (skipped)")
        def send_message(self, msg):
            print(f"[DUMMY] Tracker message: {msg}")
        def start_recording(self, gaze=True):
            print("[DUMMY] Start recording")
        def stop_recording(self, gaze=True):
            print("[DUMMY] Stop recording")
        def save_data(self):
            print("[DUMMY] Save data")
    class DummyTTL:
        def __init__(self, *a, **kw):
            pass
        def add_participant(self, pid):
            return {'participant_id': pid, 'recording_id': 'dummy_rec'}
        def get_state(self):
            return {'state': 'ready'}
        def start_recording(self, *a, **kw):
            return {'recording_id': 'dummy_rec'}
        def send_custom_event(self, *a, **kw):
            print(f"[DUMMY] Custom event: {a}, {kw}")
        def stop_recording(self):
            print("[DUMMY] Stop recording")
        def finalize_recording(self, rec_id):
            print(f"[DUMMY] Finalize recording {rec_id}")
        def disconnect(self):
            print("[DUMMY] Disconnect")
        def get_time_stamp(self):
            import time
            return {'timestamp': int(time.time() * 1000)}
    class DummyLSL:
        def push_sample(self, msg):
            print(f"[DUMMY] LSL push: {msg}")
        def pull_sample(self, timeout=0.0):
            return (['dummy'], None)
    tracker = DummyTracker()
    ttl = DummyTTL()
    from_master = DummyLSL()
    to_master = DummyLSL()
    et_name = 'DUMMY_ET'
    et_address = 'DUMMY_ADDR'
    participant_info = {'participant_id': pid, 'recording_id': 'dummy_rec'}

#%% Setup window and stimuli
win = visual.Window(monitor=mon, fullscr=FULLSCREEN,
                   screen=1, size=SCREEN_RES, units='pix',
                   multiSample=True, numSamples=4, checkTiming=False)

# Create reusable stimuli
stimuli = {
    'fixation': helpers.MyDot2(win=win),
    'go_circle': draw_circle(win, GONOGO_GO_COLOR, GONOGO_CROSS_SIZE),
    'nogo_circle': draw_hollow_circle(win, GONOGO_GO_COLOR, GONOGO_CROSS_SIZE, GONOGO_CROSS_WIDTH),
    'text': visual.TextStim(win, height=40, units='pix', wrapWidth=SCREEN_RES[0] - 200),
    'timer': visual.TextStim(win, height=50, units='pix', color='white')
}

# Load forest image for relaxation phase
# Note: You need to provide a forest.jpg image in the same directory
try:
    forest_image = visual.ImageStim(win, image='forest.jpg', units='norm', size=(2, 2))
    print("Forest image loaded successfully")
except:
    print("Warning: forest.jpg not found. Using placeholder.")
    # Create a placeholder if image not found
    forest_image = visual.Rect(win, width=SCREEN_RES[0], height=SCREEN_RES[1],
                               fillColor='darkgreen', units='pix')
    placeholder_text = visual.TextStim(win, text='Forest Scene\n(Calming Nature Image)',
                                      height=60, color='white')
    # Wrap both in a function to draw together
    def draw_placeholder():
        forest_image.draw()
        placeholder_text.draw()
    forest_image.draw = draw_placeholder

#%% Calibrate
print("Starting calibration...")
tracker.calibrate(win)
win.flip()

if len(tracker.deviations) >= 1:
    dev_L, dev_R = tracker.deviations[0][0], tracker.deviations[0][1]
else:
    dev_L, dev_R = np.nan, np.nan
msg = f'calibration_done,{dev_L:.2f},{dev_R:.2f}'
to_master.push_sample([msg])
print(f"Calibration complete. Deviations: L={dev_L:.2f}, R={dev_R:.2f}")


#%% Start recording
print("Starting eye tracker recording...")
tracker.start_recording(gaze=True)

if not dummy_mode:
    print("Creating LSL gaze stream...")
    sender = TittaLSLPy.Sender(et_address)
    sender.create('gaze')
else:
    class DummySender:
        def create(self, what):
            print(f"[DUMMY] Create stream: {what}")
        def destroy(self, what):
            print(f"[DUMMY] Destroy stream: {what}")
    sender = DummySender()


#%% Check Pro Lab
state = ttl.get_state()
assert state['state'] == 'ready', f"Pro Lab not ready: {state['state']}"

print("Starting Pro Lab recording...")
rec = ttl.start_recording("stress_experiment",
                         participant_info['participant_id'],
                         screen_width=SCREEN_RES[0],
                         screen_height=SCREEN_RES[1])

to_master.push_sample(['ready_to_go'])
print("Ready and waiting for start command from master...")

if not dummy_mode:
    wait_for_message('start_exp', from_master)
print("Received start command. Beginning experiment...")

#%% Define and randomize block order

# First, decide which task comes first
if args.first_task:
    if args.first_task == 'gonogo':
        task_order = ['gonogo', 'scanning']
    else:
        task_order = ['scanning', 'gonogo']
else:
    task_order = ['gonogo', 'scanning']
    random.shuffle(task_order)

# For each task, randomize stress/no-stress order
blocks = []
for task in task_order:
    # Randomize stress condition order for this task
    stress_conditions = [True, False]
    random.shuffle(stress_conditions)
    
    for is_stress in stress_conditions:
        condition_name = 'stress' if is_stress else 'nostress'
        block_name = f'{task}_{condition_name}'
        blocks.append({
            'task': task,
            'stress': is_stress,
            'name': block_name
        })

print(f"\nBlock order: {[b['name'] for b in blocks]}")
print(f"Task order: {task_order[0]} (both conditions) → RELAXATION → {task_order[1]} (both conditions)")
to_master.push_sample([f'experiment,block_order,{json.dumps([b["name"] for b in blocks])}'])
to_master.push_sample([f'experiment,task_order,{json.dumps(task_order)}'])

# Welcome
stimuli['text'].text = """Welcome to the Stress Experiment!

You will complete 2 Tasks:
- Go/No-Go task (respond to green crosses)
- Visual Scanning task (find target letters)

You will be asked how stressed you are

There will be short breaks between blocks

Press SPACEBAR to begin"""
stimuli['text'].draw()
win.flip()
event.waitKeys(keyList=['space'])

#%% Run experiment blocks
all_results = {}
all_stress_probes = {}

for block_idx, block in enumerate(blocks):
    print(f"\nStarting block {block_idx + 1}/4: {block['name']}")
    instructions_needed = True
    if block_idx == 1 or block_idx == 3:
        instructions_needed = False
    if block['task'] == 'gonogo':
        results, stress_probes = run_gonogo_block(
            win, stimuli, tracker, to_master, ttl, rec,
            block['stress'], BLOCK_DURATION, block['name'],instructions_needed
        )
    else:  # scanning
        results, stress_probes = run_visual_scanning_block(
            win, stimuli, tracker, to_master, ttl, rec,
            block['stress'], BLOCK_DURATION, block['name'],instructions_needed
        )
    
    all_results[block['name']] = results
    all_stress_probes[block['name']] = stress_probes
    
    # After block 2 (both conditions of first task): show relaxation
    # No break between blocks of same task (blocks 0->1 and 2->3)
    # After block 4: no break
    if block_idx == 1:
        # Just completed both conditions of first task - show relaxation
        print(f"\nCompleted {blocks[0]['task']} task - showing 5-minute relaxation phase")
        show_relaxation_phase(win, forest_image, stimuli['text'], 
                            tracker, to_master, ttl, rec, RELAXATION_DURATION)
    # No other breaks - seamless transition between blocks of same task

#%% Calculate summary statistics
print("\n=== Experiment Summary ===")
summary = {}

for block_name, results in all_results.items():
    if 'gonogo' in block_name:
        accuracy = np.mean(results['correct']) * 100 if results['correct'] else 0
        rts = [rt for rt in results['rt'] if not np.isnan(rt)]
        mean_rt = np.mean(rts) if rts else np.nan
        summary[block_name] = {'accuracy': accuracy, 'mean_rt': mean_rt}
        print(f"{block_name}: Accuracy={accuracy:.1f}%, RT={mean_rt:.3f}s")
    else:  # scanning
        mean_found = np.mean(results['n_found']) if results['n_found'] else 0
        mean_errors = np.mean(results['n_errors']) if results['n_errors'] else 0
        mean_time = np.mean(results['completion_time']) if results['completion_time'] else 0
        summary[block_name] = {'mean_found': mean_found, 'mean_errors': mean_errors, 
                              'mean_time': mean_time}
        print(f"{block_name}: Found={mean_found:.1f}, Errors={mean_errors:.1f}, Time={mean_time:.1f}s")

# Stress probe summary
for block_name, probes in all_stress_probes.items():
    if probes['response']:
        mean_stress = np.mean(probes['response'])
        print(f"{block_name} stress: {mean_stress:.2f}")

# Send completion to master
to_master.push_sample([f'experiment_complete,{json.dumps(summary)}'])

# Final message
stimuli['text'].text = """Experiment Complete!

Thank you for your participation!"""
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