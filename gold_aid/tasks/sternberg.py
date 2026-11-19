"""Working memory: a Sternberg task after Wainstein et al. (2017), as set out
in "Neuropsych. Testungen" (13.11.2026):

  fixation 500 → stage 1 1500 → delay 500 → stage 2 1500 → delay 500 → stage 3 1500
  → delay 1500 → probe until the answer → feedback 1500 (✓ / ✗)

One of the three stages shows the picture to remember (variant 1/2/3: its place),
the other two a pattern — a picture that isn't in the trial, cut into tiles and
scrambled. Yes trials probe with the remembered picture, no trials with another
one. 40 trials, half yes half no, the places as even as possible, in random order.
Every picture is the picture to remember only once, a no trial's probe is a
picture never used otherwise, and the practice pictures (their own folder) never
come up in the test. Which pictures are suitable (familiar objects, one style,
no related ones, different colours) is the picture set's job; of the candidates
the patterns are taken from the ones whose colour differs most from the trial's
pictures. The probe's onset is marked on its own (pupil dilation after it).
"""

import random

from gold_aid.tasks.base import Event, ImageSlot, Param, TaskSpec, frame_s, keep_showing, picture_files

YES, NO = 'yes', 'no'
STAGES = (1, 2, 3)
KEYS = ('j', 'n', 'f', 'k', 'd', 'l', 'y', 'x', 'left', 'right', 'up', 'down')

SPEC = TaskSpec(
    name='sternberg',
    title='Sternberg (Arbeitsgedächtnis)',
    description='Ein Bild merken zwischen zwei Mustern, dann: war das Probe-Bild dabei? '
                '(Wainstein et al. 2017; Neuropsych. Testungen, 13.11.2026)',
    params=[
        Param('n_trials', 'Durchgänge', 'int', 40, 2, 500,
              help='halb Ja, halb Nein; Stellen 1/2/3 möglichst gleich oft'),
        Param('n_practice', 'Übungsdurchgänge', 'int', 6, 0, 60, help='aus dem Übungsordner'),
        Param('fixation_ms', 'Fixation (ms)', 'int', 500, 0, 10000),
        Param('stage_ms', 'Bild / Muster (ms)', 'int', 1500, 50, 10000),
        Param('delay_ms', 'Delay 1 und 2 (ms)', 'int', 500, 0, 10000),
        Param('last_delay_ms', 'Delay 3 (ms)', 'int', 1500, 0, 10000),
        Param('probe_timeout_ms', 'Probe höchstens (ms)', 'int', 0, 0, 60000, help='0 = bis zur Antwort'),
        Param('feedback_ms', 'Feedback (ms)', 'int', 1500, 0, 10000),
        Param('yes_key', 'Taste Ja', 'choice', 'j', choices=KEYS),
        Param('no_key', 'Taste Nein', 'choice', 'n', choices=KEYS),
        Param('picture_size_px', 'Bildgröße (px)', 'int', 400, 50, 2000),
        Param('pattern_tiles', 'Muster: Kacheln je Seite', 'int', 6, 2, 20,
              help='das Quellbild wird in n × n Kacheln zerschnitten und gemischt'),
        Param('background', 'Hintergrund', 'choice', 'grey', choices=('grey', 'black', 'white')),
        Param('instructions', 'Instruktion', 'text',
              'Du siehst nacheinander drei Bilder. Eines davon ist ein Gegenstand, die anderen sind Muster.\n\n'
              'Merke dir den Gegenstand.\n\n'
              'Am Ende kommt noch ein Bild: War es dabei? Ja: Taste J, Nein: Taste N.\n\n'
              'Weiter mit der Leertaste.'),
    ],
    images=[
        ImageSlot('pictures', 'Bilder (Test)', 'ein Ordner mit den Bildern', kind='folder', required=True,
                  default='sternberg/test'),
        ImageSlot('practice_pictures', 'Bilder (Übung)', 'ein Ordner, andere Bilder als im Test', kind='folder',
                  default='sternberg/practice'),
    ],
    events=[
        Event('task_start', 'Aufgabe Start', 'event,task_start,sternberg', 700),
        Event('task_end', 'Aufgabe Ende', 'event,task_end,sternberg', 701),
        Event('task_aborted', 'Aufgabe abgebrochen', 'event,task_aborted,sternberg', 702),
        Event('practice_start', 'Übung Start', 'event,practice_start,sternberg', 703),
        Event('practice_end', 'Übung Ende', 'event,practice_end,sternberg', 704),
        Event('fixation_on', 'Fixation', 'event,fixation_on,{trial},{condition},{position}', 710),
        Event('picture_on', 'Merkbild', 'event,picture_on,{trial},{stage},{picture}', 711),
        Event('pattern_on', 'Muster', 'event,pattern_on,{trial},{stage}', 712),
        Event('delay_on', 'Delay', 'event,delay_on,{trial},{stage}', 720),
        Event('probe_yes', 'Probe (Ja-Durchgang)', 'event,probe_on,{trial},yes,{probe}', 730),
        Event('probe_no', 'Probe (Nein-Durchgang)', 'event,probe_on,{trial},no,{probe}', 731),
        Event('response_correct', 'Antwort richtig', 'event,response,{trial},correct,{answer},{rt}', 740),
        Event('response_incorrect', 'Antwort falsch', 'event,response,{trial},incorrect,{answer},{rt}', 741),
        Event('response_timeout', 'Keine Antwort', 'event,response,{trial},timeout,,', 742),
        Event('feedback_correct', 'Feedback ✓', 'event,feedback_on,{trial},correct', 750),
        Event('feedback_incorrect', 'Feedback ✗', 'event,feedback_on,{trial},incorrect', 751),
    ],
    placeholders=('trial', 'condition', 'position', 'stage', 'picture', 'probe', 'answer', 'rt'),
)


