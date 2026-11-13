"""GOLD-AID without PsychoPy: the anti-saccade trials, the configuration and
its checks, the markers, run() against a small fake PsychoPy, and the GUI
(built hidden, never shown).

    python -m pytest tests/test_gold_aid.py -q
"""

import random
import sys
import types
from collections import Counter

import pytest

from gold_aid import config as gc
from gold_aid.events import EventSender
from gold_aid.tasks import antisaccade as anti
from gold_aid.tasks import spec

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
    assert [m for _, _, _, m in sender.log] == ['event,response,4,correct,0.231', 'event,target_on,5,']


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

            def callOnFlip(self, fn):
                self.pending.append(fn)

            def flip(self):
                fake.t += 1 / 60
                pending, self.pending = self.pending, []
                for fn in pending:
                    fn()

        def get_keys(keyList=None, timeStamped=None):
            if keyList and 'left' in keyList and fake.keys:
                return [(fake.keys.pop(0), 0.25)]
            return []
        self.win = Win()
        self.visual = types.SimpleNamespace(ImageStim=Stim, ShapeStim=Stim, Circle=Stim, Rect=Stim, TextStim=Stim)
        self.core = types.SimpleNamespace(Clock=Clock, wait=lambda s: None)
        self.event = types.SimpleNamespace(waitKeys=lambda keyList=None: ['space'], getKeys=get_keys,
                                           clearEvents=lambda: None)

    def install(self, monkeypatch):
        pkg = types.ModuleType('psychopy')
        pkg.visual, pkg.core, pkg.event = self.visual, self.core, self.event
        for name, mod in (('psychopy', pkg), ('psychopy.visual', self.visual), ('psychopy.core', self.core),
                          ('psychopy.event', self.event)):
            monkeypatch.setitem(sys.modules, name, mod)


def test_a_run_sends_every_onset_in_order(monkeypatch):
    fake = _FakePsychoPy(keys=['left', 'right', 'right', 'left'])
    fake.install(monkeypatch)
    p = dict(PARAMS, mode='gemischt', n_trials=4, n_practice=2, keyboard_response=True, target_ms=100)
    sender = EventSender(gc.default_lsl('antisaccade'), dummy=True)
    results = anti.run(fake.win, p, {}, sender, random.Random(5))
    keys = [k for _, k, _, _ in sender.log]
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

        dialog = gui.LslCodesDialog(app, 'antisaccade', cfg.lsl, lambda lsl: setattr(app.cfg, 'lsl', lsl))
        dialog.withdraw()
        dialog.rows['task_start'][1].set('900')
        dialog.apply()
        assert app.cfg.lsl['events']['task_start']['code'] == 900

        errors = []
        monkeypatch.setattr(gui.messagebox, 'showerror', lambda *a, **kw: errors.append(a))
        dialog = gui.LslCodesDialog(app, 'antisaccade', app.cfg.lsl, lambda lsl: None)
        dialog.withdraw()
        dialog.rows['task_end'][1].set('900')                    # the same code twice
        dialog.apply()
        assert errors and '900' in errors[0][1]
        dialog.destroy()
    finally:
        app.destroy()
