# ── Display ────────────────────────────────────────────────────────────────
MY_MONITOR   = 'testMonitor'
FULLSCREEN   = True
SCREEN_RES   = [1920, 1080]
SCREEN_NUMBER = 2   # 0 = primary, 1 = first extended screen
SCREEN_WIDTH = 54   # cm
VIEWING_DIST = 60   # cm

ET_NAME = 'Tobii Pro Spark'

# ── Screen Recording ────────────────────────────────────────────────────────
# FFmpeg gdigrab captures the full desktop. SCREEN_RECORDER_MONITOR is kept for
# reference but gdigrab targets the whole desktop, not a specific monitor index.
SCREEN_RECORDER_MONITOR    = 2
SCREEN_RECORDER_FPS        = 60
# gdigrab takes this long to capture its first frame after the process starts.
# This shifts the video earlier in Pro Lab's timeline by this amount — correct
# for it by offsetting start_timestamp in send_stimulus_event.
SCREEN_RECORDER_INIT_MS    = 50

# ── Timing (real-mode defaults; call apply_dummy_timings() to override) ────
FEEDBACK_DURATION     = 1.0
BLOCK_DURATION        = 600   # 10 minutes
STRESS_PROBE_INTERVAL = 120   # every 2 minutes
RELAXATION_DURATION   = 300   # 5 minutes

# ── Go/No-Go ───────────────────────────────────────────────────────────────
GONOGO_GO_PROPORTION = 0.7
GONOGO_CROSS_SIZE    = 100
GONOGO_CROSS_WIDTH   = 20
GONOGO_GO_COLOR      = 'white'

GONOGO_STRESS_FIXATION   = (0.6, 0.1)   # mean ± range
GONOGO_STRESS_STIMULUS   = (0.3, 0.2)
GONOGO_STRESS_RESPONSE   = (0.4, 0.1)
GONOGO_STRESS_ITI        = (0.2, 0.1)

GONOGO_NOSTRESS_FIXATION = (0.5, 0.1)
GONOGO_NOSTRESS_STIMULUS = (1.5, 0.3)
GONOGO_NOSTRESS_RESPONSE = (0.9, 0.3)
GONOGO_NOSTRESS_ITI_MIN  = 0.6
GONOGO_NOSTRESS_ITI_MAX  = 0.9

# ── Visual Scanning ────────────────────────────────────────────────────────
SCANNING_GRID_SIZE          = (5, 5)
SCANNING_FIGURE_SIZE        = 80
SCANNING_YES_KEY            = 'y'
SCANNING_NO_KEY             = 'n'
SCANNING_TARGET_PROBABILITY = 0.5
SCANNING_STRESS_DURATION    = 3.0
SCANNING_NOSTRESS_DURATION  = (6.5, 1.5)   # mean ± range
SCANNING_TARGET_SHAPE       = 'triangle'
ALL_SHAPES                  = ['circle', 'triangle', 'square', 'diamond', 'pentagon', 'hexagon']
SCANNING_DISTRACTOR_SHAPES  = ALL_SHAPES  # triangles allowed as distractors (dot will be on left or absent)


def apply_dummy_timings():
    """Shorten durations so the experiment can be tested quickly."""
    import stress_experiment.config as cfg
    cfg.BLOCK_DURATION        = 60
    cfg.STRESS_PROBE_INTERVAL = 30
    cfg.RELAXATION_DURATION   = 10

def apply_short_timings():
    """3-minute blocks for a quick real-hardware run."""
    import stress_experiment.config as cfg
    cfg.BLOCK_DURATION        = 180
    cfg.STRESS_PROBE_INTERVAL = 60
    cfg.RELAXATION_DURATION   = 60