def pictures_needed(n_trials: int) -> int:
    """One picture to remember per trial and a fresh probe per no trial."""
    return n_trials + n_trials // 2


def _check(cfg) -> list:
    p, out = cfg.params, []
    have = len(picture_files(cfg.images.get('pictures', '')))
    if have < pictures_needed(int(p['n_trials'])) + 2:
        out.append(f'Bilder (Test): {have} Bilder im Ordner, für {p["n_trials"]} Durchgänge braucht es '
                   f'mindestens {pictures_needed(int(p["n_trials"])) + 2}')
    if int(p['n_practice']) > 0:
        folder = cfg.images.get('practice_pictures', '')
        have = len(picture_files(folder))
        if not folder:
            out.append('Bilder (Übung): ein Ordner muss gesetzt sein (oder 0 Übungsdurchgänge)')
        elif have < pictures_needed(int(p['n_practice'])) + 2:
            out.append(f'Bilder (Übung): {have} Bilder, für {p["n_practice"]} Übungsdurchgänge braucht es '
                       f'mindestens {pictures_needed(int(p["n_practice"])) + 2}')
        else:
            test = {f.name.lower() for f in picture_files(cfg.images.get('pictures', ''))}
            same = sorted(f.name for f in picture_files(folder) if f.name.lower() in test)
            if same:
                out.append(f'Bilder (Übung): {", ".join(same[:5])} auch im Testordner')
    if p['yes_key'] == p['no_key']:
        out.append('Taste Ja und Taste Nein sind gleich')
    return out


SPEC.check = _check


# ── trials (pure) ───────────────────────────────────────────────────────────

