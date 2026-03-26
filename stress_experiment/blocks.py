import random
import numpy as np
from psychopy import visual, core, event

import stress_experiment.config as cfg
from stress_experiment.utils import jitter, jitter_range
from stress_experiment.stimuli import make_shape, generate_shape_array


# ── Base class ─────────────────────────────────────────────────────────────
class Block:
    """Shared infrastructure: probe display, escape handling."""

    def __init__(self, win, stimuli, sender, is_stress, block_name):
        self.win       = win
        self.stimuli   = stimuli
        self.sender    = sender
        self.is_stress = is_stress
        self.name      = block_name

    def _abort(self):
        self.sender.send(lsl=f'event,block_aborted,{self.name}',
                         titta=f'block_aborted_{self.name}')
        return None, None

    def _show_probe(self):
        self.stimuli['text'].text = (
            "Wie fühlen Sie sich gerade?\n\n"
            "1 = Sehr ruhig\n2 = Ruhig\n3 = Weder noch\n"
            "4 = Angespannt\n5 = Sehr angespannt\n\n"
            "Drücken Sie 1, 2, 3, 4 oder 5"
        )
        self.stimuli['text'].draw()
        self.win.flip()

        self.sender.send(lsl='event,stress_probe_on', titta='stress_probe_on')
        t_probe = int(self.sender.ttl.get_time_stamp()['timestamp'])

        event.clearEvents()
        rating, rt = None, None
        timer = core.Clock()
        while rating is None:
            keys = event.getKeys(keyList=['1', '2', '3', '4', '5'], timeStamped=timer)
            if keys:
                rating, rt = int(keys[0][0]), keys[0][1]

        # Use probe-onset timestamp for Pro Lab (not response time)
        self.sender.tracker.send_message(f'stress_probe_response_{rating}_rt_{rt:.3f}')
        self.sender.to_master.push_sample([f'event,stress_probe_response,{rating},{rt:.3f}'])
        self.sender.ttl.send_custom_event(self.sender.rec['recording_id'], str(t_probe),
                                          f'stress_probe_response_{rating}', "101")

        self.stimuli['text'].text = f"Sie haben gewählt: {rating}\n\nWeiter..."
        self.stimuli['text'].draw()
        self.win.flip()
        core.wait(1.0)
        return rating, rt

    def _run_probe_if_due(self, block_timer, last_probe_time, probes):
        current = block_timer.getTime()
        if current - last_probe_time >= cfg.STRESS_PROBE_INTERVAL:
            rating, rt = self._show_probe()
            probes['time'].append(current)
            probes['response'].append(rating)
            probes['rt'].append(rt)
            return current
        return last_probe_time


