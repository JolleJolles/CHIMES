"""Render arena walls and edit wall shapes with interactive mouse tools."""
import copy
import numpy as np
from chimesim.core.walls import _stroke_points, fill_region


def _filled_image(environment):
    """Repaint fills at visual resolution so coarse cell edges are never exposed."""
    from PIL import Image, ImageDraw
    cached = getattr(environment, '_filled_visual', None)
    if cached is not None:
        return cached
    factor = min(2., 2048 / max(environment.width, environment.height))
    width, height = max(2, round(environment.width * factor)), max(2, round(environment.height * factor))
    image = Image.new('L', (width, height), 255)
    if environment._mask_path is not None:
        with Image.open(environment._mask_path) as source:
            image = source.convert('L').point(lambda value: 0 if value < 128 else 255).resize((width, height))
    footprints = {}
    for shape in environment.wall_shapes:
        painter = ImageDraw.Draw(image)
        if shape['kind'] == 'Region':
            colour = 0 if shape['solid'] else 255
            key = tuple(tuple(rectangle) for rectangle in shape['rectangles'])
            if key not in footprints:
                x, y = shape['seed']
                seed = (min(width - 1, max(0, int(x * width))),
                        min(height - 1, max(0, int(y * height))))
                marked = image.copy()
                ImageDraw.floodfill(marked, seed, 128, thresh=0)
                footprints[key] = np.asarray(marked) == 128
            pixels = np.array(image)
            pixels[footprints[key]] = colour
            image = Image.fromarray(pixels)
            continue
        points = _stroke_points(shape) if shape['kind'] == 'Brush' else np.asarray(shape['points'])
        coords = [(float(x * width), float(y * height)) for x, y in points]
        if shape['kind'] == 'Brush':
            stroke = max(1, round(shape.get('width', .01) * min(width, height)))
            painter.line(coords, fill=0, width=stroke, joint='curve')
            radius = stroke / 2
            for x, y in coords:
                painter.ellipse((x - radius, y - radius, x + radius, y + radius), fill=0)
        elif shape['kind'] == 'Polygon':
            painter.polygon(coords, fill=0)
        else:
            low, high = np.min(coords, axis=0), np.max(coords, axis=0)
            box = (*low, *high)
            if shape['kind'] == 'Ellipse':
                painter.ellipse(box, fill=0)
            else:
                painter.rectangle(box, fill=0)
    environment._filled_visual = image
    return image


def _image_contours(image):
    """Trace display-resolution black regions into cached canvas polygons."""
    solid = np.asarray(image) < 128
    padded = np.pad(solid, 1)
    edges = {}

    def add(y, x, dx0, dy0, dx1, dy1):
        for row, col in zip(y, x):
            a, b = (int(col + dx0), int(row + dy0)), (int(col + dx1), int(row + dy1))
            edges.setdefault(a, set()).add(b)
    add(*np.nonzero(solid & ~padded[:-2, 1:-1]), 0, 0, 1, 0)
    add(*np.nonzero(solid & ~padded[1:-1, 2:]), 1, 0, 1, 1)
    add(*np.nonzero(solid & ~padded[2:, 1:-1]), 1, 1, 0, 1)
    add(*np.nonzero(solid & ~padded[1:-1, :-2]), 0, 1, 0, 0)
    loops = []
    while edges:
        start = next(iter(edges))
        current, previous = start, None
        points = []
        while True:
            points.append(current)
            choices = edges[current]
            if previous is None or len(choices) == 1:
                end = next(iter(choices))
            else:
                dx, dy = current[0] - previous[0], current[1] - previous[1]

                def turn(point):
                    ex, ey = point[0] - current[0], point[1] - current[1]
                    return {(1, 0): 3, (0, 1): 2, (-1, 0): 1, (0, -1): 0}[(dx * ey - dy * ex, dx * ex + dy * ey)]
                end = max(choices, key=turn)
            choices.remove(end)
            if not choices:
                del edges[current]
            previous, current = current, end
            if current == start:
                break
        points = np.asarray(points, dtype=float)
        before, after = points - np.roll(points, 1, axis=0), np.roll(points, -1, axis=0) - points
        points = points[before[:, 0] * after[:, 1] != before[:, 1] * after[:, 0]]
        if len(points) >= 3:
            area = np.sum(points[:, 0] * np.roll(points[:, 1], -1) - points[:, 1] * np.roll(points[:, 0], -1))
            loops.append((area, points / [solid.shape[1], solid.shape[0]]))
    return sorted(loops, key=lambda item: -abs(item[0]))


