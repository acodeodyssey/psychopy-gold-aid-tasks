"""GOLD-AID without PsychoPy: the trials of every task, the configuration and
its checks, the markers and TTL pulses, run() against a small fake PsychoPy,
and the GUI (built hidden, never shown).

    python -m pytest tests/test_gold_aid.py -q
"""

import random
import sys
import types
from collections import Counter

import pytest

from gold_aid import config as gc
from gold_aid.events import EventSender
from gold_aid import ttl as gttl
from gold_aid.tasks import antisaccade as anti
from gold_aid.tasks import gap_overlap as gapo
from gold_aid.tasks import spec
from gold_aid.tasks import sternberg as stb

PARAMS = spec('antisaccade').defaults()


# ── trials ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('mode, anti_share', [('anti', 1.0), ('pro', 0.0), ('gemischt', 0.25)])
def test_conditions_and_sides_are_balanced(mode, anti_share):
    trials = anti.make_trials(dict(PARAMS, mode=mode, anti_proportion=0.25), 40, random.Random(1))
    assert [t['trial'] for t in trials] == list(range(1, 41))
    conds = Counter(t['condition'] for t in trials)
    assert conds[anti.ANTI] == round(40 * anti_share)
    for cond in (anti.PRO, anti.ANTI):
        sides = Counter(t['side'] for t in trials if t['condition'] == cond)
        assert abs(sides[anti.LEFT] - sides[anti.RIGHT]) <= 1


def test_the_answer_is_mirrored_in_anti_trials_only():
    for t in anti.make_trials(dict(PARAMS, mode='gemischt'), 50, random.Random(2)):
        mirrored = t['answer_side'] != t['side']
        assert mirrored == (t['condition'] == anti.ANTI)


def test_durations_jitter_within_their_range():
    p = dict(PARAMS, fixation_ms=1000, fixation_jitter_ms=500, iti_ms=800, iti_jitter_ms=200, gap_ms=200)
    trials = anti.make_trials(p, 200, random.Random(3))
    assert all(0.5 <= t['fixation_s'] <= 1.5 and 0.6 <= t['iti_s'] <= 1.0 and t['gap_s'] == 0.2 for t in trials)
    assert len({round(t['fixation_s'], 3) for t in trials}) > 50          # really jittered


def test_a_keyboard_answer_is_scored_against_the_answer_side():
    t = {'answer_side': anti.RIGHT}
    assert anti.score(t, 'right') == 'correct' and anti.score(t, 'left') == 'incorrect'
    assert anti.score(t, None) == 'timeout'


# ── configuration ───────────────────────────────────────────────────────────

def test_the_defaults_are_fine_and_survive_a_round_trip(tmp_path):
    cfg = gc.default_config('antisaccade')
    assert gc.problems(cfg) == []
    cfg.params['n_trials'] = 12
    cfg.lsl['events']['task_start']['code'] = 77
    cfg.save(tmp_path / 'c.json')
    back = gc.load(tmp_path / 'c.json')
    assert back.params['n_trials'] == 12 and back.lsl['events']['task_start']['code'] == 77


def test_loading_an_old_file_fills_in_what_it_lacks(tmp_path):
    (tmp_path / 'old.json').write_text('{"task": "antisaccade", "params": {"n_trials": 5}}', encoding='utf-8')
    cfg = gc.load(tmp_path / 'old.json')
    assert cfg.params['n_trials'] == 5 and cfg.params['gap_ms'] == PARAMS['gap_ms']
    assert set(cfg.lsl['events']) == set(spec('antisaccade').default_events())


def test_problems_are_named():
    cfg = gc.default_config('antisaccade')
    cfg.params['n_trials'] = 0
    cfg.images['cue'] = '/no/such/image.png'
    cfg.lsl['events']['gap_on']['code'] = 510                                 # fixation_on has 510
    cfg.lsl['events']['iti_on']['lsl'] = 'event,iti,{nope}'
    found = '\n'.join(gc.problems(cfg))
    assert 'Durchgänge' in found and 'image.png' in found and '510' in found and 'nope' in found


def test_param_coercion():
    p = spec('antisaccade').param('gap_ms')
    assert p.coerce('250') == 250
    with pytest.raises(ValueError):
        p.coerce('5000')
    assert spec('antisaccade').param('keyboard_response').coerce('ja') is True


