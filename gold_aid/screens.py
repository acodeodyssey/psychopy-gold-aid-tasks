"""The screens to choose from, numbered as PsychoPy's Window(screen=…) counts
them (pyglet's order — PsychoPy's own dependency)."""


def list_screens() -> list:
    """[(index, label)] — at least the primary screen."""
    try:
        import pyglet
        display = (pyglet.canvas.get_display() if hasattr(pyglet, 'canvas')
                   else pyglet.display.get_display())
        screens = display.get_screens()
        return [(i, f'Bildschirm {i + 1}: {s.width}×{s.height} bei ({s.x}, {s.y})') for i, s in enumerate(screens)]
    except Exception:
        pass
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
        return [(0, f'Bildschirm 1: {w}×{h} (weitere ohne PsychoPy nicht erkennbar)')]
    except Exception:
        return [(0, 'Bildschirm 1')]