def draw_walls(canvas, environment, transform):
    """Display original wall geometry independently of the coarse collision grid."""
    scale, ox, oy = transform
    width, height = environment.width * scale, environment.height * scale
    canvas._wall_image = None
    filled = any(shape['kind'] == 'Region' for shape in environment.wall_shapes)
    if filled:
        try:
            from PIL import Image
            filled = Image is not None
        except ImportError:
            filled = False
    if environment._mask_path is not None or filled:
        from PIL import Image
        if filled:
            alpha = _filled_image(environment).point(lambda value: 255 - value)
        else:
            with Image.open(environment._mask_path) as source:
                alpha = source.convert("L").point(lambda value: 255 if value < 128 else 0)
        contours = getattr(environment, '_display_contours', None)
        if contours is None:
            contours = _image_contours(Image.fromarray(255 - np.asarray(alpha)))
            environment._display_contours = contours
        for area, points in contours:
            coords = [value for x, y in points for value in (ox + x * width, oy + y * height)]
            canvas.create_polygon(*coords, fill='black' if area > 0 else 'white',
                                  outline='', tags='walls')
    for shape in ([] if filled else environment.wall_shapes):
        if shape['kind'] == 'Region':
            for x0, y0, x1, y1 in shape['rectangles']:
                canvas.create_rectangle(ox + x0 * width, oy + y0 * height,
                                        ox + x1 * width, oy + y1 * height,
                                        fill='black' if shape['solid'] else 'white', outline='', tags='walls')
            continue
        points = _stroke_points(shape) if shape['kind'] == 'Brush' else shape['points']
        coords = [value for x, y in points for value in (ox + x * width, oy + y * height)]
        if shape['kind'] == 'Brush':
            canvas.create_line(*coords, fill='black', capstyle='round', joinstyle='round',
                               width=max(1, shape.get('width', .01) * min(width, height)), tags='walls')
        elif shape['kind'] == 'Polygon':
            canvas.create_polygon(*coords, fill='black', outline='', tags='walls')
        else:
            method = canvas.create_rectangle if shape['kind'] == 'Rectangle' else canvas.create_oval
            method(*coords, fill='black', outline='', tags='walls')


