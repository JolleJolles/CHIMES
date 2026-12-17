"""Edit and preview individual trait distributions in agent windows.

Sampling, validation and assignment are implemented by core.heterogeneity;
this module translates display units and user input into those operations.
"""
import copy
import math
import numpy as np
import tkinter as tk
from chimesim.models import model_id
from chimesim.interface.widgets import choice, disclosure

_TRAIT_LABELS = {
    "vector_noise": "Vectorial noise strength",
    "force_alignment": "Force alignment",
    "force_distance": "Force distance",
    "distance_slope": "Distance slope",
    "turn_friction": "Turn friction",
    "angular_diffusion": "Angular diffusion",
    "speed_diffusion": "Speed diffusion",
    "klamser_spacing": "Klamser spacing",
    "klamser_relaxation": "Klamser relaxation",

    "speed_scale": "Speed multiplier", "r_r": "Repulsion range", "r_o": "Orientation range",
    "r_a": "Attraction / max range", "flee_dist": "Threat detection range",
    "max_turn": "Max turn", "noise": "Heading noise", "attraction_start": "Attraction inner radius",
    "separation_weight": "Separation strength", "alignment_weight": "Alignment strength",
    "cohesion_weight": "Cohesion strength",
    "information_weight": "Information weight", "preferred_direction": "Preferred direction",
}


