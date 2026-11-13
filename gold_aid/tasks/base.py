"""What a task declares about itself, so the GUI and the runner need no
task-specific code: its parameters, its image slots and its events (each an
LSL message template and a numeric code, both editable in the GUI)."""

from dataclasses import dataclass, field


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


@dataclass(frozen=True)
class Event:
    key: str
    label: str
    lsl: str                       # template: {trial}, {condition}, {side}, {rt} …
    code: int                      # numeric marker (e.g. for Tobii Pro Lab)


@dataclass
class TaskSpec:
    name: str
    title: str
    description: str
    params: list = field(default_factory=list)
    images: list = field(default_factory=list)
    events: list = field(default_factory=list)
    placeholders: tuple = ()       # what an event's LSL template may contain

    def param(self, key) -> Param:
        return next(p for p in self.params if p.key == key)

    def defaults(self) -> dict:
        return {p.key: p.default for p in self.params}

    def default_events(self) -> dict:
        return {e.key: {'lsl': e.lsl, 'code': e.code} for e in self.events}