class WallEditor:
    """Preview and commit wall drawings while the simulation is paused."""

    def __init__(self, parent, canvas, transform, environment, pause, commit, shapes=None, fill=True, bind=True):
        import tkinter as tk
        self.canvas, self.transform, self.environment = canvas, transform, environment
        self.pause, self.commit = pause, commit
        self.allow_fill = fill
        self.shapes = shapes or (lambda: self.environment().wall_shapes)
        self.points = []
        self.mode = tk.StringVar(value='Off')
        row = tk.Frame(parent)
        row.pack(fill=tk.X)
        tk.Label(row, text='Draw objects:').pack(side=tk.LEFT)
        self.selector = tk.OptionMenu(row, self.mode, 'Off', 'Brush', 'Rectangle', 'Ellipse', 'Polygon', 'Fill', command=self.select)
        self.selector.pack(side=tk.LEFT)
        self.width = tk.IntVar(value=12)
        tk.Label(row, text='Width').pack(side=tk.LEFT)
        tk.Spinbox(row, from_=4, to=100, width=4, textvariable=self.width).pack(side=tk.LEFT)
        buttons = tk.Frame(parent)
        buttons.pack(fill=tk.X)
        tk.Button(buttons, text='Undo', command=self.undo).pack(side=tk.LEFT)
        tk.Button(buttons, text='Clear drawings', command=self.clear).pack(side=tk.LEFT)
        self.polygon_tools = tk.Frame(parent)
        tk.Label(self.polygon_tools, text='Click the arena to add at least three vertices.').pack(anchor='w')
        tk.Button(self.polygon_tools, text='Finish polygon', command=self.finish_polygon).pack(side=tk.LEFT)
        tk.Button(self.polygon_tools, text='Cancel polygon', command=self.cancel).pack(side=tk.LEFT)
        if bind:
            for event, callback in (('<ButtonPress-1>', self.press), ('<B1-Motion>', self.motion),
                                    ('<ButtonRelease-1>', self.release)):
                canvas.bind(event, callback, add='+')
            canvas.bind('<Return>', self.finish_polygon, add='+')
            canvas.bind('<Escape>', self.cancel, add='+')

    def set_fill_available(self, enabled):
        self.allow_fill = enabled
        self.selector["menu"].entryconfigure("Fill", state="normal" if enabled else "disabled")

    def select(self, value):
        self.cancel()
        if value == 'Polygon':
            self.polygon_tools.pack(fill='x')
        else:
            self.polygon_tools.pack_forget()
        self.canvas.config(cursor='crosshair' if value != 'Off' else '')
        if value != 'Off':
            self.pause()

    def point(self, event):
        scale, ox, oy = self.transform()
        env = self.environment()
        return [float(np.clip((event.x - ox) / scale / env.width, 0, 1)),
                float(np.clip((event.y - oy) / scale / env.height, 0, 1))]

    def press(self, event):
        if self.mode.get() == 'Off':
            return
        self.pause()
        point = self.point(event)
        scale, ox, oy = self.transform()
        env = self.environment()
        if not (ox <= event.x <= ox + env.width * scale and oy <= event.y <= oy + env.height * scale):
            return 'break'
        if self.mode.get() == 'Fill':
            if not self.allow_fill:
                return 'break'
            self.commit(copy.deepcopy(env.wall_shapes) + [fill_region(env, point)])
            return 'break'
        if self.mode.get() == 'Polygon':
            self.canvas.focus_set()
            if not self.points or point != self.points[-1]:
                self.points.append(point)
                self.preview_polygon()
            return 'break'
        self.points = [point]
        return 'break'

    def motion(self, event):
        if not self.points or self.mode.get() == 'Polygon':
            return
        point = self.point(event)
        if self.mode.get() == 'Brush':
            self.points.append(point)
        else:
            self.points = [self.points[0], point]
        self.canvas.delete('wall-preview')
        scale, ox, oy = self.transform()
        env = self.environment()
        coords = [(ox + p[0] * env.width * scale, oy + p[1] * env.height * scale) for p in self.points]
        coords = [v for p in coords for v in p]
        if len(coords) >= 4:
            if self.mode.get() == 'Brush':
                self.canvas.create_line(*coords, fill='black', capstyle='round', joinstyle='round', width=max(1, self.width.get() * scale), tags='wall-preview')
            else:
                method = self.canvas.create_rectangle if self.mode.get() == 'Rectangle' else self.canvas.create_oval
                method(*coords, fill='black', outline='', tags='wall-preview')
        return 'break'

    def release(self, event):
        if not self.points or self.mode.get() == 'Polygon':
            return
        self.motion(event)
        env = self.environment()
        shape = dict(kind=self.mode.get(), points=self.points,
                     width=max(4, self.width.get()) / min(env.width, env.height))
        self.points = []
        self.canvas.delete('wall-preview')
        self.commit(copy.deepcopy(self.shapes()) + [shape])
        return 'break'

    def undo(self):
        if self.points and self.mode.get() == 'Polygon':
            self.points.pop()
            self.preview_polygon()
            return
        self.commit(copy.deepcopy(self.shapes()[:-1]))

    def clear(self):
        self.cancel()
        self.commit([])

    def cancel(self, event=None):
        self.points = []
        self.canvas.delete('wall-preview')

    def preview_polygon(self):
        if self.mode.get() != 'Polygon':
            return
        self.canvas.delete('wall-preview')
        if not self.points:
            return
        scale, ox, oy = self.transform()
        env = self.environment()
        points = [(ox + x * env.width * scale, oy + y * env.height * scale) for x, y in self.points]
        if len(points) >= 3:
            self.canvas.create_polygon(*points, fill='', outline='black', dash=(4, 3), tags='wall-preview')
        elif len(points) == 2:
            self.canvas.create_line(*points, fill='black', tags='wall-preview')
        for x, y in points:
            self.canvas.create_oval(x-3, y-3, x+3, y+3, fill='black', tags='wall-preview')

    def finish_polygon(self, event=None):
        if self.mode.get() != 'Polygon':
            return
        if len({tuple(point) for point in self.points}) >= 3:
            points = np.asarray(self.points)
            if np.linalg.matrix_rank(points - points[0]) == 2:
                self.pause()
                shape = dict(kind='Polygon', points=self.points)
                self.cancel()
                self.commit(copy.deepcopy(self.shapes()) + [shape])
        return 'break'