# ── markers ─────────────────────────────────────────────────────────────────

def test_markers_fill_their_placeholders_and_are_logged():
    sender = EventSender(gc.default_lsl('antisaccade'), dummy=True)
    assert sender.message('cue_anti_left', trial=3) == ('event,cue_on,3,anti,left', 522)
    sender.send('response_correct', trial=4, rt='0.231')
    sender.send('target_on', trial=5)                                        # {side} not given: empty
    assert [m for _, _, _, _, m in sender.log] == ['event,response,4,correct,0.231', 'event,target_on,5,']
    assert [t for _, _, _, t, _ in sender.log] == [sender.events['response_correct']['ttl'],
                                                   sender.events['target_on']['ttl']]


# ── run() against a fake PsychoPy ───────────────────────────────────────────

class _FakePsychoPy:
    """Just enough of psychopy.visual/core/event: every flip is 1/60 s."""

    def __init__(self, keys=()):
        self.t = 0.0
        self.keys = list(keys)          # what getKeys answers for left/right, one per cue
        fake = self

        class Stim:
            def __init__(self, *a, **kw):
                self.pos, self.color, self.text = (0, 0), 'white', ''

            def draw(self):
                pass

        class Clock:
            def __init__(self):
                self.start = fake.t

            def getTime(self):
                return fake.t - self.start

            def reset(self):
                self.start = fake.t

        class Win:
            size = (1920, 1080)

            def __init__(self):
                self.pending = []

            def callOnFlip(self, fn, *args, **kwargs):
                self.pending.append(lambda: fn(*args, **kwargs))

            def flip(self):
                fake.t += 1 / 60
                fake.flips.append(fake.t)
                pending, self.pending = self.pending, []
                for fn in pending:
                    fn()

        class Sound:
            def __init__(self, *a, **kw):
                pass

            def play(self):
                fake.beeps.append(fake.t)

        def get_keys(keyList=None, timeStamped=None):
            if keyList and fake.keys and any(k in keyList for k in ('left', 'j')):
                return [(fake.keys.pop(0), 0.25)]
            return []
        self.flips, self.beeps = [], []
        self.win = Win()
        self.visual = types.SimpleNamespace(ImageStim=Stim, ShapeStim=Stim, Circle=Stim, Rect=Stim, TextStim=Stim)
        self.core = types.SimpleNamespace(Clock=Clock, wait=lambda s: None)
        self.event = types.SimpleNamespace(waitKeys=lambda keyList=None: ['space'], getKeys=get_keys,
                                           clearEvents=lambda: None)
        self.sound = types.SimpleNamespace(Sound=Sound)

    def install(self, monkeypatch):
        pkg = types.ModuleType('psychopy')
        pkg.visual, pkg.core, pkg.event, pkg.sound = self.visual, self.core, self.event, self.sound
        for name, mod in (('psychopy', pkg), ('psychopy.visual', self.visual), ('psychopy.core', self.core),
                          ('psychopy.event', self.event), ('psychopy.sound', self.sound)):
            monkeypatch.setitem(sys.modules, name, mod)


def test_a_run_sends_every_onset_in_order(monkeypatch):
    fake = _FakePsychoPy(keys=['left', 'right', 'right', 'left'])
    fake.install(monkeypatch)
    p = dict(PARAMS, mode='gemischt', n_trials=4, n_practice=2, keyboard_response=True, target_ms=100)
    sender = EventSender(gc.default_lsl('antisaccade'), dummy=True)
    results = anti.run(fake.win, p, {}, sender, random.Random(5))
    keys = [k for _, k, _, _, _ in sender.log]
    assert keys[0] == 'practice_start' and 'practice_end' in keys and keys[-1] == 'task_end'
    main = keys[keys.index('task_start') + 1:-1]
    assert main.count('fixation_on') == 4 and main.count('gap_on') == 4 and main.count('target_on') == 4
    assert sum(k.startswith('cue_') for k in main) == 4 and main.count('iti_on') == 4
    first = main[:6]
    assert first[0] == 'fixation_on' and first[1] == 'gap_on' and first[2].startswith('cue_')
    assert first[3] == 'target_on' and first[4].startswith('response_') and first[5] == 'iti_on'
    assert len(results) == 4 and all(r['outcome'] in ('correct', 'incorrect', 'timeout') for r in results)


