"""Draw agents, trails, geometric edges and perception ranges within the arena."""
import math
import numpy as np
from scipy.spatial import Delaunay, QhullError
from chimesim.interface.visual_network import wrapped_segments

from chimesim.core.agents import body_geometry, body_size
from chimesim.models import RANGE_CIRCLE_MODELS, effective_visual_range, model_id


def cover_arena_margins(canvas, bounds, viewport, background, tag):
    """Cover canvas items outside the arena without covering its interior."""
    ox, oy, right, bottom = bounds
    width, height = viewport
    left, top = max(0, ox), max(0, oy)
    right, bottom = min(width, right), min(height, bottom)
    for x0, y0, x1, y1 in ((0, 0, left, height), (right, 0, width, height),
                           (left, 0, right, top), (left, bottom, right, height)):
        if x1 > x0 and y1 > y0:
            canvas.create_rectangle(x0, y0, x1, y1, fill=background, outline='', tags=tag)


def draw_agents(canvas, agents, environment, view, style, display_scale, colour_for):
    """Draw bodies and their periodic copies in a layer clipped at the border."""
    canvas.delete("agents")
    scale, ox, oy = view
    w, h = environment.width * scale, environment.height * scale
    right, bottom = ox + w, oy + h
    width, height = canvas.winfo_width(), canvas.winfo_height()
    line_width = max(1., scale) + 1.
    overflow = False
    for agent in agents:
        if not (math.isfinite(agent.x) and math.isfinite(agent.y)):
            continue
        heading = math.atan2(agent.dy, agent.dx) if math.hypot(agent.dx, agent.dy) > 1e-10 else agent.heading
        geometry = body_geometry(agent.x, agent.y, heading, body_size(agent.type), style, display_scale)
        colour = colour_for(agent)
        for kind, values in geometry.items():
            coords = [value * scale + (ox if i % 2 == 0 else oy) for i, value in enumerate(values)]
            pad = line_width / 2 if kind == "tail" else 0
            left = min(coords[::2]) - pad
            top = min(coords[1::2]) - pad
            far_x = max(coords[::2]) + pad
            far_y = max(coords[1::2]) + pad
            xs, ys = [0.], [0.]
            if not environment.bounded:
                # Only draw images that can overlap the arena, including corner copies.
                xs = [i * w for i in range(math.ceil((ox - far_x) / w), math.floor((right - left) / w) + 1)]
                ys = [i * h for i in range(math.ceil((oy - far_y) / h), math.floor((bottom - top) / h) + 1)]
            for dx in xs:
                for dy in ys:
                    if (far_x + dx <= max(0, ox) or far_y + dy <= max(0, oy) or
                            left + dx >= min(width, right) or top + dy >= min(height, bottom)):
                        continue
                    overflow |= (left + dx < ox or far_x + dx > right or
                                 top + dy < oy or far_y + dy > bottom)
                    shifted = [v + (dy if i % 2 else dx) for i, v in enumerate(coords)]
                    if kind == "polygon":
                        canvas.create_polygon(*shifted, fill=colour, outline="", tags="agents")
                    elif kind == "circle":
                        canvas.create_oval(*shifted, fill=colour, outline="", tags="agents")
                    else:
                        canvas.create_line(*shifted, fill=colour, width=line_width, tags="agents")
    if overflow:
        cover_arena_margins(canvas, (ox, oy, right, bottom), (width, height),
                            canvas.cget("background"), "agents")


def draw_edges(canvas, agents, environment, view, enabled):
    """Draw geometric neighbour edges, wrapping at periodic boundaries."""
    canvas.delete("edges")
    if not enabled:
        return
    pos = np.array([[a.x, a.y] for a in agents], dtype=float)
    if len(pos) < 2:
        return
    edges = {(0, 1)} if len(pos) == 2 else set()
    if len(pos) >= 3:
        try:
            triangles = Delaunay(pos).simplices
        except QhullError:
            return
        for triangle in triangles:
            for i in range(3):
                edges.add(tuple(sorted((triangle[i], triangle[(i + 1) % 3]))))
    scale, ox, oy = view
    for i, j in edges:
        size = None if environment.bounded else (environment.width, environment.height)
        for a, b, _ in wrapped_segments(pos[i], pos[j], size):
            canvas.create_line(ox + a[0] * scale, oy + a[1] * scale,
                               ox + b[0] * scale, oy + b[1] * scale,
                               fill="#bbbbbb", tags="edges")