def draw_features(canvas, environment, transform):
    """Draw zone fields and resource markers beneath the moving agents."""
    scale, ox, oy = transform
    width, height = environment.width * scale, environment.height * scale
    features = environment.features
    canvas.delete('environment-features')
    gradients = [features.weight(i) for i, zone in enumerate(features.zones) if zone['gradient']]
    if gradients:
        import tkinter as tk
        weight = np.maximum.reduce(gradients)
        w, h = max(1, min(1600, int(width))), max(1, min(1600, int(height)))
        sample = weight[np.linspace(0, weight.shape[0]-1, h).astype(int)[:, None],
                        np.linspace(0, weight.shape[1]-1, w).astype(int)[None, :]]
        pixels = (255 - sample[..., None] * np.array([85, 45, 20])).astype(np.uint8)
        photo = tk.PhotoImage(data=f"P6\n{w} {h}\n255\n".encode() + pixels.tobytes(), format='PPM')
        canvas._feature_images.append(photo)
        canvas.create_image(ox + width / 2, oy + height / 2, image=photo, tags='environment-features')
    for i, zone in enumerate(features.zones):
        if zone['gradient'] and zone['show_edges'] and zone['gradient_radius'] > 0:
            inside, distance, _ = features.fields[i]
            # Outline the complete zone and its exterior transition band.
            band = inside | (distance <= zone['gradient_radius'])
            for _, points in _image_contours(np.where(band, 0, 255).astype(np.uint8)):
                coords = [v for x, y in points for v in (ox+x*width, oy+y*height)]
                if len(coords) >= 6:
                    canvas.create_polygon(*coords, fill='', outline='#83a5bc', dash=(3,3), tags='environment-features')
        for shape in zone['shapes']:
            points = shape.get('points', [])
            if not points:
                continue
            coords = [v for x, y in points for v in (ox+x*width, oy+y*height)]
            if shape['kind'] == 'Brush':
                canvas.create_line(*coords, fill='#94bdce', width=max(1, shape.get('width', .01)*min(width,height)), tags='environment-features')
            else:
                method = {'Rectangle': canvas.create_rectangle, 'Ellipse': canvas.create_oval, 'Polygon': canvas.create_polygon}[shape['kind']]
                method(*coords, fill='' if zone['gradient'] else '#d9edf4', outline='#6097b2', tags='environment-features')
    for i, resource in enumerate(features.resources):
        x, y = resource['position']
        x, y = ox+x*width, oy+y*height
        canvas.create_oval(x-5,y-5,x+5,y+5,fill='#45934c',outline='',tags=('environment-features',f'resource-marker:{i}'))
        canvas.create_text(x,y-10,text='',tags=('environment-features',f'resource-quantity:{i}'))
        r = resource['radius']*scale
        canvas.create_oval(x-r,y-r,x+r,y+r,outline='#9bbf9e',dash=(3,4),tags='environment-features')


def update_resource_markers(canvas, environment):
    for i, resource in enumerate(environment.features.resources):
        remaining = environment.features.remaining[i]
        canvas.itemconfigure(f'resource-marker:{i}', fill='#45934c' if not resource['quantity'] or remaining > 0 else '#aaaaaa')
        canvas.itemconfigure(f'resource-quantity:{i}', text=f'{remaining:.3g}' if resource['quantity'] else '')
