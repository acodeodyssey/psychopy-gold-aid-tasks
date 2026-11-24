"""One task configuration — what the GUI edits and the runner runs — saved as
JSON: the task, the participant, its parameters, its stimulus images, the
screen, the LSL stream with every event's message, code and TTL value, and the
TTL output (BIOPAC)."""

import json
import string
from dataclasses import asdict, dataclass, field
from pathlib import Path

from gold_aid.tasks import TASKS, spec
from gold_aid.ttl import default_ttl


@dataclass
class Config:
    task: str
    participant: str = 'p01'
    params: dict = field(default_factory=dict)
    images: dict = field(default_factory=dict)          # slot → file ('' = the default shape)
    screen: int = 0                                     # PsychoPy's screen index
    fullscreen: bool = True
    lsl: dict = field(default_factory=dict)             # stream_name, stream_type, numeric_stream, events
    ttl: dict = field(default_factory=default_ttl)      # the TTL output (ttl.py)
    data_dir: str = 'data'

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding='utf-8')


def default_config(task: str) -> Config:
    s = spec(task)
    return Config(task=task, params=s.defaults(), images={i.key: i.default_path() for i in s.images},
                  lsl=default_lsl(task))


def default_lsl(task: str) -> dict:
    return {'stream_name': 'GoldAid_Markers', 'stream_type': 'Markers', 'numeric_stream': True,
            'events': spec(task).default_events()}


def load(path) -> Config:
    """A saved configuration, completed with the task's defaults for anything it lacks
    (a parameter or event added to the task since it was saved)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('task') not in TASKS:
        raise ValueError(f'die Aufgabe {data.get("task")!r} gibt es nicht (mehr)')
    cfg = default_config(data['task'])
    for key in ('participant', 'screen', 'fullscreen', 'data_dir'):
        if key in data:
            setattr(cfg, key, data[key])
    cfg.params.update({k: v for k, v in data.get('params', {}).items() if k in cfg.params})
    cfg.images.update({k: v for k, v in data.get('images', {}).items() if k in cfg.images})
    lsl = data.get('lsl', {})
    cfg.lsl.update({k: v for k, v in lsl.items() if k != 'events'})
    cfg.ttl.update(data.get('ttl', {}))
    for key, ev in lsl.get('events', {}).items():
        if key in cfg.lsl['events']:
            cfg.lsl['events'][key].update(ev)
    return cfg


def template_fields(template: str) -> set:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def problems(cfg: Config) -> list:
    """What would stop the task from running as configured (empty = fine)."""
    s = spec(cfg.task)
    out = []
    for p in s.params:
        try:
            p.coerce(cfg.params.get(p.key, p.default))
        except (ValueError, TypeError) as e:
            out.append(str(e))
    for slot in s.images:
        path = cfg.images.get(slot.key, '')
        if not path:
            if slot.required:
                out.append(f'{slot.label}: {"ein Ordner" if slot.kind == "folder" else "ein Bild"} muss gesetzt sein')
        elif slot.kind == 'folder' and not Path(path).is_dir():
            out.append(f'{slot.label}: den Ordner {path} gibt es nicht')
        elif slot.kind == 'file' and not Path(path).is_file():
            out.append(f'{slot.label}: {path} gibt es nicht')
    codes, ttls = {}, {}
    for key, ev in cfg.lsl.get('events', {}).items():
        try:
            unknown = template_fields(ev['lsl']) - set(s.placeholders)
        except ValueError as e:
            out.append(f'{key}: LSL-Nachricht ungültig ({e})')
            continue
        if unknown:
            out.append(f'{key}: unbekannte Platzhalter {", ".join(sorted(unknown))} '
                       f'(erlaubt: {", ".join("{" + p + "}" for p in s.placeholders)})')
        if not isinstance(ev.get('code'), int):
            out.append(f'{key}: der Code muss eine ganze Zahl sein')
        elif ev['code'] in codes:
            out.append(f'{key}: Code {ev["code"]} hat schon {codes[ev["code"]]}')
        else:
            codes[ev['code']] = key
        ttl = ev.get('ttl', 0)
        if not isinstance(ttl, int) or not 0 <= ttl <= 255:
            out.append(f'{key}: der TTL-Wert muss 0–255 sein')
        elif ttl and ttl in ttls:
            out.append(f'{key}: TTL {ttl} hat schon {ttls[ttl]}')
        elif ttl:
            ttls[ttl] = key
    if cfg.ttl.get('backend') not in ('off', 'parallel', 'serial'):
        out.append('TTL: Ausgang muss off, parallel oder serial sein')
    if not str(cfg.ttl.get('pulse_ms', '')).replace('.', '', 1).isdigit():
        out.append('TTL: Pulsbreite in ms')
    if cfg.ttl.get('backend') == 'serial' and not isinstance(cfg.ttl.get('baudrate'), int):
        out.append('TTL: die Baudrate muss eine ganze Zahl sein')
    if cfg.ttl.get('backend') == 'parallel':
        try:
            int(str(cfg.ttl.get('address')), 0)
        except ValueError:
            out.append('TTL: Parallelport-Adresse als Zahl, z. B. 0x378')
    if s.check is not None and not out:
        out += s.check(cfg)
    if not cfg.lsl.get('stream_name'):
        out.append('LSL: der Stream braucht einen Namen')
    if not str(cfg.participant).strip():
        out.append('Teilnehmer-ID fehlt')
    return out
