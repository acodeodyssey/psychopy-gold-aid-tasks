"""CPT: a cued Go/NoGo task after Münger et al. (2022), as set out in
"CPT_Aufgabe.docx" (Gold-Aid documents):

  blank 300 → S1 (cue) 500 → blank (ISI) 1000 → S2 (target) 500 → blank 1500   = 3800 ms

Each trial is a pair of pictures, animals and plants:

  go      animal → animal   press the key
  nogo    animal → plant    don't press
  ignore  plant  → plant    don't press

100 trials per condition (300), in pseudorandom order: no condition more than
`max_run` times in a row. Every picture comes up equally often (as far as the
numbers allow): with 20 animals, 20 plants and 300 trials each picture 15 times.
A press counts in the response window, 200–1500 ms after S2's onset; one before
200 ms is premature. No feedback.

Markers: every onset on its flip; a press when it is seen (the next frame); the
trial's outcome at its end.
"""

import random

from gold_aid.tasks.base import Event, ImageSlot, Param, TaskSpec, frame_s, keep_showing, load_picture, \
    picture_files

GO, NOGO, IGNORE = 'go', 'nogo', 'ignore'
CONDITIONS = (GO, NOGO, IGNORE)
ANIMAL, PLANT = 'animal', 'plant'
CUE = {GO: ANIMAL, NOGO: ANIMAL, IGNORE: PLANT}
TARGET = {GO: ANIMAL, NOGO: PLANT, IGNORE: PLANT}
# the outcome of a trial: (pressed in the window, not pressed)
OUTCOMES = {GO: ('hit', 'miss'), NOGO: ('commission', 'correct_rejection'), IGNORE: ('ignore_press', 'ignore_correct')}
PREMATURE = 'premature'
KEYS = ('space', 'j', 'f', 'k', 'd', 'n', 'return')