# ── the GUI, built hidden ───────────────────────────────────────────────────

def test_the_gui_builds_collects_and_takes_lsl_codes(monkeypatch, tmp_path):
    tk = pytest.importorskip('tkinter')
    from gold_aid import gui
    monkeypatch.chdir(tmp_path)                                  # no gold_aid_last.json from elsewhere
    monkeypatch.setattr(gui, 'list_screens', lambda: [(0, 'Bildschirm 1'), (1, 'Bildschirm 2')])
    monkeypatch.setattr(tk.Toplevel, 'grab_set', lambda self: None)
    try:
        app = gui.App()
    except tk.TclError as e:
        pytest.skip(f'no display: {e}')
    app.withdraw()
    try:
        assert app.task_box.get() == 'Anti-Sakkaden' and len(app.screens) == 2
        app.param_widgets['n_trials'].set('12')
        app.screen_box.current(1)
        cfg = app._collect()
        assert cfg.params['n_trials'] == 12 and cfg.screen == 1 and gc.problems(cfg) == []

        def take(lsl, ttl):
            app.cfg.lsl, app.cfg.ttl = lsl, ttl
        dialog = gui.LslCodesDialog(app, 'antisaccade', cfg.lsl, take, cfg.ttl)
        dialog.withdraw()
        dialog.rows['task_start'][1].set('900')
        dialog.rows['task_start'][2].set('200')
        dialog.ttl_vars['backend'].set('parallel')
        dialog.ttl_vars['address'].set('0xD010')
        dialog.apply()
        assert app.cfg.lsl['events']['task_start']['code'] == 900
        assert app.cfg.lsl['events']['task_start']['ttl'] == 200
        assert app.cfg.ttl['backend'] == 'parallel' and app.cfg.ttl['address'] == '0xD010'

        errors = []
        monkeypatch.setattr(gui.messagebox, 'showerror', lambda *a, **kw: errors.append(a))
        dialog = gui.LslCodesDialog(app, 'antisaccade', app.cfg.lsl, lambda lsl, ttl: None, app.cfg.ttl)
        dialog.withdraw()
        dialog.rows['task_end'][1].set('900')                    # the same code twice
        dialog.rows['task_end'][2].set('200')                    # the same TTL value twice
        dialog.apply()
        assert errors and '900' in errors[0][1] and 'TTL 200' in errors[0][1]
        dialog.destroy()

        app.task_box.current(list(gui.TASKS).index('sternberg'))
        app._task_changed()
        app.image_vars['pictures'].set(str(_pictures(tmp_path / 'test', 70)))
        app.image_vars['practice_pictures'].set(str(_pictures(tmp_path / 'practice', 12, 'u')))
        assert gc.problems(app._collect()) == []
    finally:
        app.destroy()


# ── TTL (BIOPAC) ────────────────────────────────────────────────────────────

def test_every_event_has_its_own_ttl_value():
    for name in ('antisaccade', 'gap_overlap', 'sternberg'):
        ttls = [e['ttl'] for e in spec(name).default_events().values()]
        assert len(set(ttls)) == len(ttls) and all(1 <= t <= 255 for t in ttls)


def test_ttl_problems_are_named():
    cfg = gc.default_config('antisaccade')
    cfg.lsl['events']['gap_on']['ttl'] = 300
    cfg.lsl['events']['iti_on']['ttl'] = cfg.lsl['events']['task_start']['ttl']
    cfg.ttl.update(backend='serial', baudrate='schnell')
    found = '\n'.join(gc.problems(cfg))
    assert '0–255' in found and f"TTL {cfg.lsl['events']['task_start']['ttl']}" in found and 'Baudrate' in found
    cfg = gc.default_config('antisaccade')
    cfg.ttl.update(backend='parallel', address='LPT1')
    assert any('Adresse' in p for p in gc.problems(cfg))
    cfg.ttl['address'] = '0xD010'
    assert gc.problems(cfg) == []


def _wait_for(cond, timeout=1.0):
    import time
    end = time.time() + timeout
    while not cond() and time.time() < end:
        time.sleep(0.005)
    return cond()