# ── Go/No-Go ───────────────────────────────────────────────────────────────
class GoNoGoBlock(Block):

    def run(self, block_duration, instructions_needed):
        if self.is_stress:
            fix_p  = cfg.GONOGO_STRESS_FIXATION
            stim_p = cfg.GONOGO_STRESS_STIMULUS
            resp_p = cfg.GONOGO_STRESS_RESPONSE
            iti_lo = cfg.GONOGO_STRESS_ITI[0] - cfg.GONOGO_STRESS_ITI[1]
            iti_hi = cfg.GONOGO_STRESS_ITI[0] + cfg.GONOGO_STRESS_ITI[1]
        else:
            fix_p  = cfg.GONOGO_NOSTRESS_FIXATION
            stim_p = cfg.GONOGO_NOSTRESS_STIMULUS
            resp_p = cfg.GONOGO_NOSTRESS_RESPONSE
            iti_lo = cfg.GONOGO_NOSTRESS_ITI_MIN
            iti_hi = cfg.GONOGO_NOSTRESS_ITI_MAX

        if instructions_needed:
            self.stimuli['text'].text = (
                "Go/No-Go Aufgabe – Reagieren Sie genau\n\n"
                "Drücken Sie die LEERTASTE, wenn Sie einen vollen Kreis sehen (GO)\n"
                "Drücken Sie NICHT, wenn Sie einen hohlen Kreis sehen (NO-GO)\n\n"
                "Reagieren Sie so genau wie möglich\n\n"
                "Drücken Sie die LEERTASTE, um zu beginnen"
            )
            self.stimuli['text'].draw()
            self.win.flip()
            event.waitKeys(keyList=['space'])

        results = {k: [] for k in ('trial', 'type', 'response', 'rt', 'correct',
                                   'trial_onset', 'fixation_dur', 'stimulus_dur',
                                   'response_window', 'iti_dur', 'feedback_dur')}
        probes = {'time': [], 'response': [], 'rt': []}

        self.sender.send(lsl=f'event,block_start,{self.name}',
                         titta=f'block_start_{self.name}',
                         prolab_label=f'block_start_{self.name}', prolab_code='1')

        block_timer     = core.Clock()
        last_probe_time = 0
        trial_num       = 0

        while block_timer.getTime() < block_duration:
            if event.getKeys(['escape']):
                return self._abort()

            last_probe_time = self._run_probe_if_due(block_timer, last_probe_time, probes)

            fix_dur  = jitter(*fix_p)
            stim_dur = jitter(*stim_p)
            resp_dur = jitter(*resp_p)
            iti_dur  = jitter_range(iti_lo, iti_hi)

            if block_timer.getTime() + fix_dur + stim_dur + resp_dur + cfg.FEEDBACK_DURATION + iti_dur > block_duration:
                break

            trial_type  = 'go' if random.random() < cfg.GONOGO_GO_PROPORTION else 'nogo'
            trial_onset = block_timer.getTime()

            # Fixation
            for frame in range(int(fix_dur * 60)):
                self.stimuli['fixation'].draw()
                self.win.flip()
                if frame == 0:
                    self.sender.send(titta=f'fixation_on_{self.name}_trial_{trial_num}')

            # Stimulus
            stim_obj = self.stimuli['go_circle'] if trial_type == 'go' else self.stimuli['nogo_circle']
            event.clearEvents()
            response, rt = None, None
            stim_clock   = core.Clock()
            _esc = False

            for frame in range(int(stim_dur * 60)):
                stim_obj.draw()
                self.win.flip()
                if frame == 0:
                    self.sender.send(
                        lsl=f'event,stimulus,{self.name},{trial_num},{trial_type}',
                        titta=f'stimulus_{trial_type}_{self.name}_trial_{trial_num}',
                        prolab_label=f'stimulus_{trial_type}', prolab_code=str(trial_num))
                for k, t in event.getKeys(keyList=['space', 'escape'], timeStamped=stim_clock):
                    if k == 'escape':      _esc = True
                    elif response is None: response, rt = 'press', t
                if _esc:
                    break
            if _esc:
                return self._abort()

            # Extra response window
            for _ in range(int(resp_dur * 60)):
                self.win.flip()
                for k, t in event.getKeys(keyList=['space', 'escape'], timeStamped=stim_clock):
                    if k == 'escape':      return self._abort()
                    elif response is None: response, rt = 'press', t

            # Feedback
            correct = (trial_type == 'go'   and response == 'press') or \
                      (trial_type == 'nogo' and response is None)

            if correct and not self.is_stress:
                self.stimuli['text'].text, self.stimuli['text'].color = "✓ richtig", 'green'
            elif correct:
                self.stimuli['text'].text, self.stimuli['text'].color = " ", ' '
            else:
                self.stimuli['text'].text, self.stimuli['text'].color = "✗ falsch", 'red'

            self.stimuli['text'].pos    = (0, 0)
            self.stimuli['text'].height = 80
            self.stimuli['text'].draw()
            self.win.flip()
            core.wait(cfg.FEEDBACK_DURATION)
            self.stimuli['text'].color  = 'white'
            self.stimuli['text'].height = 40

            results['trial'].append(trial_num)
            results['type'].append(trial_type)
            results['response'].append(response or 'none')
            results['rt'].append(rt if rt else np.nan)
            results['correct'].append(correct)
            results['trial_onset'].append(trial_onset)
            results['fixation_dur'].append(fix_dur)
            results['stimulus_dur'].append(stim_dur)
            results['response_window'].append(resp_dur)
            results['iti_dur'].append(iti_dur)
            results['feedback_dur'].append(cfg.FEEDBACK_DURATION)

            # ITI
            for _ in range(int(iti_dur * 60)):
                self.stimuli['fixation'].draw()
                self.win.flip()

            trial_num += 1

        self.sender.send(lsl=f'event,block_end,{self.name}', titta=f'block_end_{self.name}')
        return results, probes


