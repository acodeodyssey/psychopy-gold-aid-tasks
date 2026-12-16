"""GOLD-AID without PsychoPy: the CPT's trials, the configuration and its
checks, the markers and TTL pulses, run() against a small fake PsychoPy, and
the GUI (built hidden, never shown).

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
from gold_aid.tasks import cpt
from gold_aid.tasks import spec

CPT = spec('cpt').defaults()
ANIMALS = [f'tier{i:02d}.png' for i in range(20)]
PLANTS = [f'pflanze{i:02d}.png' for i in range(20)]


# ── CPT trials ──────────────────────────────────────────────────────────────

def _longest_run(seq):
    longest = run = 1
    for a, b in zip(seq, seq[1:]):
        run = run + 1 if a == b else 1
        longest = max(longest, run)
    return longest


def test_cpt_trials_follow_the_document():
    trials = cpt.make_trials(100, ANIMALS, PLANTS, random.Random(1))
    assert len(trials) == 300 and [t['trial'] for t in trials] == list(range(1, 301))
    assert Counter(t['condition'] for t in trials) == {cpt.GO: 100, cpt.NOGO: 100, cpt.IGNORE: 100}
    assert _longest_run([t['condition'] for t in trials]) <= 3
    for t in trials:
        cue_kind = 'tier' if t['condition'] in (cpt.GO, cpt.NOGO) else 'pflanze'
        target_kind = 'tier' if t['condition'] == cpt.GO else 'pflanze'
        assert t['cue'].startswith(cue_kind) and t['target'].startswith(target_kind)
        if t['condition'] != cpt.NOGO:
            assert t['cue'] != t['target']                       # two different pictures by default
    shown = Counter([t['cue'] for t in trials] + [t['target'] for t in trials])
    assert set(shown) == set(ANIMALS + PLANTS) and set(shown.values()) == {15}   # each picture 15 times


def test_cpt_pairs_of_one_picture_keep_the_count():
    trials = cpt.make_trials(100, ANIMALS, PLANTS, random.Random(2), same_picture=True)
    assert all(t['cue'] == t['target'] for t in trials if t['condition'] != cpt.NOGO)
    shown = Counter([t['cue'] for t in trials] + [t['target'] for t in trials])
    assert set(shown.values()) == {15}


def test_cpt_order_is_shuffled_and_the_run_limit_holds():
    a = [t['condition'] for t in cpt.make_trials(30, ANIMALS, PLANTS, random.Random(3), max_run=1)]
    b = [t['condition'] for t in cpt.make_trials(30, ANIMALS, PLANTS, random.Random(4), max_run=1)]
    assert a != b and _longest_run(a) == 1 and _longest_run(b) == 1
    unlimited = [t['condition'] for t in cpt.make_trials(30, ANIMALS, PLANTS, random.Random(5), max_run=0)]
    assert Counter(unlimited) == {cpt.GO: 30, cpt.NOGO: 30, cpt.IGNORE: 30}


def test_cpt_with_numbers_that_dont_divide_stays_within_one():
    trials = cpt.make_trials(7, ANIMALS[:4], PLANTS[:3], random.Random(6))
    animals = Counter(t[r] for t in trials for r in ('cue', 'target') if t[r].startswith('tier'))
    plants = Counter(t[r] for t in trials for r in ('cue', 'target') if t[r].startswith('pflanze'))
    assert max(animals.values()) - min(animals.values()) <= 1 and sum(animals.values()) == 21
    assert max(plants.values()) - min(plants.values()) <= 1 and sum(plants.values()) == 21


def test_cpt_practice_mixes_the_conditions():
    trials = cpt.practice_trials(8, ANIMALS, PLANTS, random.Random(7))
    counts = Counter(t['condition'] for t in trials)
    assert sum(counts.values()) == 8 and max(counts.values()) - min(counts.values()) <= 1
    assert trials[0]['trial'] == 'practice_1'


@pytest.mark.parametrize('condition, rt, outcome', [
    (cpt.GO, 0.45, 'hit'), (cpt.GO, None, 'miss'), (cpt.GO, 0.15, 'premature'),
    (cpt.NOGO, 0.6, 'commission'), (cpt.NOGO, None, 'correct_rejection'),
    (cpt.IGNORE, 0.3, 'ignore_press'), (cpt.IGNORE, None, 'ignore_correct'), (cpt.IGNORE, 0.1, 'premature'),
])
def test_cpt_scoring(condition, rt, outcome):
    assert cpt.score(condition, rt, 0.2) == outcome


def test_every_cpt_outcome_has_its_marker():
    keys = set(spec('cpt').default_events())
    outcomes = {o for pair in cpt.OUTCOMES.values() for o in pair} | {cpt.PREMATURE}
    assert {f'outcome_{o}' for o in outcomes} <= keys
    assert {f'target_{c}' for c in cpt.CONDITIONS} <= keys and {'cue_animal', 'cue_plant'} <= keys


def test_cpt_checks_its_folders_and_window(tmp_path):
    cfg = gc.default_config('cpt')
    assert gc.problems(cfg) == []
    cfg.images['animals'] = str(_pictures(tmp_path / 'one', 1))
    assert any('Tiere: 1 Bilder' in p for p in gc.problems(cfg))
    cfg.params['same_picture_pairs'] = True
    assert gc.problems(cfg) == []
    cfg.images['plants'] = cfg.images['animals']
    assert any('in beiden Ordnern' in p for p in gc.problems(cfg))
    cfg = gc.default_config('cpt')
    cfg.params.update(window_end_ms=2500)
    assert any('höchstens 2000 ms' in p for p in gc.problems(cfg))
    cfg.params.update(window_start_ms=900, window_end_ms=800)
    assert any('vor „bis“' in p for p in gc.problems(cfg))


# ── configuration ───────────────────────────────────────────────────────────

def test_the_defaults_are_fine_and_survive_a_round_trip(tmp_path):
    cfg = gc.default_config('cpt')
    assert gc.problems(cfg) == []
    cfg.params['n_per_condition'] = 12
    cfg.lsl['events']['task_start']['code'] = 77
    cfg.save(tmp_path / 'c.json')
    back = gc.load(tmp_path / 'c.json')
    assert back.params['n_per_condition'] == 12 and back.lsl['events']['task_start']['code'] == 77


def test_loading_an_old_file_fills_in_what_it_lacks(tmp_path):
    (tmp_path / 'old.json').write_text('{"task": "cpt", "params": {"n_per_condition": 5}}', encoding='utf-8')
    cfg = gc.load(tmp_path / 'old.json')
    assert cfg.params['n_per_condition'] == 5 and cfg.params['isi_ms'] == CPT['isi_ms']
    assert set(cfg.lsl['events']) == set(spec('cpt').default_events())


def test_a_file_of_an_unknown_task_is_refused_by_name(tmp_path):
    (tmp_path / 'old.json').write_text('{"task": "gibtsnicht"}', encoding='utf-8')
    with pytest.raises(ValueError, match='gibtsnicht'):
        gc.load(tmp_path / 'old.json')


def test_problems_are_named():
    cfg = gc.default_config('cpt')
    cfg.params['n_per_condition'] = 0
    cfg.images['animals'] = '/no/such/folder'
    cfg.lsl['events']['isi_on']['code'] = 810                                 # trial_start has 810
    cfg.lsl['events']['post_on']['lsl'] = 'event,post,{nope}'
    found = '\n'.join(gc.problems(cfg))
    assert 'Durchgänge' in found and '/no/such/folder' in found and '810' in found and 'nope' in found


def test_param_coercion():
    p = spec('cpt').param('isi_ms')
    assert p.coerce('1000') == 1000
    with pytest.raises(ValueError):
        p.coerce('50000')
    assert spec('cpt').param('same_picture_pairs').coerce('ja') is True


# ── markers ─────────────────────────────────────────────────────────────────

def test_markers_fill_their_placeholders_and_are_logged():
    sender = EventSender(gc.default_lsl('cpt'), dummy=True)
    assert sender.message('target_go', trial=3, picture='hund.png') == ('event,target_on,3,go,hund.png', 840)
    sender.send('outcome_hit', trial=4, rt='0.431')
    sender.send('cue_animal', trial=5, condition='go')                       # {picture} not given: empty
    assert [m for _, _, _, _, m in sender.log] == ['event,outcome,4,hit,0.431', 'event,cue_on,5,go,']
    assert [t for _, _, _, t, _ in sender.log] == [sender.events['outcome_hit']['ttl'],
                                                   sender.events['cue_animal']['ttl']]


# ── run() against a fake PsychoPy ───────────────────────────────────────────

class _FakePsychoPy:
    """Just enough of psychopy.visual/core/event: every flip is 1/60 s; a
    press is due at a time of the fake clock and is reported by the first
    getKeys after it."""

    def __init__(self):
        self.t = 0.0
        self.presses = []               # fake times (s) at which the key is pressed
        self.flips = []
        fake = self

        class Stim:
            def __init__(self, *a, **kw):
                self.pos, self.color, self.text, self.image = (0, 0), 'white', '', None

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

        def get_keys(keyList=None, timeStamped=None):
            due = [p for p in fake.presses if p <= fake.t]
            fake.presses = [p for p in fake.presses if p > fake.t]
            return [('space', p - timeStamped.start if timeStamped else p) for p in due]

        def clear_events():
            fake.presses = [p for p in fake.presses if p > fake.t]
        self.win = Win()
        self.visual = types.SimpleNamespace(ImageStim=Stim, ShapeStim=Stim, TextStim=Stim)
        self.core = types.SimpleNamespace(Clock=Clock, wait=lambda s: None)
        self.event = types.SimpleNamespace(waitKeys=lambda keyList=None: ['space'], getKeys=get_keys,
                                           clearEvents=clear_events)

    def install(self, monkeypatch):
        pkg = types.ModuleType('psychopy')
        pkg.visual, pkg.core, pkg.event = self.visual, self.core, self.event
        for name, mod in (('psychopy', pkg), ('psychopy.visual', self.visual), ('psychopy.core', self.core),
                          ('psychopy.event', self.event)):
            monkeypatch.setitem(sys.modules, name, mod)


def _timed(sender, fake):
    """Every marker with the fake time it went out at."""
    sent = []
    send = sender.send

    def timed(key, **fields):
        sent.append((key, fake.t, fields))
        send(key, **fields)
    sender.send = timed
    return sent


def _pictures(folder, n, prefix='p'):
    from PIL import Image, ImageDraw
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        img = Image.new('RGB', (120, 90), 'white')
        ImageDraw.Draw(img).ellipse((10, 10, 100, 80), fill=((i * 37) % 256, (i * 91) % 256, (i * 53) % 256))
        img.save(folder / f'{prefix}{i:03d}.png')
    return folder


def test_a_cpt_run_keeps_the_times_and_scores(monkeypatch, tmp_path):
    animals, plants = _pictures(tmp_path / 'tiere', 4, 't'), _pictures(tmp_path / 'pflanzen', 4, 'f')
    fake = _FakePsychoPy()
    fake.install(monkeypatch)
    sender = EventSender(gc.default_lsl('cpt'), dummy=True)
    sent = _timed(sender, fake)
    send = sender.send

    def press(key, **fields):         # go: press 400 ms after S2; every 2nd nogo: 600 ms; the 1st ignore: 100 ms
        send(key, **fields)
        if key.startswith('target_') and isinstance(fields['trial'], int):          # the test, not the practice
            trial, cond = fields['trial'], key[len('target_'):]
            if cond == 'go' or (cond == 'nogo' and trial % 2 == 0):
                fake.presses.append(fake.t + (0.4 if cond == 'go' else 0.6))
            elif cond == 'ignore' and not any(k == 'outcome_premature' for k, _, _ in sent):
                fake.presses.append(fake.t + 0.1)
    sender.send = press
    p = dict(CPT, n_per_condition=4, n_practice=3, picture_size_px=60)
    results = cpt.run(fake.win, p, {'animals': str(animals), 'plants': str(plants)}, sender, random.Random(8))
    assert len(results) == 12 and not any(str(r['trial']).startswith('practice') for r in results)
    keys = [k for k, _, _ in sent]
    assert keys[0] == 'practice_start' and 'practice_end' in keys and keys[-1] == 'task_end'
    main = sent[keys.index('task_start'):]
    for r in results:
        if r['condition'] == 'go':
            assert r['outcome'] == 'hit' and abs(r['rt'] - 0.4) <= 1 / 60 + 1e-9
    outcomes = Counter(r['outcome'] for r in results)
    assert outcomes['hit'] == 4 and outcomes['commission'] + outcomes['correct_rejection'] == 4
    assert outcomes['premature'] == 1 and outcomes['ignore_correct'] == 3
    assert outcomes['commission'] == sum(1 for r in results if r['condition'] == 'nogo' and r['trial'] % 2 == 0)
    # the timeline: S1 300, ISI 800, S2 1800, post 2300 ms after the trial's start; 3800 ms a trial
    starts = [t for k, t, _ in main if k == 'trial_start']
    assert all(abs((b - a) - 3.8) < 1e-6 for a, b in zip(starts, starts[1:]))
    for k, t, _ in main:
        offset = {'cue_animal': 0.3, 'cue_plant': 0.3, 'isi_on': 0.8, 'target_go': 1.8, 'target_nogo': 1.8,
                  'target_ignore': 1.8, 'post_on': 2.3}.get(k)
        if offset is not None:
            start = max(s for s in starts if s <= t)
            assert abs((t - start) - offset) <= 1 / 60 + 1e-9, k
    assert [k for k, _, _ in main].count('press') == sum(r['presses'] for r in results)


def test_a_press_before_s2_is_counted_apart(monkeypatch, tmp_path):
    animals, plants = _pictures(tmp_path / 'tiere', 3, 't'), _pictures(tmp_path / 'pflanzen', 3, 'f')
    fake = _FakePsychoPy()
    fake.install(monkeypatch)
    sender = EventSender(gc.default_lsl('cpt'), dummy=True)
    send = sender.send

    def press(key, **fields):
        send(key, **fields)
        if key == 'isi_on':
            fake.presses.append(fake.t + 0.2)                    # during the ISI
    sender.send = press
    results = cpt.run(fake.win, dict(CPT, n_per_condition=1), {'animals': str(animals), 'plants': str(plants)},
                      sender, random.Random(9))
    assert all(r['presses_before_s2'] == 1 and r['rt'] == '' for r in results)
    assert {r['outcome'] for r in results} <= {'miss', 'correct_rejection', 'ignore_correct'}
    assert [k for _, k, _, _, _ in sender.log].count('press_outside') == 3


def test_the_cpt_runs_with_its_default_pictures():
    cfg = gc.default_config('cpt')
    assert gc.problems(cfg) == []
    animals = [f.name for f in cpt.picture_files(cfg.images['animals'])]
    plants = [f.name for f in cpt.picture_files(cfg.images['plants'])]
    assert len(animals) == 20 and len(plants) == 20
    trials = cpt.make_trials(100, animals, plants, random.Random(10))
    assert set(Counter([t['cue'] for t in trials] + [t['target'] for t in trials]).values()) == {15}


# ── the GUI, built hidden ───────────────────────────────────────────────────

def test_the_gui_builds_collects_and_takes_lsl_codes(monkeypatch, tmp_path):
    tk = pytest.importorskip('tkinter')
    from gold_aid import gui
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'gold_aid_last.json').write_text('{"task": "gibtsnicht"}', encoding='utf-8')   # an unknown task
    monkeypatch.setattr(gui, 'LAST_CONFIG', tmp_path / 'gold_aid_last.json')
    monkeypatch.setattr(gui, 'list_screens', lambda: [(0, 'Bildschirm 1'), (1, 'Bildschirm 2')])
    monkeypatch.setattr(tk.Toplevel, 'grab_set', lambda self: None)
    try:
        app = gui.App()
    except tk.TclError as e:
        pytest.skip(f'no display: {e}')
    app.withdraw()
    try:
        assert app.task_box.get() == 'CPT (Go/NoGo mit Hinweisreiz)' and len(app.screens) == 2
        app.param_widgets['n_per_condition'].set('12')
        app.screen_box.current(1)
        cfg = app._collect()
        assert cfg.params['n_per_condition'] == 12 and cfg.screen == 1 and gc.problems(cfg) == []

        def take(lsl, ttl):
            app.cfg.lsl, app.cfg.ttl = lsl, ttl
        dialog = gui.LslCodesDialog(app, 'cpt', cfg.lsl, take, cfg.ttl)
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
        dialog = gui.LslCodesDialog(app, 'cpt', app.cfg.lsl, lambda lsl, ttl: None, app.cfg.ttl)
        dialog.withdraw()
        dialog.rows['task_end'][1].set('900')                    # the same code twice
        dialog.rows['task_end'][2].set('200')                    # the same TTL value twice
        dialog.apply()
        assert errors and '900' in errors[0][1] and 'TTL 200' in errors[0][1]
        dialog.destroy()

        app.image_vars['animals'].set(str(_pictures(tmp_path / 'tiere', 5, 't')))
        app.image_vars['plants'].set(str(_pictures(tmp_path / 'pflanzen', 5, 'f')))
        assert gc.problems(app._collect()) == []

        assert list(gui.TASKS) == ['cpt', 'sternberg', 'gap_overlap', 'antisaccade']
        for i, name in enumerate(gui.TASKS):                      # every task can be chosen and is ready to start
            app.task_box.current(i)
            app._task_changed()
            cfg = app._collect()
            assert cfg.task == name and gc.problems(cfg) == []
    finally:
        app.destroy()


# ── TTL (BIOPAC) ────────────────────────────────────────────────────────────

def test_every_event_has_its_own_ttl_value():
    ttls = [e['ttl'] for e in spec('cpt').default_events().values()]
    assert len(set(ttls)) == len(ttls) and all(1 <= t <= 255 for t in ttls)


def test_ttl_problems_are_named():
    cfg = gc.default_config('cpt')
    cfg.lsl['events']['isi_on']['ttl'] = 300
    cfg.lsl['events']['post_on']['ttl'] = cfg.lsl['events']['task_start']['ttl']
    cfg.ttl.update(backend='serial', baudrate='schnell')
    found = '\n'.join(gc.problems(cfg))
    assert '0–255' in found and f"TTL {cfg.lsl['events']['task_start']['ttl']}" in found and 'Baudrate' in found
    cfg = gc.default_config('cpt')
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
    sender = EventSender(gc.default_lsl('cpt'), dummy=True,
                         ttl={'backend': 'parallel', 'address': '0x378'})
    assert sender.ttl.backend == 'off'
    sender.send('task_start')
    assert sender.log[0][3] == sender.events['task_start']['ttl']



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
        app._watch(proc, log, 'CPT')
        assert errors and "No module named 'psychopy'" in errors[0][1]
        assert 'abgebrochen' in app.status.cget('text')
    finally:
        app.destroy()
