"""Asynchronous snapshot visual-network overlay; Tk stays on the main thread."""
import copy
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import numpy as np
from chimesim.core.perception import perceive
from chimesim.core.agents import body_size
from chimesim.models import model_id


def wrapped_segments(start, end, size=None):
    """Split minimum-image connections at arena seams; mark the final segment."""
    start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    if size is None:
        return [(start, end, True)]
    size = np.asarray(size, dtype=float)
    start %= size
    delta = end - start
    delta -= np.round(delta / size) * size
    stops = [0., 1.]
    for axis in range(2):
        if delta[axis] != 0:
            for boundary in (0., size[axis]):
                t = (boundary - start[axis]) / delta[axis]
                if 0 < t < 1:
                    stops.append(t)
    stops = sorted(set(stops))
    segments = []
    for low, high in zip(stops[:-1], stops[1:]):
        offset = np.floor((start + delta * ((low + high) / 2)) / size) * size
        segments.append((start + delta * low - offset, start + delta * high - offset, high == 1.))
    return segments


class VisualNetwork:
    def __init__(self, canvas, refresh):
        self.canvas, self.refresh = canvas, refresh
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='chimesim-vision')
        self.pending = None
        self.result = None
        self.signature = None
        self.wall_grid = None
        self.last = -float('inf')
        self.poll = None
        self.closed = False

    def _poll(self):
        self.poll = None
        if self.closed:
            return
        if self.pending is not None and not self.pending.done():
            self.poll = self.canvas.after(50, self._poll)
        else:
            self.refresh()

    def draw(self, agents, environment, transform, enabled, style, fov, radius, threshold, step):
        self.canvas.delete('visual-network')
        if not enabled or self.closed:
            self.result = None
            self.signature = None
            self.wall_grid = None
            return
        ids = tuple(a.unique_id for a in agents)
        models = tuple(model_id(a.type.interaction_model) for a in agents)
        # A wall edit can replace the grid without replacing the environment.
        # Keep the grid reference so an old result cannot match a reused id.
        signature = (ids, tuple(body_size(a.type) for a in agents), id(environment),
                     id(environment._wall), environment.bounded, style, fov, radius, models)
        if signature != self.signature:
            self.signature = signature
            self.wall_grid = environment._wall
            self.result = None
            self.last = -float('inf')
        if self.pending is not None and self.pending.done():
            result, submitted_signature, submitted_step = self.pending.result()
            self.pending = None
            if submitted_signature == signature:
                self.result = result
                self.result_step = submitted_step
        now = time.perf_counter()
        if self.pending is None and now - self.last >= .5 and (self.result is None or step != self.result_step):
            snapshot = [SimpleNamespace(unique_id=a.unique_id, x=a.x, y=a.y, dx=a.dx, dy=a.dy,
                                        heading=a.heading, type=SimpleNamespace(size=body_size(a.type))) for a in agents]
            # Snapshot only collision geometry; never copy the cached smooth
            # display image or drawing history into a perception job.
            frozen_env = copy.copy(environment)
            frozen_env._wall = environment._wall.copy()
            frozen_env._filled_visual = None
            frozen_env._display_contours = None
            frozen_env.wall_shapes = []

            def calculate():
                return (perceive(snapshot, frozen_env, body_style=style, fov_deg=fov,
                                 max_distance=radius, samples_per_body=16), signature, step)
            self.pending = self.executor.submit(calculate)
            self.last = now
            if self.poll is None:
                self.poll = self.canvas.after(50, self._poll)
        if self.result is None:
            return
        scale, ox, oy = transform
        visible = self.result.visible & (self.result.visible_fraction >= threshold)
        rows, cols = np.nonzero(visible)
        if not len(rows):
            return
        by_id = {a.unique_id: a for a in agents}
        current = [by_id[uid] for uid in self.result.ids]
        positions = np.array([(a.x, a.y) for a in current], dtype=float)
        size = None if environment.bounded else np.array([environment.width, environment.height])
        offsets = positions[cols] - positions[rows]
        if size is not None:
            offsets -= np.round(offsets / size) * size
        distances = np.linalg.norm(offsets, axis=1)
        ranges = np.broadcast_to(np.inf if radius is None else np.asarray(radius, dtype=float),
                                 (len(current),))
        keep = (ranges[rows] > 0) & (distances <= ranges[rows])
        boids = np.array([kind == "boids" for kind in models])
        # Boids uses an open interval and excludes coincident centres.
        keep &= ~boids[rows] | ((distances > 0) & (distances < ranges[rows]))
        visible[rows, cols] = keep
        # Snapshot rays can see a sliver of a body around a wall. The overlay
        # draws centre-to-centre lines at current positions, so check those
        # actual lines before drawing them.
        if visible.any() and environment.has_mask:
            visible &= environment.los_mask(positions, positions, candidates=visible)
        for i, j in zip(*np.nonzero(visible)):
            source, target = current[i], current[j]
            fraction = self.result.visible_fraction[i, j]
            shade = round(180 - 60 * fraction)
            colour = f'#{shade:02x}{shade:02x}{shade:02x}'
            for a, b, final in wrapped_segments((source.x, source.y), (target.x, target.y), size):
                self.canvas.create_line(ox + a[0] * scale, oy + a[1] * scale,
                                        ox + b[0] * scale, oy + b[1] * scale,
                                        fill=colour, stipple='gray50', tags='visual-network')
                if final:
                    tail, tip = a + (b - a) * .45, a + (b - a) * .6
                    self.canvas.create_line(ox + tail[0] * scale, oy + tail[1] * scale,
                                            ox + tip[0] * scale, oy + tip[1] * scale,
                                            fill=colour, stipple='gray50', arrow='last',
                                            arrowshape=(6, 7, 3), tags='visual-network')

    def close(self):
        self.closed = True
        if self.poll is not None:
            self.canvas.after_cancel(self.poll)
        # Finish background calculations before releasing the Tk session.
        self.executor.shutdown(wait=True, cancel_futures=True)
