"""Setup GUI (tkinter): choose the task, set its parameters, its stimulus
images and the screen; the markers (LSL codes, BIOPAC TTL values and the TTL
output) in a window of their own. "Starten"
saves the configuration and runs the task in its own process (PsychoPy and
tkinter don't share a process well)."""

import copy
import subprocess
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from gold_aid.config import Config, default_config, default_lsl, load, problems
from gold_aid.screens import list_screens
from gold_aid.tasks import TASKS, spec
from gold_aid.tasks.base import picture_files
from gold_aid.ttl import TtlOutput, default_ttl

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
    """The markers: the LSL stream, the TTL output (BIOPAC) and, per event, its
    LSL message, code and TTL value. Changes count on "Übernehmen" — then
    on_apply(lsl, ttl); the main window's configuration is only changed then."""

    def __init__(self, master, task: str, lsl: dict, on_apply, ttl: dict | None = None):
        super().__init__(master)
        self.title('Marker: LSL-Codes und TTL')
        self.transient(master)
        self.task, self.on_apply = task, on_apply
        self.lsl = copy.deepcopy(lsl)
        self.ttl = dict(default_ttl(), **(ttl or {}))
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
        self._build_ttl()

        table = ttk.Frame(self, padding=(12, 0))
        table.pack(fill='both', expand=True)
        for col, head in enumerate(('Ereignis', 'LSL-Nachricht', 'Code', 'TTL')):
            ttk.Label(table, text=head, font=('TkDefaultFont', 9, 'bold')).grid(row=0, column=col, sticky='w',
                                                                               padx=4, pady=(0, 4))
        self.rows = {}
        for r, ev in enumerate(s.events, start=1):
            current = self.lsl['events'][ev.key]
            msg, code = tk.StringVar(value=current['lsl']), tk.StringVar(value=str(current['code']))
            ttl = tk.StringVar(value=str(current.get('ttl', 0)))
            ttk.Label(table, text=ev.label).grid(row=r, column=0, sticky='w', padx=4, pady=1)
            ttk.Entry(table, textvariable=msg, width=46).grid(row=r, column=1, sticky='we', padx=4, pady=1)
            ttk.Entry(table, textvariable=code, width=7).grid(row=r, column=2, sticky='w', padx=4, pady=1)
            ttk.Entry(table, textvariable=ttl, width=5).grid(row=r, column=3, sticky='w', padx=4, pady=1)
            self.rows[ev.key] = (msg, code, ttl)
        table.columnconfigure(1, weight=1)

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill='x')
        ttk.Button(buttons, text='Standard', command=self.reset).pack(side='left')
        ttk.Button(buttons, text='Abbrechen', command=self.destroy).pack(side='right')
        ttk.Button(buttons, text='Übernehmen', command=self.apply).pack(side='right', padx=6)
        self.grab_set()

    def _build_ttl(self):
        box = ttk.LabelFrame(self, text='TTL-Ausgang (BIOPAC)', padding=8)
        box.pack(fill='x', padx=12, pady=(0, 10))
        self.ttl_vars = {k: tk.StringVar(value=str(self.ttl[k]))
                         for k in ('backend', 'address', 'port', 'baudrate', 'pulse_ms')}
        self.reset_var = tk.BooleanVar(value=bool(self.ttl['reset_byte']))
        ttk.Label(box, text='Ausgang').grid(row=0, column=0, sticky='w')
        ttk.Combobox(box, textvariable=self.ttl_vars['backend'], values=['off', 'parallel', 'serial'],
                     state='readonly', width=9).grid(row=0, column=1, sticky='w', padx=6)
        ttk.Label(box, text='Pulsbreite (ms)').grid(row=0, column=2, sticky='e', padx=(12, 0))
        ttk.Entry(box, textvariable=self.ttl_vars['pulse_ms'], width=6).grid(row=0, column=3, sticky='w', padx=6)
        ttk.Button(box, text='Testpuls (255)', command=self.test_pulse).grid(row=0, column=4, padx=(12, 0))
        ttk.Label(box, text='Parallelport-Adresse').grid(row=1, column=0, sticky='w', pady=(4, 0))
        ttk.Entry(box, textvariable=self.ttl_vars['address'], width=9).grid(
            row=1, column=1, sticky='w', padx=6, pady=(4, 0))
        ttk.Label(box, text='Seriell: Port').grid(row=1, column=2, sticky='e', padx=(12, 0), pady=(4, 0))
        ttk.Entry(box, textvariable=self.ttl_vars['port'], width=7).grid(
            row=1, column=3, sticky='w', padx=6, pady=(4, 0))
        ttk.Label(box, text='Baud').grid(row=1, column=4, sticky='e', pady=(4, 0))
        ttk.Entry(box, textvariable=self.ttl_vars['baudrate'], width=8).grid(
            row=1, column=5, sticky='w', padx=6, pady=(4, 0))
        ttk.Checkbutton(box, text='nach dem Puls 0 senden', variable=self.reset_var).grid(
            row=1, column=6, sticky='w', padx=(6, 0), pady=(4, 0))
        ttk.Label(box, foreground='grey', text='Parallel: z. B. 0x378 bzw. die Adresse der PCIe-Karte (Gerätemanager), '
                  'am BIOPAC über das STP100D. Seriell: ein TTL-Modul, das ein Byte je Wert ausgibt. '
                  'TTL 0 = für dieses Ereignis kein Puls.', wraplength=640).grid(
            row=2, column=0, columnspan=7, sticky='w', pady=(6, 0))

    def collect_ttl(self) -> dict:
        ttl = {k: v.get().strip() for k, v in self.ttl_vars.items()}
        ttl['reset_byte'] = self.reset_var.get()
        ttl['baudrate'] = _number(ttl['baudrate'])
        ttl['pulse_ms'] = _number(ttl['pulse_ms'])
        return ttl

    def test_pulse(self):
        """One pulse of 255 (every line high) through the output as set here, to see it in AcqKnowledge."""
        ttl = self.collect_ttl()
        if ttl['backend'] == 'off':
            messagebox.showinfo('TTL', 'Der Ausgang ist aus.', parent=self)
            return
        try:
            out = TtlOutput(ttl)
            out.pulse(255)
            out.close()
        except Exception as e:
            messagebox.showerror('TTL', f'Testpuls ging nicht:\n{e}', parent=self)
            return
        messagebox.showinfo('TTL', 'Testpuls 255 gesendet.', parent=self)

    def collect(self) -> dict:
        lsl = {'stream_name': self.name_var.get().strip(), 'stream_type': self.type_var.get().strip(),
               'numeric_stream': self.numeric_var.get(), 'events': {}}
        for key, (msg, code, ttl) in self.rows.items():
            lsl['events'][key] = {'lsl': msg.get(), 'code': _number(code.get()), 'ttl': _number(ttl.get())}
        return lsl

    def reset(self):
        d = default_lsl(self.task)
        self.name_var.set(d['stream_name'])
        self.type_var.set(d['stream_type'])
        self.numeric_var.set(d['numeric_stream'])
        for key, (msg, code, ttl) in self.rows.items():
            msg.set(d['events'][key]['lsl'])
            code.set(str(d['events'][key]['code']))
            ttl.set(str(d['events'][key]['ttl']))

    def apply(self):
        lsl, ttl = self.collect(), self.collect_ttl()
        check = default_config(self.task)
        check.lsl, check.ttl = lsl, ttl
        found = [p for p in problems(check) if p.startswith(tuple(lsl['events']) + ('LSL', 'TTL'))]
        if found:
            messagebox.showerror('Marker', '\n'.join(found), parent=self)
            return
        self.on_apply(lsl, ttl)
        self.destroy()


