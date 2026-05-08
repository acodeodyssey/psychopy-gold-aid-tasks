import os
import json
import socket
import random
import traceback as _tb
import numpy as np
from psychopy import visual, monitors, core, event
import TittaLSLPy_v2 as TittaLSLPy
import time as _time
from titta import Titta

import stress_experiment.config as cfg
from stress_experiment.utils import warm_up_bidirectional_comms, wait_for_message
from stress_experiment.stimuli import FixationCross
from stress_experiment.hardware import (DummyTracker, DummyTTL, DummyLSL,
                                        DummySender, EventSender, ScreenRecorder,
                                        psychopy_window_rect, show_startup_gui)
from stress_experiment.blocks import GoNoGoBlock, ScanningBlock


class Experiment:

    def __init__(self, dummy_mode, first_task=None):
        self.dummy_mode  = dummy_mode
        self.first_task  = first_task
        self.pid         = None
        self.tracker     = None
        self.sender      = None
        self.sender_gaze = None
        self.win         = None
        self.stimuli          = {}
        self.rec              = None
        self._ttl             = None
        self._settings        = None
        self._screen_recorder = None
        self._rec_start_ts    = None

    # ── Setup ──────────────────────────────────────────────────────────────
    def setup(self):
        self._init_pid()
        to_master, from_master = self._connect_lsl()
        self.tracker, et_address = self._connect_tracker(to_master, from_master)
        self._ttl, participant_info = self._connect_prolab()
        self._build_window()
        self._calibrate(to_master)
        self._start_recording(et_address, participant_info, to_master, from_master)

    def _init_pid(self):
        if not self.dummy_mode:
            from titta import Titta
            settings  = Titta.get_defaults(cfg.ET_NAME)
            base, num = 'exp', 1
            while any(f.startswith(f"{base}_{num:02d}") for f in os.listdir('.')):
                num += 1
            default_pid       = f"{base}_{num:02d}"
            self._settings    = settings
        else:
            default_pid    = 'dummy_participant'
            self._settings = None

        gui = show_startup_gui(default_pid, self.dummy_mode)
        if not gui['start']:
            raise SystemExit(0)

        self.pid = gui['pid']
        if not self.dummy_mode:
            self._settings.FILENAME = self.pid

    def _connect_lsl(self):
        if not self.dummy_mode:
            import pylsl
            print("Looking for LSL master...")
            streams = pylsl.resolve_byprop('type', 'Experiment_master', timeout=10.0)
            if not streams:
                raise RuntimeError('No LSL master found on the network')
            from_master = pylsl.StreamInlet(streams[0])
            info        = pylsl.StreamInfo('Stress_Experiment', 'Tobii_client', 1,
                                           pylsl.IRREGULAR_RATE, pylsl.cf_string,
                                           f'{socket.gethostname()}_{cfg.ET_NAME}')
            to_master   = pylsl.StreamOutlet(info, 1)
            print("Establishing LSL connection...")
            warm_up_bidirectional_comms(to_master, from_master)
        else:
            to_master   = DummyLSL()
            from_master = DummyLSL()
        return to_master, from_master

    def _connect_tracker(self, to_master, from_master):
        if not self.dummy_mode:
            print("Connecting to eye tracker...")
            tracker    = Titta.Connect(self._settings)
            tracker.init()
            et_address = tracker.buffer.address
            wait_for_message('get_eye_tracker', from_master)
            to_master.push_sample([f'eye_tracker,{tracker.buffer.serial_number},{et_address}'])
            print(f"Connected: {tracker.buffer.serial_number}")
        else:
            tracker    = DummyTracker()
            et_address = 'DUMMY_ADDR'
        return tracker, et_address

    def _connect_prolab(self):
        if not self.dummy_mode:
            from titta.TalkToProLab import TalkToProLab
            print("Connecting to Tobii Pro Lab...")
            ttl = TalkToProLab(project_name=None, dummy_mode=False)
        else:
            ttl = DummyTTL()
        return ttl, ttl.add_participant(self.pid)

    def _build_window(self):
        mon = monitors.Monitor(cfg.MY_MONITOR)
        mon.setWidth(cfg.SCREEN_WIDTH)
        mon.setDistance(cfg.VIEWING_DIST)
        mon.setSizePix(cfg.SCREEN_RES)

        self.win = visual.Window(monitor=cfg.MY_MONITOR, fullscr=cfg.FULLSCREEN,
                                 screen=cfg.SCREEN_NUMBER, size=cfg.SCREEN_RES, units='pix',
                                 multiSample=True, numSamples=4, checkTiming=False)
        self.stimuli = {
            'fixation':    FixationCross(self.win),
            'go_circle':   visual.Circle(self.win, radius=cfg.GONOGO_CROSS_SIZE / 2,
                                         fillColor=cfg.GONOGO_GO_COLOR,
                                         lineColor=cfg.GONOGO_GO_COLOR, units='pix'),
            'nogo_circle': visual.Circle(self.win, radius=cfg.GONOGO_CROSS_SIZE / 2,
                                         fillColor=None, lineColor='white',
                                         lineWidth=cfg.GONOGO_CROSS_WIDTH, units='pix'),
            'text':        visual.TextStim(self.win, height=40, units='pix',
                                           wrapWidth=cfg.SCREEN_RES[0] - 200),
        }
        try:
            self.forest_image = visual.ImageStim(self.win, image='forest.jpg',
                                                  units='norm', size=(2, 2))
        except Exception:
            rect        = visual.Rect(self.win, width=cfg.SCREEN_RES[0],
                                      height=cfg.SCREEN_RES[1], fillColor='darkgreen', units='pix')
            placeholder = visual.TextStim(self.win,
                                          text='Forest Scene\n(Calming Nature Image)',
                                          height=60, color='white')
            orig_draw   = rect.draw
            def _draw(): orig_draw(); placeholder.draw()
            rect.draw         = _draw
            self.forest_image = rect

    def _calibrate(self, to_master):
        print("Starting calibration...")
        self.stimuli['text'].text = (
            "Gleich werden wir Ihre Augenbewegungen kalibrieren.\n\n"
            "Bitte folgen Sie den Punkten auf dem Bildschirm\n"
            "mit Ihren Augen, ohne den Kopf zu bewegen.\n\n"
            "Bitte warten Sie einen Moment."
        )
        self.stimuli['text'].draw()
        self.win.flip()
        core.wait(3.0)
        self.tracker.calibrate(self.win)
        self.win.flip()
        if self.tracker.deviations:
            dev_L, dev_R = self.tracker.deviations[0][0], self.tracker.deviations[0][1]
        else:
            dev_L, dev_R = np.nan, np.nan
        to_master.push_sample([f'calibration_done,{dev_L:.2f},{dev_R:.2f}'])
        print(f"Calibration complete. L={dev_L:.2f}, R={dev_R:.2f}")

    def _start_recording(self, et_address, participant_info, to_master, from_master):
        print("Starting eye tracker recording...")
        self.tracker.start_recording(gaze=True)

        if not self.dummy_mode:
            self.sender_gaze = TittaLSLPy.Sender(et_address)
            self.sender_gaze.create('gaze')
        else:
            self.sender_gaze = DummySender()

        state = self._ttl.get_state()
        if state['state'] != 'ready':
            print(f"[WARN] Pro Lab state is '{state['state']}' — attempting recovery.")
            if state['state'] == 'recording':
                try:
                    self._ttl.stop_recording()
                except Exception as e:
                    print(f"[WARN] stop_recording during recovery: {e}")
            try:
                self._ttl.finalize_recording(state.get('recording_id', ''))
            except Exception as e:
                print(f"[WARN] finalize_recording during recovery: {e}")
            state = self._ttl.get_state()
            print(f"[WARN] Pro Lab state after recovery: '{state['state']}'")
        assert state['state'] == 'ready', f"Pro Lab not ready: {state}"

        # Create a temporary sender for the handshake (rec not started yet)
        self.sender = EventSender(self.tracker, to_master, self._ttl, None)

        self.sender.push(f'participant_id,{self.pid}')
        self.sender.push('ready_to_go')
        print("Waiting for start command...")
        if not self.dummy_mode:
            wait_for_message('start_exp', from_master)
        print("Starting experiment...")

        # Start Pro Lab recording and screen recorder only after start_exp —
        # all timestamps are guaranteed to fall within the recording window.
        self.rec    = self._ttl.start_recording("experiment", participant_info['participant_id'],
                                                 screen_width=cfg.SCREEN_RES[0],
                                                 screen_height=cfg.SCREEN_RES[1])
        if not self.rec or not self.rec.get('recording_id'):
            raise RuntimeError(f"Pro Lab start_recording failed: {self.rec}")
        self.sender.rec = self.rec

        # Poll until Pro Lab confirms the recording is active before capturing
        # any timestamps — avoids "out of recording bounds" on finalization.
        deadline = _time.time() + 10
        while _time.time() < deadline:
            if self._ttl.get_state().get('state') == 'recording':
                break
            _time.sleep(0.05)
        else:
            raise RuntimeError("Pro Lab did not enter 'recording' state within 10 s.")
        # Extra wait: Pro Lab sets T_start asynchronously after entering 'recording'
        # state. Without this, the first get_time_stamp() can land before T_start.
        _time.sleep(0.5)

        if not self.dummy_mode:
            x, y, w, h = psychopy_window_rect(self.win)
            self._screen_recorder = ScreenRecorder(
                output_path=f'{self.pid}_screen.mp4',
                fps=cfg.SCREEN_RECORDER_FPS,
                offset_x=x, offset_y=y, width=w, height=h,
            )
            self._screen_recorder.start()
            self.win.color = 'white'
            self.win.flip()
            self._rec_start_ts    = int(self._ttl.get_time_stamp()['timestamp'])
            self.sender.min_ts    = self._rec_start_ts
            print(f"[REC] _rec_start_ts = {self._rec_start_ts}")
            # Reuse _rec_start_ts — avoids a second get_time_stamp() call that
            # could return a slightly different (potentially out-of-bounds) value.
            self.sender.send(titta='screen_recorder_sync',
                             prolab_label='screen_recorder_sync', prolab_code='500',
                             prolab_ts=self._rec_start_ts)
            self.win.color = 'black'
            self.win.flip()
        else:
            self._rec_start_ts = int(self._ttl.get_time_stamp()['timestamp'])
            self.sender.min_ts = self._rec_start_ts

        self.stimuli['text'].text = "Gleich geht es los!"
        self.stimuli['text'].draw()
        self.win.flip()
        core.wait(2.0)

    # ── Run ────────────────────────────────────────────────────────────────
    def run(self):
        task_order = self._make_task_order()
        blocks     = self._make_blocks(task_order)

        self.sender.push(f'experiment,block_order,{json.dumps([b["name"] for b in blocks])}')
        self.sender.push(f'experiment,task_order,{json.dumps(task_order)}')

        self.stimuli['text'].text = (
            "Willkommen zum Experiment!\n\n"
            "Sie werden 2 Aufgaben absolvieren:\n"
            " - Go/No-Go Aufgabe (auf Kreise reagieren)\n"
            " - Visuelle Such-Aufgabe (Dreieck finden)\n\n"
            "Sie werden zwischendurch einige Fragen gestellt.\n\n"
            "Drücken Sie die LEERTASTE, um zu beginnen"
        )
        self.stimuli['text'].draw()
        self.win.flip()
        event.waitKeys(keyList=['space'])

        all_results, all_probes = {}, {}

        for idx, block in enumerate(blocks):
            print(f"\nStarting block {idx + 1}/4: {block['name']}")
            cls             = GoNoGoBlock if block['task'] == 'gonogo' else ScanningBlock
            results, probes = cls(self.win, self.stimuli, self.sender,
                                  block['stress'], block['name']).run(cfg.BLOCK_DURATION, idx % 2 == 0)
            if results is None:
                self.quit(aborted=True)
                return

            all_results[block['name']] = results
            all_probes[block['name']]  = probes

            if idx == 1:
                self._show_relaxation()

        self._finish(all_results, all_probes)

    def _make_task_order(self):
        if self.first_task:
            return ['gonogo', 'scanning'] if self.first_task == 'gonogo' else ['scanning', 'gonogo']
        order = ['gonogo', 'scanning']
        random.shuffle(order)
        return order

    def _make_blocks(self, task_order):
        blocks = []
        for task in task_order:
            conditions = [True, False]
            random.shuffle(conditions)
            for is_stress in conditions:
                name = f"{task}_{'stress' if is_stress else 'nostress'}"
                blocks.append({'task': task, 'stress': is_stress, 'name': name})
        return blocks

    # ── Phases ─────────────────────────────────────────────────────────────
    def _show_relaxation(self):
        self.stimuli['text'].text = (
            "Entspannungspause\n\n"
            "Bitte entspannen Sie sich und schauen Sie auf das Waldbild\n\n"
            "Die Pause dauert 5 Minuten\n\n"
            "Drücken Sie die LEERTASTE, um zu beginnen"
        )
        self.stimuli['text'].draw()
        self.win.flip()
        event.waitKeys(keyList=['space'])

        self.sender.send(lsl='event,relaxation_phase_start', titta='relaxation_phase_start',
                         prolab_label='relaxation_phase_start', prolab_code='400')

        timer = core.Clock()
        while timer.getTime() < cfg.RELAXATION_DURATION:
            self.forest_image.draw()
            self.stimuli['text'].text   = f"Entspannen... noch {int(cfg.RELAXATION_DURATION - timer.getTime())}s"
            self.stimuli['text'].pos    = (0, -cfg.SCREEN_RES[1] / 2 + 50)
            self.stimuli['text'].height = 30
            self.stimuli['text'].color  = 'white'
            self.stimuli['text'].draw()
            self.win.flip()
            if 'escape' in event.getKeys(['escape']):
                break

        self.sender.send(lsl='event,relaxation_phase_end', titta='relaxation_phase_end',
                         prolab_label='relaxation_phase_end', prolab_code='401')

        self.stimuli['text'].text   = "Entspannung abgeschlossen\n\nVorbereitung auf nächste Aufgabe...\n\nDrücken Sie die LEERTASTE, um fortzufahren"
        self.stimuli['text'].pos    = (0, 0)
        self.stimuli['text'].height = 40
        self.stimuli['text'].draw()
        self.win.flip()
        event.waitKeys(keyList=['space'])

    def _finish(self, all_results, all_probes):
        print("\n=== Experiment Summary ===")
        summary = {}
        for name, res in all_results.items():
            if 'gonogo' in name:
                acc     = np.mean(res['correct']) * 100 if res['correct'] else 0
                rts     = [r for r in res['rt'] if not np.isnan(r)]
                mean_rt = np.mean(rts) if rts else np.nan
                summary[name] = {'accuracy': acc, 'mean_rt': mean_rt}
                print(f"{name}: Accuracy={acc:.1f}%, RT={mean_rt:.3f}s")
            else:
                acc     = np.mean(res['correct']) * 100 if res['correct'] else 0
                mean_rt = np.mean(res['rt']) if res['rt'] else np.nan
                n_to    = sum(res['timed_out'])
                summary[name] = {'accuracy': acc, 'mean_rt': mean_rt, 'timeouts': n_to}
                print(f"{name}: Accuracy={acc:.1f}%, RT={mean_rt:.3f}s, Timeouts={n_to}")
        for name, p in all_probes.items():
            if p['response']:
                print(f"{name} mean arousal: {np.mean(p['response']):.2f}")

        self.sender.push(f'experiment_complete,{json.dumps(summary)}')
        self.stimuli['text'].text = "Experiment abgeschlossen!\n\nVielen Dank für Ihre Teilnahme!"
        self.stimuli['text'].draw()
        self.win.flip()
        core.wait(5.0)
        self.quit(aborted=False)

    # ── Quit ───────────────────────────────────────────────────────────────
    def quit(self, aborted=True):
        print("\n[QUIT] Starting cleanup...")

        # Helper defined early so all blocks can use it.
        def _get_prolab_state():
            try:
                s = self._ttl.get_state().get('state', 'unknown')
                print(f"[QUIT] Pro Lab state query → '{s}'")
                return s
            except Exception:
                print(f"[QUIT] get_state failed:\n{_tb.format_exc()}")
                return 'unknown'

        if aborted:
            print("[QUIT] Sending abort marker...")
            try:
                # Pro Lab is excluded here: the abort happens after the recording's
                # internal T_end, so a custom event timestamp would be out of bounds
                # and cause FinalizeRecording to return 201.
                self.sender.send(lsl='experiment_aborted', titta='experiment_aborted')
            except Exception:
                print(f"[QUIT] Abort marker failed (ok):\n{_tb.format_exc()}")

        rec_end_ts = None
        print("[QUIT] Getting end timestamp...")
        try:
            rec_end_ts = int(self._ttl.get_time_stamp()['timestamp'])
            print(f"[QUIT] End timestamp: {rec_end_ts}")
        except Exception:
            print(f"[QUIT] End timestamp failed (ok):\n{_tb.format_exc()}")

        # ── Stop Pro Lab recording BEFORE tearing down any data streams ────
        # TittaLSLPy stream destruction and eye-tracker stop cause Pro Lab to
        # lose its gaze source, after which it refuses StopRecording (103).
        prolab_state = _get_prolab_state()
        we_stopped_recording = False  # True only when WE called stop_recording

        if prolab_state == 'recording':
            print("[QUIT] Stopping Pro Lab recording...")
            for attempt in range(5):
                try:
                    self._ttl.stop_recording()
                    prolab_state = 'awaits_finalization'
                    we_stopped_recording = True
                    print(f"[QUIT] stop_recording succeeded (attempt {attempt + 1}).")
                    break
                except Exception:
                    print(f"[QUIT] stop_recording attempt {attempt + 1} raised:\n{_tb.format_exc()}")
                    _time.sleep(0.3)
                    prolab_state = _get_prolab_state()
                    if prolab_state != 'recording':
                        print(f"[QUIT] State changed to '{prolab_state}' — no more stop attempts.")
                        break
            else:
                print("[QUIT] WARNING: stop_recording failed after 5 attempts.")
        else:
            print(f"[QUIT] Skipping stop_recording (state='{prolab_state}').")

        # ── Now it is safe to tear down data sources ───────────────────────
        print("[QUIT] Stopping gaze LSL sender...")
        try:
            self.sender_gaze.destroy('gaze')
        except Exception:
            print(f"[QUIT] Gaze sender stop failed (ok):\n{_tb.format_exc()}")

        print("[QUIT] Stopping screen recorder...")
        try:
            if self._screen_recorder:
                self._screen_recorder.stop()
        except Exception:
            print(f"[QUIT] Screen recorder stop failed (ok):\n{_tb.format_exc()}")

        print("[QUIT] Stopping eye tracker recording...")
        try:
            self.tracker.stop_recording(gaze=True)
            self.tracker.save_data()
        except Exception:
            print(f"[QUIT] Eye tracker stop failed (ok):\n{_tb.format_exc()}")

        if self._screen_recorder and prolab_state == 'awaits_finalization':
            print("[QUIT] Uploading screen recording to Pro Lab...")
            try:
                result   = self._ttl.upload_media(f'{self.pid}_screen.mp4', 'video')
                media_id = result.get('media_id')
                print(f"[QUIT] Upload done (media_id={media_id}, md5={result.get('md5_checksum')})")
                if media_id and self._rec_start_ts:
                    print("[QUIT] Linking screen recording to recording timeline...")
                    kwargs = dict(
                        recording_id=self.rec['recording_id'],
                        start_timestamp=str(self._rec_start_ts + cfg.SCREEN_RECORDER_INIT_MS),
                        media_id=media_id,
                    )
                    # Only supply end_timestamp when WE stopped the recording —
                    # if Pro Lab auto-stopped, rec_end_ts is after T_end and would
                    # cause finalization to fail with status 201.
                    if we_stopped_recording and rec_end_ts:
                        kwargs['end_timestamp'] = str(rec_end_ts)
                    self._ttl.send_stimulus_event(**kwargs)
                    print("[QUIT] Stimulus event sent.")
            except Exception:
                print(f"[QUIT] Screen recording upload/link failed:\n{_tb.format_exc()}")

        print(f"[QUIT] Finalizing Pro Lab recording (state='{prolab_state}')...")
        try:
            if self.rec and prolab_state in ('awaits_finalization', 'recording'):
                try:
                    self._ttl.finalize_recording(self.rec['recording_id'])
                except AssertionError as _e:
                    _resp = _e.args[0] if _e.args else {}
                    if isinstance(_resp, dict) and _resp.get('status_code') == 102:
                        # Newer Pro Lab requires end_timestamp in FinalizeRecording,
                        # but the titta library doesn't pass it — send directly.
                        _ts = str(rec_end_ts) if rec_end_ts else str(self._rec_start_ts)
                        print(f"[QUIT] Retrying FinalizeRecording with end_timestamp={_ts}...")
                        _fin_resp = self._ttl.send_message(
                            self._ttl.external_presenter_address,
                            {"operation": "FinalizeRecording",
                             "recording_id": self.rec['recording_id'],
                             "end_timestamp": _ts}
                        )
                        # Stop titta's internal ping-pong thread (normally done by
                        # finalize_recording itself).
                        try:
                            self._ttl._TalkToProLab__stop = True
                        except Exception:
                            pass
                        assert _fin_resp['status_code'] == 0, _fin_resp
                    else:
                        raise
                deadline = _time.time() + 30
                while _time.time() < deadline:
                    s = _get_prolab_state()
                    if s not in ('finalizing', 'awaits_finalization'):
                        break
                    _time.sleep(0.5)
                else:
                    print("[QUIT] WARNING: Pro Lab did not finish finalizing within 30 s.")
                print("[QUIT] Pro Lab recording finalized.")
            else:
                print(f"[QUIT] Skipping finalize (state='{prolab_state}', rec={bool(self.rec)}).")
        except AssertionError as e:
            resp = e.args[0] if e.args else {}
            if isinstance(resp, dict) and resp.get('status_code') == 201:
                print("[QUIT] WARNING: Pro Lab finalization failed (status 201) — "
                      "a custom event has a timestamp outside the recording bounds. "
                      "Please finalize this recording manually from Pro Lab's UI.")
            else:
                print(f"[QUIT] finalize_recording raised:\n{_tb.format_exc()}")
        except Exception:
            print(f"[QUIT] finalize_recording raised:\n{_tb.format_exc()}")

        print("[QUIT] Disconnecting from Pro Lab...")
        try:
            self._ttl.disconnect()
        except Exception:
            print(f"[QUIT] Disconnect failed (ok):\n{_tb.format_exc()}")

        print("[QUIT] Closing window...")
        if self.win:
            self.win.close()
        print("[QUIT] Done.")
        core.quit()