SPEC = TaskSpec(
    name='cpt',
    title='CPT (Go/NoGo mit Hinweisreiz)',
    description='Zwei Bilder nacheinander. Tier, dann Tier: Taste drücken. Tier, dann Pflanze, '
                'oder Pflanze, dann Pflanze: nichts drücken. (Münger et al. 2022; CPT_Aufgabe.docx)',
    params=[
        Param('n_per_condition', 'Durchgänge je Bedingung', 'int', 100, 1, 500,
              help='Go, NoGo und Ignore je so oft (100 → 300 Durchgänge, etwa 19 Minuten)'),
        Param('max_run', 'Höchstens gleiche Bedingung hintereinander', 'int', 3, 0, 50,
              help='Pseudorandomisierung; 0 = ohne Grenze'),
        Param('same_picture_pairs', 'Paare aus demselben Bild', 'bool', False,
              help='Go: zweimal dasselbe Tier, Ignore: zweimal dieselbe Pflanze (sonst zwei verschiedene)'),
        Param('n_practice', 'Übungsdurchgänge', 'int', 0, 0, 60,
              help='vor dem Test, nicht gewertet; mit denselben Bildern'),
        Param('blank_ms', 'Leer am Anfang (ms)', 'int', 300, 0, 10000),
        Param('cue_ms', 'S1 Hinweisreiz (ms)', 'int', 500, 16, 10000),
        Param('isi_ms', 'Leer zwischen S1 und S2 (ms)', 'int', 1000, 0, 10000),
        Param('target_ms', 'S2 Zielreiz (ms)', 'int', 500, 16, 10000),
        Param('post_ms', 'Leer bis Trialende (ms)', 'int', 1500, 0, 10000),
        Param('window_start_ms', 'Antwortfenster ab (ms nach S2)', 'int', 200, 0, 10000,
              help='ein Druck davor gilt als verfrüht'),
        Param('window_end_ms', 'Antwortfenster bis (ms nach S2)', 'int', 1500, 1, 10000,
              help='höchstens S2 + Leer bis Trialende'),
        Param('response_key', 'Taste', 'choice', 'space', choices=KEYS),
        Param('picture_size_px', 'Bildgröße (px)', 'int', 400, 50, 2000),
        Param('background', 'Hintergrund', 'choice', 'grey', choices=('grey', 'black', 'white')),
        Param('instructions', 'Instruktion', 'text',
              'Du siehst immer zwei Bilder nacheinander.\n\n'
              'Kommt zuerst ein Tier und danach wieder ein Tier: Drücke schnell die Leertaste.\n\n'
              'Bei allen anderen Bildern drückst du nichts.\n\n'
              'Weiter mit der Leertaste.'),
    ],
    images=[
        ImageSlot('animals', 'Tiere', 'ein Ordner mit den Tierbildern', kind='folder', required=True,
                  default='cpt/tiere'),
        ImageSlot('plants', 'Pflanzen', 'ein Ordner mit den Pflanzenbildern', kind='folder', required=True,
                  default='cpt/pflanzen'),
    ],
    events=[
        Event('task_start', 'Aufgabe Start', 'event,task_start,cpt', 800),
        Event('task_end', 'Aufgabe Ende', 'event,task_end,cpt', 801),
        Event('task_aborted', 'Aufgabe abgebrochen', 'event,task_aborted,cpt', 802),
        Event('practice_start', 'Übung Start', 'event,practice_start,cpt', 803),
        Event('practice_end', 'Übung Ende', 'event,practice_end,cpt', 804),
        Event('trial_start', 'Trialbeginn (leer)', 'event,trial_start,{trial},{condition}', 810),
        Event('cue_animal', 'S1 Tier', 'event,cue_on,{trial},{condition},{picture}', 820),
        Event('cue_plant', 'S1 Pflanze', 'event,cue_on,{trial},{condition},{picture}', 821),
        Event('isi_on', 'Leer zwischen S1 und S2', 'event,isi_on,{trial}', 830),
        Event('target_go', 'S2 Go (Tier → Tier)', 'event,target_on,{trial},go,{picture}', 840),
        Event('target_nogo', 'S2 NoGo (Tier → Pflanze)', 'event,target_on,{trial},nogo,{picture}', 841),
        Event('target_ignore', 'S2 Ignore (Pflanze → Pflanze)', 'event,target_on,{trial},ignore,{picture}', 842),
        Event('post_on', 'Leer bis Trialende', 'event,post_on,{trial}', 850),
        Event('press', 'Tastendruck nach S2', 'event,press,{trial},{condition},{rt}', 860),
        Event('press_outside', 'Tastendruck vor S2', 'event,press_outside,{trial},{condition}', 861),
        Event('outcome_hit', 'Ergebnis: Treffer (Go)', 'event,outcome,{trial},hit,{rt}', 870),
        Event('outcome_miss', 'Ergebnis: Auslassung (Go)', 'event,outcome,{trial},miss,', 871),
        Event('outcome_commission', 'Ergebnis: Fehlreaktion (NoGo)', 'event,outcome,{trial},commission,{rt}', 872),
        Event('outcome_correct_rejection', 'Ergebnis: richtig nicht gedrückt (NoGo)',
              'event,outcome,{trial},correct_rejection,', 873),
        Event('outcome_ignore_press', 'Ergebnis: Druck bei Ignore', 'event,outcome,{trial},ignore_press,{rt}', 874),
        Event('outcome_ignore_correct', 'Ergebnis: richtig nicht gedrückt (Ignore)',
              'event,outcome,{trial},ignore_correct,', 875),
        Event('outcome_premature', 'Ergebnis: verfrüht', 'event,outcome,{trial},premature,{rt}', 876),
    ],
    placeholders=('trial', 'condition', 'picture', 'rt'),
)


def _check(cfg) -> list:
    p, out = cfg.params, []
    same = SPEC.param('same_picture_pairs').coerce(p['same_picture_pairs'])
    for slot in SPEC.images:
        have = len(picture_files(cfg.images.get(slot.key, '')))
        need = 1 if same else 2
        if have < need:
            out.append(f'{slot.label}: {have} Bilder im Ordner, mindestens {need} nötig')
    animals = {f.name.lower() for f in picture_files(cfg.images.get('animals', ''))}
    plants = {f.name.lower() for f in picture_files(cfg.images.get('plants', ''))}
    if animals & plants:
        out.append(f'Tiere und Pflanzen: {", ".join(sorted(animals & plants)[:5])} in beiden Ordnern')
    if int(p['window_start_ms']) >= int(p['window_end_ms']):
        out.append('Antwortfenster: „ab“ muss vor „bis“ liegen')
    if int(p['window_end_ms']) > int(p['target_ms']) + int(p['post_ms']):
        out.append(f'Antwortfenster: „bis“ höchstens {int(p["target_ms"]) + int(p["post_ms"])} ms '
                   f'(S2 + Leer bis Trialende)')
    return out