def test_a_parallel_port_pulse_goes_back_to_zero(monkeypatch):
    written = []

    class Port:
        def __init__(self, address):
            written.append(('address', address))

        def setData(self, value):
            written.append(value)
    parallel = types.SimpleNamespace(ParallelPort=Port)
    pkg = types.ModuleType('psychopy')
    pkg.parallel = parallel
    monkeypatch.setitem(sys.modules, 'psychopy', pkg)
    monkeypatch.setitem(sys.modules, 'psychopy.parallel', parallel)
    out = gttl.TtlOutput({'backend': 'parallel', 'address': '0x378', 'pulse_ms': 5})
    out.pulse(17)
    out.pulse(0)                                                       # 0: nothing
    assert _wait_for(lambda: written[-1] == 0 and len(written) == 4)
    assert written == [('address', 0x378), 0, 17, 0]


def test_a_serial_module_gets_one_byte_per_value(monkeypatch):
    written = []

    class Serial:
        def __init__(self, port, baudrate, timeout=None):
            self.port = port

        def write(self, data):
            written.append(data)

        def close(self):
            written.append('closed')
    monkeypatch.setitem(sys.modules, 'serial', types.SimpleNamespace(Serial=Serial))
    out = gttl.TtlOutput({'backend': 'serial', 'port': 'COM4', 'pulse_ms': 5, 'reset_byte': False})
    out.pulse(255)
    out.close()
    assert written == [bytes([255]), 'closed']
    written.clear()
    out = gttl.TtlOutput({'backend': 'serial', 'port': 'COM4', 'pulse_ms': 5, 'reset_byte': True})
    out.pulse(3)
    out.close()                                                        # waits for the reset
    assert written == [bytes([3]), bytes([0]), 'closed']


def test_a_dummy_run_never_touches_the_ttl_hardware():
    sender = EventSender(gc.default_lsl('antisaccade'), dummy=True,
                         ttl={'backend': 'parallel', 'address': '0x378'})
    assert sender.ttl.backend == 'off'
    sender.send('task_start')
    assert sender.log[0][3] == sender.events['task_start']['ttl']


# ── gap / overlap ───────────────────────────────────────────────────────────

GAP = spec('gap_overlap').defaults()


def test_gap_overlap_trials_are_20_per_condition_10_per_side():
    trials = gapo.make_trials(20, random.Random(4))
    assert len(trials) == 60 and [t['trial'] for t in trials] == list(range(1, 61))
    cells = Counter((t['condition'], t['side']) for t in trials)
    assert set(cells.values()) == {10} and len(cells) == 6
    assert [t['condition'] for t in trials[:12]] != sorted(t['condition'] for t in trials[:12])  # mixed


def test_gap_overlap_timelines_are_the_documents():
    t = {'trial': 1, 'side': 'left'}
    assert gapo.timeline(dict(t, condition='gap'), GAP) == [
        (0, 1200, {'center'}, 'center_gap'), (1200, 1400, set(), 'gap_on'),
        (1400, 2400, {'target'}, 'target_gap_left'), (2400, 3400, set(), 'blank_on')]
    assert gapo.timeline(dict(t, condition='overlap'), GAP) == [
        (0, 1400, {'center'}, 'center_overlap'), (1400, 2400, {'center', 'target'}, 'target_overlap_left'),
        (2400, 3400, set(), 'blank_on')]
    assert gapo.timeline(dict(t, condition='overlap_tone', side='right'), GAP) == [
        (0, 1100, {'center'}, 'center_overlap_tone'), (1100, 1200, {'center', 'tone'}, 'tone_on'),
        (1200, 1400, {'center'}, None), (1400, 2400, {'center', 'target'}, 'target_overlap_tone_right'),
        (2400, 3400, set(), 'blank_on')]


def _timed(sender, fake):
    """sender.send, also noting the fake clock's time of each marker."""
    sent, send = [], sender.send

    def timed(key, **fields):
        sent.append((key, fake.t))
        send(key, **fields)
    sender.send = timed
    return sent


