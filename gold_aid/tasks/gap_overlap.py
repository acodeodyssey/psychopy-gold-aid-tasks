"""Saccade task, gap / overlap with and without a warning tone (after Kleberg,
Frick & Brocki 2020), as set out in "Neuropsych. Testungen" (13.11.2026):

  60 trials in random order: 20 gap still, 20 overlap still, 20 overlap with tone,
  the target 10× left and 10× right in each; practice trials first (≥ 5).
  A picture in the middle (a crab), the target at the screen's edge (a turtle;
  pictures after Hakvoort Schwerdtfeger et al. 2012).

  gap still          0–1200 crab | 1200–1400 blank | 1400–2400 turtle (crab gone) | 2400–3400 blank
  overlap still      0–1400 crab | 1400–2400 crab + turtle | 2400–3400 blank
  overlap with tone  0–1100 crab | 1100–1200 crab + beep | 1200–1400 crab | 1400–2400 crab + turtle
                     | 2400–3400 blank

The target always comes at 1400 ms. The fixed durations are the document's
("würde ich konstant halten" instead of Kleberg's 800–1700 ms / 120–200 ms);
all are parameters. The beep's loudness (65–75 dB in Kleberg) is set on the
playback device and checked with a sound level meter, not here.
"""

import random

from gold_aid.tasks.base import Event, ImageSlot, Param, TaskSpec, frame_s, keep_showing

GAP, OVERLAP, TONE = 'gap', 'overlap', 'overlap_tone'
CONDITIONS = (GAP, OVERLAP, TONE)
LEFT, RIGHT = 'left', 'right'

SPEC = TaskSpec(
    name='gap_overlap',
    title='Sakkaden Gap/Overlap (Kleberg)',
    description='Krabbe in der Mitte, Schildkröte links oder rechts am Rand: Gap still, Overlap still, '
                'Overlap mit Warnton (Neuropsych. Testungen, 13.11.2026).',
    params=[
        Param('n_per_condition', 'Durchgänge je Bedingung', 'int', 20, 2, 500,
              help='20 → 60 Durchgänge (je Bedingung zur Hälfte links, zur Hälfte rechts)'),
        Param('n_practice', 'Übungsdurchgänge', 'int', 6, 0, 60, help='mindestens 5; gleichmäßig über die Bedingungen'),
        Param('gap_ms', 'Gap: Lücke vor dem Ziel (ms)', 'int', 200, 0, 2000,
              help='Gap: die Krabbe verschwindet so lange vor dem Ziel (1400 − 200 = 1200 ms)'),
        Param('target_onset_ms', 'Zielbeginn (ms)', 'int', 1400, 100, 10000,
              help='in allen Bedingungen gleich; Overlap: Krabbe bis hierhin'),
        Param('target_ms', 'Ziel (ms)', 'int', 1000, 50, 10000),
        Param('blank_ms', 'Leer nach dem Ziel (ms)', 'int', 1000, 0, 10000),
        Param('tone_onset_ms', 'Ton-Beginn (ms)', 'int', 1100, 0, 10000),
        Param('tone_ms', 'Ton-Dauer (ms)', 'int', 100, 10, 2000),
        Param('tone_hz', 'Ton-Frequenz (Hz)', 'int', 1000, 100, 8000),
        Param('tone_volume', 'Ton-Lautstärke (0–1)', 'float', 1.0, 0.0, 1.0,
              help='65–75 dB am Ohr mit Schallpegelmesser einstellen'),
        Param('center_size_px', 'Größe Krabbe (px)', 'int', 150, 10, 1000),
        Param('target_size_px', 'Größe Schildkröte (px)', 'int', 150, 10, 1000),
        Param('target_margin_px', 'Abstand Ziel vom Rand (px)', 'int', 120, 0, 2000,
              help='Mitte der Schildkröte so weit vom linken bzw. rechten Bildschirmrand'),
        Param('background', 'Hintergrund', 'choice', 'grey', choices=('grey', 'black', 'white')),
        Param('instructions', 'Instruktion', 'text',
              'Schau auf die Krabbe in der Mitte.\n\n'
              'Wenn die Schildkröte erscheint, schau so schnell wie möglich zu ihr.\n\n'
              'Weiter mit der Leertaste.'),
    ],
    images=[
        ImageSlot('center', 'Mitte (Krabbe)', 'ohne Bild: ein Kreis', default='gap_overlap/krabbe.png'),
        ImageSlot('target', 'Ziel (Schildkröte)', 'ohne Bild: ein Quadrat', default='gap_overlap/schildkroete.png'),
    ],
    events=[
        Event('task_start', 'Aufgabe Start', 'event,task_start,gap_overlap', 600),
        Event('task_end', 'Aufgabe Ende', 'event,task_end,gap_overlap', 601),
        Event('task_aborted', 'Aufgabe abgebrochen', 'event,task_aborted,gap_overlap', 602),
        Event('practice_start', 'Übung Start', 'event,practice_start,gap_overlap', 603),
        Event('practice_end', 'Übung Ende', 'event,practice_end,gap_overlap', 604),
        Event('center_gap', 'Krabbe (Gap)', 'event,center_on,{trial},gap', 610),
        Event('center_overlap', 'Krabbe (Overlap)', 'event,center_on,{trial},overlap', 611),
        Event('center_overlap_tone', 'Krabbe (Overlap Ton)', 'event,center_on,{trial},overlap_tone', 612),
        Event('gap_on', 'Lücke', 'event,gap_on,{trial}', 615),
        Event('tone_on', 'Warnton', 'event,tone_on,{trial}', 616),
        Event('target_gap_left', 'Ziel Gap links', 'event,target_on,{trial},gap,left', 620),
        Event('target_gap_right', 'Ziel Gap rechts', 'event,target_on,{trial},gap,right', 621),
        Event('target_overlap_left', 'Ziel Overlap links', 'event,target_on,{trial},overlap,left', 622),
        Event('target_overlap_right', 'Ziel Overlap rechts', 'event,target_on,{trial},overlap,right', 623),
        Event('target_overlap_tone_left', 'Ziel Ton links', 'event,target_on,{trial},overlap_tone,left', 624),
        Event('target_overlap_tone_right', 'Ziel Ton rechts', 'event,target_on,{trial},overlap_tone,right', 625),
        Event('blank_on', 'Leer nach dem Ziel', 'event,blank_on,{trial}', 630),
    ],
    placeholders=('trial', 'condition', 'side'),
)