SPEC.check = _check


# ── trials (pure) ───────────────────────────────────────────────────────────

def make_conditions(counts: dict, max_run: int, rng: random.Random, attempts: int = 1000) -> list:
    """Every condition as often as counts says, shuffled, none more than max_run
    times in a row (0 = no limit). Drawn condition by condition, weighted by
    what is left; a dead end starts over."""
    total = sum(counts.values())
    for _ in range(attempts):
        left, seq = dict(counts), []
        while len(seq) < total:
            blocked = seq[-1] if max_run and len(seq) >= max_run and len(set(seq[-max_run:])) == 1 else None
            options = [c for c in CONDITIONS if left.get(c) and c != blocked]
            if not options:
                break
            c = rng.choices(options, weights=[left[o] for o in options])[0]
            seq.append(c)
            left[c] -= 1
        if len(seq) == total:
            return seq
    raise ValueError(f'keine Reihenfolge mit höchstens {max_run} gleichen hintereinander')


def assign_pictures(conditions: list, animals: list, plants: list, rng: random.Random,
                    same_picture: bool = False, attempts: int = 200) -> list:
    """A cue and a target picture for each trial, every picture of a kind as
    often as the others (differing by one at most where the numbers don't
    divide). Two different pictures in a go or ignore pair, unless
    same_picture. Each slot takes one of the pictures used least so far; if
    that ends uneven (a pair's rule got in the way), it starts over."""
    best = None
    for _ in range(attempts):
        trials = [{'condition': c} for c in conditions]
        spread = 0
        for kind, pictures in ((ANIMAL, animals), (PLANT, plants)):
            count = {p: 0 for p in pictures}
            slots = []
            for i, c in enumerate(conditions):
                if same_picture and CUE[c] == TARGET[c] == kind:
                    slots.append((i, ('cue', 'target'), 2))
                else:
                    slots += [(i, (role,), 1) for role, of in (('cue', CUE), ('target', TARGET)) if of[c] == kind]
            rng.shuffle(slots)
            slots.sort(key=lambda s: -s[2])                     # pairs of one picture first
            for i, roles, weight in slots:
                t = trials[i]
                pair = CUE[t['condition']] == TARGET[t['condition']]
                other = t.get('target' if roles == ('cue',) else 'cue') if pair and len(roles) == 1 else None
                choices = [p for p in pictures if p != other] or list(pictures)
                low = min(count[p] for p in choices)
                picked = rng.choice([p for p in choices if count[p] == low])
                for role in roles:
                    t[role] = picked
                count[picked] += weight
            spread = max(spread, max(count.values()) - min(count.values()))
        if best is None or spread < best[0]:
            best = (spread, trials)
        if spread <= 1:
            break
    return best[1]


def make_trials(n_per_condition: int, animals: list, plants: list, rng: random.Random, max_run: int = 3,
                same_picture: bool = False, prefix: str = '') -> list:
    return _numbered(assign_pictures(make_conditions({c: n_per_condition for c in CONDITIONS}, max_run, rng),
                                     animals, plants, rng, same_picture), prefix)