def _number(text: str):
    """An int from an entry's text, else the text as it is (problems() names it)."""
    text = str(text).strip()
    return int(text) if text.lstrip('-').isdigit() else text


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title('GOLD-AID – Aufgaben')
        self.minsize(720, 560)
        try:
            self.cfg = load(LAST_CONFIG) if LAST_CONFIG.is_file() else default_config(next(iter(TASKS)))
        except ValueError:                       # e.g. the last run was a task that has been removed
            self.cfg = default_config(next(iter(TASKS)))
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
        ttk.Button(buttons, text='Marker (LSL / TTL) …', command=self._open_lsl).pack(side='left')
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
            ttk.Label(self.images_frame, text=slot.label + (' *' if slot.required else ''),
                      width=18).grid(row=r, column=0, sticky='w', pady=2)
            var = tk.StringVar()
            ttk.Entry(self.images_frame, textvariable=var, width=52).grid(row=r, column=1, sticky='we', pady=2)
            ttk.Button(self.images_frame, text='Ordner …' if slot.kind == 'folder' else 'Wählen …',
                       command=lambda v=var, k=slot.kind: self._choose_image(v, k)).grid(row=r, column=2, padx=4)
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

    def _choose_image(self, var, kind='file'):
        if kind == 'folder':
            path = filedialog.askdirectory(parent=self, title='Bilderordner wählen')
        else:
            path = filedialog.askopenfilename(parent=self, title='Stimulusbild wählen', filetypes=IMAGE_TYPES)
        if path:
            var.set(path)

    def _preview(self, var, label, default_text):
        path = var.get().strip()
        if not path:
            label.config(image='', text=default_text)
            return
        if Path(path).is_dir():
            label.config(image='', text=f'{len(picture_files(path))} Bilder')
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
        def apply(lsl, ttl):
            self.cfg.lsl, self.cfg.ttl = lsl, ttl
            self.status.config(text=f'Marker übernommen (TTL: {ttl["backend"]})')
        LslCodesDialog(self, self.cfg.task, self.cfg.lsl, apply, self.cfg.ttl)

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
        log = tempfile.TemporaryFile()
        proc = subprocess.Popen(cmd, stderr=log)
        self.status.config(text=f'{spec(cfg.task).title} gestartet ({cfg.participant})')
        self.after(500, self._watch, proc, log, spec(cfg.task).title)

    def _watch(self, proc, log, title):
        """Tell when the run ends; with its error if it failed."""
        code = proc.poll()
        if code is None:
            self.after(500, self._watch, proc, log, title)
            return
        log.seek(0)
        error = log.read().decode('utf-8', 'replace').strip()
        log.close()
        if code == 0:
            self.status.config(text=f'{title} beendet')
            return
        self.status.config(text=f'{title} abgebrochen (Fehler {code})')
        lines = error.splitlines()
        messagebox.showerror('Lauf fehlgeschlagen', '\n'.join(lines[-12:]) or f'Exit-Code {code}', parent=self)


def main():
    App().mainloop()