def make_trials(n_per_condition: int, rng: random.Random) -> list:
    """Every condition n_per_condition times, half left half right, shuffled together."""
    trials = []
    for cond in CONDITIONS:
        sides = [LEFT, RIGHT] * (n_per_condition // 2) + ([rng.choice((LEFT, RIGHT))] if n_per_condition % 2 else [])
        trials += [(cond, side) for side in sides]
    rng.shuffle(trials)
    return [{'trial': k + 1, 'condition': c, 'side': s} for k, (c, s) in enumerate(trials)]


def practice_trials(n: int, rng: random.Random) -> list:
    """n practice trials spread over the conditions and sides."""
    pool = [(c, s) for c in CONDITIONS for s in (LEFT, RIGHT)]
    rng.shuffle(pool)
    return [{'trial': f'practice_{k + 1}', 'condition': pool[k % len(pool)][0], 'side': pool[k % len(pool)][1]}
            for k in range(n)]


def timeline(trial: dict, p: dict) -> list:
    """The trial as (start_ms, end_ms, shown, event or None): shown is a set of
    'center' / 'target'; the beep is its own step (shown with the crab)."""
    t0, tgt = 0, p['target_onset_ms']
    end_target = tgt + p['target_ms']
    cond, side = trial['condition'], trial['side']
    target_event = f'target_{cond}_{side}'
    if cond == GAP:
        gap_start = tgt - p['gap_ms']
        steps = [(t0, gap_start, {'center'}, 'center_gap'),
                 (gap_start, tgt, set(), 'gap_on')]
        steps.append((tgt, end_target, {'target'}, target_event))
    elif cond == OVERLAP:
        steps = [(t0, tgt, {'center'}, 'center_overlap'),
                 (tgt, end_target, {'center', 'target'}, target_event)]
    else:
        on, off = p['tone_onset_ms'], p['tone_onset_ms'] + p['tone_ms']
        steps = [(t0, on, {'center'}, 'center_overlap_tone'),
                 (on, off, {'center', 'tone'}, 'tone_on'),
                 (off, tgt, {'center'}, None),
                 (tgt, end_target, {'center', 'target'}, target_event)]
    steps.append((end_target, end_target + p['blank_ms'], set(), 'blank_on'))
    return [s for s in steps if s[1] > s[0]]


def run(win, params: dict, images: dict, events, rng: random.Random) -> list:
    from psychopy import core, event, sound, visual

    def image_or(key, size, make):
        path = images.get(key)
        return visual.ImageStim(win, image=path, size=size, units='pix') if path else make()
    center = image_or('center', params['center_size_px'],
                      lambda: visual.Circle(win, radius=params['center_size_px'] / 2, fillColor='white',
                                            lineColor='white', units='pix'))
    target = image_or('target', params['target_size_px'],
                      lambda: visual.Rect(win, width=params['target_size_px'], height=params['target_size_px'],
                                          fillColor='white', lineColor='white', units='pix'))
    # stereo=True: PsychoPy's PTB backend only opens a stream itself with the channels given
    beep = sound.Sound(value=params['tone_hz'], secs=params['tone_ms'] / 1000.0, volume=params['tone_volume'],
                       stereo=True)
    text = visual.TextStim(win, height=32, units='pix', wrapWidth=win.size[0] * 0.7, color='white')
    edge_x = win.size[0] / 2 - params['target_margin_px']
    frame = frame_s(win)

    def show_text(message):
        text.text = message
        text.draw()
        win.flip()
        return 'escape' not in event.waitKeys(keyList=['space', 'escape'])

    def one_trial(trial):
        """The trial's steps on one clock from its first flip; False if aborted."""
        target.pos = (-edge_x if trial['side'] == LEFT else edge_x, 0)
        clock = core.Clock()
        win.callOnFlip(clock.reset)
        for start, end, shown, ev in timeline(trial, params):
            first = True
            while first or keep_showing(clock.getTime(), end / 1000.0, frame):
                if 'center' in shown:
                    center.draw()
                if 'target' in shown:
                    target.draw()
                if first:
                    if ev:
                        win.callOnFlip(events.send, ev, **trial)
                    if 'tone' in shown:
                        win.callOnFlip(beep.play)
                win.flip()
                first = False
                if event.getKeys(keyList=['escape']):
                    return False
        return True

    if not show_text(params['instructions']):
        events.send('task_aborted')
        return []
    if params['n_practice'] > 0:
        events.send('practice_start')
        for trial in practice_trials(params['n_practice'], rng):
            if not one_trial(trial):
                events.send('task_aborted')
                return []
        events.send('practice_end')
        if not show_text('Die Übung ist vorbei. Weiter mit der Leertaste.'):
            events.send('task_aborted')
            return []
    events.send('task_start')
    done = []
    for trial in make_trials(params['n_per_condition'], rng):
        if not one_trial(trial):
            events.send('task_aborted')
            return done
        done.append(dict(trial))
    events.send('task_end')
    show_text('Geschafft, vielen Dank!\n\nWeiter mit der Leertaste.')
    return done
