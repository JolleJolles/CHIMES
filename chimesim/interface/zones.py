"""Embeddable interaction sectors with optional visual-range display."""
import math
import tkinter as tk
from chimesim.models import effective_visual_range, model_id
from chimesim.core.agents import body_geometry, body_size


class InteractionZones:
    def __init__(self, parent, snapshot, settings=None, on_change=None):
        self.snapshot = snapshot
        settings = settings or {}
        self.on_change = on_change
        self.visible = tk.BooleanVar(value=settings.get('visible', True))
        tk.Checkbutton(parent, text='Show interaction zone diagram', variable=self.visible,
                       command=self._toggle_diagram).pack(anchor='w')
        self.diagram = tk.Frame(parent, bg='white')
        self.show_visual_range = tk.BooleanVar(value=settings.get('show_visual_range', True))
        tk.Checkbutton(self.diagram, text='Show visual range outline (dashed)',
                       variable=self.show_visual_range, command=self._outline_changed,
                       bg='white', activebackground='white').pack(anchor='w', padx=8, pady=4)
        self.canvas = tk.Canvas(self.diagram, bg='white', height=210, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.signature = None
        self.canvas.bind('<Configure>', lambda _: self.render(force=True))
        self._show_diagram()

    def _show_diagram(self):
        if self.visible.get():
            self.diagram.pack(fill=tk.X, pady=(0, 8))
            self.render(force=True)
        else:
            self.diagram.pack_forget()
            self.canvas.delete('all')
            self.signature = None

    def _toggle_diagram(self):
        self._show_diagram()
        if self.on_change:
            self.on_change()

    def _outline_changed(self):
        self.render(force=True)
        if self.on_change:
            self.on_change()

    def settings(self):
        return {'visible': self.visible.get(), 'show_visual_range': self.show_visual_range.get()}

    def render(self, force=False):
        if not self.visible.get() or not self.diagram.winfo_ismapped():
            return
        types, _, fov, visual_range, style, display_scale, repulsion_fov = self.snapshot()
        if not types:
            return
        width, height = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        show_visual_range = self.show_visual_range.get()
        signature = (width, height, show_visual_range, fov, repulsion_fov, visual_range, style, display_scale,
                     tuple((t.name, t.r_r, t.r_o, t.r_a, t.attraction_start, t.interaction_model, t.restricted, body_size(t), t.color, t.visual_range_multiplier) for t in types))
        if not force and self.signature == signature:
            return
        self.signature = signature
        self.canvas.delete('all')
        columns = len(types) if width >= len(types) * 220 else 1
        rows = math.ceil(len(types) / columns)
        cw, ch = width / columns, height / rows
        radius = max(max(t.r_a, body_size(t) * max(1, display_scale), 1) for t in types)
        scale = max(.001, min(cw, ch) - 32) / (2 * radius)
        # Keep agent and zones on one scale without enlarging a lone body.
        max_body_length = max(body_size(t) * (2 + display_scale) / 3 for t in types)
        if max_body_length > 0:
            scale = min(scale, 50 / max_body_length)
        for index, t in enumerate(types):
            cx, cy = (index % columns + .5) * cw, (index // columns + .5) * ch

            def sector(distance, colour, tag, angle=fov, **outline_options):
                if distance <= 0 or angle <= 0:
                    return
                outline_options.setdefault('outline', '#777777')
                r = distance * scale
                box = (cx - r, cy - r, cx + r, cy + r)
                if angle >= 360:
                    self.canvas.create_oval(*box, fill=colour, tags=tag, **outline_options)
                else:
                    self.canvas.create_arc(*box, start=90 - angle / 2, extent=angle,
                                           style=tk.PIESLICE, fill=colour, tags=tag, **outline_options)
            kind = model_id(t.interaction_model)
            angle = 360 if kind in {'vicsek', 'boids', 'couzin2005'} and t.restricted else fov
            sector(t.r_a, '#e0ebf5', 'attraction', angle)
            if kind not in {'vicsek', 'boids', 'couzin2005'}:
                sector(t.r_o, '#dcebdc', 'alignment')
            if kind == 'couzin2002' and not t.restricted:
                sector(t.attraction_start, '', 'attraction-inner')
                sector(t.r_o, '', 'alignment-outer')
            if kind not in {'vicsek', 'boids'}:
                sector(t.r_r, '#f1d4d4', 'repulsion', 360 if t.restricted and kind in {'couzin2002', 'couzin2005'} else repulsion_fov)
            if show_visual_range:
                distance = effective_visual_range(t, visual_range)
                sector(distance, '', 'visual-range', angle, outline='#244d78', width=2, dash=(5, 3))
                self.canvas.create_text(cx, (index // columns + 1) * ch - 4, anchor='s',
                                        text=f'Visual range: {distance:.3g}', fill='#244d78',
                                        tags='visual-range')
            for kind, values in body_geometry(0, 0, -math.pi / 2, body_size(t), style, display_scale=display_scale).items():
                coords = [value * scale + (cx if i % 2 == 0 else cy) for i, value in enumerate(values)]
                if kind == 'polygon':
                    self.canvas.create_polygon(*coords, fill=t.color, outline='', tags='example-agent')
                elif kind == 'circle':
                    self.canvas.create_oval(*coords, fill=t.color, outline='', tags='example-agent')
                else:
                    self.canvas.create_line(*coords, fill=t.color, width=max(1, scale) + 1, tags='example-agent')