def test_a_gap_overlap_run_keeps_the_times(monkeypatch):
    fake = _FakePsychoPy()
    fake.install(monkeypatch)
    sender = EventSender(gc.default_lsl('gap_overlap'), dummy=True)
    sent = _timed(sender, fake)
    results = gapo.run(fake.win, dict(GAP, n_per_condition=2, n_practice=5), {}, sender, random.Random(6))
    assert len(results) == 6
    keys = [k for k, _ in sent]
    assert keys[0] == 'practice_start' and keys[-1] == 'task_end'
    assert keys.count('tone_on') == len(fake.beeps) and len(fake.beeps) >= 2
    frame = 1 / 60
    starts = [(k, t) for k, t in sent if k.startswith('center_')]
    for (key, t0), nxt in zip(starts, starts[1:] + [(None, None)]):
        trial = [(k, t) for k, t in sent if t >= t0 and (nxt[1] is None or t < nxt[1])]
        onsets = {k: round((t - t0) * 1000) for k, t in trial}
        target = next(v for k, v in onsets.items() if k.startswith('target_'))
        assert abs(target - 1400) <= frame * 500 and abs(onsets['blank_on'] - 2400) <= frame * 500
        if key == 'center_gap':
            assert abs(onsets['gap_on'] - 1200) <= frame * 500
        if key == 'center_overlap_tone':
            assert abs(onsets['tone_on'] - 1100) <= frame * 500
    trial_ends = [t for k, t in sent if k == 'blank_on']
    assert all(abs((b - a) - 3.4) < 0.02 for a, b in zip(trial_ends, trial_ends[1:]))   # 3400 ms per trial


# ── Sternberg ───────────────────────────────────────────────────────────────

STB = spec('sternberg').defaults()


def _pictures(folder, n, prefix='p'):
    from PIL import Image, ImageDraw
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        img = Image.new('RGB', (120, 90), 'white')
        ImageDraw.Draw(img).ellipse((10, 10, 100, 80), fill=((i * 37) % 256, (i * 91) % 256, (i * 53) % 256))
        img.save(folder / f'{prefix}{i:03d}.png')
    return folder


def test_sternberg_trials_follow_the_document():
    names = [f'b{i}.png' for i in range(62)]
    trials = stb.make_trials(40, names, random.Random(7))
    assert len(trials) == 40
    for cond in (stb.YES, stb.NO):
        places = Counter(t['position'] for t in trials if t['condition'] == cond)
        assert sum(places.values()) == 20 and max(places.values()) - min(places.values()) <= 1
    remembered = [t['picture'] for t in trials]
    lures = [t['probe'] for t in trials if t['condition'] == stb.NO]
    assert len(set(remembered)) == 40                                   # each only once to remember
    assert len(set(lures)) == 20 and not set(lures) & set(remembered)   # a fresh probe each no trial
    for t in trials:
        assert (t['probe'] == t['picture']) == (t['condition'] == stb.YES)
        assert t['pattern_1'] != t['pattern_2']
        assert not {t['pattern_1'], t['pattern_2']} & {t['picture'], t['probe']}
    with pytest.raises(ValueError):
        stb.make_trials(40, names[:50], random.Random(7))


def test_the_picture_sits_at_its_place_between_two_patterns():
    for pos in (1, 2, 3):
        shown = stb.stages({'position': pos, 'picture': 'apfel.png'})
        assert shown[pos - 1] == ('picture', 'apfel.png')
        assert [s for s in shown if s[0] == 'pattern'] == [('pattern', 1), ('pattern', 2)]


def test_patterns_come_from_the_most_different_colours():
    colors = {'rot': (250, 0, 0), 'rot2': (240, 10, 10), 'blau': (0, 0, 250), 'gruen': (0, 250, 0),
              'merk': (255, 5, 5)}
    picked = stb.pattern_sources(['merk'], list(colors), random.Random(1), colors)
    assert set(picked) == {'blau', 'gruen'}