def practice_trials(n: int, animals: list, plants: list, rng: random.Random, max_run: int = 3,
                    same_picture: bool = False) -> list:
    """n trials, the conditions as even as possible (the rest at random)."""
    counts = {c: n // 3 for c in CONDITIONS}
    for c in rng.sample(CONDITIONS, n % 3):
        counts[c] += 1
    conditions = make_conditions(counts, max_run, rng)
    return _numbered(assign_pictures(conditions, animals, plants, rng, same_picture), 'practice_')


def _numbered(trials: list, prefix: str) -> list:
    for k, t in enumerate(trials, start=1):
        t['trial'] = f'{prefix}{k}' if prefix else k
    return [{k: t[k] for k in ('trial', 'condition', 'cue', 'target')} for t in trials]


def score(condition: str, rt: float | None, window_start_s: float) -> str:
    """The outcome of a trial from its first press after S2 within the window
    (rt in s from S2's onset, None = none)."""
    if rt is not None and rt < window_start_s:
        return PREMATURE
    pressed, not_pressed = OUTCOMES[condition]
    return not_pressed if rt is None else pressed


# ── the run ─────────────────────────────────────────────────────────────────

def run(win, params: dict, images: dict, events, rng: random.Random) -> list:
    from psychopy import core, event, visual

    size = params['picture_size_px']
    ink = 'black' if params['background'] != 'black' else 'white'
    picture = visual.ImageStim(win, size=(size, size), units='pix')
    text = visual.TextStim(win, height=32, units='pix', wrapWidth=win.size[0] * 0.7, color=ink)
    key = params['response_key']
    frame = frame_s(win)
    files = {ANIMAL: {f.name: f for f in picture_files(images['animals'])},
             PLANT: {f.name: f for f in picture_files(images['plants'])}}
    loaded = {(kind, name): load_picture(path, size) for kind, named in files.items() for name, path in named.items()}
    window_start, window_end = params['window_start_ms'] / 1000.0, params['window_end_ms'] / 1000.0

    def show_text(message):
        text.text = message
        text.draw()
        win.flip()
        return 'escape' not in event.waitKeys(keyList=['space', 'escape'])

    def one_trial(trial):
        cond = trial['condition']
        fields = {'trial': trial['trial'], 'condition': cond}
        steps = [('blank', params['blank_ms'], None, 'trial_start', ''),
                 ('cue', params['cue_ms'], (CUE[cond], trial['cue']), f'cue_{CUE[cond]}', trial['cue']),
                 ('isi', params['isi_ms'], None, 'isi_on', ''),
                 ('target', params['target_ms'], (TARGET[cond], trial['target']), f'target_{cond}', trial['target']),
                 ('post', params['post_ms'], None, 'post_on', '')]
        clock = core.Clock()
        win.callOnFlip(clock.reset)
        win.callOnFlip(event.clearEvents)
        onset = {}
        presses = []                                     # (time on the trial clock, after S2)
        until = 0
        for name, duration, shown, ev, pic in steps:
            until += duration
            if duration <= 0:
                continue
            if shown is not None:
                picture.image = loaded[shown]
            first = True
            while first or keep_showing(clock.getTime(), until / 1000.0, frame):
                if shown is not None:
                    picture.draw()
                if first:
                    win.callOnFlip(events.send, ev, picture=pic, **fields)
                    win.callOnFlip(lambda n=name: onset.__setitem__(n, clock.getTime()))
                win.flip()
                first = False
                for k, t in event.getKeys(keyList=[key, 'escape'], timeStamped=clock):
                    if k == 'escape':
                        return None
                    after = 'target' in onset and t >= onset['target']
                    presses.append((t, after))
                    if after:
                        events.send('press', rt=f'{t - onset["target"]:.3f}', **fields)
                    else:
                        events.send('press_outside', **fields)
        s2 = onset['target']
        in_window = [t - s2 for t, after in presses if after and t - s2 <= window_end]
        rt = in_window[0] if in_window else None
        outcome = score(cond, rt, window_start)
        events.send(f'outcome_{outcome}', rt=f'{rt:.3f}' if rt is not None else '', **fields)
        result = dict(trial)
        result.update(rt=round(rt, 4) if rt is not None else '', outcome=outcome,
                      presses=len(presses), presses_before_s2=sum(1 for _, after in presses if not after))
        return result

    def block(trials, done):
        for trial in trials:
            result = one_trial(trial)
            if result is None:
                events.send('task_aborted')
                return False
            done.append(result)
        return True

    animals, plants = sorted(files[ANIMAL]), sorted(files[PLANT])
    same, max_run = params['same_picture_pairs'], params['max_run']
    if not show_text(params['instructions']):
        events.send('task_aborted')
        return []
    if params['n_practice'] > 0:
        events.send('practice_start')
        if not block(practice_trials(params['n_practice'], animals, plants, rng, max_run, same), []):
            return []
        events.send('practice_end')
        if not show_text('Die Übung ist vorbei. Weiter mit der Leertaste.'):
            events.send('task_aborted')
            return []
    trials = make_trials(params['n_per_condition'], animals, plants, rng, max_run, same)
    events.send('task_start')
    done = []
    if not block(trials, done):
        return done
    events.send('task_end')
    show_text('Geschafft, vielen Dank!\n\nWeiter mit der Leertaste.')
    return done
