"""Anti-saccade task (Hallett 1978): a central fixation, then a stimulus left
or right — in an anti trial the participant looks at the mirrored position, in
a pro trial at the stimulus. The eye tracker measures the saccade; the task
sends a marker at every onset. Optionally a keyboard answer (← / →) for testing
without an eye tracker.

A trial: fixation (jittered) → gap (blank, 0 = none) → cue at ±eccentricity
(cue_ms) → optional target at the answer position (target_ms, 0 = none) →
inter-trial interval (jittered). In mixed blocks the fixation's colour says
pro or anti.

make_trials() is pure (testable without PsychoPy); run() draws them.
"""

import random

from gold_aid.tasks.base import Event, ImageSlot, Param, TaskSpec, frame_s, keep_showing

PRO, ANTI = 'pro', 'anti'
LEFT, RIGHT = 'left', 'right'

SPEC = TaskSpec(
    name='antisaccade',
    title='Anti-Sakkaden',
    description='Fixation, dann ein Reiz links oder rechts: bei Anti-Durchgängen auf die gespiegelte Position schauen.',
    params=[
        Param('mode', 'Modus', 'choice', 'anti', choices=('anti', 'pro', 'gemischt'),
              help='nur Anti-, nur Pro- oder gemischte Durchgänge'),
        Param('anti_proportion', 'Anteil Anti (gemischt)', 'float', 0.5, 0.0, 1.0),
        Param('n_trials', 'Durchgänge', 'int', 40, 1, 2000),
        Param('n_practice', 'Übungsdurchgänge', 'int', 4, 0, 100),
        Param('fixation_ms', 'Fixation (ms)', 'int', 1000, 0, 10000),
        Param('fixation_jitter_ms', 'Fixation ± (ms)', 'int', 500, 0, 5000),
        Param('gap_ms', 'Gap (ms)', 'int', 200, 0, 2000, help='leerer Bildschirm vor dem Reiz, 0 = kein Gap'),
        Param('cue_ms', 'Reiz-Dauer (ms)', 'int', 1000, 50, 10000),
        Param('target_ms', 'Ziel-Dauer (ms)', 'int', 0, 0, 10000,
              help='Ziel an der Antwortposition nach dem Reiz, 0 = kein Ziel'),
        Param('iti_ms', 'Pause zwischen Durchgängen (ms)', 'int', 1000, 0, 10000),
        Param('iti_jitter_ms', 'Pause ± (ms)', 'int', 200, 0, 5000),
        Param('eccentricity_px', 'Exzentrizität (px)', 'int', 400, 20, 2000),
        Param('stimulus_size_px', 'Reizgröße (px)', 'int', 80, 5, 1000),
        Param('background', 'Hintergrund', 'choice', 'black', choices=('black', 'grey', 'white')),
        Param('pro_color', 'Fixationsfarbe Pro', 'choice', 'green',
              choices=('green', 'red', 'blue', 'yellow', 'white')),
        Param('anti_color', 'Fixationsfarbe Anti', 'choice', 'red',
              choices=('green', 'red', 'blue', 'yellow', 'white')),
        Param('keyboard_response', 'Tastatur-Antwort (← / →)', 'bool', False,
              help='zum Testen ohne Eyetracker'),
        Param('instructions', 'Instruktion', 'text',
              'Schauen Sie auf das Kreuz in der Mitte.\n\n'
              'Erscheint ein Reiz, schauen Sie so schnell wie möglich auf die GEGENÜBERLIEGENDE Seite.\n\n'
              'Weiter mit der Leertaste.'),
    ],
    images=[
        ImageSlot('fixation', 'Fixation', 'ohne Bild: ein Kreuz'),
        ImageSlot('cue', 'Reiz', 'ohne Bild: ein weißer Kreis'),
        ImageSlot('target', 'Ziel', 'ohne Bild: ein weißes Quadrat'),
    ],
    events=[
        Event('task_start', 'Aufgabe Start', 'event,task_start,antisaccade', 500),
        Event('task_end', 'Aufgabe Ende', 'event,task_end,antisaccade', 501),
        Event('task_aborted', 'Aufgabe abgebrochen', 'event,task_aborted,antisaccade', 502),
        Event('practice_start', 'Übung Start', 'event,practice_start,antisaccade', 503),
        Event('practice_end', 'Übung Ende', 'event,practice_end,antisaccade', 504),
        Event('fixation_on', 'Fixation', 'event,fixation_on,{trial},{condition}', 510),
        Event('gap_on', 'Gap', 'event,gap_on,{trial}', 511),
        Event('cue_pro_left', 'Reiz Pro links', 'event,cue_on,{trial},pro,left', 520),
        Event('cue_pro_right', 'Reiz Pro rechts', 'event,cue_on,{trial},pro,right', 521),
        Event('cue_anti_left', 'Reiz Anti links', 'event,cue_on,{trial},anti,left', 522),
        Event('cue_anti_right', 'Reiz Anti rechts', 'event,cue_on,{trial},anti,right', 523),
        Event('target_on', 'Ziel', 'event,target_on,{trial},{side}', 530),
        Event('response_correct', 'Antwort richtig', 'event,response,{trial},correct,{rt}', 540),
        Event('response_incorrect', 'Antwort falsch', 'event,response,{trial},incorrect,{rt}', 541),
        Event('response_timeout', 'Keine Antwort', 'event,response,{trial},timeout', 542),
        Event('iti_on', 'Pause', 'event,iti_on,{trial}', 550),
    ],
    placeholders=('trial', 'condition', 'side', 'rt'),
)