# ── Visual Scanning ────────────────────────────────────────────────────────
class ScanningBlock(Block):

    SEARCH_HINTS = [
        "Suchtipp: Suchen Sie zeilenweise von links nach rechts.",
        "Suchtipp: Suchen Sie zeilenweise von rechts nach links.",
        "Suchtipp: Suchen Sie spaltenweise von oben nach unten.",
        "Suchtipp: Suchen Sie spaltenweise von unten nach oben.",
        "Suchtipp: Beginnen Sie in der Mitte und arbeiten Sie sich nach außen vor.",
        "Suchtipp: Beginnen Sie an den Ecken und arbeiten Sie sich zur Mitte vor.",
    ]

    def run(self, block_duration, instructions_needed):
        if self.is_stress:
            array_dur_fn = lambda: cfg.SCANNING_STRESS_DURATION
            cond = "Arbeiten Sie schnell!"
        else:
            array_dur_fn = lambda: jitter(*cfg.SCANNING_NOSTRESS_DURATION)
            cond = "Nehmen Sie sich Zeit"

        spacing = int(cfg.SCREEN_RES[0] * 0.12)

        if instructions_needed:
            chosen_hint = 'none' if self.is_stress else random.choice(self.SEARCH_HINTS)
            hint_line   = (chosen_hint + "\n\n") if chosen_hint != 'none' else ""

            self.stimuli['text'].text = (
                f"Visuelle Such-Aufgabe – {cond}\n\n"
                f"Ein 5×5 Raster mit Formen wird erscheinen.\n"
                f"Entscheiden Sie, ob die ZIELFORM vorhanden ist.\n\n"
                f"Drücken Sie  [{cfg.SCANNING_YES_KEY.upper()}]  = JA, Zielform IST vorhanden\n"
                f"Drücken Sie  [{cfg.SCANNING_NO_KEY.upper()}]   = NEIN, Zielform ist NICHT vorhanden\n\n"
                f"{hint_line}"
                "Drücken Sie die LEERTASTE, um die Zielform zu sehen"
            )
            self.stimuli['text'].draw()
            self.win.flip()
            self.sender.send(lsl=f'event,search_hint,{self.name},{chosen_hint}',
                             titta=f'search_hint_{self.name},{chosen_hint}')
            event.waitKeys(keyList=['space'])

            # Page 2: target shape demo
            visual.TextStim(self.win, text="Dies ist die ZIELFORM, nach der Sie suchen:",
                            height=38, pos=(0, 220), units='pix', color='white',
                            wrapWidth=cfg.SCREEN_RES[0] - 200).draw()
            make_shape(self.win, cfg.SCANNING_TARGET_SHAPE, pos=(0, 60),
                       size=cfg.SCANNING_FIGURE_SIZE * 1.6, color='white').draw()
            dot_offset = cfg.SCANNING_FIGURE_SIZE * 1.6 * 0.75
            visual.Circle(self.win, radius=9, fillColor='white', lineColor='white',
                          pos=(dot_offset, 60), units='pix').draw()
            visual.TextStim(self.win,
                            text="Hinweis: Ein weißer Punkt kann neben jeder Form erscheinen,\nnicht nur neben der Zielform.",
                            height=30, pos=(0, -80), units='pix', color='lightgrey',
                            wrapWidth=cfg.SCREEN_RES[0] - 300).draw()
            visual.TextStim(self.win, text="Drücken Sie die LEERTASTE, um zu beginnen",
                            height=34, pos=(0, -200), units='pix', color='white').draw()
            self.win.flip()
            event.waitKeys(keyList=['space'])

        results = {k: [] for k in ('array', 'target_present', 'response', 'correct',
                                   'rt', 'timed_out', 'array_onset', 'array_duration',
                                   'fixation_dur', 'feedback_dur')}
        probes = {'time': [], 'response': [], 'rt': []}

        self.sender.send(lsl=f'event,block_start,{self.name}',
                         titta=f'block_start_{self.name}',
                         prolab_label=f'block_start_{self.name}', prolab_code='11')

        block_timer     = core.Clock()
        last_probe_time = 0
        array_num       = 0

        while block_timer.getTime() < block_duration:
            if event.getKeys(['escape']):
                return self._abort()

            last_probe_time = self._run_probe_if_due(block_timer, last_probe_time, probes)

            array_duration = array_dur_fn()
            if block_timer.getTime() + array_duration + cfg.FEEDBACK_DURATION > block_duration:
                break

            array_onset    = block_timer.getTime()
            target_present = random.random() < cfg.SCANNING_TARGET_PROBABILITY
            shape_stims, dot_stims, _ = generate_shape_array(
                self.win, cfg.SCANNING_GRID_SIZE, cfg.SCANNING_TARGET_SHAPE,
                cfg.SCANNING_DISTRACTOR_SHAPES, target_present, cfg.SCANNING_FIGURE_SIZE, spacing)

            # Fixation
            for _ in range(int(0.5 * 60)):
                self.stimuli['fixation'].draw()
                self.win.flip()

            self.sender.send(
                lsl=f'event,array_start,{self.name},{array_num},{target_present}',
                titta=f'array_start_{self.name}_array_{array_num}_target_{target_present}',
                prolab_label=f'array_{array_num}', prolab_code='11')

            event.clearEvents()
            array_timer           = core.Clock()
            user_response, rt     = None, None
            timed_out             = False

            while array_timer.getTime() < array_duration and user_response is None:
                for s in shape_stims: s.draw()
                for d in dot_stims:
                    if d is not None: d.draw()
                self.stimuli['text'].text   = f"[{cfg.SCANNING_YES_KEY.upper()}] Vorhanden  |  [{cfg.SCANNING_NO_KEY.upper()}] Nicht vorhanden"
                self.stimuli['text'].pos    = (0, -cfg.SCREEN_RES[1] / 2 + 50)
                self.stimuli['text'].height = 30
                self.stimuli['text'].draw()
                self.win.flip()

                for k, t in event.getKeys(
                        keyList=[cfg.SCANNING_YES_KEY, cfg.SCANNING_NO_KEY, 'escape'],
                        timeStamped=array_timer):
                    if k == 'escape':           return self._abort()
                    elif user_response is None: user_response, rt = k, t

            if user_response is None:
                timed_out, rt = True, array_duration

            correct = (user_response == cfg.SCANNING_YES_KEY and     target_present) or \
                      (user_response == cfg.SCANNING_NO_KEY  and not target_present)

            if correct and not self.is_stress:
                self.stimuli['text'].text, self.stimuli['text'].color = "✓ richtig", 'green'
            elif correct:
                self.stimuli['text'].text, self.stimuli['text'].color = " ", ' '
            elif timed_out:
                self.stimuli['text'].text, self.stimuli['text'].color = "⏱ zu langsam!", 'orange'
            else:
                self.stimuli['text'].text, self.stimuli['text'].color = "✗ falsch", 'red'

            self.stimuli['text'].pos    = (0, 0)
            self.stimuli['text'].height = 70
            self.stimuli['text'].draw()
            self.win.flip()
            core.wait(cfg.FEEDBACK_DURATION)
            self.stimuli['text'].color  = 'white'
            self.stimuli['text'].height = 40
            self.stimuli['text'].pos    = (0, 0)

            self.sender.send(
                lsl=f'event,array_end,{self.name},{array_num},{user_response},{correct}',
                titta=f'array_end_{self.name}_array_{array_num}_resp_{user_response}_correct_{correct}')

            results['array'].append(array_num)
            results['target_present'].append(target_present)
            results['response'].append(user_response or 'none')
            results['correct'].append(correct)
            results['rt'].append(rt)
            results['timed_out'].append(timed_out)
            results['array_onset'].append(array_onset)
            results['array_duration'].append(array_duration)
            results['fixation_dur'].append(0.5)
            results['feedback_dur'].append(cfg.FEEDBACK_DURATION)

            array_num += 1

            for _ in range(int(0.5 * 60)):
                self.stimuli['fixation'].draw()
                self.win.flip()

        self.sender.send(lsl=f'event,block_end,{self.name}', titta=f'block_end_{self.name}')
        return results, probes
