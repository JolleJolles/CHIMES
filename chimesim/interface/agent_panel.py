"""Build the controls for one agent type and its directed relationships.

The session creates and positions each window. This module populates its
contents, using callbacks for live trait changes, rendering and persistence.
Model-specific control availability is defined in models/.
"""
import math
import tkinter as tk
from chimesim.models import model_id, zone_fields
from chimesim.interface.zones import InteractionZones
from chimesim.interface.widgets import disclosure, choice
from chimesim.interface.agent_variation import _TRAIT_LABELS


def build_agent_panel(window, col, atype, *, agents, agent_types, type_count,
                      zone_panels, zone_settings, zone_snapshot, slider_row,
                      agent_controls, trait_controls, trait_baselines, n_vars, panel_counts,
                      perception_radius, reference_speed, variation_editor,
                      relationship_controls, refresh_titles, trait_changed, save_settings,
                      log_changes, draw):
    """Populate one existing agent window using the session's shared bindings."""
    window.type_title = tk.Label(col, text=f"Agent type {atype.name[1:]}", fg=atype.color,
                                font=("TkDefaultFont", 16, "bold"), anchor="w")
    window.type_title.pack(fill=tk.X, pady=(0, 8))
    if model_id(atype.interaction_model) not in {"klamser2021", "ginelli2010", "ballerini2008"}:
        zone_host = tk.Frame(col)
        zone_host.pack(fill=tk.X)
        zone_panels[atype.name] = InteractionZones(zone_host,
            lambda t=atype: zone_snapshot(t),
            settings={**zone_settings, **zone_settings.get('types', {}).get(atype.name, {})},
            on_change=lambda: save_settings())
    size_multiplier = tk.DoubleVar(value=atype.size_multiplier)

    def _on_size(value, agent_type=atype):
        agent_type.size_multiplier = float(value)
        log_changes()
        draw()
    size_scale = slider_row(col, "Body size ×", size_multiplier, .1, max(5., atype.size_multiplier), .1, _on_size)
    agent_controls[f"{atype.name}.size"] = (f"Agent {atype.name} · Body size", size_scale)
    trait_controls[atype.name] = {}
    trait_baselines[atype.name] = {key: getattr(atype, key) for key in _TRAIT_LABELS}

    def trait_slider(parent, label, field, var, low, high, resolution, callback=None, factor=1.):
        base_label = label if isinstance(label, tk.StringVar) else tk.StringVar(value=label)
        title = tk.StringVar()
        trait_controls[atype.name][field] = dict(var=var, label=base_label, title=title, factor=factor)
        base_label.trace_add("write", lambda *_: refresh_titles(atype))
        refresh_titles(atype)
        trait_controls[atype.name][field]["scale"] = slider_row(parent, title, var, low, high, resolution,
                    lambda value: trait_changed(atype, field, float(value) * trait_controls[atype.name][field]["factor"], callback))
    n_vars[atype.name] = tk.IntVar(value=panel_counts.get(atype.name, len(agents)))
    kind = model_id(atype.interaction_model)
    restricted = atype.restricted
    def section(title):
        header = tk.Frame(col)
        header.pack(fill=tk.X, pady=(8, 0))
        body = tk.Frame(col)
        body.pack(fill=tk.X)
        def toggle():
            if body.winfo_manager():
                body.pack_forget()
                arrow.configure(text="▸")
            else:
                body.pack(fill=tk.X, after=header)
                arrow.configure(text="▾")
        arrow = disclosure(header, toggle)
        arrow.configure(text="▾")
        label = tk.Label(header, text=title, font=("TkDefaultFont", 12, "bold"))
        label.pack(side=tk.LEFT)
        label.bind("<ButtonRelease-1>", lambda _: toggle())
        return body

    interactions = section("Social interactions")
    if kind == "ballerini2008":
        selection = tk.StringVar(value=atype.neighbour_selection if atype.neighbour_selection != "model" else "nearest")
        tk.Label(interactions, text="Neighbour selection").pack(anchor="w")
        choice(interactions, selection, *("nearest", "metric") if restricted else ("nearest", "metric", "voronoi", "visual"),
               command=lambda value: (setattr(atype, "neighbour_selection", value), log_changes(), save_settings(), draw())).pack(fill=tk.X)
        slider_row(interactions, "Nearest neighbour count", tk.DoubleVar(value=atype.neighbour_count), 1, 50, 1,
                   lambda value: (setattr(atype, "neighbour_count", int(float(value))), log_changes(), save_settings(), draw()))
        weighted = tk.BooleanVar(value=atype.ballerini_weighted)
        tk.Checkbutton(interactions, text="Distance / rank weighting (Fig. S6)", variable=weighted,
                       command=lambda: (setattr(atype, "ballerini_weighted", weighted.get()), log_changes(), save_settings(), draw())).pack(anchor="w")
        slider_row(interactions, "Predator turning strength", tk.DoubleVar(value=atype.ballerini_predator_strength), 0, 1, .01,
                   lambda value: (setattr(atype, "ballerini_predator_strength", float(value)), log_changes(), save_settings(), draw()))
    if not restricted and kind not in {"klamser2021", "ballerini2008"}:
        selection = tk.StringVar(value=atype.neighbour_selection)
        tk.Label(interactions, text="Neighbour selection").pack(anchor="w")
        choice(interactions, selection, "model", "metric", "voronoi", "nearest", "visual",
               command=lambda value: (setattr(atype, "neighbour_selection", value), log_changes(), save_settings(), draw())).pack(fill=tk.X)
        count = tk.DoubleVar(value=atype.neighbour_count)
        slider_row(interactions, "Nearest neighbour count", count, 1, 50, 1,
                   lambda value: (setattr(atype, "neighbour_count", int(float(value))), log_changes(), save_settings(), draw()))
        slider_row(interactions, "Minimum visible angle (°)", tk.DoubleVar(value=atype.visual_angle_threshold),
                   0, 20, .1, lambda value: (setattr(atype, "visual_angle_threshold", float(value)), log_changes(), save_settings(), draw()))
    if kind == "hemelrijkhildenbrandt2008":
        for field, label, high in (("separation_weight", "Separation strength", 20),
                                   ("alignment_weight", "Alignment strength", 20),
                                   ("cohesion_weight", "Cohesion strength", 20)):
            trait_slider(interactions, label, field, tk.DoubleVar(value=getattr(atype, field)), 0, high, .1)
    if kind == "klamser2021":
        for field, label, high in (
                ("force_alignment", "Alignment strength", 10.),
                ("force_distance", "Distance force strength", 10.),
                ("distance_slope", "Distance force steepness", 10.),
                ("klamser_spacing", "Preferred spacing (reference units)", 10.)):
            trait_slider(interactions, label, field, tk.DoubleVar(value=getattr(atype, field)),
                         0., max(high, getattr(atype, field)), .05)
    for field, label in zone_fields(kind, restricted).items():
        low = atype.r_r if field in {"r_o", "attraction_start"} else 0.
        high = max(1000., atype.r_a)
        factor = max(perception_radius, 1e-10) if kind == "boids" and field == "r_a" and type_count > 1 else 1.
        if kind == "boids" and field == "r_a" and type_count > 1:
            label = "Boids visual range modifier"
        trait_slider(interactions, label, field, tk.DoubleVar(value=getattr(atype, field) / factor),
                     low / factor, max(high, getattr(atype, field)) / factor,
                     .05 if factor != 1. else 1., factor=factor)
        if kind == "boids" and field == "r_a" and type_count == 1:
            control = trait_controls[atype.name][field]["scale"]
            control.control_row.pack_forget()
            control.control_separator.pack_forget()
    if kind == "couzin2005":
        trait_slider(interactions, "Information weight (ω)", "information_weight",
                     tk.DoubleVar(value=atype.information_weight), 0,
                     max(5., atype.information_weight), .05)
        direction = math.degrees(atype.preferred_direction)
        trait_slider(interactions, "Preferred direction (°)", "preferred_direction",
                     tk.DoubleVar(value=direction), min(-360., direction), max(360., direction), 1,
                     factor=math.pi / 180)
    if kind == "boids":
        for field, label, high, resolution in (("separation_weight", "Separation strength", 5., .1),
                ("alignment_weight", "Alignment strength", 5., .1),
                ("cohesion_weight", "Cohesion strength", 5., .1)):
            trait_slider(interactions, label, field, tk.DoubleVar(value=getattr(atype, field)), 0., max(high, getattr(atype, field)), resolution)

    if not restricted:
        visual_multiplier = tk.DoubleVar(value=atype.visual_range_multiplier)
        visual_scale = slider_row(interactions, "Visual range cap ×", visual_multiplier, 0, max(5., atype.visual_range_multiplier), .1,
                    lambda value, t=atype: (setattr(t, "visual_range_multiplier", float(value)), draw()))
        agent_controls[f"{atype.name}.visual_range_multiplier"] = (f"Agent {atype.name} · Visual range cap multiplier", visual_scale)
    if not restricted:
        det_v = tk.DoubleVar(value=atype.flee_dist)

        def _on_det(val, t=atype): t.flee_dist = float(val)
        trait_slider(interactions, "Threat detect range", "flee_dist", det_v, 0, max(400, atype.flee_dist), 10, _on_det)

    movement = section("Variable speed" if kind in {"klamser2021", "hemelrijkhildenbrandt2008"} else "Movement")
    if kind == "hemelrijkhildenbrandt2008":
        for field, label, low, high in (("hh_relaxation", "Cruise speed recovery time", .01, 2),
                                        ("hh_max_force", "Maximum force", 0, 20),
                                        ("hh_noise", "Random force", 0, 5),
                                        ("hh_density_weight", "Perception reduction per neighbour", 0, 5),
                                        ("hh_adaptation", "Perception adaptation rate", 0, 10)):
            slider_row(movement, label, tk.DoubleVar(value=getattr(atype, field)), low, high, .05,
                       lambda value, field=field: (setattr(atype, field, float(value)), log_changes(), draw()))

    if kind == "klamser2021":
        for field, label, high in (
                ("klamser_relaxation", "Speed recovery rate", 5.),
                ("speed_diffusion", "Speed diffusion", 5.),
                ("turn_friction", "Turning friction", 5.),
                ("angular_diffusion", "Angular diffusion", 5.)):
            trait_slider(movement, label, field, tk.DoubleVar(value=getattr(atype, field)),
                         0., max(high, getattr(atype, field)), .05)
    if kind not in {"vicsek", "ginelli2010", "ballerini2008"} or not restricted:
        ss_v = tk.DoubleVar(value=atype.speed_scale)

        def _on_ss(val, t=atype): t.speed_scale = float(val)
        if kind == "boids":
            reference_speed = max(reference_speed, 1e-10)
            ss_v.set(atype.speed_scale * reference_speed)
            trait_slider(movement, "Maximum speed", "speed_scale", ss_v, 0,
                         max(20., ss_v.get()), .1, _on_ss, factor=1. / reference_speed)
        else:
            trait_slider(movement, "Speed multiplier", "speed_scale", ss_v, 0,
                         max(5.0, atype.speed_scale), .1, _on_ss)

    if kind not in {"vicsek", "ginelli2010", "ballerini2008", "boids", "klamser2021", "hemelrijkhildenbrandt2008"}:
        mt_v = tk.DoubleVar(value=round(math.degrees(atype.max_turn)))
        trait_slider(movement, "Max turn", "max_turn", mt_v, 0, 180, 1, factor=math.pi / 180)

    if kind == "ginelli2010":
        trait_slider(movement, "Vectorial noise strength", "vector_noise", tk.DoubleVar(value=atype.vector_noise), 0, 1, .01)
    if kind not in {"boids", "ginelli2010", "ballerini2008", "klamser2021", "hemelrijkhildenbrandt2008"}:
        no_v = tk.DoubleVar(value=round(math.degrees(atype.noise)))
        trait_slider(movement, ("Heading noise (full width, °)" if kind == "vicsek" else "Heading noise (SD, °)"), "noise", no_v, 0, (360 if kind == "vicsek" else max(90, no_v.get())), 1, factor=math.pi / 180)
    if not restricted and kind not in {"vicsek", "ginelli2010", "ballerini2008", "boids", "klamser2021", "hemelrijkhildenbrandt2008"}:
        memory_var = tk.DoubleVar(value=atype.heading_noise_memory)
        memory_scale = slider_row(movement, "Noise memory (steps)", memory_var, 0, max(50, atype.heading_noise_memory), 1,
                    lambda value, t=atype: setattr(t, "heading_noise_memory", float(value)))
        agent_controls[f"{atype.name}.heading_noise_memory"] = (f"Agent {atype.name} · Noise memory (steps)", memory_scale)

    if trait_controls[atype.name]:
        variation_editor(col, atype)

    # Directed relationships: steering and removal are separate choices.
    others = [t for t in agent_types if t.name != atype.name] if not restricted else []
    if others:
        tk.Frame(col, height=1, bg="#999999").pack(fill=tk.X, pady=4)
        tk.Label(col, text="Relationships", font=("TkDefaultFont", 12, "bold")).pack(anchor=tk.W)
        for other in others:
            variables = {key: tk.BooleanVar(value=other.name in getattr(atype, key))
                         for key in ('pursues', 'flees', 'captures')}

            def change(key, target=other.name, agent_type=atype, variables=variables):
                enabled = variables[key].get()
                if enabled:
                    getattr(agent_type, key).add(target)
                    opposite = {'pursues':'flees', 'flees':'pursues'}.get(key)
                    if opposite:
                        getattr(agent_type, opposite).discard(target)
                        variables[opposite].set(False)
                else:
                    getattr(agent_type, key).discard(target)
                log_changes()
                draw()
            for key, label in (('pursues', 'Pursues'), ('flees', 'Flees'), ('captures', 'Captures')):
                relationship_controls[f"{atype.name}.{key}.{other.name}"] = (
                    f"Agent {atype.name} · {label} {other.name}", variables[key],
                    lambda key=key, change=change: change(key))
                tk.Checkbutton(col, text=f"{label} {other.name}", variable=variables[key],
                               command=lambda key=key, change=change: change(key)).pack(anchor=tk.W)
