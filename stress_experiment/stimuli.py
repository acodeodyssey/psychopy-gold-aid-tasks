import random
import numpy as np
from psychopy import visual


class FixationCross:
    def __init__(self, win, size=20, width=3, color='white'):
        self.h = visual.Line(win, start=(-size, 0), end=(size, 0),
                             lineColor=color, lineWidth=width, units='pix')
        self.v = visual.Line(win, start=(0, -size), end=(0, size),
                             lineColor=color, lineWidth=width, units='pix')

    def draw(self):
        self.h.draw()
        self.v.draw()


def make_shape(win, shape_name, pos=(0, 0), size=80, color='white'):
    if shape_name == 'circle':
        return visual.Circle(win, radius=size / 2, fillColor=color,
                             lineColor=color, pos=pos, units='pix')
    elif shape_name == 'square':
        return visual.Rect(win, width=size, height=size, fillColor=color,
                           lineColor=color, pos=pos, units='pix')
    elif shape_name == 'triangle':
        h = size * np.sqrt(3) / 2
        verts = [(0, h * 2 / 3), (-size / 2, -h / 3), (size / 2, -h / 3)]
        return visual.ShapeStim(win, vertices=verts, fillColor=color,
                                lineColor=color, pos=pos, units='pix')
    elif shape_name == 'diamond':
        verts = [(0, size / 2), (size / 2, 0), (0, -size / 2), (-size / 2, 0)]
        return visual.ShapeStim(win, vertices=verts, fillColor=color,
                                lineColor=color, pos=pos, units='pix')
    elif shape_name == 'pentagon':
        angles = [np.pi / 2 + 2 * np.pi * k / 5 for k in range(5)]
        verts  = [(size / 2 * np.cos(a), size / 2 * np.sin(a)) for a in angles]
        return visual.ShapeStim(win, vertices=verts, fillColor=color,
                                lineColor=color, pos=pos, units='pix')
    elif shape_name == 'hexagon':
        angles = [np.pi / 6 + np.pi * k / 3 for k in range(6)]
        verts  = [(size / 2 * np.cos(a), size / 2 * np.sin(a)) for a in angles]
        return visual.ShapeStim(win, vertices=verts, fillColor=color,
                                lineColor=color, pos=pos, units='pix')
    return visual.Circle(win, radius=size / 2, fillColor=color,
                         lineColor=color, pos=pos, units='pix')


def generate_shape_array(win, grid_size, target_shape, distractor_shapes,
                         target_present, figure_size, spacing):
    """5×5 grid of shapes, each optionally accompanied by a small dot."""
    n_rows, n_cols = grid_size
    total  = n_rows * n_cols
    shapes = [random.choice(distractor_shapes) for _ in range(total)]

    if target_present:
        target_idx = random.randint(0, total - 1)
        shapes[target_idx] = target_shape
    else:
        target_idx = None

    start_x = -((n_cols - 1) * spacing) / 2
    start_y =  ((n_rows - 1) * spacing) / 2
    DOT_RADIUS = 6
    DOT_OFFSET = figure_size * 0.75

    stim_list, dot_list = [], []
    for k, shape_name in enumerate(shapes):
        x = start_x + (k % n_cols) * spacing
        y = start_y - (k // n_cols) * spacing
        stim_list.append(make_shape(win, shape_name, pos=(x, y),
                                    size=figure_size, color='white'))
        if k == target_idx:
            # Target: dot always on the right
            dot_list.append(visual.Circle(win, radius=DOT_RADIUS,
                                          fillColor='white', lineColor='white',
                                          pos=(x + DOT_OFFSET, y), units='pix'))
        elif random.random() < 0.5:
            # Distractors: triangles may only get a dot on the left; others random
            if shape_name == target_shape:
                side = -1  # left only — right side is reserved for the true target
            else:
                side = random.choice([-1, 1])
            dot_list.append(visual.Circle(win, radius=DOT_RADIUS,
                                          fillColor='white', lineColor='white',
                                          pos=(x + side * DOT_OFFSET, y), units='pix'))
        else:
            dot_list.append(None)

    return stim_list, dot_list, target_idx