def make_trials(n: int, pictures: list, rng: random.Random, colors: dict | None = None, prefix: str = '') -> list:
    """n trials over the picture names: half yes half no (the odd one random),
    the places 1/2/3 as even as possible within each, shuffled. Every picture
    is remembered once at most, a no trial's probe is never used elsewhere, and
    the two patterns come from pictures not in the trial (colours, if given,
    as far from the trial's as possible)."""
    if len(pictures) < pictures_needed(n) + 2:
        raise ValueError(f'{len(pictures)} Bilder, {pictures_needed(n) + 2} nötig')
    n_yes = n // 2 + (rng.random() < 0.5 if n % 2 else 0)
    cells = []
    for cond, count in ((YES, n_yes), (NO, n - n_yes)):
        places = list(STAGES) * (count // 3) + rng.sample(STAGES, count % 3)
        cells += [(cond, pos) for pos in places]
    rng.shuffle(cells)
    pool = list(pictures)
    rng.shuffle(pool)
    remembered, lures = pool[:n], iter(pool[n:])
    trials = []
    for k, ((cond, pos), picture) in enumerate(zip(cells, remembered)):
        probe = picture if cond == YES else next(lures)
        sources = pattern_sources([picture, probe], pictures, rng, colors)
        trials.append({'trial': f'{prefix}{k + 1}' if prefix else k + 1, 'condition': cond, 'position': pos,
                       'picture': picture, 'probe': probe, 'pattern_1': sources[0], 'pattern_2': sources[1]})
    return trials


def pattern_sources(in_trial: list, pictures: list, rng: random.Random, colors: dict | None,
                    k: int = 2, candidates: int = 8) -> list:
    """k pictures not in the trial for its patterns: of a random handful, the
    ones whose colour is farthest from the trial's pictures."""
    others = [p for p in pictures if p not in in_trial]
    picked = rng.sample(others, min(candidates, len(others)))
    if colors:
        def distance(name):
            return min(sum((a - b) ** 2 for a, b in zip(colors[name], colors[t])) for t in in_trial)
        picked.sort(key=distance, reverse=True)
    return picked[:k]


def score(trial: dict, answer: str | None) -> str:
    if answer is None:
        return 'timeout'
    return 'correct' if answer == trial['condition'] else 'incorrect'


# ── pictures (PIL) ──────────────────────────────────────────────────────────

def load_picture(path, size: int):
    """The picture fitted into size × size on a transparent square."""
    from PIL import Image
    img = Image.open(path).convert('RGBA')
    img.thumbnail((size, size))
    square = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    square.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return square


def mean_color(img) -> tuple:
    """The mean colour of what is drawn (not transparent, not near white)."""
    pixels = getattr(img, 'get_flattened_data', None) or img.getdata      # Pillow ≥ 12 / older (PsychoPy)
    data = [px[:3] for px in pixels() if px[3] > 128 and min(px[:3]) < 235]
    if not data:
        return (255.0, 255.0, 255.0)
    return tuple(sum(c[i] for c in data) / len(data) for i in range(3))


def make_pattern(img, tiles: int, rng: random.Random):
    """img cut into tiles × tiles squares, shuffled and each turned by a multiple of 90°."""
    from PIL import Image
    size = img.width - img.width % tiles
    img = img.crop((0, 0, size, size))
    step = size // tiles
    pieces = [img.crop((x * step, y * step, (x + 1) * step, (y + 1) * step))
              for y in range(tiles) for x in range(tiles)]
    rng.shuffle(pieces)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    for i, piece in enumerate(pieces):
        turned = piece.rotate(90 * rng.randrange(4))
        out.paste(turned, ((i % tiles) * step, (i // tiles) * step))
    return out


def prepare(folder, n: int, params: dict, rng: random.Random, prefix: str = ''):
    """The trials over a folder's pictures, and every picture / pattern they show, loaded."""
    files = {f.name: f for f in picture_files(folder)}
    size = params['picture_size_px']
    loaded = {name: load_picture(path, size) for name, path in files.items()}
    colors = {name: mean_color(img) for name, img in loaded.items()}
    trials = make_trials(n, sorted(files), rng, colors, prefix)
    for t in trials:
        for key in ('pattern_1', 'pattern_2'):
            t['_' + key] = make_pattern(loaded[t[key]], params['pattern_tiles'], rng)
    return trials, loaded


def stages(trial: dict) -> list:
    """What each stage shows: ('picture', name) at the trial's place, ('pattern', 1|2) at the others."""
    patterns = iter((1, 2))
    return [('picture', trial['picture']) if s == trial['position'] else ('pattern', next(patterns))
            for s in STAGES]


# ── the run ─────────────────────────────────────────────────────────────────

def run(win, params: dict, images: dict, events, rng: random.Random) -> list:
    from psychopy import core, event, visual

    size = params['picture_size_px']
    ink = 'black' if params['background'] != 'black' else 'white'
    arm = size * 0.06
    cross = visual.ShapeStim(win, vertices=((-arm, 0), (arm, 0), (0, 0), (0, arm), (0, -arm)), closeShape=False,
                             lineWidth=6, lineColor=ink, units='pix')
    check = visual.ShapeStim(win, vertices=((-size * .2, 0), (-size * .05, -size * .15), (size * .22, size * .18)),
                             closeShape=False, lineWidth=14, lineColor=ink, units='pix')
    s = size * .16
    wrong = visual.ShapeStim(win, vertices=((-s, -s), (s, s), (0, 0), (-s, s), (s, -s)), closeShape=False,
                             lineWidth=14, lineColor=ink, units='pix')
    picture = visual.ImageStim(win, size=(size, size), units='pix')
    text = visual.TextStim(win, height=32, units='pix', wrapWidth=win.size[0] * 0.7, color=ink)
    keys = [params['yes_key'], params['no_key']]
    frame = frame_s(win)

    def show_text(message):
        text.text = message
        text.draw()
        win.flip()
        return 'escape' not in event.waitKeys(keyList=['space', 'escape'])

    def hold(clock, until_ms, draw, ev=None, **fields):
        """Show draw() until the clock reaches until_ms; ev is sent on its first flip. False if aborted."""
        first = True
        while first or keep_showing(clock.getTime(), until_ms / 1000.0, frame):
            draw()
            if first and ev:
                win.callOnFlip(events.send, ev, **fields)
            win.flip()
            first = False
            if event.getKeys(keyList=['escape']):
                return False
        return True

    def one_trial(trial, loaded):
        fields = {k: trial[k] for k in ('trial', 'condition', 'position')}
        clock = core.Clock()
        win.callOnFlip(clock.reset)
        t = params['fixation_ms']
        if not hold(clock, t, cross.draw, 'fixation_on', **fields):
            return None
        for stage, (kind, which) in zip(STAGES, stages(trial)):
            picture.image = loaded[which] if kind == 'picture' else trial[f'_pattern_{which}']
            t += params['stage_ms']
            ev = 'picture_on' if kind == 'picture' else 'pattern_on'
            if not hold(clock, t, picture.draw, ev, stage=stage, picture=trial['picture'], **fields):
                return None
            t += params['delay_ms'] if stage < 3 else params['last_delay_ms']
            if not hold(clock, t, cross.draw, 'delay_on', stage=stage, **fields):
                return None
        # the probe, until the answer (or the timeout)
        picture.image = loaded[trial['probe']]
        picture.draw()
        rt_clock = core.Clock()
        win.callOnFlip(rt_clock.reset)
        win.callOnFlip(event.clearEvents)
        win.callOnFlip(events.send, f'probe_{trial["condition"]}', probe=trial['probe'], **fields)
        win.flip()
        answer = rt = None
        timeout = params['probe_timeout_ms'] / 1000.0
        while answer is None and (not timeout or rt_clock.getTime() < timeout):
            pressed = event.getKeys(keyList=keys + ['escape'], timeStamped=rt_clock)
            if pressed:
                key, rt = pressed[0]
                if key == 'escape':
                    return None
                answer = YES if key == params['yes_key'] else NO
            else:
                picture.draw()
                win.flip()
        outcome = score(trial, answer)
        events.send(f'response_{outcome}', answer=answer or '', rt=f'{rt:.3f}' if rt is not None else '', **fields)
        if params['feedback_ms'] > 0:
            feedback = check if outcome == 'correct' else wrong
            fb_clock = core.Clock()
            win.callOnFlip(fb_clock.reset)
            ev = 'feedback_correct' if outcome == 'correct' else 'feedback_incorrect'
            if not hold(fb_clock, params['feedback_ms'], feedback.draw, ev, **fields):
                return None
        result = {k: v for k, v in trial.items() if not k.startswith('_')}
        result.update(answer=answer or '', rt=round(rt, 4) if rt is not None else '', outcome=outcome)
        return result

    def block(trials, loaded, done):
        for trial in trials:
            result = one_trial(trial, loaded)
            if result is None:
                events.send('task_aborted')
                return False
            done.append(result)
        return True

    if not show_text(params['instructions']):
        events.send('task_aborted')
        return []
    if params['n_practice'] > 0:
        practice, loaded = prepare(images['practice_pictures'], params['n_practice'], params, rng, 'practice_')
        events.send('practice_start')
        if not block(practice, loaded, []):
            return []
        events.send('practice_end')
        if not show_text('Die Übung ist vorbei. Weiter mit der Leertaste.'):
            events.send('task_aborted')
            return []
    trials, loaded = prepare(images['pictures'], params['n_trials'], params, rng)
    events.send('task_start')
    done = []
    if not block(trials, loaded, done):
        return done
    events.send('task_end')
    show_text('Geschafft, vielen Dank!\n\nWeiter mit der Leertaste.')
    return done
