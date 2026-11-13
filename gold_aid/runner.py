"""Run one configured task: the PsychoPy window on the chosen screen, the
markers, and the results (one CSV row per trial, plus every marker sent)."""

import csv
import random
import time
from pathlib import Path

from gold_aid.config import load, problems
from gold_aid.events import EventSender
from gold_aid.tasks import TASKS


def run(config_path, dummy: bool = False) -> Path | None:
    cfg = load(config_path)
    found = problems(cfg)
    if found:
        raise SystemExit('Die Konfiguration hat Fehler:\n  ' + '\n  '.join(found))
    task = TASKS[cfg.task]
    params = {p.key: p.coerce(cfg.params[p.key]) for p in task.SPEC.params}
    events = EventSender(cfg.lsl, dummy=dummy, ttl=cfg.ttl)

    from psychopy import core, visual
    win = visual.Window(screen=int(cfg.screen), fullscr=bool(cfg.fullscreen), units='pix',
                        color=params.get('background', 'black'), allowGUI=not cfg.fullscreen, checkTiming=False)
    win.mouseVisible = False
    try:
        results = task.run(win, params, cfg.images, events, random.Random())
    finally:
        win.close()
        events.close()
    out = save_results(cfg, results, events.log)
    core.quit()
    return out


def save_results(cfg, results: list, log: list) -> Path:
    stamp = time.strftime('%Y%m%d_%H%M%S')
    folder = Path(cfg.data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f'{cfg.task}_{cfg.participant}_{stamp}.csv'
    if results:
        with open(out, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(results[0]))
            w.writeheader()
            w.writerows(results)
    with open(folder / f'{cfg.task}_{cfg.participant}_{stamp}_events.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['time', 'event', 'code', 'ttl', 'message'])
        w.writerows(log)
    cfg.save(folder / f'{cfg.task}_{cfg.participant}_{stamp}_config.json')
    print(f'[DATA] {out}', flush=True)
    return out
