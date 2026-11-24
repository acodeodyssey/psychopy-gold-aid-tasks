"""What a task declares about itself, so the GUI and the runner need no
task-specific code: its parameters, its image slots (a file, or a folder of
pictures) and its events (each an LSL message template, a numeric code and a
TTL value for BIOPAC, all editable in the GUI)."""

from dataclasses import dataclass, field
from pathlib import Path

STIMULI = Path(__file__).resolve().parent.parent / 'stimuli'   # the default pictures (stimuli/README.md)
IMAGE_SUFFIXES = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tif', '.tiff')


def frame_s(win) -> float:
    """The screen's frame period (PsychoPy measures it on opening the window)."""
    return getattr(win, 'monitorFramePeriod', None) or 1 / 60


def keep_showing(elapsed_s: float, until_s: float, frame: float) -> bool:
    """After a flip at elapsed_s: is the next flip (one frame later) still before
    until_s (half a frame tolerance)? So a step lasts round(duration / frame)
    frames and the next one starts on the flip nearest its time."""
    return elapsed_s + 1.5 * frame < until_s


def load_picture(path, size: int):
    """The picture fitted into size × size on a transparent square (PIL)."""
    from PIL import Image
    img = Image.open(path).convert('RGBA')
    img.thumbnail((size, size))
    square = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    square.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return square


def picture_files(folder) -> list:
    """The pictures in a folder (not its subfolders), sorted by name."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted((f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES),
                  key=lambda f: f.name.lower())


@dataclass(frozen=True)
class Param:
    key: str
    label: str
    kind: str                      # 'int' | 'float' | 'bool' | 'choice' | 'text'
    default: object
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple = ()
    help: str = ''

    def coerce(self, value):
        """value (e.g. text from an entry) as this parameter's type; ValueError if it doesn't fit."""
        if self.kind == 'bool':
            if isinstance(value, str):
                return value.strip().lower() in ('1', 'true', 'ja', 'yes', 'on')
            return bool(value)
        if self.kind == 'choice':
            if value not in self.choices:
                raise ValueError(f'{self.label}: one of {", ".join(self.choices)}')
            return value
        if self.kind == 'text':
            return str(value)
        number = int(float(value)) if self.kind == 'int' else float(value)
        if self.minimum is not None and number < self.minimum:
            raise ValueError(f'{self.label}: at least {self.minimum:g}')
        if self.maximum is not None and number > self.maximum:
            raise ValueError(f'{self.label}: at most {self.maximum:g}')
        return number


@dataclass(frozen=True)
class ImageSlot:
    key: str
    label: str
    help: str = ''                 # what is drawn when no image is set
    kind: str = 'file'             # 'file' | 'folder' (a set of pictures)
    required: bool = False
    default: str = ''              # under stimuli/ ('' = none: the plain shape)

    def default_path(self) -> str:
        return str(STIMULI / self.default) if self.default else ''


@dataclass(frozen=True)
class Event:
    key: str
    label: str
    lsl: str                       # template: {trial}, {condition}, {side}, {rt} …
    code: int                      # numeric marker (e.g. for Tobii Pro Lab)
    ttl: int = 0                   # TTL value 1–255 for BIOPAC (0 = the event's place in the list)


@dataclass
class TaskSpec:
    name: str
    title: str
    description: str
    params: list = field(default_factory=list)
    images: list = field(default_factory=list)
    events: list = field(default_factory=list)
    placeholders: tuple = ()       # what an event's LSL template may contain
    check: object = None           # (config) -> [problems] the task adds (e.g. enough pictures)

    def param(self, key) -> Param:
        return next(p for p in self.params if p.key == key)

    def defaults(self) -> dict:
        return {p.key: p.default for p in self.params}

    def default_events(self) -> dict:
        """key → {lsl, code, ttl}; a TTL value left 0 is the event's place in the list (1, 2, …)."""
        return {e.key: {'lsl': e.lsl, 'code': e.code, 'ttl': e.ttl or i}
                for i, e in enumerate(self.events, start=1)}
