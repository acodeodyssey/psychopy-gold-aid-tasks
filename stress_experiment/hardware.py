import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox


# ── Dummy stubs ────────────────────────────────────────────────────────────
class DummyTracker:
    def __init__(self):
        self.deviations = [(0.0, 0.0)]
        self.buffer = type('buf', (), {
            'serial_number': 'DUMMY_SN', 'address': 'DUMMY_ADDR'
        })()

    def calibrate(self, win):        print("[DUMMY] Calibrating (skipped)")
    def send_message(self, msg):     print(f"[DUMMY] Tracker: {msg}")
    def start_recording(self, **kw): print("[DUMMY] Start recording")
    def stop_recording(self, **kw):  print("[DUMMY] Stop recording")
    def save_data(self):             print("[DUMMY] Save data")


class DummyTTL:
    def add_participant(self, pid):        return {'participant_id': pid, 'recording_id': 'dummy_rec'}
    def get_state(self):                   return {'state': 'ready'}
    def start_recording(self, *a, **kw):   return {'recording_id': 'dummy_rec'}
    def send_custom_event(self, *a, **kw): print(f"[DUMMY] Event: {a}")
    def stop_recording(self):              print("[DUMMY] Stop recording")
    def finalize_recording(self, r):       print(f"[DUMMY] Finalize {r}")
    def disconnect(self):                  print("[DUMMY] Disconnect")
    def get_time_stamp(self):
        import time
        return {'timestamp': int(time.time() * 1000)}


class DummyLSL:
    def push_sample(self, msg):         print(f"[DUMMY] LSL: {msg}")
    def pull_sample(self, timeout=0.0): return (['dummy'], None)
    def have_consumers(self):           return True


class DummySender:
    def create(self, w):  print(f"[DUMMY] Create stream: {w}")
    def destroy(self, w): print(f"[DUMMY] Destroy stream: {w}")


# ── ScreenRecorder ─────────────────────────────────────────────────────────
class ScreenRecorder:
    """Captures a monitor at a fixed frame rate in a background thread.

    Uses the Windows DXGI Desktop Duplication API via mss, which reads
    directly from the GPU framebuffer without touching PsychoPy's render loop.
    mss and opencv-python must be installed: pip install mss opencv-python
    """

    def __init__(self, output_path, fps=60, monitor_index=2):
        self.output_path   = output_path
        self.fps           = fps
        self.monitor_index = monitor_index
        self._stop         = threading.Event()
        self._thread       = None

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._record, daemon=True)
        self._thread.start()
        print(f"[RECORDER] Started — {self.fps} fps, monitor {self.monitor_index} → {self.output_path}")

    def stop(self):
        print("[RECORDER] Stopping...")
        self._stop.set()
        if self._thread:
            self._thread.join()
        print("[RECORDER] Stopped.")

    def _record(self):
        import mss
        import cv2
        import numpy as np
        with mss.mss() as sct:
            mon    = sct.monitors[self.monitor_index]
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out    = cv2.VideoWriter(
                self.output_path, fourcc, self.fps,
                (mon['width'], mon['height'])
            )
            interval   = 1.0 / self.fps
            next_frame = time.perf_counter()
            while not self._stop.is_set():
                now = time.perf_counter()
                if now >= next_frame:
                    frame = np.array(sct.grab(mon))
                    out.write(cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR))
                    next_frame += interval
                else:
                    time.sleep(0.001)
            out.release()


# ── EventSender ────────────────────────────────────────────────────────────
class EventSender:
    """Broadcasts markers to Titta, LSL master, and Tobii Pro Lab."""

    def __init__(self, tracker, to_master, ttl, rec):
        self.tracker   = tracker
        self.to_master = to_master
        self.ttl       = ttl
        self.rec       = rec

    def send(self, lsl=None, titta=None, prolab_label=None, prolab_code=None, prolab_ts=None):
        if titta:
            self.tracker.send_message(titta)
        if lsl:
            self.to_master.push_sample([lsl])
        if prolab_label and prolab_code:
            if prolab_ts is None:
                prolab_ts = int(self.ttl.get_time_stamp()['timestamp'])
            self.ttl.send_custom_event(self.rec['recording_id'],
                                       str(prolab_ts),
                                       prolab_label, prolab_code)

    def push(self, msg):
        """Send a raw LSL sample (metadata / setup messages)."""
        self.to_master.push_sample([msg])


# ── Startup GUI ────────────────────────────────────────────────────────────
def show_startup_gui(default_pid, is_dummy):
    """Tkinter dialog for participant ID entry and optional LSL connection test."""
    result = {'pid': default_pid, 'start': False}

    root = tk.Tk()
    root.title("Experiment – Start")
    root.geometry("440x230")
    root.resizable(False, False)
    root.attributes('-topmost', True)

    frame = ttk.Frame(root, padding=20)
    frame.pack(fill='both', expand=True)

    ttk.Label(frame, text="Experiment", font=('Helvetica', 14, 'bold')).grid(
        row=0, column=0, columnspan=2, pady=(0, 15))
    ttk.Label(frame, text="Participant ID:").grid(row=1, column=0, sticky='e', padx=(0, 8))

    pid_var   = tk.StringVar(value=default_pid)
    pid_entry = ttk.Entry(frame, textvariable=pid_var, width=28)
    pid_entry.grid(row=1, column=1, sticky='w')

    status_var   = tk.StringVar(value="")
    status_label = ttk.Label(frame, textvariable=status_var, foreground='gray')
    status_label.grid(row=2, column=0, columnspan=2, pady=8)

    def test_lsl():
        status_var.set("Suche LSL Master...")
        status_label.config(foreground='gray')
        root.update()
        try:
            import pylsl
            streams = pylsl.resolve_byprop('type', 'Experiment_master', timeout=5.0)
            if streams:
                status_var.set(f"✓ LSL Master gefunden: {streams[0].name()}")
                status_label.config(foreground='green')
            else:
                status_var.set("✗ Kein LSL Master gefunden")
                status_label.config(foreground='red')
        except Exception as e:
            status_var.set(f"✗ Fehler: {e}")
            status_label.config(foreground='red')

    def start():
        pid_val = pid_var.get().strip()
        if not pid_val:
            messagebox.showwarning("Fehlende ID", "Bitte geben Sie eine Participant ID ein.")
            return
        result['pid']   = pid_val
        result['start'] = True
        root.destroy()

    def cancel():
        result['start'] = False
        root.destroy()

    btn_frame = ttk.Frame(frame)
    btn_frame.grid(row=3, column=0, columnspan=2)

    if not is_dummy:
        ttk.Button(btn_frame, text="LSL testen", command=test_lsl).pack(side='left', padx=5)
    ttk.Button(btn_frame, text="Start",     command=start).pack(side='left', padx=5)
    ttk.Button(btn_frame, text="Abbrechen", command=cancel).pack(side='left', padx=5)

    root.protocol("WM_DELETE_WINDOW", cancel)
    pid_entry.focus()
    pid_entry.select_range(0, 'end')
    root.mainloop()
    return result
