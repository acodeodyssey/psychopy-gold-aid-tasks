"""Setup GUI (tkinter): choose the task, set its parameters, its stimulus
images and the screen; the LSL codes in a window of their own. "Starten"
saves the configuration and runs the task in its own process (PsychoPy and
tkinter don't share a process well)."""

import copy
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from gold_aid.config import Config, default_config, default_lsl, load, problems
from gold_aid.screens import list_screens
from gold_aid.tasks import TASKS, spec

LAST_CONFIG = Path('gold_aid_last.json')
RUN_SCRIPT = Path(__file__).resolve().parent.parent / 'run_gold_aid.py'
IMAGE_TYPES = [('Bilder', '*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff'), ('Alle Dateien', '*.*')]


class Tooltip:
    """A parameter's help text while the mouse is over its label."""

    def __init__(self, widget, text):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind('<Enter>', self.show)
        widget.bind('<Leave>', self.hide)

    def show(self, _event=None):
        if self.tip or not self.text:
            return
        x, y = self.widget.winfo_rootx() + 16, self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f'+{x}+{y}')
        ttk.Label(self.tip, text=self.text, padding=(6, 3), relief='solid', borderwidth=1,
                  background='#ffffe0', wraplength=320).pack()

    def hide(self, _event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class LslCodesDialog(tk.Toplevel):
    """The LSL stream and, per event, its message and code. Changes count on
    "Übernehmen"; the main window's configuration is only changed then."""

    def __init__(self, master, task: str, lsl: dict, on_apply):
        super().__init__(master)
        self.title('LSL-Codes')
        self.transient(master)
        self.task, self.on_apply = task, on_apply
        self.lsl = copy.deepcopy(lsl)
        s = spec(task)

        top = ttk.Frame(self, padding=12)
        top.pack(fill='x')
        self.name_var = tk.StringVar(value=self.lsl['stream_name'])
        self.type_var = tk.StringVar(value=self.lsl['stream_type'])
        self.numeric_var = tk.BooleanVar(value=self.lsl.get('numeric_stream', True))
        ttk.Label(top, text='Stream-Name').grid(row=0, column=0, sticky='w')
        ttk.Entry(top, textvariable=self.name_var, width=28).grid(row=0, column=1, sticky='w', padx=6)
        ttk.Label(top, text='Typ').grid(row=0, column=2, sticky='w', padx=(12, 0))
        ttk.Entry(top, textvariable=self.type_var, width=14).grid(row=0, column=3, sticky='w', padx=6)
        ttk.Checkbutton(top, text='zusätzlich ein Stream mit den Zahlencodes', variable=self.numeric_var).grid(
            row=1, column=0, columnspan=4, sticky='w', pady=(6, 0))
        ttk.Label(top, foreground='grey', text='Platzhalter in Nachrichten: '
                  + '  '.join('{' + p + '}' for p in s.placeholders)).grid(row=2, column=0, columnspan=4,
                                                                           sticky='w', pady=(6, 0))

        table = ttk.Frame(self, padding=(12, 0))
        table.pack(fill='both', expand=True)
        for col, head in enumerate(('Ereignis', 'LSL-Nachricht', 'Code')):
            ttk.Label(table, text=head, font=('TkDefaultFont', 9, 'bold')).grid(row=0, column=col, sticky='w',
                                                                               padx=4, pady=(0, 4))
        self.rows = {}
        for r, ev in enumerate(s.events, start=1):
            current = self.lsl['events'][ev.key]
            msg, code = tk.StringVar(value=current['lsl']), tk.StringVar(value=str(current['code']))
            ttk.Label(table, text=ev.label).grid(row=r, column=0, sticky='w', padx=4, pady=1)
            ttk.Entry(table, textvariable=msg, width=46).grid(row=r, column=1, sticky='we', padx=4, pady=1)
            ttk.Entry(table, textvariable=code, width=7).grid(row=r, column=2, sticky='w', padx=4, pady=1)
            self.rows[ev.key] = (msg, code)
        table.columnconfigure(1, weight=1)

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill='x')
        ttk.Button(buttons, text='Standard', command=self.reset).pack(side='left')
        ttk.Button(buttons, text='Abbrechen', command=self.destroy).pack(side='right')
        ttk.Button(buttons, text='Übernehmen', command=self.apply).pack(side='right', padx=6)
        self.grab_set()

    def collect(self) -> dict:
        lsl = {'stream_name': self.name_var.get().strip(), 'stream_type': self.type_var.get().strip(),
               'numeric_stream': self.numeric_var.get(), 'events': {}}
        for key, (msg, code) in self.rows.items():
            text = code.get().strip()
            lsl['events'][key] = {'lsl': msg.get(), 'code': int(text) if text.lstrip('-').isdigit() else text}
        return lsl

    def reset(self):
        d = default_lsl(self.task)
        self.name_var.set(d['stream_name'])
        self.type_var.set(d['stream_type'])
        self.numeric_var.set(d['numeric_stream'])
        for key, (msg, code) in self.rows.items():
            msg.set(d['events'][key]['lsl'])
            code.set(str(d['events'][key]['code']))

    def apply(self):
        lsl = self.collect()
        check = default_config(self.task)
        check.lsl = lsl
        found = [p for p in problems(check) if p.startswith(tuple(lsl['events'])) or p.startswith('LSL')]
        if found:
            messagebox.showerror('LSL-Codes', '\n'.join(found), parent=self)
            return
        self.on_apply(lsl)
        self.destroy()


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title('GOLD-AID – Aufgaben')
        self.minsize(720, 560)
        self.cfg = load(LAST_CONFIG) if LAST_CONFIG.is_file() else default_config(next(iter(TASKS)))
        self.screens = []
        self._build()
        self._show(self.cfg)

    # ── layout ────────────────────────────────────────────────────────────

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill='both', expand=True)

        # 1 · task and participant
        head = ttk.LabelFrame(outer, text='Aufgabe', padding=8)
        head.pack(fill='x')
        self.task_var = tk.StringVar()
        self.task_box = ttk.Combobox(head, state='readonly', width=30,
                                     values=[spec(n).title for n in TASKS])
        self.task_box.grid(row=0, column=0, sticky='w')
        self.task_box.bind('<<ComboboxSelected>>', self._task_changed)
        ttk.Label(head, text='Teilnehmer-ID').grid(row=0, column=1, sticky='e', padx=(24, 6))
        self.participant_var = tk.StringVar()
        ttk.Entry(head, textvariable=self.participant_var, width=16).grid(row=0, column=2, sticky='w')
        self.description = ttk.Label(head, foreground='grey', wraplength=660)
        self.description.grid(row=1, column=0, columnspan=3, sticky='w', pady=(6, 0))

        # 2 · parameters
        self.params_frame = ttk.LabelFrame(outer, text='Parameter', padding=8)
        self.params_frame.pack(fill='x', pady=(10, 0))

        # 3 · stimulus images
        self.images_frame = ttk.LabelFrame(outer, text='Stimulusbilder', padding=8)
        self.images_frame.pack(fill='x', pady=(10, 0))

        # 4 · screen
        screen = ttk.LabelFrame(outer, text='Bildschirm', padding=8)
        screen.pack(fill='x', pady=(10, 0))
        self.screen_box = ttk.Combobox(screen, state='readonly', width=48)
        self.screen_box.grid(row=0, column=0, sticky='w')
        ttk.Button(screen, text='Neu erkennen', command=self._detect_screens).grid(row=0, column=1, padx=6)
        self.fullscreen_var = tk.BooleanVar()
        ttk.Checkbutton(screen, text='Vollbild', variable=self.fullscreen_var).grid(row=0, column=2, padx=6)

        # buttons — 5 · LSL codes in their own window
        buttons = ttk.Frame(outer)
        buttons.pack(fill='x', pady=(14, 0))
        ttk.Button(buttons, text='LSL-Codes …', command=self._open_lsl).pack(side='left')
        ttk.Button(buttons, text='Laden …', command=self._load).pack(side='left', padx=(12, 0))
        ttk.Button(buttons, text='Speichern …', command=self._save).pack(side='left', padx=6)
        ttk.Button(buttons, text='Starten', command=self._start).pack(side='right')
        self.dummy_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(buttons, text='Testlauf ohne LSL', variable=self.dummy_var).pack(side='right', padx=10)
        self.status = ttk.Label(outer, foreground='grey')
        self.status.pack(fill='x', pady=(8, 0))
        self._detect_screens()

    def _build_params(self, task: str):
        for child in self.params_frame.winfo_children():
            child.destroy()
        self.param_widgets = {}
        row = col = 0
        for p in spec(task).params:
            if p.kind == 'text':
                continue
            label = ttk.Label(self.params_frame, text=p.label)
            label.grid(row=row, column=col * 2, sticky='w', padx=(0 if col == 0 else 18, 6), pady=2)
            Tooltip(label, p.help)
            if p.kind == 'bool':
                var = tk.BooleanVar()
                widget = ttk.Checkbutton(self.params_frame, variable=var)
            elif p.kind == 'choice':
                var = tk.StringVar()
                widget = ttk.Combobox(self.params_frame, textvariable=var, values=list(p.choices),
                                      state='readonly', width=12)
            else:
                var = tk.StringVar()
                widget = ttk.Entry(self.params_frame, textvariable=var, width=10)
            widget.grid(row=row, column=col * 2 + 1, sticky='w', pady=2)
            self.param_widgets[p.key] = var
            col = (col + 1) % 2
            row += col == 0
        texts = [p for p in spec(task).params if p.kind == 'text']
        row += 1 if col else 0
        for p in texts:
            ttk.Label(self.params_frame, text=p.label).grid(row=row, column=0, sticky='nw', pady=(6, 2))
            box = tk.Text(self.params_frame, height=4, width=70, wrap='word')
            box.grid(row=row, column=1, columnspan=3, sticky='we', pady=(6, 2))
            self.param_widgets[p.key] = box
            row += 1

    def _build_images(self, task: str):
        for child in self.images_frame.winfo_children():
            child.destroy()
        self.image_vars, self.previews = {}, {}
        for r, slot in enumerate(spec(task).images):
            ttk.Label(self.images_frame, text=slot.label, width=10).grid(row=r, column=0, sticky='w', pady=2)
            var = tk.StringVar()
            ttk.Entry(self.images_frame, textvariable=var, width=52).grid(row=r, column=1, sticky='we', pady=2)
            ttk.Button(self.images_frame, text='Wählen …',
                       command=lambda v=var: self._choose_image(v)).grid(row=r, column=2, padx=4)
            ttk.Button(self.images_frame, text='×', width=2, command=lambda v=var: v.set('')).grid(row=r, column=3)
            preview = ttk.Label(self.images_frame, text=slot.help, foreground='grey')
            preview.grid(row=r, column=4, sticky='w', padx=8)
            var.trace_add('write', lambda *_a, v=var, p=preview, h=slot.help: self._preview(v, p, h))
            self.image_vars[slot.key] = var
        self.images_frame.columnconfigure(1, weight=1)

    # ── configuration ↔ widgets ──────────────────────────────────────────

    def _show(self, cfg: Config):
        self.cfg = cfg
        s = spec(cfg.task)
        self.task_box.set(s.title)
        self.description.config(text=s.description)
        self.participant_var.set(cfg.participant)
        self._build_params(cfg.task)
        for p in s.params:
            widget, value = self.param_widgets[p.key], cfg.params.get(p.key, p.default)
            if isinstance(widget, tk.Text):
                widget.delete('1.0', 'end')
                widget.insert('1.0', value)
            else:
                widget.set(value if p.kind != 'float' else f'{float(value):g}')
        self._build_images(cfg.task)
        for key, var in self.image_vars.items():
            var.set(cfg.images.get(key, ''))
        if self.screens:
            self.screen_box.current(min(int(cfg.screen), len(self.screens) - 1))
        self.fullscreen_var.set(bool(cfg.fullscreen))

    def _collect(self) -> Config:
        """The configuration as the widgets show it (the LSL part as the dialog set it)."""
        cfg = copy.deepcopy(self.cfg)
        cfg.participant = self.participant_var.get().strip()
        for p in spec(cfg.task).params:
            widget = self.param_widgets[p.key]
            raw = widget.get('1.0', 'end-1c') if isinstance(widget, tk.Text) else widget.get()
            try:
                cfg.params[p.key] = p.coerce(raw)
            except (ValueError, TypeError):
                cfg.params[p.key] = raw          # problems() names it
        cfg.images = {k: v.get().strip() for k, v in self.image_vars.items()}
        cfg.screen = self.screen_box.current() if self.screens else 0
        cfg.fullscreen = self.fullscreen_var.get()
        return cfg

    # ── actions ──────────────────────────────────────────────────────────

    def _task_changed(self, _event=None):
        name = list(TASKS)[self.task_box.current()]
        if name != self.cfg.task:
            self._show(default_config(name))

    def _detect_screens(self):
        self.screens = list_screens()
        self.screen_box.config(values=[label for _, label in self.screens])
        if self.screens:
            self.screen_box.current(min(int(getattr(self.cfg, 'screen', 0)), len(self.screens) - 1))

    def _choose_image(self, var):
        path = filedialog.askopenfilename(parent=self, title='Stimulusbild wählen', filetypes=IMAGE_TYPES)
        if path:
            var.set(path)

    def _preview(self, var, label, default_text):
        path = var.get().strip()
        if not path:
            label.config(image='', text=default_text)
            return
        try:
            from PIL import Image, ImageTk
            img = Image.open(path)
            img.thumbnail((40, 40))
            label.image = ImageTk.PhotoImage(img)
            label.config(image=label.image, text='')
        except Exception:
            label.config(image='', text='Bild nicht lesbar' if Path(path).exists() else 'Datei fehlt')

    def _open_lsl(self):
        def apply(lsl):
            self.cfg.lsl = lsl
            self.status.config(text='LSL-Codes übernommen')
        LslCodesDialog(self, self.cfg.task, self.cfg.lsl, apply)

    def _checked(self) -> Config | None:
        cfg = self._collect()
        found = problems(cfg)
        if found:
            messagebox.showerror('Konfiguration', '\n'.join(found), parent=self)
            return None
        return cfg

    def _save(self):
        cfg = self._checked()
        if cfg is None:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension='.json',
                                            initialfile=f'{cfg.task}_config.json',
                                            filetypes=[('Konfiguration', '*.json')])
        if path:
            cfg.save(path)
            self.status.config(text=f'Gespeichert: {path}')

    def _load(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[('Konfiguration', '*.json')])
        if not path:
            return
        try:
            self._show(load(path))
            self.status.config(text=f'Geladen: {path}')
        except Exception as e:
            messagebox.showerror('Laden', f'{path}:\n{e}', parent=self)

    def _start(self):
        cfg = self._checked()
        if cfg is None:
            return
        cfg.save(LAST_CONFIG)
        self.cfg = cfg
        cmd = [sys.executable, str(RUN_SCRIPT), '--run', str(LAST_CONFIG)] + (['--dummy'] if self.dummy_var.get() else [])
        subprocess.Popen(cmd)
        self.status.config(text=f'{spec(cfg.task).title} gestartet ({cfg.participant})')


def main():
    App().mainloop()