def draw_trails(canvas, agents, environment, view, trails, enabled, colour_for):
    """Render recent trajectories with periodic seams suppressed."""
    canvas.delete("trails")
    if not enabled:
        return
    scale, ox, oy = view
    for agent in agents:
        points = trails.get(agent.unique_id, ())
        rgb = canvas.winfo_rgb(colour_for(agent))
        colour = "#" + "".join(f"{round((channel / 257 + 255) / 2):02x}" for channel in rgb)
        for (x0, y0), (x1, y1) in zip(points, list(points)[1:]):
            # Split periodic wraps instead of drawing a line across the arena.
            if not environment.bounded and (abs(x1 - x0) > environment.width / 2 or
                                          abs(y1 - y0) > environment.height / 2):
                continue
            canvas.create_line(ox + x0 * scale, oy + y0 * scale,
                               ox + x1 * scale, oy + y1 * scale,
                               fill=colour, tags="trails")


class RangeCircles:
    def __init__(self, canvas):
        self.canvas = canvas
        self.items = {}
        self.tint_key = None
        self.tints = {}

    def draw(self, agents, environment, view, enabled, visual_range,
             *, background='#e8e8e8', visibility=10):
        canvas = self.canvas
        if not enabled or visibility <= 0:
            if self.items:
                canvas.delete('perception-circles')
                self.items.clear()
            return

        scale, ox, oy = view
        arena_w, arena_h = environment.width * scale, environment.height * scale
        right, bottom = ox + arena_w, oy + arena_h
        width, height = canvas.winfo_width(), canvas.winfo_height()
        left_clip, top_clip = max(0, ox), max(0, oy)
        right_clip, bottom_clip = min(width, right), min(height, bottom)
        if visibility != self.tint_key:
            self.tint_key = visibility
            self.tints.clear()
        if self.items:
            canvas.delete('range-margin')
        used = set()
        overflow = False
        for agent in agents:
            t = agent.type
            if model_id(t.interaction_model) not in RANGE_CIRCLE_MODELS:
                continue
            radius = effective_visual_range(t, visual_range, agent.individual.get('r_a', t.r_a))
            if radius <= 0 or not all(math.isfinite(v) for v in (radius, agent.x, agent.y)):
                continue
            x, y = ox + agent.x * scale, oy + agent.y * scale
            r = radius * scale
            xs, ys = [0], [0]
            if not environment.bounded:
                if x - r < ox:
                    xs.append(1)
                if x + r > right:
                    xs.append(-1)
                if y - r < oy:
                    ys.append(1)
                if y + r > bottom:
                    ys.append(-1)
            if t.color not in self.tints:
                rgb = canvas.winfo_rgb(t.color)
                strength = .008 * visibility
                self.tints[t.color] = '#' + ''.join(
                    f'{round(255 * (1 - strength) + channel / 257 * strength):02x}'
                    for channel in rgb)
            outline = self.tints[t.color]
            for i in xs:
                cx = x + i * arena_w
                if cx + r <= left_clip or cx - r >= right_clip:
                    continue
                for j in ys:
                    cy = y + j * arena_h
                    if cy + r <= top_clip or cy - r >= bottom_clip:
                        continue
                    box = (cx - r, cy - r, cx + r, cy + r)
                    overflow |= box[0] < ox or box[1] < oy or box[2] > right or box[3] > bottom
                    key = (agent.unique_id, i, j)
                    used.add(key)
                    if key not in self.items:
                        item = canvas.create_oval(*box, outline=outline, width=.5,
                                                  tags='perception-circles')
                    else:
                        item, previous_box, previous_outline = self.items[key]
                        if box != previous_box:
                            canvas.coords(item, *box)
                        if outline != previous_outline:
                            canvas.itemconfigure(item, outline=outline)
                    self.items[key] = (item, box, outline)
        for key in self.items.keys() - used:
            canvas.delete(self.items.pop(key)[0])
        if overflow:
            cover_arena_margins(canvas, (ox, oy, right, bottom), (width, height),
                                background, ('perception-circles', 'range-margin'))