def make_trials(params: dict, n: int, rng: random.Random) -> list:
    """n trials: condition and side balanced (as evenly as n allows) and shuffled,
    with their jittered durations in seconds."""
    mode = params['mode']
    if mode == 'gemischt':
        n_anti = round(n * params['anti_proportion'])
        conditions = [ANTI] * n_anti + [PRO] * (n - n_anti)
    else:
        conditions = [ANTI if mode == 'anti' else PRO] * n
    rng.shuffle(conditions)
    # sides balanced within each condition
    trials = []
    for cond in (PRO, ANTI):
        idx = [i for i, c in enumerate(conditions) if c == cond]
        sides = [LEFT, RIGHT] * (len(idx) // 2 + 1)
        sides = sides[:len(idx)]
        rng.shuffle(sides)
        trials += [(i, cond, s) for i, s in zip(idx, sides)]
    trials.sort()

    def jitter(mean_ms, plus_minus_ms):
        return max(0.0, (mean_ms + rng.uniform(-plus_minus_ms, plus_minus_ms)) / 1000.0)
    return [{
        'trial': k + 1,
        'condition': cond,
        'side': side,
        'answer_side': side if cond == PRO else (RIGHT if side == LEFT else LEFT),
        'fixation_s': jitter(params['fixation_ms'], params['fixation_jitter_ms']),
        'gap_s': params['gap_ms'] / 1000.0,
        'cue_s': params['cue_ms'] / 1000.0,
        'target_s': params['target_ms'] / 1000.0,
        'iti_s': jitter(params['iti_ms'], params['iti_jitter_ms']),
    } for k, (_, cond, side) in enumerate(trials)]


def score(trial: dict, key: str | None) -> str:
    """A keyboard answer: correct when it names the answer side."""
    if key is None:
        return 'timeout'
    return 'correct' if {'left': LEFT, 'right': RIGHT}.get(key) == trial['answer_side'] else 'incorrect'


def run(win, params: dict, images: dict, events, rng: random.Random) -> list:
    """Show the instructions, the practice trials and the trials; send the events;
    return one result row per (non-practice) trial. Escape aborts."""
    from psychopy import core, event, visual

    size = params['stimulus_size_px']
    ecc = params['eccentricity_px']

    def image_or(key, make):
        path = images.get(key)
        if path:
            return visual.ImageStim(win, image=path, size=size, units='pix')
        return make()

    def cross():
        return visual.ShapeStim(win, vertices='cross', size=size / 3, lineColor='white', fillColor='white',
                                units='pix')
    fixation = image_or('fixation', cross)
    cue = image_or('cue', lambda: visual.Circle(win, radius=size / 2, fillColor='white', lineColor='white',
                                                units='pix'))
    target = image_or('target', lambda: visual.Rect(win, width=size, height=size, fillColor='white',
                                                    lineColor='white', units='pix'))
    text = visual.TextStim(win, height=32, units='pix', wrapWidth=win.size[0] * 0.7, color='white')
    side_x = {LEFT: -ecc, RIGHT: ecc}

    def tint(stim, color):
        if hasattr(stim, 'color') and params['mode'] == 'gemischt':
            stim.color = color

    def show_text(message):
        text.text = message
        text.draw()
        win.flip()
        keys = event.waitKeys(keyList=['space', 'escape'])
        return 'escape' not in keys

    frame = frame_s(win)

    def phase(seconds, draw=(), on_flip=None):
        """Draw `draw` for `seconds` from its first flip; on_flip is sent with that flip. False if aborted."""
        clock = core.Clock()
        first = True
        while first or keep_showing(clock.getTime(), seconds, frame):
            for stim in draw:
                stim.draw()
            if first:
                win.callOnFlip(clock.reset)
                if on_flip:
                    win.callOnFlip(on_flip)
            win.flip()
            first = False
            if event.getKeys(keyList=['escape']):
                return False
        return True

    def one_trial(t):
        tint(fixation, params['pro_color'] if t['condition'] == PRO else params['anti_color'])
        if not phase(t['fixation_s'], [fixation], lambda: events.send('fixation_on', **t)):
            return None
        if t['gap_s'] > 0 and not phase(t['gap_s'], [], lambda: events.send('gap_on', **t)):
            return None
        cue.pos = (side_x[t['side']], 0)
        event.clearEvents()
        rt_clock = core.Clock()
        win.callOnFlip(rt_clock.reset)
        if not phase(t['cue_s'], [cue], lambda: events.send(f"cue_{t['condition']}_{t['side']}", **t)):
            return None
        key, rt = None, None
        if params['keyboard_response']:
            pressed = event.getKeys(keyList=['left', 'right'], timeStamped=rt_clock)
            if pressed:
                key, rt = pressed[0]
        if t['target_s'] > 0:
            target.pos = (side_x[t['answer_side']], 0)
            if not phase(t['target_s'], [target], lambda: events.send('target_on', **dict(t, side=t['answer_side']))):
                return None
        outcome = None
        if params['keyboard_response']:
            outcome = score(t, key)
            events.send(f'response_{outcome}', **dict(t, rt=f'{rt:.3f}' if rt is not None else ''))
        if not phase(t['iti_s'], [], lambda: events.send('iti_on', **t)):
            return None
        return dict(t, key=key, rt=rt, outcome=outcome)

    if not show_text(params['instructions']):
        events.send('task_aborted')
        return []
    if params['n_practice'] > 0:
        events.send('practice_start')
        for t in make_trials(params, params['n_practice'], rng):
            if one_trial(dict(t, trial=f"practice_{t['trial']}")) is None:
                events.send('task_aborted')
                return []
        events.send('practice_end')
        if not show_text('Die Übung ist vorbei. Weiter mit der Leertaste.'):
            events.send('task_aborted')
            return []
    events.send('task_start')
    results = []
    for t in make_trials(params, params['n_trials'], rng):
        row = one_trial(t)
        if row is None:
            events.send('task_aborted')
            return results
        results.append(row)
    events.send('task_end')
    show_text('Geschafft, vielen Dank!\n\nWeiter mit der Leertaste.')
    return results
