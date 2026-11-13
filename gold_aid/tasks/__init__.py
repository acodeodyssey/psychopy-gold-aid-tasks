"""The tasks the GUI offers: name → module with SPEC (what it declares) and
run(win, params, images, events, rng). A new task is a module here plus a line
in TASKS."""

from gold_aid.tasks import antisaccade, gap_overlap, sternberg

TASKS = {m.SPEC.name: m for m in (antisaccade, gap_overlap, sternberg)}


def spec(name):
    return TASKS[name].SPEC