def variation_editor(parent, atype, *, fields, model, variation_enabled,
                     variation_visibility, variation_hosts,
                     trait_previews, trait_baselines, traits_dirty, refresh_titles,
                     save_settings, log_changes, refresh_colours, record_traits):
    """Create the distribution editor for a single type, including its preview."""
    labels = {_TRAIT_LABELS[key]: key for key in fields}
    host = tk.Frame(parent)
    if variation_enabled.get():
        host.pack(fill=tk.X, pady=(8, 0))
    parent = tk.Frame(host)
    visible = tk.BooleanVar(value=variation_visibility.get(atype.name, False))

    def show_editor():
        arrow.configure(text="▾" if visible.get() else "▸")
        if visible.get() and variation_enabled.get():
            parent.pack(fill=tk.X)
            draw_preview()
        else:
            parent.pack_forget()

    def toggle_editor():
        visible.set(not visible.get())
        variation_visibility[atype.name] = visible.get()
        show_editor()
        save_settings()

    heading = tk.Frame(host)
    heading.pack(fill=tk.X)
    arrow = disclosure(heading, toggle_editor)
    label = tk.Label(heading, text="Individual variation")
    label.pack(side=tk.LEFT)
    label.bind("<ButtonRelease-1>", lambda _: toggle_editor())
    variation_hosts[atype.name] = (host, show_editor, visible)
    parameter_var = tk.StringVar(value=next(iter(labels)))
    choice(parent, parameter_var, *labels, command=lambda _: reload_editor()).pack(fill=tk.X)
    row = tk.Frame(parent)
    row.pack(fill=tk.X)
    tk.Label(row, text="Distribution:").pack(side=tk.LEFT)
    mode_var = tk.StringVar(value="Fixed")
    choice(row, mode_var, "Fixed", "Normal", "Uniform", command=lambda _: show_fields()).pack(side=tk.LEFT)
    detail = tk.Frame(parent)
    std_var, low_var, high_var = (tk.StringVar() for _ in range(3))
    std_row = tk.Frame(detail)
    tk.Label(std_row, text="Spread (SD)", width=13, anchor="w").pack(side=tk.LEFT)
    tk.Entry(std_row, textvariable=std_var, width=10).pack(side=tk.LEFT)
    for title, var in (("Minimum", low_var), ("Maximum", high_var)):
        line = tk.Frame(detail)
        line.pack(fill=tk.X)
        tk.Label(line, text=title, width=13, anchor="w").pack(side=tk.LEFT)
        tk.Entry(line, textvariable=var, width=10).pack(side=tk.LEFT)
    note = tk.StringVar()
    tk.Label(parent, textvariable=note, fg="#777777", wraplength=290, justify=tk.LEFT).pack(anchor="w")
    preview = tk.Canvas(parent, height=85, highlightthickness=0, bg="white")
    preview.pack(fill=tk.X)
    message = tk.StringVar()
    tk.Label(parent, textvariable=message, fg="#777777", wraplength=290, justify=tk.LEFT).pack(anchor="w")

    def physical_bounds(key):
        lower, upper = 0., float("inf")
        if key in {"r_r", "r_o", "r_a"}: upper = max(1000., atype.r_a)
        if key == "max_turn": upper = math.pi
        if key == "preferred_direction": lower, upper = -2 * math.pi, 2 * math.pi
        if atype.restricted and model_id(atype.interaction_model) in {"couzin2002", "couzin2005", "vicsek", "boids"} and key in {"r_r", "r_o", "r_a"}:
            upper = max(1000., atype.r_a)
        if key == "attraction_start":
            lower, upper = atype.r_r, atype.r_a
        agents = model.groups[atype.name]
        if model_id(atype.interaction_model) in {"couzin2002", "hemelrijkhildenbrandt2008"} and key in {"r_o", "r_a"}:
            other = "r_r" if key == "r_o" else "r_o"
            lower = max([lower] + [a.individual.get(other, getattr(atype, other)) for a in agents])
        if model_id(atype.interaction_model) in {"couzin2002", "hemelrijkhildenbrandt2008"} and key in {"r_r", "r_o"}:
            other = "r_o" if key == "r_r" else "r_a"
            upper = min([upper] + [a.individual.get(other, getattr(atype, other)) for a in agents])
        return lower, upper

    def proposed():
        key = labels[parameter_var.get()]
        factor = fields[key]["factor"]
        centre = getattr(atype, key)
        low, high = physical_bounds(key)
        if mode_var.get() != "Fixed":
            if low_var.get().strip():
                entered = float(low_var.get()) * factor
                if not math.isfinite(entered): raise ValueError("Minimum must be finite or blank")
                low = max(low, entered)
            if high_var.get().strip():
                entered = float(high_var.get()) * factor
                if not math.isfinite(entered): raise ValueError("Maximum must be finite or blank")
                high = min(high, entered)
        if not low <= high or not math.isfinite(low):
            raise ValueError("Minimum must not exceed maximum or the valid zone limits")
        if mode_var.get() == "Normal":
            sd = float(std_var.get()) * factor
            if not math.isfinite(sd) or sd < 0 or not low <= centre <= high:
                raise ValueError("Use a nonnegative SD and keep the mean inside the bounds")
            return key, centre, dict(dist="normal", mean=centre, std=sd, clip=(low, high if math.isfinite(high) else None), truncate=True)
        if mode_var.get() == "Uniform":
            if not math.isfinite(high):
                raise ValueError("Uniform requires finite minimum and maximum")
            return key, (low + high) / 2, dict(dist="uniform", low=low, high=high)
        if mode_var.get() != "Fixed":
            raise ValueError("Select Fixed, Normal or Uniform to replace this imported distribution")
        return key, centre, None

    def draw_preview(*_):
        if not visible.get() or not variation_enabled.get():
            return
        preview.delete("all")
        key = labels[parameter_var.get()]
        factor = fields[key]["factor"]
        values = np.array([a.individual.get(key, getattr(atype, key)) / factor for a in model.groups[atype.name]])
        try:
            _, centre, spec = proposed()
            if spec is None:
                x = np.array([centre / factor])
                density = np.ones(1)
            elif spec["dist"] == "uniform":
                x = np.linspace(spec["low"] / factor, spec["high"] / factor, 80)
                density = np.ones(len(x))
            else:
                from scipy.stats import truncnorm
                sd, low, high = spec["std"], spec["clip"][0], spec["clip"][1]
                high = np.inf if high is None else high
                if sd == 0 or low == high:
                    x, density = np.array([centre / factor]), np.ones(1)
                else:
                    start, end = max(low, centre - 3.5 * sd), min(high, centre + 3.5 * sd)
                    x = np.linspace(start / factor, end / factor, 80)
                    density = truncnorm.pdf(x * factor, (low - centre) / sd, (high - centre) / sd, loc=centre, scale=sd)
            minimum = min(x.min(), values.min() if len(values) else x.min())
            maximum = max(x.max(), values.max() if len(values) else x.max())
            if maximum <= minimum:
                padding = max(abs(minimum) * .1, .1)
                minimum, maximum = minimum - padding, maximum + padding
            span = maximum - minimum
            width = max(200, preview.winfo_width() - 28)
            if len(values):
                counts, edges = np.histogram(values, bins=12, range=(minimum, maximum if maximum > minimum else minimum + 1e-6))
                for count, left, right in zip(counts, edges[:-1], edges[1:]):
                    preview.create_rectangle(12 + (left - minimum) / span * width, 62 - 42 * count / max(counts.max(), 1),
                                             12 + (right - minimum) / span * width, 62, fill="#dddddd", outline="")
            coords = [v for xx, yy in zip(x, density) for v in
                      (12 + (xx - minimum) / span * width, 62 - 45 * yy / max(density.max(), 1e-12))]
            if len(coords) >= 4:
                preview.create_line(*coords, fill=atype.color, width=2)
            else:
                preview.create_line(coords[0], 15, coords[0], 62, fill=atype.color, width=2)
            preview.create_text(12, 68, anchor="nw", text=f"{minimum:.3g}", fill="#777777")
            preview.create_text(12 + width, 68, anchor="ne", text=f"{maximum:.3g}", fill="#777777")
        except (ValueError, TypeError):
            preview.create_text(12, 25, anchor="nw", text="Enter valid bounds and spread", fill="#777777")

    def show_fields():
        if mode_var.get() == "Fixed":
            detail.pack_forget()
            note.set("One value for every agent.")
        else:
            detail.pack(fill=tk.X, before=preview)
            if mode_var.get() == "Normal":
                std_row.pack(fill=tk.X, before=detail.winfo_children()[1])
                note.set("Slider = mean; SD sets spread. Bounds are optional.")
            else:
                std_row.pack_forget()
                note.set("Uniform uses min/max; applying sets the slider to their midpoint.")
        draw_preview()

    def reload_editor():
        key = labels[parameter_var.get()]
        factor = fields[key]["factor"]
        spec = atype._distributions.get(key)
        centre = getattr(atype, key)
        low, high = physical_bounds(key)
        if spec:
            mode_var.set(spec["_dist"].title())
            bounds = spec.get("_clip")
            if spec["_dist"] == "uniform":
                low, high = spec.get("low", centre * .5), spec.get("high", centre * 1.5)
            elif bounds:
                low, high = bounds
                low, high = (-np.inf if low is None else low, np.inf if high is None else high)
            std_var.set(f"{spec.get('std', max(abs(centre) * .2, .001)) / factor:.5g}")
        else:
            mode_var.set("Fixed")
            std_var.set(f"{max(abs(centre) * .2, .001) / factor:.5g}")
        low_var.set(f"{low / factor:.5g}" if math.isfinite(low) else "")
        high_var.set(f"{high / factor:.5g}" if math.isfinite(high) else "")
        if not spec and not math.isfinite(high):
            high_var.set(f"{(centre + max(abs(centre) * .5, .1)) / factor:.5g}")
        message.set("Grey: current agents. Line: proposed distribution.")
        show_fields()

    def apply():
        old_specs, old_baseline = copy.deepcopy(atype._distributions), trait_baselines[atype.name].copy()
        try:
            key, centre, spec = proposed()
            setattr(atype, key, centre)
            if spec is None:
                atype._distributions.pop(key, None)
            else:
                atype.set_distribution(key, color_by=False, **spec)
            atype.apply_variation(model.groups[atype.name], key, rng=model.rng)
        except (ValueError, TypeError) as exc:
            atype._distributions = old_specs
            for field, previous in old_baseline.items(): setattr(atype, field, previous)
            message.set(str(exc))
            return
        fields[key]["var"].set(centre / fields[key]["factor"])
        trait_baselines[atype.name] = {key: getattr(atype, key) for key in fields}
        refresh_titles(atype)
        traits_dirty.add(atype.name)
        log_changes()
        record_traits()
        save_settings()
        draw_preview()
        message.set("Applied to current agents; other traits and positions kept.")
        refresh_colours()

    tk.Button(parent, text="Apply variation", command=apply).pack(anchor="w", pady=3)
    for var in (std_var, low_var, high_var): var.trace_add("write", draw_preview)
    preview.bind("<Configure>", draw_preview)
    trait_previews[atype.name] = dict(reload=reload_editor, preview=draw_preview)
    reload_editor()
    show_editor()
