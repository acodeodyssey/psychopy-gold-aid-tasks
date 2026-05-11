import os
import subprocess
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
    def upload_media(self, name, mtype):        print(f"[DUMMY] Upload media: {name} ({mtype})"); return {'media_id': 'dummy_id', 'md5_checksum': 'dummy_md5', 'status_code': 0}
    def send_stimulus_event(self, **kw):        print(f"[DUMMY] Stimulus event: {kw}")
    def finalize_recording(self, r):           print(f"[DUMMY] Finalize {r}")
    def disconnect(self):                  print("[DUMMY] Disconnect")
    def get_time_stamp(self):
        return {'timestamp': int(time.time() * 1000)}


class DummyLSL:
    def push_sample(self, msg):         print(f"[DUMMY] LSL: {msg}")
    def pull_sample(self, timeout=0.0): return (['dummy'], None)
    def have_consumers(self):           return True


class DummySender:
    def create(self, w):  print(f"[DUMMY] Create stream: {w}")
    def destroy(self, w): print(f"[DUMMY] Destroy stream: {w}")


# ── ScreenRecorder ─────────────────────────────────────────────────────────
def psychopy_window_rect(win):
    """Return (x, y, w, h) of a PsychoPy window in virtual-desktop pixel coordinates.

    Uses pyglet's get_location() — already a PsychoPy dependency, no ctypes needed.
    """
    x, y = win.winHandle.get_location()
    w, h = win.winHandle.width, win.winHandle.height
    return x, y, w, h


class ScreenRecorder:
    """Captures a screen region via FFmpeg gdigrab with GPU-accelerated encoding.

    Runs entirely outside Python (subprocess), so it does not compete with
    PsychoPy for the GIL and can sustain 60 fps at full resolution.

    Encoder priority: h264_nvenc (Nvidia) → h264_qsv (Intel) → libx264 ultrafast.
    FFmpeg must be on PATH.
    """

    _ENCODERS = ['h264_nvenc', 'h264_qsv', 'h264_amf']

    def __init__(self, output_path, fps, offset_x, offset_y, width, height):
        self.output_path  = output_path
        self.fps          = fps
        self.offset_x     = offset_x
        self.offset_y     = offset_y
        self.width        = width
        self.height       = height
        self._proc        = None
        self._start_mono  = None  # monotonic time just after Popen

    @property
    def is_running(self):
        return self._proc is not None and self._proc.poll() is None

    def start(self):
        if self.is_running:
            raise RuntimeError("ScreenRecorder already running")
        encoder = self._pick_encoder()
        preset  = 'fast' if encoder != 'libx264' else 'ultrafast'
        cmd = [
            'ffmpeg', '-y',
            '-f', 'gdigrab',
            '-framerate', str(self.fps),
            '-offset_x', str(self.offset_x),
            '-offset_y', str(self.offset_y),
            '-video_size', f'{self.width}x{self.height}',
            '-i', 'desktop',
            '-c:v', encoder,
            '-preset', preset,
            '-pix_fmt', 'yuv420p',
            self.output_path,
        ]
        self._proc       = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._start_mono = time.monotonic()
        print(f"[RECORDER] Started — {self.fps} fps, encoder={encoder}, "
              f"region=({self.offset_x},{self.offset_y} {self.width}x{self.height}) → {self.output_path}")

    def stop(self):
        if not self._proc:
            return
        print("[RECORDER] Stopping...")
        try:
            self._proc.stdin.write(b'q')
            self._proc.stdin.flush()
            self._proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            print("[RECORDER] FFmpeg timed out, killed.")
        except Exception as e:
            self._proc.kill()
            print(f"[RECORDER] Stop error: {e}")
        finally:
            self._proc = None
        print("[RECORDER] Stopped.")

    def wait_for_first_frame(self, timeout=5.0):
        """Block until FFmpeg has written the first encoded data to the output file.

        Polls file size every 5 ms. Returns the monotonic timestamp (time.monotonic())
        at the moment of detection, or None on timeout.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if os.path.getsize(self.output_path) > 4096:
                    t = time.monotonic()
                    print(f"[RECORDER] First frame in {(t - self._start_mono)*1000:.1f} ms")
                    return t
            except OSError:
                pass
            time.sleep(0.005)
        print(f"[RECORDER] WARNING: first frame not seen within {timeout:.1f}s")
        return None

    def _pick_encoder(self):
        probe = subprocess.run(
            ['ffmpeg', '-hide_banner', '-encoders'],
            capture_output=True, text=True,
        )
        for enc in self._ENCODERS:
            if enc in probe.stdout:
                return enc
        return 'libx264'


# ── EventSender ────────────────────────────────────────────────────────────
class EventSender:
    """Broadcasts markers to Titta, LSL master, and Tobii Pro Lab."""

    def __init__(self, tracker, to_master, ttl, rec):
        self.tracker   = tracker
        self.to_master = to_master
        self.ttl       = ttl
        self.rec       = rec
        self.min_ts         = None  # set to _rec_start_ts after recording confirmed
        self.last_prolab_ts = None  # timestamp of the most recent Pro Lab event (always in-bounds)

    def send(self, lsl=None, titta=None, prolab_label=None, prolab_code=None, prolab_ts=None):
        if titta:
            self.tracker.send_message(titta)
        if lsl:
            self.to_master.push_sample([lsl])
        if prolab_label and prolab_code:
            if prolab_ts is None:
                prolab_ts = int(self.ttl.get_time_stamp()['timestamp'])
            if self.min_ts and prolab_ts < self.min_ts:
                print(f"[EVENT] WARNING: ts {prolab_ts} < rec_start {self.min_ts} "
                      f"for '{prolab_label}' — clamping to rec_start")
                prolab_ts = self.min_ts
            print(f"[EVENT] {prolab_label} ts={prolab_ts}"
                  + (f" (min={self.min_ts})" if self.min_ts else ""))
            self.ttl.send_custom_event(self.rec['recording_id'],
                                       str(prolab_ts),
                                       prolab_label, prolab_code)
            self.last_prolab_ts = prolab_ts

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