def test_a_pattern_is_the_picture_scrambled():
    from PIL import Image, ImageDraw
    img = Image.new('RGBA', (120, 120), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((0, 0, 59, 119), fill=(200, 30, 30, 255))
    pattern = stb.make_pattern(img, 6, random.Random(2))

    def pixels(im):
        return list((getattr(im, 'get_flattened_data', None) or im.getdata)())
    assert pattern.size == img.size and sorted(pixels(pattern)) == sorted(pixels(img))
    assert pixels(pattern) != pixels(img)


def test_sternberg_checks_its_picture_folders(tmp_path):
    cfg = gc.default_config('sternberg')
    cfg.images['pictures'] = str(_pictures(tmp_path / 'test', 30))
    cfg.images['practice_pictures'] = str(_pictures(tmp_path / 'practice', 12, 'u'))
    found = '\n'.join(gc.problems(cfg))
    assert '30 Bilder' in found and '62' in found
    cfg.images['pictures'] = str(_pictures(tmp_path / 'test', 62))
    assert gc.problems(cfg) == []
    cfg.images['practice_pictures'] = str(_pictures(tmp_path / 'same', 12))   # p000… also in the test
    assert any('auch im Testordner' in p for p in gc.problems(cfg))
    cfg.params.update(n_practice=0, yes_key='n')
    assert gc.problems(cfg) == ['Taste Ja und Taste Nein sind gleich']


def test_a_sternberg_run_keeps_the_times_and_scores(monkeypatch, tmp_path):
    test, practice = _pictures(tmp_path / 'test', 10), _pictures(tmp_path / 'practice', 8, 'u')
    fake = _FakePsychoPy()
    fake.install(monkeypatch)
    sender = EventSender(gc.default_lsl('sternberg'), dummy=True)
    sent = _timed(sender, fake)
    send = sender.send

    def answer(key, **fields):                       # the right key for each probe, wrong for the 1st test trial
        send(key, **fields)
        if key.startswith('probe_'):
            right = 'j' if key == 'probe_yes' else 'n'
            fake.keys.append(right if fields['trial'] != 1 else {'j': 'n', 'n': 'j'}[right])
    sender.send = answer
    p = dict(STB, n_trials=4, n_practice=2, picture_size_px=60)
    results = stb.run(fake.win, p, {'pictures': str(test), 'practice_pictures': str(practice)}, sender,
                      random.Random(8))
    assert [r['outcome'] for r in results] == ['incorrect', 'correct', 'correct', 'correct']
    assert [r['answer'] == r['condition'] for r in results] == [False, True, True, True]
    assert [r['outcome'] for r in results].count('incorrect') == 1 and len(results) == 4
    assert all(r['rt'] == 0.25 for r in results) and not any(k.startswith('_') for k in results[0])
    keys = [k for k, _ in sent]
    assert keys.count('fixation_on') == 6 and keys.count('picture_on') == 6 and keys.count('pattern_on') == 12
    main = sent[[k for k, _ in sent].index('task_start'):]
    fixations = [t for k, t in main if k == 'fixation_on']
    probes = [t for k, t in main if k.startswith('probe_')]
    assert all(abs((b - a) - 7.5) < 1 / 60 for a, b in zip(fixations, probes))   # 500+3×1500+500+500+1500
    feedback = [t for k, t in main if k.startswith('feedback_')]
    assert all(abs((b - a) - 1.5) < 1 / 60 + 1e-9 for a, b in zip(feedback, fixations[1:]))
    assert [k for k, _ in main].count('feedback_incorrect') == 1


def test_every_task_runs_as_it_comes_with_its_default_pictures():
    for name in ('antisaccade', 'gap_overlap', 'sternberg'):
        assert gc.problems(gc.default_config(name)) == [], name
    cfg = gc.default_config('sternberg')
    trials, loaded = stb.prepare(cfg.images['pictures'], 40, dict(STB), random.Random(9))
    assert len(trials) == 40 and len(loaded) == 68
    practice = {f.name for f in stb.picture_files(cfg.images['practice_pictures'])}
    assert len(practice) == 12 and not practice & set(loaded)


def test_the_gui_shows_why_a_run_failed(monkeypatch, tmp_path):
    tk = pytest.importorskip('tkinter')
    import subprocess
    import tempfile
    from gold_aid import gui
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(gui, 'list_screens', lambda: [(0, 'Bildschirm 1')])
    try:
        app = gui.App()
    except tk.TclError as e:
        pytest.skip(f'no display: {e}')
    app.withdraw()
    errors = []
    monkeypatch.setattr(gui.messagebox, 'showerror', lambda *a, **kw: errors.append(a))
    monkeypatch.setattr(app, 'after', lambda ms, fn, *args: None)    # _watch is called by hand
    try:
        log = tempfile.TemporaryFile()
        proc = subprocess.Popen([sys.executable, '-c', "raise ModuleNotFoundError(\"No module named 'psychopy'\")"],
                                stderr=log)
        proc.wait()
        app._watch(proc, log, 'Sternberg')
        assert errors and "No module named 'psychopy'" in errors[0][1]
        assert 'abgebrochen' in app.status.cget('text')
    finally:
        app.destroy()
