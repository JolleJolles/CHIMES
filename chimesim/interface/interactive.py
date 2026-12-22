"""Interactive windows for viewing a fixed arena and controlling its model."""

import gc
import tkinter as tk
from tkinter import messagebox, filedialog, colorchooser
import time
import json
import warnings
import re
import copy
from collections import deque
from contextlib import ExitStack
from pathlib import Path

import numpy as np
from chimesim.core.simulation import Model
from chimesim.models import (
    ALL_OPTIONS, CORE_OPTIONS, MODELS, RANGE_CIRCLE_MODELS, effective_visual_range,
    model_id, model_options_help,
)
from chimesim.core.agents import AgentType, DEFAULT_AGENT_TYPE, TYPE_COLOURS
from chimesim.core.heterogeneity import change_trait_values
from chimesim.configuration import model_defaults
from chimesim.configuration import SPEED_LIMIT, CAPTURE_DISTANCE, FOV
from chimesim.analysis import metrics
from chimesim.interface.recording import InteractiveRecorder
from chimesim.output.trajectories import agent_snapshot
from chimesim.interface.widgets import slider_row, disclosure, scrollable, bind_wheel, wheel_units, choice, popup_active, show_window, destroy_window, arena_pointer
from chimesim.interface.agent_panel import build_agent_panel
from chimesim.interface.information import draw_information
from chimesim.interface.agent_variation import variation_editor, _TRAIT_LABELS
from chimesim.interface.controller import CustomController
from chimesim.interface.settings_panel import build_settings_panel
from chimesim.interface.arena import RangeCircles, draw_agents, draw_edges, draw_trails
from chimesim.interface.positions import POSITION_HISTORY_TITLE, PositionHistory
from chimesim.interface.visual_network import VisualNetwork
from chimesim.core.environment import Environment
from chimesim.interface.environment_drawing import WallEditor, draw_walls, draw_features, update_resource_markers
from chimesim.interface.environment_panel import EnvironmentPanel
from chimesim.configuration import load_file as _load_file, _resolve_settings
from chimesim.configuration import flatten, display_preferences, interface_configuration, load_interface, DEFAULTS

_MAX_TYPES = 3
_GROUP_METRICS_TITLE = "Live group metrics"


def _arena_transform(width, height, view_width, view_height):
    """Uniform scale and centred offsets; viewing never changes model geometry."""
    scale = min(max(1, view_width) / width, max(1, view_height) / height)
    return scale, (view_width - width * scale) / 2, (view_height - height * scale) / 2


def _load_settings():
    from chimesim.configuration import last_scenario
    return {**display_preferences(), **flatten(last_scenario())}


def _save_settings(data):
    from chimesim.configuration import save_session
    try:
        save_session(data)
    except (OSError, ValueError) as exc:
        warnings.warn(f"Could not save session: {exc}", RuntimeWarning)


def _prepare_model(saved, agent_types=None, width=None, height=None, bounded=None, mask=None, seed=None):
    if agent_types is not None:
        all_types = [t.clone() for t in agent_types]
    elif saved.get("agents"):
        all_types = [AgentType.from_dict(name, values) for name, values in saved["agents"].items()]
    else:
        all_types = [DEFAULT_AGENT_TYPE.clone()]
    if not 1 <= len(all_types) <= _MAX_TYPES or len({t.name for t in all_types}) != len(all_types):
        raise ValueError(f"The GUI supports 1–{_MAX_TYPES} uniquely named agent types")
    names = {t.name: f"A{i}" for i, t in enumerate(all_types, 1)}
    if all(t.name in {"A1", "A2", "A3"} for t in all_types):
        names = {t.name: t.name for t in all_types}
    for agent_type in all_types:
        original_name = agent_type.name
        agent_type.name = names[original_name]
        if agent_types is None and 'color' not in saved.get('agents', {}).get(original_name, {}):
            agent_type.color = TYPE_COLOURS[agent_type.name]
        agent_type.pursues = {names.get(name, name) for name in agent_type.pursues}
        agent_type.flees = {names.get(name, name) for name in agent_type.flees}
        agent_type.captures = {names.get(name, name) for name in agent_type.captures}
        if saved.get("interaction_model") is not None:
            agent_type.interaction_model = saved["interaction_model"]
            if "restricted" not in saved.get("agents", {}).get(agent_type.name, {}):
                agent_type.restricted = True
        agent_type.validate()
    # Resolve the shared scientific settings after mapping GUI type names.
    # The GUI has historically used a visual cap of 200 when unset.
    scientific = {key: value for key, value in saved.items()
                  if key in DEFAULTS or key in {"wall_shapes", "spatial_unit", "zones", "resources"}}
    scientific["visual_range"] = (saved.get("visual_range") if saved.get("visual_range") is not None else 200.)
    resolved, all_types = _resolve_settings(settings=scientific, agent_types=all_types,
                                            width=width, height=height, bounded=bounded,
                                            mask=mask, seed=seed)
    width, height, bounded, mask, seed = (resolved[key] for key in ("width", "height", "bounded", "mask", "seed"))
    model = Model(agent_types=all_types, seed=seed)
    model.env = Environment(width, height, bounded=bounded, mask=mask,
                            avoid_radius=resolved["wall_avoid_radius"],
                            avoid_strength=resolved["wall_strength"], thigmotaxis=resolved["thigmotaxis"],
                            wall_shapes=resolved["wall_shapes"], spawn_radius=resolved["spawn_radius"], zones=resolved["zones"], resources=resolved["resources"])
    for t in all_types:
        model.init_agents(t.name, t.n_default)

    return all_types, model, width, height, bounded, mask, seed


def interactive(agent_types=None, log=False, mask=None, bounded=None, settings=None, seed=None,
        width=None, height=None, window_width=None, window_height=None, interface=None):
    """Run the interactive GUI; settings accepts a dictionary or JSON path.

    Load settings opens a fresh paused session. With log=True, return the metrics
    from the final session. See _interactive_session for arena and window behaviour.
    """
    arguments = dict(agent_types=agent_types, log=log, mask=mask, bounded=bounded,
                     settings=settings, seed=seed, width=width, height=height,
                     window_width=window_width, window_height=window_height, interface=interface)
    while True:
        rows, loaded = _interactive_session(**arguments)
        # Release closed-window reference cycles on the Tk thread before reopening.
        gc.collect()
        if loaded is None:
            return rows
        arguments = dict(settings=loaded, log=log)


def _interactive_session(agent_types=None, log=False, mask=None, bounded=None, settings=None, seed=None,
                 width=None, height=None, window_width=None, window_height=None, benchmark_seconds=None, interface=None):
    """Open simulation, controls, information and per-agent-type windows.

    width/height are initial arena dimensions in model pixels. They stay fixed
    when Lock arena size is selected. Otherwise resizing rescales the
    arena after movement settles. window_width/window_height set the initial
    visualisation size in screen pixels. Explicit arguments override dictionary/JSON settings. With
    settings=None, restore the last GUI session. Lock arena size fixes the space;
    Apply size & reset changes the arena and clears recorded data. Closing the
    simulation exits, and closing any other panel hides it. log=True returns metrics
    for each model step after closing. Seed controls initial randomisation.
    """
    measuring = benchmark_seconds is not None
    if measuring:
        saved = {**flatten(settings), "lock_arena_size": True,
                 "zone_panel": {"visible": False}, "cursor_mode": "off",
                 "information_plots": {key: False for key in ("polarisation", "cohesion", "speed", "milling", "spatial")},
                 "window_layout": {"information": {"visible": False}, "positions": {"visible": False}}}
    elif settings is None:
        saved = _load_settings()
    elif isinstance(settings, (str, Path)):
        saved = {**display_preferences(), **flatten(_load_file(settings))}
    elif isinstance(settings, dict):
        saved = {**display_preferences(), **flatten(settings)}
    else:
        raise TypeError("settings must be a dictionary or JSON path")
    explicit_interface = interface is not None
    if explicit_interface:
        presentation = interface_configuration(saved)["interface"]
        # Grouping is also a saved analysis setting in the scenario.
        presentation.pop("group_distance_multiplier", None)
        saved = {**{k: v for k, v in saved.items() if k not in presentation},
                 **load_interface(interface)}

    def persist(data):
        if not measuring:
            _save_settings(data)

    all_types, model, width, height, bounded, mask, seed = _prepare_model(
        saved, agent_types, width, height, bounded, mask, seed)
    source_names = list(saved.get("agents", {})) if agent_types is None else [t.name for t in agent_types]
    names = dict(zip(source_names, [t.name for t in all_types]))
    root = tk.Tk()
    root.title("Simulation")
    screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight()
    view_w = saved.get("window_width", min(width, int(screen_w * .6))) if window_width is None else window_width
    view_h = saved.get("window_height", min(height, int(screen_h * .7))) if window_height is None else window_height
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 2 for v in (view_w, view_h)):
        root.destroy()
        raise ValueError("Window width and height must be integers >= 2")
    left_w, right_w = 340, 330
    cascade = 26
    left_x, top_y, gap = 12, 30, 12
    control_h = max(300, screen_h - top_y - 40)
    layout = {key: value for key, value in saved.get("window_layout", {}).items()
              if key in {"controls", "simulation", "information", "positions", "custom_controller"} or key.startswith("agent:")}
    for old_name, name in names.items():
        if old_name != name and f"agent:{old_name}" in layout:
            layout[f"agent:{name}"] = layout.pop(f"agent:{old_name}")
    geometry_pattern = re.compile(r"(\d+)x(\d+)([+-]\d+[+-]\d+)")

    def saved_width(key, fallback):
        match = geometry_pattern.fullmatch(str(layout.get(key, {}).get("geometry", "")))
        return int(match[1]) if match and int(match[1]) >= 160 and int(match[2]) >= 120 else fallback

    # Budget the columns together so saved widths cannot move the columns
    # behind one another. Keep a usable simulation viewport on smaller screens.
    available = screen_w - 2 * (left_x + gap)
    left_limit = max(160, (available - 200) // 2)
    left_w = min(left_limit, saved_width("controls", left_w))
    right_w = min(max(160, available - left_w - 200), max(
        saved_width(f"agent:{t.name}", right_w) for t in all_types))
    view_w = min(max(200, view_w if window_width is not None else saved_width("simulation", view_w)),
                 max(200, available - left_w - right_w))
    sim_x = left_x + left_w + gap
    right_x = sim_x + view_w + gap
    windows = {}
    positioned = set()
    window_menu_vars = {}
    aqua = root.tk.call("tk", "windowingsystem") == "aqua"
    menu = tk.Menu(root, name="menubar")

    def _place(window, key, geometry, column_width=None):
        windows[key] = window
        # On macOS the native menu follows the active window. Every simulator
        # panel must expose the same menu, including after a scenario reload.
        if aqua or window is root:
            window.configure(menu=menu)
        stored = layout.get(key, {})
        match = geometry_pattern.fullmatch(str(stored.get("geometry", "")))
        if match and int(match[1]) >= 160 and int(match[2]) >= 120:
            # Start each session at the default anchors. Within the session,
            # rebuilding an agent panel keeps wherever the user moved it.
            if explicit_interface or key in positioned:
                geometry = match[0]
            else:
                default_offsets = geometry[geometry.index('+'):]
                max_height = control_h if key == "controls" else screen_h - top_y - 40
                restored_width = column_width if column_width is not None else min(int(match[1]), screen_w)
                restored_height = min(int(match[2]), max_height)
                geometry = f"{restored_width}x{restored_height}{default_offsets}"
        positioned.add(key)
        window.geometry(geometry)
        layout[key] = dict(geometry=geometry, visible=stored.get('visible',True))
        if key != "simulation" and stored.get("visible", True) is False:
            window.withdraw()
        window.protocol("WM_DELETE_WINDOW", lambda: _hide(window, key))

    def _hide(window, key):
        if key == "custom_controller" and custom_controller.dialog is not None and custom_controller.dialog.winfo_exists():
            custom_controller.dialog.destroy()
        if key == "controls":
            show_controls_var.set(False)
        layout[key] = dict(geometry=window.geometry(), visible=False)
        window.withdraw()
        if key in window_menu_vars:
            window_menu_vars[key].set(False)
        if key == "information":
            show_info_var.set(False)
        if key == "positions":
            show_positions_var.set(False)
        persist(_collect_settings())

    _place(root, "simulation", f"{view_w}x{view_h}+{sim_x}+{top_y}", column_width=view_w)
    root.minsize(200, 150)
    view_toolbar = tk.Frame(root, padx=6, pady=3)
    view_toolbar.pack(side=tk.TOP, fill=tk.X)
    canvas = tk.Canvas(root, bg="#e8e8e8", highlightthickness=0)
    horizontal = tk.Scrollbar(root, orient=tk.HORIZONTAL)
    horizontal.pack(side=tk.BOTTOM, fill=tk.X)
    vertical = tk.Scrollbar(root, orient=tk.VERTICAL)
    vertical.pack(side=tk.RIGHT, fill=tk.Y)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    controls = tk.Toplevel(root)
    controls.title("Controls")
    _place(controls, "controls", f"{left_w}x{control_h}+{left_x}+{top_y}", column_width=left_w)
    info = tk.Toplevel(root)
    info.title(_GROUP_METRICS_TITLE)
    info.minsize(340,280)
    _place(info, "information", f"440x{min(900, screen_h - 120)}+{sim_x + gap}+{top_y + 2 * gap}")
    plot_titles = {
        "polarisation": "Polarisation (largest group)",
        "cohesion": "Cohesion (largest-group NND)",
        "speed": "Mean speed",
        "milling": "Milling (within spatial groups)",
        "spatial": "Spatial groups (all types, ≥2 agents)",
    }
    plot_labels = ("Polarisation", "Cohesion", "Speed", "Milling", "Spatial groups")
    saved_plots = saved.get("information_plots", {})
    if not isinstance(saved_plots, dict):
        saved_plots = {}
    plot_choices = {key: tk.BooleanVar(value=saved_plots.get(key, True)) for key in plot_titles}
    plot_controls = tk.LabelFrame(info, text="Plots", padx=4)
    plot_controls.pack(side=tk.TOP, fill=tk.X)

    def _change_information_plots():
        _refresh_info(force=True)
        persist(_collect_settings())
    for i, (key, label) in enumerate(zip(plot_titles, plot_labels)):
        tk.Checkbutton(plot_controls, text=label, variable=plot_choices[key],
                       command=_change_information_plots).grid(row=i // 3, column=i % 3, sticky="w")
    info_scroll = tk.Scrollbar(info)
    info_canvas = tk.Canvas(info, bg="white", highlightthickness=0, yscrollcommand=info_scroll.set)
    info_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    info_scroll.config(command=info_canvas.yview)

    def _info_scroll_visibility(first, last):
        info_scroll.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            info_scroll.pack_forget()
        elif not info_scroll.winfo_manager():
            info_scroll.pack(side=tk.RIGHT, fill=tk.Y, before=info_canvas)
    info_canvas.config(yscrollcommand=_info_scroll_visibility)
    bind_wheel(info, lambda event: info_canvas.yview_scroll(wheel_units(event), "units"))

    state = dict(active=False, moving=False, timer=None, settle=None, remaining=0,
                 step=0, fps=0., last_frame=time.perf_counter(), last_info=0., closing=False,
                 reload_settings=None, mouse_pointer=None)
    benchmark_result = None
    benchmark_frames = 0
    benchmark_start = None
    rows = [] if log else None
    status = tk.StringVar(value="Paused")
    n_vars, panels, panel_counts, zone_labels = {}, {}, {}, {}
    min_speed_var = tk.DoubleVar(value=saved.get("min_speed", 0.))
    speed_var = tk.DoubleVar(value=saved.get("desired_speed", SPEED_LIMIT))
    repulsion_fov_var = tk.DoubleVar(value=saved.get("repulsion_fov_deg") if saved.get("repulsion_fov_deg") is not None else saved.get("fov_deg", FOV))
    fov_var = tk.DoubleVar(value=saved.get("fov_deg", FOV))
    capture_distance_var = tk.DoubleVar(value=saved.get("capture_distance", CAPTURE_DISTANCE))
    bounded_var = tk.BooleanVar(value=bounded)
    wall_ar_var = tk.DoubleVar(value=model.env.avoid_radius)
    wall_as_var = tk.DoubleVar(value=model.env.avoid_strength)
    wall_thig_var = tk.DoubleVar(value=model.env.thigmotaxis)
    initial_cursor = saved.get('cursor_mode', 'off')
    cursor_mode_var = tk.StringVar(value=initial_cursor if initial_cursor in {'off','repel','attract'} else 'off')
    variation_enabled = tk.BooleanVar(value=saved.get("variation_controls_enabled", True))
    variation_hosts = {}
    saved_variation = saved.get("agent_variation_panels", {})
    variation_visibility = dict(saved_variation) if isinstance(saved_variation, dict) else {}
    show_visual_var = tk.BooleanVar(value=saved.get("show_visual_neighbours", False))
    visual_range_var = tk.DoubleVar(value=(saved.get("visual_range") if saved.get("visual_range") is not None else 200.))
    visual_fraction_var = tk.DoubleVar(value=saved.get("visual_fraction", .05))
    show_perception_var = tk.BooleanVar(value=saved.get("show_perception_circles", False))
    range_visibility = tk.DoubleVar(value=saved.get("visual_range_visibility", 10))
    perception_var = tk.DoubleVar(value=saved.get("boids_perception_radius", all_types[0].r_a))
    perception_base = [perception_var.get()]
    show_edges_var = tk.BooleanVar(value=saved.get("show_edges", False))
    show_info_var = tk.BooleanVar(value=info.state() != "withdrawn")
    show_scale_var = tk.BooleanVar(value=saved.get("show_scale_bar", True))
    show_trails_var = tk.BooleanVar(value=saved.get("show_trails", False))
    trail_length_var = tk.IntVar(value=max(1, min(500, int(saved.get("trail_length", 50)))))
    grouping_var = tk.DoubleVar(value=saved.get("group_distance_multiplier", 2.5))
    positions = PositionHistory(root, _TRAIT_LABELS,
                                colour_mode=saved.get("position_colour", "Type colours"),
                                order_by=saved.get("position_order_by", "Agent ID"),
                                view=saved.get("position_view", "Spatial leadership"),
                                on_change=lambda: _change_position_colour(sync_view=False),
                                palette=saved.get('position_palette', 'RdBu_r'),
                                statistic=saved.get('position_statistic', 'Instantaneous'))
    layout.setdefault("positions", dict(visible=False))
    _place(positions.window, "positions", f"800x{min(650, screen_h - 120)}+{sim_x + 2 * gap}+{top_y + 3 * gap}")
    positions.window.minsize(460, 220)
    show_positions_var = tk.BooleanVar(value=positions.window.state() != "withdrawn")
    position_colours = {}
    trails = {}
    info_history = deque(maxlen=180)
    type_colours = {}
    trait_controls, trait_baselines, trait_previews = {}, {}, {}
    cluster_state = dict(last_time=-float("inf"), groups=0, isolated=0, link_distance=0., milling={})
    type_count_var = tk.StringVar(value=str(len(all_types)))
    show_controls_var = tk.BooleanVar(value=controls.state() != "withdrawn")
    steps_per_frame = tk.IntVar(value=1)
    width_var, height_var = tk.StringVar(value=str(width)), tk.StringVar(value=str(height))
    spatial_unit_var = tk.StringVar(value=saved.get("spatial_unit", ""))
    view = [1., 0., 0.]
    camera = dict(zoom=1., x=.5, y=.5, drag=None)
    placement_type = tk.StringVar(value="Off")
    display_size_var = tk.DoubleVar(value=saved.get("display_size", 1.))
    body_style = tk.StringVar(value=saved.get("body_style", "Triangle"))
    lock_var = tk.BooleanVar(value=saved.get("lock_arena_size", False))
    record_var = tk.BooleanVar(value=False)
    recording_status = tk.StringVar(value="Not recording — 0 samples")
    recorder = InteractiveRecorder()
    traits_dirty = recorder.traits_dirty
    state["canvas_size"] = None

    def _record_state(force=False, previous=None):
        if not record_var.get() and not force:
            return
        _log_parameter_changes()
        _record_traits()
        recorder.record_state(model, state["step"], previous, _mouse_position(), cursor_mode_var.get())
        _refresh_recording_controls()

    def _reset_recording():
        recorder.reset()
        _record_state()
        _refresh_recording_controls()

    selected_model = model_id(saved.get("interaction_model", all_types[0].interaction_model))
    model_var = tk.StringVar(value=selected_model)
    model_label = tk.StringVar(value=MODELS[selected_model])
    restricted_var = tk.BooleanVar(value=all(t.restricted for t in all_types))
    for t in all_types:
        t.interaction_model = selected_model

    def _scrollable(window):
        return scrollable(window, screen_w, screen_h, top_y)

    top = _scrollable(controls)
    agent_controls, relationship_controls = {}, {}
    custom_window = tk.Toplevel(root)
    custom_window.title("Custom controller")
    layout.setdefault("custom_controller", {"visible": False})
    _place(custom_window, "custom_controller", f"340x400+{left_x}+{top_y}")
    custom_controller = CustomController(custom_window, _scrollable(custom_window),
                                        saved.get("custom_controls", []),
                                        lambda: persist(_collect_settings()),
                                        labels=saved.get("custom_control_labels", {}))

    def _redraw_arena():
        view[:] = _arena_transform(model.env.width, model.env.height,
                                   canvas.winfo_width(), canvas.winfo_height())
        view[0] *= camera["zoom"]
        for axis, dimension, screen in (("x", model.env.width, canvas.winfo_width()),
                                         ("y", model.env.height, canvas.winfo_height())):
            extent = dimension * view[0]
            offset = (screen - extent) / 2 if extent <= screen else min(0., max(screen - extent, screen / 2 - camera[axis] * extent))
            view[1 if axis == "x" else 2] = offset
            camera[axis] = (screen / 2 - offset) / extent
            bar = horizontal if axis == "x" else vertical
            bar.set(max(0., -offset / extent), min(1., (screen - offset) / extent))
        scale, ox, oy = view
        canvas.delete("arena")
        canvas.delete("walls")
        canvas.create_rectangle(ox, oy, ox + model.env.width * scale, oy + model.env.height * scale,
                                fill="white", outline="", tags="arena")
        canvas.create_rectangle(ox, oy, ox + model.env.width * scale, oy + model.env.height * scale,
                                fill="", outline="#444444", width=2,
                                dash=() if model.env.bounded else (4, 4), tags=("arena", "arena-border"))
        canvas._feature_images = []
        draw_features(canvas, model.env, view)
        draw_walls(canvas, model.env, view)
        if canvas.find_withtag("environment-features"):
            canvas.tag_lower("environment-features", "walls" if canvas.find_withtag("walls") else "arena-border")
        canvas.tag_lower("walls")
        canvas.tag_lower("arena")
        wall_editor.preview_polygon()

    zone_settings = copy.deepcopy(saved.get('zone_panel', {}))
    zone_panels = {}

    def _zone_settings():
        preferences = copy.deepcopy(zone_settings.get('types', {}))
        preferences.update({name: panel.settings() for name, panel in zone_panels.items()})
        return dict(visible=zone_settings.get('visible', True), types=preferences)

    def _draw_edges():
        draw_edges(canvas, model.all_agents, model.env, view, show_edges_var.get())

    def _update_trails():
        if not show_trails_var.get():
            trails.clear()
            return
        alive = {agent.unique_id for agent in model.all_agents}
        for uid in set(trails) - alive:
            del trails[uid]
        for agent in model.all_agents:
            trails.setdefault(agent.unique_id, deque(maxlen=trail_length_var.get())).append((agent.x, agent.y))

    def _toggle_trails():
        trails.clear()
        _update_trails()
        draw()

    def _set_grouping_multiplier(value):
        positions.clear()
        position_colours.clear()
        # A new cutoff defines a different grouping. Start its history afresh.
        info_history.clear()
        cluster_state.update(groups=0, isolated=0, link_distance=0., milling={})
        grouping_status.set("Calculating spatial groups…")
        _refresh_info(force=True)
        persist(_collect_settings())

    def _set_trail_length(value):
        length = int(float(value))
        for uid, points in list(trails.items()):
            trails[uid] = deque(points, maxlen=length)
        draw()

    def _agent_colour(agent):
        base = (agent.color or agent.type.color) if positions.colour_var.get() == 'Trait colours' else agent.type.color
        return position_colours.get(agent.unique_id, base)

    def _draw_trails():
        draw_trails(canvas, model.all_agents, model.env, view, trails, show_trails_var.get(), _agent_colour)

    def _update_positions(force=False):
        if positions.window.state() == "withdrawn" and positions.colour_var.get() in {"Type colours", "Trait colours"} and info.state() == "withdrawn":
            position_colours.clear()
            return
        if positions.update(model.all_agents, model.env, grouping_var.get(), state["step"], force=force):
            position_colours.clear()
            position_colours.update(positions.colours())

    def _show_positions():
        _show(positions.window)
        show_positions_var.set(True)
        _update_positions(force=True)

    def _change_position_colour(_value=None, *, sync_view=True):
        if sync_view and positions.colour_var.get() in {'Spatial leadership', 'Centre distance'}:
            positions.mode_var.set(positions.colour_var.get())
        position_colours.clear()
        position_colours.update(positions.colours())
        positions.render()
        draw()
        _update_positions(force=True)
        persist(_collect_settings())
        draw()

    def _sync_zone_limits():
        for t in all_types:
            cap = max(1000., t.r_a, t.r_o, t.r_r)
            controls_for_type = trait_controls.get(t.name, {})
            kind = model_id(t.interaction_model)
            limits = (("r_r", 0., t.r_o if kind in {"couzin2002", "hemelrijkhildenbrandt2008"} else t.r_a),
                      ("r_o", t.r_r, t.r_a), ("r_a", t.r_o if kind in {"couzin2002", "hemelrijkhildenbrandt2008"} else t.r_r if kind not in {"vicsek", "boids", "ginelli2010", "ballerini2008"} else 0., cap),
                      ("attraction_start", t.r_r, t.r_a))
            for key, low, high in limits:
                item = controls_for_type.get(key)
                if item and "scale" in item:
                    widget = item['scale']
                    if float(widget.cget('from')) != low / item['factor'] or float(widget.cget('to')) != high / item['factor']:
                        widget.config(from_=low / item['factor'], to=high / item['factor'])
                    if item['var'].get() != getattr(t, key) / item['factor']:
                        item['var'].set(getattr(t, key) / item['factor'])
                    trait_baselines[t.name][key] = getattr(t, key)

    def _mouse_position():
        if placement_type.get() != "Off" or feature_panel.resource_placement.get():
            return None
        if cursor_mode_var.get() == 'off' or state['mouse_pointer'] is None:
            return None
        if wall_editor.mode.get() != 'Off' or camera['drag'] is not None:
            return None
        return arena_pointer(state['mouse_pointer'], view, (model.env.width, model.env.height),
                             (canvas.winfo_width(), canvas.winfo_height()))

    def _draw_mouse_predator():
        canvas.delete('mouse-predator')
        point = _mouse_position()
        if point is not None:
            scale, ox, oy = view
            x, y = ox + point[0]*scale, oy + point[1]*scale
            colour = '#c63838' if cursor_mode_var.get() == 'repel' else '#269c70'
            canvas.create_oval(x-7, y-7, x+7, y+7, outline=colour, width=2, tags='mouse-predator')
            canvas.create_line(x-10, y, x+10, y, fill=colour, tags='mouse-predator')
            canvas.create_line(x, y-10, x, y+10, fill=colour, tags='mouse-predator')

    def _mouse_move(event):
        state['mouse_pointer'] = (event.x, event.y)
        _draw_mouse_predator()

    def _mouse_leave(_event):
        state['mouse_pointer'] = None
        canvas.delete('mouse-predator')

    def _set_cursor_mode(mode):
        cursor_mode_var.set(mode.lower())
        recorder.mouse_trajectory.reset()
        _draw_mouse_predator()
        _log_parameter_changes()
        persist(_collect_settings())

    range_circles = RangeCircles(canvas)

    def draw():
        update_resource_markers(canvas, model.env)
        if not popup_active(root):
            _sync_zone_limits()
            if custom_controller.window.state() != "withdrawn":
                _sync_custom_scales()
            for panel in zone_panels.values():
                if panel.visible.get():
                    panel.render()
            _update_positions()
        agents = model.all_agents
        range_circles.draw(agents, model.env, view,
                                show_perception_var.get(), visual_range_var.get(),
                                background=canvas.cget("background"), visibility=range_visibility.get())
        if show_perception_var.get():
            if canvas.find_withtag("walls"):
                canvas.tag_lower("perception-circles", "walls")
                canvas.tag_raise("arena-border", "walls")
            else:
                canvas.tag_lower("perception-circles", "arena-border")
        _draw_edges()
        _draw_trails()
        visual_range = visual_range_var.get()
        fov = fov_var.get()
        visual_network.draw(agents, model.env, view, show_visual_var.get(),
                            body_style.get(),
                            tuple(360. if a.type.restricted and model_id(a.type.interaction_model) in {"boids", "vicsek", "couzin2005", "ginelli2010", "ballerini2008"}
                                  else fov for a in agents),
                            tuple(effective_visual_range(a.type, visual_range, a.individual.get("r_a", a.type.r_a))
                                  if model_id(a.type.interaction_model) in RANGE_CIRCLE_MODELS
                                  else visual_range * a.type.visual_range_multiplier for a in agents),
                            visual_fraction_var.get(), state["step"])
        canvas.tag_raise("visual-network")
        draw_agents(canvas, agents, model.env, view, body_style.get(), display_size_var.get(), _agent_colour)
        canvas.tag_raise("arena-border")
        canvas.tag_raise("wall-preview")
        _draw_distance_scale()
        _draw_mouse_predator()

    def _draw_distance_scale():
        canvas.delete("distance-scale")
        if not show_scale_var.get():
            return
        x, y = 18, canvas.winfo_height() - 22
        width = 100 * view[0]
        canvas.create_rectangle(x - 7, y - 12, x + width + 7, y + 12,
                                fill="white", outline="", tags="distance-scale")
        canvas.create_line(x, y, x + width, y, fill="#333333", width=2, tags="distance-scale")
        for fraction in (0, .25, .5, .75, 1):
            tick = x + width * fraction
            canvas.create_line(tick, y - 5, tick, y + 5, fill="#333333", tags="distance-scale")
        if unit := spatial_unit_var.get().strip():
            canvas.create_text(x + width + 10, y, text=f"100 {unit}", anchor="w", tags="distance-scale")
        fps = canvas.create_text(18, 18, text=f"FPS: {state['fps']:.0f}", anchor="nw",
                                 fill="#333333", font=("TkDefaultFont", 10), tags="distance-scale")
        left, top, right, bottom = canvas.bbox(fps)
        background = canvas.create_rectangle(left - 6, top - 4, right + 6, bottom + 4,
                                             fill="white", outline="", tags="distance-scale")
        canvas.tag_lower(background, fps)
        canvas.tag_raise("distance-scale")

    visual_network = VisualNetwork(canvas, draw)

    def _positions_ready():
        if state['closing']:
            return
        position_colours.clear()
        position_colours.update(positions.colours())
        draw()
        _refresh_info()
    positions.on_ready = _positions_ready

    def _refresh_info(force=False):
        if popup_active(root):
            return
        now = time.perf_counter()
        if not force and now - state["last_info"] < .15:
            return
        state["last_info"] = now
        _update_positions(force=force)
        info_canvas.delete("all")
        frame = positions.latest_frame
        collective = frame['collective'] if frame is not None else {}
        if frame is not None:
            observed = frame['scores']
            cluster_state.update({key: observed[key] for key in ('groups','isolated','link_distance')},
                                 milling=frame['milling'])
            grouping_status.set(f"Groups: {observed['groups']}   Isolated: {observed['isolated']}   "
                                f"Link distance: {observed['link_distance']:.1f}")
        values = {name: (*collective.get(name, (float('nan'),float('nan'))), metrics.mean_speed(agents),
                        cluster_state['milling'].get(name,float('nan'))) for name, agents in model.groups.items()}
        values['spatial']=(cluster_state['groups'],)
        sample=(state['step'],values)
        if info_history and info_history[-1][0]==state['step']:
            info_history[-1]=sample
        else:
            info_history.append(sample)
        draw_information(info_canvas, model.agent_types, state['step'], state['fps'], values,
                         info_history, cluster_state, {key: var.get() for key, var in plot_choices.items()},
                         plot_titles, positions.colour_var.get())

    def _cancel_frame():
        if state["timer"] is not None:
            root.after_cancel(state["timer"])
            state["timer"] = None

    def _schedule(delay=1):
        if state["active"] and not state["moving"] and state["timer"] is None:
            state["timer"] = root.after(delay, loop)

    def _advance_step():
        _log_parameter_changes()
        point = _mouse_position()
        mode = cursor_mode_var.get()
        previous = agent_snapshot(model.all_agents) if record_var.get() else None
        model.step(
            min_speed=min_speed_var.get(), capture_distance=capture_distance_var.get(),
            desired_speed=speed_var.get(), fov_deg=fov_var.get(),
            visual_range=visual_range_var.get(), repulsion_fov_deg=repulsion_fov_var.get(),
            external_threats=[point] if point is not None and mode == "repel" else None,
            external_attractors=[point] if point is not None and mode == "attract" else None,
        )
        _update_trails()
        state["step"] += 1
        _record_state(previous=previous)
        if rows is not None:
            rows.append({"step": state["step"], "width": model.env.width, "height": model.env.height,
                         **metrics.compute(model.groups, model.env, grouping_var.get()),
                         **{f"resource_{i+1}_remaining":float(q) for i,q in enumerate(model.env.features.remaining)}})

    def loop():
        nonlocal benchmark_frames
        state["timer"] = None
        if not state["active"] or state["moving"] or state["closing"]:
            return
        if state["remaining"] == 0:
            state["remaining"] = steps_per_frame.get()
        deadline = time.perf_counter() + .012
        try:
            while state["remaining"] > 0:
                _advance_step()
                state["remaining"] -= 1
                if time.perf_counter() >= deadline:
                    break
        except (ValueError, RuntimeError) as exc:
            stop_sim()
            if measuring:
                exit_sim()
                return
            messagebox.showerror("Simulation stopped", str(exc), parent=controls)
            return
        if state["remaining"]:
            _schedule()
            return
        now = time.perf_counter()
        dt = now - state["last_frame"]
        state["last_frame"] = now
        if dt > 0:
            state["fps"] = .8 * state["fps"] + .2 / dt
        draw()
        _refresh_info()
        if measuring:
            benchmark_frames += 1
        _schedule(max(1, int(16 - (time.perf_counter() - now) * 1000)))

    def start_sim():
        state["active"] = True
        state["last_frame"] = time.perf_counter()
        status.set("Resizing / moving" if state["moving"] else "Running")
        _schedule()

    def stop_sim():
        state["active"] = False
        state["remaining"] = 0
        state["fps"] = 0.
        _cancel_frame()
        status.set("Paused")
        draw()
        _refresh_info(force=True)

    def _toggle_running():
        if state["closing"]:
            return
        if state["active"]:
            stop_sim()
        else:
            start_sim()

    def _single_step():
        if state["active"] or state["moving"] or state["closing"]:
            return
        try:
            _advance_step()
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror("Simulation stopped", str(exc), parent=controls)
            return
        draw()
        _refresh_info(force=True)

    def _simulation_shortcut(event, action):
        if event.widget in (root, canvas) and not popup_active(root):
            action()
            return "break"

    def _finish_move():
        if state["settle"] is not None:
            root.after_cancel(state["settle"])
            state["settle"] = None
        if state["closing"]:
            return
        if popup_active(root):
            state['settle']=root.after(100,_finish_move)
            return
        size = (canvas.winfo_width(), canvas.winfo_height())
        if min(size) < 2:
            state["moving"] = False
            return
        previous = state["canvas_size"]
        if previous is not None and size != previous and not lock_var.get():
            previous_scale = min(previous[0] / model.env.width, previous[1] / model.env.height)
            w = max(2, round(size[0] / previous_scale))
            h = max(2, round(size[1] / previous_scale))
            camera.update(zoom=1., x=.5, y=.5)
            try:
                environment = Environment(w, h, bounded=model.env.bounded, mask=mask,
                                          avoid_radius=wall_ar_var.get(), avoid_strength=wall_as_var.get(),
                                          thigmotaxis=wall_thig_var.get(), wall_shapes=model.env.wall_shapes, spawn_radius=model.env.spawn_radius, zones=model.env.features.zones, resources=model.env.features.resources)
                agents = model.all_agents
                positions = np.array([[a.x, a.y] for a in agents], dtype=float).reshape(-1, 2)
                positions *= [w / model.env.width, h / model.env.height]
                environment.project_free(positions)
                for a, (x, y) in zip(agents, positions):
                    a.x, a.y = float(x), float(y)
                environment.features.remaining[:] = model.env.features.remaining
                model.env = environment
                trails.clear()
                width_var.set(str(w))
                height_var.set(str(h))
                _record_state()
            except (ValueError, OSError, RuntimeError) as exc:
                state["active"] = False
                messagebox.showerror("Cannot resize arena", str(exc), parent=controls)
        state["canvas_size"] = size
        state["moving"] = False
        state["last_frame"] = time.perf_counter()
        status.set("Running" if state["active"] else "Paused")
        _redraw_arena()
        draw()
        _refresh_info(force=True)
        persist(_collect_settings())
        _schedule()

    def _on_window_change(event):
        if state["closing"] or event.widget not in (root, canvas, controls, info, positions.window, custom_window, *panels.values()):
            return
        if event.widget is canvas and state["canvas_size"] is None and min(event.width, event.height) > 1:
            state["canvas_size"] = (event.width, event.height)
        state["moving"] = True
        _cancel_frame()
        status.set("Resizing / moving" if state["active"] else "Paused")
        if state["settle"] is not None:
            root.after_cancel(state["settle"])
        state["settle"] = root.after(180, _finish_move)

    def _on_release(event):
        if event.widget not in (root,canvas,controls,info,positions.window,custom_window,*panels.values()) or popup_active(root):
            return
        if not state["closing"] and state["moving"]:
            _finish_move()

    def _set_group_count(name, count):
        agents = model.groups[name]
        if count > len(agents):
            model.init_agents(name, count - len(agents))
        elif count < len(agents):
            keep = set(model.rng.choice(len(agents), size=count, replace=False).tolist())
            model.groups[name] = [agent for i, agent in enumerate(agents) if i in keep]
        model.agent_types[name].update_colors(model.groups[name])
        if name in trait_previews: trait_previews[name]["preview"]()
        draw()
        _refresh_info(force=True)

    def _slider_row(parent, label, var, lo, hi, res, cb=None):
        return slider_row(parent, label, var, lo, hi, res, cb,
                          on_change=_log_parameter_changes, is_closing=lambda: state["closing"])

    def _trait_changed(atype, field, value, callback=None):
        controls_for_type = trait_controls[atype.name]
        old = {key: getattr(atype, key) for key in controls_for_type}
        try:
            if not change_trait_values(atype, model.groups[atype.name], field, value, old, model.rng, callback):
                return
        except (ValueError, TypeError) as exc:
            for key, previous in old.items():
                controls_for_type[key]["var"].set(previous / controls_for_type[key]["factor"])
            messagebox.showerror("Cannot change individual values", str(exc), parent=panels.get(atype.name, controls))
            return
        trait_baselines[atype.name] = {key: getattr(atype, key) for key in old}
        _refresh_trait_titles(atype)
        traits_dirty.add(atype.name)
        _record_traits()
        if atype.name in trait_previews:
            trait_previews[atype.name]["reload"]()
        draw()
        _refresh_info(force=True)

    def _refresh_trait_titles(atype):
        for key, item in trait_controls[atype.name].items():
            item["title"].set(item["label"].get())

    def _variation_editor(parent, atype):
        return variation_editor(parent, atype, fields=trait_controls[atype.name], model=model,
                                variation_enabled=variation_enabled, variation_visibility=variation_visibility,
                                variation_hosts=variation_hosts, trait_previews=trait_previews,
                                trait_baselines=trait_baselines, traits_dirty=traits_dirty,
                                refresh_titles=_refresh_trait_titles, save_settings=lambda: persist(_collect_settings()),
                                log_changes=_log_parameter_changes, refresh_colours=refresh_agent_colours,
                                record_traits=_record_traits)

    def _build_panel(atype):
        """Create an independently movable, scrollable agent-type window."""
        window = tk.Toplevel(root)
        window.title(f"Agent type {atype.name[1:]}")
        index = all_types.index(atype)
        offset = cascade * index
        panel_x = right_x + index * (right_w + gap)
        if panel_x + right_w > screen_w:
            panel_x = max(left_x, right_x - index * (right_w + gap))
        _place(window, f"agent:{atype.name}",
               f"{right_w}x{max(400, screen_h - 120 - offset)}+{panel_x}+{top_y + offset}",
               column_width=right_w)
        col = _scrollable(window)
        build_agent_panel(window, col, atype, agents=model.groups[atype.name],
                          agent_types=all_types, type_count=len(all_types),
                          zone_panels=zone_panels, zone_settings=zone_settings,
                          zone_snapshot=lambda t: ([t], view[0], fov_var.get(), visual_range_var.get(),
                                                   body_style.get(), display_size_var.get(), repulsion_fov_var.get()),
                          slider_row=_slider_row, agent_controls=agent_controls, trait_controls=trait_controls,
                          trait_baselines=trait_baselines, n_vars=n_vars, panel_counts=panel_counts,
                          perception_radius=perception_var.get(), reference_speed=speed_var.get(),
                          variation_editor=_variation_editor,
                          relationship_controls=relationship_controls, refresh_titles=_refresh_trait_titles,
                          trait_changed=_trait_changed, save_settings=lambda: persist(_collect_settings()),
                          log_changes=_log_parameter_changes, draw=draw)
        window.bind("<Configure>", _on_window_change)
        window.bind("<ButtonRelease-1>", _on_release)
        return window

    def _show(window):
        show_window(window)
        for key, candidate in windows.items():
            if candidate is window and key in window_menu_vars:
                window_menu_vars[key].set(True)
        if window is custom_window:
            _sync_custom_scales()
        if window is controls:
            show_controls_var.set(True)
        if window is info:
            root.after_idle(lambda: (_refresh_info(force=True), info_canvas.yview_moveto(0)))
            show_info_var.set(True)
        if window is positions.window:
            show_positions_var.set(True)
        persist(_collect_settings())

    def _remember_windows():
        for key, window in windows.items():
            if window.winfo_exists():
                visible=window.state()!='withdrawn'
                geometry=layout.get(key,{}).get('geometry',window.geometry())
                if visible and window.winfo_ismapped() and window.winfo_width()>=160 and window.winfo_height()>=120:
                    geometry=window.geometry()
                layout[key]=dict(geometry=geometry,visible=visible)
        return dict(layout)

    def _on_model(value=None, changing=True):
        selected = model_id(value or model_var.get())
        if changing:
            apply_model_defaults(selected)
            return
        model_var.set(selected)
        model_label.set(MODELS[selected])
        # Restricted Vicsek is defined on a periodic, wall-free domain. Keep
        # existing walls and offer the extension mode rather than deleting them.
        walls_require_extensions = (selected in {"vicsek", "boids", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and restricted_var.get()
                                    and model.env.has_mask)
        if walls_require_extensions:
            restricted_var.set(False)
        if selected in {"vicsek", "boids", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and restricted_var.get():
            bounded_var.set(False)
            model.env.bounded = False
            model.env.features.rebuild()
        for t in all_types:
            t.interaction_model = selected
            t.restricted = restricted_var.get()
        _rebuild_panels()
        _model_availability()
        _refresh_custom_controls()
        if walls_require_extensions:
            options_help.set("Existing walls require All parameter options. " + options_help.get())
        _log_parameter_changes()
        persist(_collect_settings())
        draw()

    def _rebuild_panels():
        _refresh_colour_controls()
        if model_var.get() == "boids" and len(all_types) == 1:
            perception_var.set(all_types[0].r_a)
            perception_base[0] = all_types[0].r_a
        panel_counts.update({name: var.get() for name, var in n_vars.items()})
        _remember_windows()
        zone_settings['types'] = _zone_settings()['types']
        for window in panels.values():
            window.destroy()
        zone_panels.clear()
        panels.clear()
        n_vars.clear()
        zone_labels.clear()
        trait_previews.clear()
        variation_hosts.clear()
        trait_controls.clear()
        agent_controls.clear()
        relationship_controls.clear()
        trait_baselines.clear()
        for t in all_types:
            panels[t.name] = _build_panel(t)
        type_count_var.set(str(len(all_types)))
        placement_selector.configure(values=("Off", *model.groups))
        if placement_type.get() not in ("Off", *model.groups):
            placement_type.set("Off")
        for child in population_frame.winfo_children():
            child.destroy()
        for t in all_types:
            population_scales[t.name] = _slider_row(population_frame, f"Nr of agents: [{t.name}]", n_vars[t.name], 0, max(500, n_vars[t.name].get()), 1,
                        lambda value, name=t.name: _set_group_count(name, int(float(value))))
        _refresh_windows_menu()
        _refresh_custom_controls()
        _refresh_info(force=True)
        _log_parameter_changes()
        root.after_idle(_raise_windows)

    def _set_type_count(event=None):
        previous = len(all_types)
        try:
            count = int(type_count_var.get())
        except ValueError:
            count = len(all_types)
        if not 1 <= count <= _MAX_TYPES:
            count = len(all_types)
        while len(all_types) > count:
            _remove_type()
        while len(all_types) < count:
            name = next(name for name in TYPE_COLOURS if name not in model.groups)
            _add_type(name)
        type_count_var.set(str(len(all_types)))
        if len(all_types) != previous:
            persist(_collect_settings())
        return "break" if event is not None and event.keysym == "Return" else None

    def _add_type(name):
        if name in model.groups or len(all_types) >= _MAX_TYPES:
            return
        first = all_types[0]
        t = first.clone(name)
        t.n_default = n_vars[first.name].get()
        panel_counts[name] = t.n_default
        t.interaction_model = model_var.get()
        t.restricted = restricted_var.get()
        t.color = type_colours.get(name, TYPE_COLOURS[name])
        for key in ('pursues', 'flees', 'captures'):
            getattr(t, key).intersection_update(model.agent_types.keys() - {name})
        all_types.append(t)
        all_types.sort(key=lambda agent_type: agent_type.name)
        model.agent_types[name] = t
        model.groups[name] = []
        model.init_agents(name, t.n_default)
        _rebuild_panels()
        draw()

    def _remove_type():
        if len(all_types) <= 1:
            return
        t = all_types[-1]
        type_colours[t.name] = t.color
        all_types.remove(t)
        del model.groups[t.name]
        del model.agent_types[t.name]
        for remaining in all_types:
            remaining.pursues.discard(t.name)
            remaining.flees.discard(t.name)
            remaining.captures.discard(t.name)
        _rebuild_panels()
        panel_counts.pop(t.name, None)
        windows.pop(f"agent:{t.name}", None)
        layout.pop(f"agent:{t.name}", None)
        _update_trails()
        draw()

    def _raise_windows():
        if state["closing"]:
            return
        # Activate this Tk application once; never leave windows permanently topmost.
        root.lift()
        root.focus_force()
        for window in windows.values():
            if window.winfo_exists() and window.state() != "withdrawn":
                window.lift()
        if controls.state() != "withdrawn":
            controls.lift()

    def _collect_settings():
        return dict(library_location=str(library_location()), show_perception_circles=show_perception_var.get(), visual_range_visibility=range_visibility.get(), boids_perception_radius=perception_var.get(), cursor_mode=cursor_mode_var.get(), agent_variation_panels=dict(variation_visibility), variation_controls_enabled=variation_enabled.get(), zone_panel=_zone_settings(), show_scale_bar=show_scale_var.get(), show_visual_neighbours=show_visual_var.get(), visual_range=visual_range_var.get(),
                    visual_fraction=visual_fraction_var.get(), display_size=display_size_var.get(), body_style=body_style.get(), seed=seed, min_speed=min_speed_var.get(), desired_speed=speed_var.get(), fov_deg=fov_var.get(), repulsion_fov_deg=repulsion_fov_var.get(), spawn_radius=model.env.spawn_radius, capture_distance=capture_distance_var.get(),
                    bounded=model.env.bounded, width=model.env.width, height=model.env.height,
                    spatial_unit=spatial_unit_var.get().strip(),
                    window_width=canvas.winfo_width(), window_height=canvas.winfo_height(),
                    wall_avoid_radius=wall_ar_var.get(), wall_strength=wall_as_var.get(),
                    thigmotaxis=wall_thig_var.get(), show_edges=show_edges_var.get(),
                    show_trails=show_trails_var.get(), trail_length=trail_length_var.get(),
                    position_palette=positions.palette_var.get(), position_statistic=positions.statistic_var.get(),
                    group_distance_multiplier=grouping_var.get(), position_colour=positions.colour_var.get(),
                    position_order_by=positions.order_var.get(), position_view=positions.mode_var.get(),
                    mask=str(Path(mask).expanduser().resolve()) if mask is not None else None,
                    wall_shapes=model.env.wall_shapes, zones=model.env.features.zones, resources=model.env.features.resources,
                    window_layout=_remember_windows(), custom_controls=list(custom_controller.selected),
                    custom_control_labels=dict(custom_controller.labels), interaction_model=model_var.get(),
                    lock_arena_size=lock_var.get(),
                    information_plots={key: var.get() for key, var in plot_choices.items()},
                    controls_sections=dict(section_visibility),
                    agents={t.name: {**t.to_dict(), "n_default": n_vars[t.name].get()} for t in all_types})

    def reset_arena():
        stop_sim()
        model.clear()
        model.env.features.remaining[:] = [r["quantity"] for r in model.env.features.resources]
        trails.clear()
        record_var.set(False)
        info_history.clear()
        positions.clear()
        position_colours.clear()
        state["step"] = 0
        if rows is not None:
            rows.clear()
        for t in all_types:
            model.init_agents(t.name, n_vars[t.name].get())
        _reset_recording()
        _redraw_arena()
        draw()
        _refresh_info(force=True)

    def _apply_arena_size():
        try:
            w, h = int(width_var.get()), int(height_var.get())
            if w < 2 or h < 2:
                raise ValueError("Width and height must be integers >= 2")
            environment = Environment(w, h, bounded=bounded_var.get(), mask=mask,
                                      avoid_radius=wall_ar_var.get(), avoid_strength=wall_as_var.get(),
                                      thigmotaxis=wall_thig_var.get(), wall_shapes=model.env.wall_shapes, spawn_radius=model.env.spawn_radius, zones=model.env.features.zones, resources=model.env.features.resources)
        except (ValueError, OSError, RuntimeError) as exc:
            messagebox.showerror("Cannot change arena size", str(exc), parent=controls)
            return
        model.env = environment
        reset_arena()

    def _on_bounded():
        model.env.bounded = bounded_var.get()
        model.env.features.rebuild()
        if model_var.get() in {"vicsek", "boids", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and restricted_var.get() and model.env.bounded:
            restricted_var.set(False)
            _on_model(changing=False)
        _log_parameter_changes()
        _wall_availability()
        _refresh_custom_controls()
        _redraw_arena()
        draw()
        _refresh_info(force=True)

    def exit_sim():
        if state["closing"]:
            return
        state["closing"] = True
        _cancel_frame()
        if state["settle"] is not None:
            root.after_cancel(state["settle"])
            state["settle"] = None
        try:
            persist(_collect_settings())
        finally:
            # Let the current Tk button-release binding finish before destroying
            # its registered Python commands and windows.
            root.after_idle(root.quit)

    def _refresh_recording_controls():
        active = record_var.get()
        recording_status.set(f"{'Recording' if active else 'Not recording'} — {recorder.samples:,} samples")
        start_record_button.config(state=tk.DISABLED if active else tk.NORMAL)
        stop_record_button.config(state=tk.NORMAL if active else tk.DISABLED)
        export_button.config(state=tk.NORMAL if recorder.recorded_rows else tk.DISABLED)

    def _parameter_values():
        parameters = dict(cursor_mode=cursor_mode_var.get(), mouse_position=_mouse_position(), visual_range=visual_range_var.get(), wall_shapes=model.env.wall_shapes, zones=model.env.features.zones, resources=model.env.features.resources, seed=seed, mask=str(mask) if mask is not None else None,
                          min_speed=min_speed_var.get(), desired_speed=speed_var.get(), fov_deg=fov_var.get(), repulsion_fov_deg=repulsion_fov_var.get(), spawn_radius=model.env.spawn_radius, capture_distance=capture_distance_var.get(),
                          width=model.env.width, height=model.env.height, bounded=model.env.bounded,
                          spatial_unit=spatial_unit_var.get().strip(),
                          wall_avoid_radius=model.env.avoid_radius, wall_strength=model.env.avoid_strength,
                          thigmotaxis=model.env.thigmotaxis, interaction_model=model_var.get(),
                          steps_per_frame=steps_per_frame.get(), group_distance_multiplier=grouping_var.get())
        for t in all_types:
            parameters.update({f"agents.{t.name}.{key}": value for key, value in
                               {**t.to_dict(), "n_default": n_vars[t.name].get()}.items()})
        return {key: json.dumps(value, sort_keys=True) for key, value in parameters.items()}

    def _record_traits():
        if record_var.get():
            recorder.record_traits(model, state["step"])

    def _parameter_event(event, parameter, old_value, new_value):
        recorder.parameter_event(state["step"], event, parameter, old_value, new_value)

    def _log_parameter_changes():
        if record_var.get():
            recorder.log_changes(state["step"], _parameter_values())

    def _start_recording():
        recorder.mouse_trajectory.reset()
        if record_var.get():
            return
        record_var.set(True)
        traits_dirty.update(model.groups)
        _parameter_event("recording_start", "recording", "false", "true")
        _record_state()
        _refresh_info(force=True)

    def _stop_recording():
        if record_var.get():
            _log_parameter_changes()
            _record_traits()
            _parameter_event("recording_stop", "recording", "true", "false")
        record_var.set(False)
        _refresh_recording_controls()
        _refresh_info(force=True)

    def _store_simulation():
        if not recorder.recorded_rows:
            return
        was_running = state["active"]
        stop_sim()
        try:
            filename = filedialog.asksaveasfilename(parent=controls, title="Export agent trajectories",
                                                   defaultextension=".csv", initialfile="chimesim-trajectories.csv",
                                                   filetypes=[("CSV trajectories", "*.csv")])
            if not filename:
                return
            _log_parameter_changes()
            _record_traits()
            recorder.export(filename)
            status.set(f"Exported {recorder.recorded_rows:,} trajectory rows")
        except OSError as exc:
            messagebox.showerror("Cannot export trajectories", str(exc), parent=controls)
        finally:
            if was_running:
                start_sim()
            _refresh_info(force=True)

    saved_sections = saved.get("controls_sections", {})
    section_visibility = dict(saved_sections) if isinstance(saved_sections, dict) else {}
    section_refreshers = {}

    def _section(title):
        section = tk.Frame(top)
        section.pack(fill=tk.X)
        heading = tk.Frame(section)
        heading.pack(fill=tk.X, pady=(0, 2) if title == "Settings" else (10, 3))
        if title != "Settings":
            tk.Frame(heading, height=1, bg="#aaaaaa").pack(fill=tk.X, pady=(0, 5))
        body = tk.Frame(section)
        section_visibility.setdefault(title, True)

        def display_contents():
            expanded = section_visibility[title]
            toggle.configure(text="▾" if expanded else "▸")
            if expanded:
                body.pack(fill=tk.X)
            else:
                body.pack_forget()

        def toggle_section():
            section_visibility[title] = not section_visibility[title]
            display_contents()
            persist(_collect_settings())

        toggle = disclosure(heading, toggle_section)
        label = tk.Label(heading, text=title, font=("TkDefaultFont", 14, "bold"), anchor="w")
        label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        label.bind("<ButtonRelease-1>", lambda _: toggle_section())
        section_refreshers[title] = display_contents
        display_contents()
        return body

    def _reload_session(loaded):
        state["reload_settings"] = loaded
        exit_sim()

    library_location = build_settings_panel(
        _section("Settings"), controls, saved.get("library_location", Path.home() / "CHIMESim"),
        measuring=measuring, is_running=lambda: state["active"],
        is_closing=lambda: state["closing"], stop_sim=stop_sim, start_sim=start_sim,
        collect_settings=_collect_settings, persist=lambda: persist(_collect_settings()),
        open_interface=lambda filename: _open_interface(filename), prepare_model=_prepare_model,
        has_recording=lambda: bool(recorder.recorded_rows), reload_session=_reload_session)
    session = _section("Simulation")
    buttons = tk.Frame(session)
    buttons.pack(fill=tk.X)
    for label, command in (("Start", start_sim), ("Pause", stop_sim), ("Reset", reset_arena), ("Exit", exit_sim)):
        tk.Button(buttons, text=label, command=command).pack(side=tk.LEFT, padx=2)
    step_row = tk.Frame(session)
    step_row.pack(fill=tk.X)
    tk.Label(step_row, text="Steps per frame").pack(side=tk.LEFT)
    choice(step_row, steps_per_frame, 1, 5, 20, 100, command=lambda _: _log_parameter_changes()).pack(side=tk.LEFT)
    arena = _section("Arena")
    size_row = tk.Frame(arena)
    size_row.pack(fill=tk.X)
    for label, var in (("Width", width_var), ("Height", height_var)):
        tk.Label(size_row, text=label).pack(side=tk.LEFT)
        tk.Entry(size_row, textvariable=var, width=5).pack(side=tk.LEFT, padx=3)
    tk.Label(size_row, text="Unit").pack(side=tk.LEFT)
    unit_entry = tk.Entry(size_row, textvariable=spatial_unit_var, width=5)
    unit_entry.pack(side=tk.LEFT, padx=3)

    def _save_spatial_unit(_event):
        spatial_unit_var.set(spatial_unit_var.get().strip())
        _log_parameter_changes()
        persist(_collect_settings())
        _draw_distance_scale()
    unit_entry.bind("<Return>", _save_spatial_unit)
    unit_entry.bind("<FocusOut>", _save_spatial_unit)
    tk.Button(arena, text="Apply size & reset", command=_apply_arena_size).pack(anchor="w", pady=4)
    tk.Checkbutton(arena, text="Lock arena size when resizing", variable=lock_var).pack(anchor="w")
    boundary_check = tk.Checkbutton(arena, text="Bounded arena", variable=bounded_var,
                   command=_on_bounded)
    boundary_check.pack(anchor="w")

    def _commit_environment(environment, new_mask):
        nonlocal mask
        stop_sim()
        environment.features.remaining[:] = model.env.features.remaining
        model.env = environment
        mask = new_mask
        agents_now = model.all_agents
        points = np.array([[a.x, a.y] for a in agents_now], dtype=float).reshape(-1, 2)
        points %= [environment.width, environment.height]
        environment.project_free(points)
        for agent, (x, y) in zip(agents_now, points):
            agent.x, agent.y = float(x), float(y)
        width_var.set(str(environment.width))
        height_var.set(str(environment.height))
        trails.clear()
        positions.clear()
        position_colours.clear()
        info_history.clear()
        _wall_availability()
        _refresh_custom_controls()
        mask_label.set(Path(mask).name if mask else "No image mask")
        _log_parameter_changes()
        _redraw_arena()
        draw()
        _refresh_info(force=True)

    def _change_walls(path, shapes, dimensions=None):
        if model_var.get() in {"vicsek", "boids", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and restricted_var.get() and (path or shapes):
            restricted_var.set(False)
            _on_model(changing=False)
        try:
            w, h = dimensions or (model.env.width, model.env.height)
            environment = Environment(w, h, bounded=model.env.bounded, mask=path,
                                      wall_shapes=shapes, avoid_radius=wall_ar_var.get(),
                                      avoid_strength=wall_as_var.get(), thigmotaxis=wall_thig_var.get(), spawn_radius=model.env.spawn_radius, zones=model.env.features.zones, resources=model.env.features.resources)
            _commit_environment(environment, path)
        except (ValueError, OSError, RuntimeError, ImportError) as exc:
            messagebox.showerror("Cannot change walls", str(exc), parent=controls)

    def _load_wall_mask():
        stop_sim()
        path = filedialog.askopenfilename(parent=controls, title="Load wall mask",
                                          filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"), ("All files", "*")])
        if not path:
            return
        try:
            from PIL import Image
            with Image.open(path) as image:
                dimensions = image.size
        except (OSError, ImportError) as exc:
            messagebox.showerror("Cannot load wall mask", str(exc), parent=controls)
            return
        resize = messagebox.askyesnocancel("Mask dimensions",
            f"Resize the arena to the image dimensions ({dimensions[0]} × {dimensions[1]})?\n"
            "Yes: use image dimensions. No: stretch the mask to the current arena.", parent=controls)
        if resize is not None:
            _change_walls(path, model.env.wall_shapes, dimensions if resize else None)

    mask_label = tk.StringVar(value=Path(mask).name if mask else "No image mask")
    environment_section = _section("Environment")
    cursor_row = tk.Frame(environment_section)
    cursor_row.pack(fill=tk.X)
    tk.Label(cursor_row, text='Cursor (external):').pack(side=tk.LEFT)
    cursor_label = tk.StringVar(value=cursor_mode_var.get().capitalize())
    choice(cursor_row, cursor_label, 'Off', 'Repel', 'Attract',
           command=_set_cursor_mode).pack(side=tk.LEFT)
    wall_tools = tk.Frame(environment_section)
    wall_tools.pack(fill=tk.X)
    tk.Label(wall_tools, textvariable=mask_label, fg="#666666").pack(anchor="w")
    mask_buttons = tk.Frame(wall_tools)
    mask_buttons.pack(fill=tk.X)
    tk.Button(mask_buttons, text="Open mask…", command=_load_wall_mask).pack(side=tk.LEFT)
    tk.Button(mask_buttons, text="Remove mask", command=lambda: _change_walls(None, model.env.wall_shapes)).pack(side=tk.LEFT)
    def commit_objects(shapes):
        if feature_panel.target.get() == 'Zones':
            feature_panel.commit_zones(shapes)
        elif feature_panel.target.get() == 'Structures':
            _change_walls(mask, shapes)
    drawing_tools = tk.Frame(environment_section)
    drawing_tools.pack(fill=tk.X)
    wall_editor = WallEditor(drawing_tools, canvas, lambda: tuple(view), lambda: model.env,
                             stop_sim, commit_objects, shapes=lambda: feature_panel.shapes())
    feature_panel = EnvironmentPanel(environment_section, lambda: model.env, stop_sim,
                                     lambda: (_redraw_arena(), draw()), lambda: (_log_parameter_changes(), persist(_collect_settings())), wall_editor,
                                     drawing_tools=drawing_tools, structure_tools=wall_tools, slider=_slider_row,
                                     structures_allowed=lambda: not (restricted_var.get() and model_var.get() in {"boids", "vicsek", "ginelli2010", "ballerini2008"}),
                                     scrollable=_scrollable, model_kind=model_var.get,
                                     structure_settings=lambda: (
                                         ("Response radius", wall_ar_var, 0, max(1000, wall_ar_var.get()), 1, lambda v: setattr(model.env, "avoid_radius", float(v))),
                                         ("Strength", wall_as_var, min(-20, wall_as_var.get()), max(20, wall_as_var.get()), .5, lambda v: setattr(model.env, "avoid_strength", float(v))),
                                         ("Following", wall_thig_var, 0, max(3, wall_thig_var.get()), .05, lambda v: setattr(model.env, "thigmotaxis", float(v)))))
    canvas.bind('<ButtonPress-1>', feature_panel.place, add='+')

    def _camera_redraw():
        _redraw_arena()
        draw()

    def _zoom(factor):
        camera["zoom"] = min(16., max(.25, camera["zoom"] * factor))
        _camera_redraw()

    def _fit_arena():
        camera.update(zoom=1., x=.5, y=.5)
        _camera_redraw()

    camera_row = tk.Frame(view_toolbar)
    camera_row.pack(fill=tk.X)
    tk.Label(camera_row, text="Zoom").pack(side=tk.LEFT)
    for label, callback in (("−", lambda: _zoom(1 / 1.25)), ("+", lambda: _zoom(1.25)),
                            ("Fit arena", _fit_arena)):
        tk.Button(camera_row, text=label, command=callback).pack(side=tk.LEFT, padx=(0, 3))
    navigation_hint = tk.Label(
        view_toolbar, text="Zoom with the mouse wheel or two-finger scroll. Pan with the scrollbars or right-drag.",
        font=("TkDefaultFont", 10), anchor="w", justify=tk.LEFT,
    )
    navigation_hint.pack(fill=tk.X)
    view_toolbar.bind("<Configure>", lambda event: navigation_hint.configure(
        wraplength=max(1, event.width - 12)))

    def _scroll_camera(axis, *args):
        dimension = model.env.width if axis == "x" else model.env.height
        screen = canvas.winfo_width() if axis == "x" else canvas.winfo_height()
        fraction = screen / (dimension * view[0])
        if args[0] == "moveto":
            camera[axis] = float(args[1]) + fraction / 2
        else:
            camera[axis] += int(args[1]) * fraction * (.9 if args[2] == "pages" else .1)
        _camera_redraw()

    def _pan_start(event):
        state['mouse_pointer'] = (event.x, event.y)
        camera["drag"] = (event.x, event.y, camera["x"], camera["y"])

    def _pan_move(event):
        state['mouse_pointer'] = (event.x, event.y)
        if camera["drag"] is not None:
            x, y, cx, cy = camera["drag"]
            camera["x"] = cx - (event.x - x) / (model.env.width * view[0])
            camera["y"] = cy - (event.y - y) / (model.env.height * view[0])
            _camera_redraw()

    horizontal.config(command=lambda *args: _scroll_camera("x", *args))
    vertical.config(command=lambda *args: _scroll_camera("y", *args))
    bind_wheel(canvas, lambda event: _zoom(1.15 if wheel_units(event) < 0 else 1 / 1.15)
               if wheel_units(event) else None)
    for button in (2, 3):
        canvas.bind(f"<ButtonPress-{button}>", _pan_start)
        canvas.bind(f"<B{button}-Motion>", _pan_move)
        canvas.bind(f"<ButtonRelease-{button}>", lambda event: camera.update(drag=None))
    canvas.bind('<Motion>', _mouse_move, add='+')
    canvas.bind('<Enter>', _mouse_move, add='+')
    canvas.bind('<Leave>', _mouse_leave, add='+')
    wall_editor.mode.trace_add('write', lambda *_: _draw_mouse_predator())
    agents = _section("Agents")
    population_scales = {}
    population_frame = tk.Frame(agents)
    population_frame.pack(fill=tk.X)
    row = tk.Frame(agents)
    row.pack(fill=tk.X)
    tk.Label(row, text="Nr of agent types").pack(side=tk.LEFT)
    for count in range(1, _MAX_TYPES + 1):
        tk.Radiobutton(row, text=str(count), value=str(count), variable=type_count_var,
                       indicatoron=False, width=2, command=_set_type_count).pack(side=tk.LEFT)
    tk.Label(agents, text="Types have separate settings. Individual variation lets a trait vary within a type.",
             wraplength=265, justify=tk.LEFT).pack(anchor="w")

    def toggle_variation_controls():
        for host, refresh, _ in variation_hosts.values():
            if variation_enabled.get():
                host.pack(fill=tk.X, pady=(8, 0))
            else:
                host.pack_forget()
            refresh()
        persist(_collect_settings())

    tk.Checkbutton(agents, text="Enable individual variation controls", variable=variation_enabled,
                   command=toggle_variation_controls).pack(anchor="w")
    initial = _section("Initial conditions")
    spawn_mode = tk.StringVar(value="Central cluster" if model.env.spawn_radius else "Dispersed")
    spawn_radius = tk.DoubleVar(value=model.env.spawn_radius or min(width, height) / 4)
    tk.Label(initial, text="Initial positions").pack(anchor="w")

    def update_spawn(_=None):
        model.env.spawn_radius = spawn_radius.get() if spawn_mode.get() == "Central cluster" else None
        if model.env.spawn_radius:
            cluster_controls.pack(fill=tk.X, before=reset_initial)
        else:
            cluster_controls.pack_forget()
        persist(_collect_settings())
    choice(initial, spawn_mode, "Dispersed", "Central cluster", command=update_spawn).pack(fill=tk.X)
    cluster_controls = tk.Frame(initial)
    _slider_row(cluster_controls, "Cluster radius", spawn_radius, 1, max(width, height, spawn_radius.get()), 1, update_spawn)
    if model.env.spawn_radius:
        cluster_controls.pack(fill=tk.X)

    def apply_initial():
        if recorder.recorded_rows and not messagebox.askokcancel("Reset initial conditions",
                "Resetting clears the current recording. Continue?", parent=controls):
            return
        reset_arena()

    reset_initial = tk.Button(initial, text="Apply initial positions & reset", command=apply_initial)
    reset_initial.pack(anchor="w")
    placement_row = tk.Frame(initial)
    placement_row.pack(fill=tk.X)
    tk.Label(placement_row, text="Place agents by click:").pack(side=tk.LEFT)
    placement_selector = choice(placement_row, placement_type, "Off", *model.groups,
                                command=lambda _: _draw_mouse_predator())
    placement_selector.pack(side=tk.LEFT)
    tk.Label(initial, text="Click free arena space to add one agent with a random heading.",
             wraplength=265, justify=tk.LEFT).pack(anchor="w")

    def place_agent(event):
        name = placement_type.get()
        if name == "Off" or wall_editor.mode.get() != "Off" or feature_panel.resource_placement.get():
            return
        if name not in model.groups:
            return "break"
        point = arena_pointer((event.x, event.y), view, (model.env.width, model.env.height),
                              (canvas.winfo_width(), canvas.winfo_height()))
        if point is None:
            return "break"
        try:
            model.init_agents(name, 1, positions=[point])
        except ValueError as exc:
            status.set(str(exc))
            return "break"
        count = n_vars[name].get() + 1
        population_scales[name].configure(to=max(float(population_scales[name].cget("to")), count))
        _sync_custom_scales()
        n_vars[name].set(count)
        if record_var.get():
            _parameter_event("agent_added", "placement", "null", json.dumps({
                "id": model.groups[name][-1].unique_id, "type": name, "x": point[0], "y": point[1]}))
            _record_state()
        persist(_collect_settings())
        draw()
        _refresh_info(force=True)
        return "break"

    canvas.bind("<ButtonPress-1>", place_agent, add="+")
    model_section = _section("Model")
    choice(model_section, model_label, *MODELS.values(), command=_on_model).pack(fill=tk.X)
    options_row = tk.Frame(model_section)
    options_row.pack(fill=tk.X)
    tk.Label(options_row, text="Parameter options").pack(side=tk.LEFT)
    options_label = tk.StringVar()
    options_help = tk.StringVar()

    def _select_model_options(value):
        restricted_var.set(value == CORE_OPTIONS)
        _on_model(changing=False)
    choice(options_row, options_label, CORE_OPTIONS, ALL_OPTIONS,
           command=_select_model_options).pack(side=tk.LEFT, fill=tk.X, expand=True)
    model_details = tk.Label(model_section, textvariable=options_help, wraplength=265,
                             justify=tk.LEFT, anchor="w")
    show_model_details = tk.BooleanVar(value=True)

    def toggle_model_details():
        if show_model_details.get():
            model_details.pack(fill=tk.X)
        else:
            model_details.pack_forget()
    tk.Checkbutton(model_section, text="Show model details", variable=show_model_details,
                   command=toggle_model_details).pack(anchor="w")
    toggle_model_details()

    def apply_model_defaults(kind):
        if recorder.recorded_rows and not messagebox.askokcancel(
                "Model defaults", "Restart with model defaults and clear the recording?", parent=controls):
            model_label.set(MODELS[model_var.get()])
            return
        stop_sim()
        defaults = model_defaults(kind)
        template = defaults["agents"]["A1"]
        model_var.set(kind)
        model_label.set(MODELS[kind])
        restricted_var.set(not (kind in {"boids", "vicsek", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and model.env.has_mask))
        movement = defaults["movement"]
        speed_var.set(movement["desired_speed"])
        min_speed_var.set(movement["min_speed"])
        fov_var.set(movement["fov_deg"])
        repulsion_fov_var.set(movement["repulsion_fov_deg"] or movement["fov_deg"])
        visual_range_var.set(movement["visual_range"])
        capture_distance_var.set(movement["capture_distance"])
        perception_var.set(template["r_a"])
        perception_base[0] = template["r_a"]
        if kind in {"boids", "vicsek", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"} and restricted_var.get():
            bounded_var.set(False)
            model.env.bounded = False
            model.env.features.rebuild()
        for index, old in enumerate(all_types):
            replacement = AgentType.from_dict(old.name, {
                **template, "restricted": restricted_var.get(),
                "n_default": n_vars[old.name].get(), "color": old.color,
                "size_multiplier": old.size_multiplier})
            all_types[index] = replacement
            model.agent_types[old.name] = replacement
        model.clear()
        _rebuild_panels()
        reset_arena()
        _model_availability()
        _refresh_custom_controls()
        persist(_collect_settings())
        draw()

    def reset_model_parameters():
        apply_model_defaults(model_var.get())

    tk.Button(model_section, text="Reset selected model…", command=reset_model_parameters).pack(anchor="w")
    parameter_top = _section("General movement")
    display = _section("Display")
    tk.Checkbutton(display, text="Show geometric (Voronoi) neighbours", variable=show_edges_var,
                   command=draw).pack(anchor="w")
    tk.Checkbutton(display, text="Show visual neighbours (directed)", variable=show_visual_var,
                   command=draw).pack(anchor="w")
    visible_fraction_scale = _slider_row(display, "Minimum visible fraction", visual_fraction_var, 0, 1, .05, lambda _: draw())
    tk.Checkbutton(display, text=f"Show {_GROUP_METRICS_TITLE.lower()}", variable=show_info_var,
                   command=lambda: _show(info) if show_info_var.get() else _hide(info, "information")).pack(anchor="w")
    tk.Checkbutton(display, text="Show scale bar and FPS", variable=show_scale_var, command=draw).pack(anchor="w")
    tk.Checkbutton(display, text="Show trajectory trails", variable=show_trails_var,
                   command=_toggle_trails).pack(anchor="w")
    trail_scale = _slider_row(display, "Trail length", trail_length_var, 1, 500, 1, _set_trail_length)
    tk.Checkbutton(display, text="Show within-group position history", variable=show_positions_var,
                   command=lambda: _show_positions() if show_positions_var.get() else _hide(positions.window, "positions")).pack(anchor="w")
    range_display = tk.Frame(display)
    range_display.pack(fill=tk.X)
    perception_check = tk.Checkbutton(range_display, text="Show visual range circles", variable=show_perception_var,
                                     command=lambda: (draw(), persist(_collect_settings())))
    perception_check.pack(anchor="w")
    range_visibility_scale = _slider_row(range_display, "Range circle visibility (%)", range_visibility,
                0, 100, 1, lambda _: (draw(), persist(_collect_settings())))
    style_row = tk.Frame(display)
    style_row.pack(fill=tk.X)
    tk.Label(style_row, text="Agent shape:").pack(side=tk.LEFT)
    choice(style_row, body_style, "Triangle", "Circle with tail", command=lambda _: draw()).pack(side=tk.LEFT)
    display_size_scale = _slider_row(display, "Triangle size / tail length ×", display_size_var, .1, 5., .1, lambda _: draw())
    grouping_controls = tk.LabelFrame(positions.header, text="Spatial grouping (fission–fusion)",
                                     padx=6, pady=4)
    grouping_controls.pack(fill=tk.X, pady=(6, 0))
    _slider_row(grouping_controls, "Link distance multiplier", grouping_var, .5,
                max(10., grouping_var.get()), .25, _set_grouping_multiplier)
    tk.Label(grouping_controls,
             text="Link distance = multiplier × median nearest-neighbour distance. "
                  "Higher values join more widely spaced agents. Applies to analysis only.",
             justify=tk.LEFT, wraplength=410).pack(anchor="w")
    grouping_status = tk.StringVar(value="Calculating spatial groups…")
    tk.Label(grouping_controls, textvariable=grouping_status, anchor="w").pack(fill=tk.X)
    colours_section = _section("Colours")
    colour_row = tk.Frame(colours_section)
    colour_row.pack(fill=tk.X)
    tk.Label(colour_row, text="Colour agents by:").pack(side=tk.LEFT)
    choice(colour_row, positions.colour_var, "Type colours", "Trait colours", "Spatial leadership", "Centre distance",
                  command=_change_position_colour).pack(side=tk.LEFT)
    trait_colour_frame = tk.Frame(colours_section)
    palette_row = tk.Frame(colours_section)
    tk.Label(palette_row, text="Palette:").pack(side=tk.LEFT)
    palette_choice = tk.StringVar()
    type_colours_frame = tk.Frame(colours_section)

    def set_palette(value):
        if positions.colour_var.get() == "Trait colours":
            for t in all_types:
                t.colormap = value
            refresh_agent_colours()
        else:
            positions.palette_var.set(value)
            _change_position_colour()

    choice(palette_row, palette_choice, 'RdBu_r', 'viridis', 'plasma', 'cividis', 'coolwarm',
           command=set_palette).pack(side=tk.LEFT)

    def show_colour_options(*_):
        mode = positions.colour_var.get()
        for row in (trait_colour_frame, palette_row, type_colours_frame):
            row.pack_forget()
        if mode == "Type colours":
            type_colours_frame.pack(fill=tk.X)
        else:
            if mode == "Trait colours":
                trait_colour_frame.pack(fill=tk.X)
                maps = {t.colormap for t in all_types}
                palette_choice.set(next(iter(maps)) if len(maps) == 1 else "Mixed")
            else:
                palette_choice.set(positions.palette_var.get())
            palette_row.pack(fill=tk.X)

    positions.colour_var.trace_add("write", show_colour_options)
    positions.palette_var.trace_add("write", show_colour_options)

    def refresh_agent_colours():
        for t in all_types:
            t.update_colors(model.groups[t.name])
            window = panels.get(t.name)
            if window is not None:
                window.type_title.config(fg=t.color)
        if positions.latest_frame is not None:
            colours = {a.unique_id: a.color or a.type.color for a in model.all_agents}
            positions.latest_frame['row_colours'] = [colours.get(int(uid),'#b8b8b8') for uid in positions.latest_frame['scores']['id']]
            base_colours = {a.unique_id:a.type.color for a in model.all_agents}
            positions.latest_frame['type_colours'] = [base_colours.get(int(uid),'#b8b8b8') for uid in positions.latest_frame['scores']['id']]
        positions.render()
        _refresh_info(force=True)
        persist(_collect_settings())
        draw()
        _log_parameter_changes()

    def _refresh_colour_controls():
        for widget in trait_colour_frame.winfo_children():
            widget.destroy()
        for t in all_types:
            labels = {"Type colour": None, **{label: key for key, label in _TRAIT_LABELS.items()}}
            trait_row = tk.Frame(trait_colour_frame)
            trait_row.pack(fill=tk.X)
            tk.Label(trait_row, text=f"{t.name} trait:").pack(side=tk.LEFT)
            selected_trait = tk.StringVar(value=_TRAIT_LABELS.get(t.color_by, "Type colour"))

            def set_trait(value, t=t):
                t.color_by = labels[value]
                t._color_label = value if t.color_by else None
                refresh_agent_colours()

            choice(trait_row, selected_trait, *labels, command=set_trait).pack(side=tk.LEFT)
        show_colour_options()
        for widget in type_colours_frame.winfo_children():
            widget.destroy()
        row = tk.Frame(type_colours_frame)
        row.pack(fill=tk.X)
        tk.Label(row, text="Agent type colour:").pack(side=tk.LEFT)
        for t in all_types:
            def pick_colour(t=t):
                selected = colorchooser.askcolor(color=t.color, parent=controls, title=f'{t.name} type colour')[1]
                if selected:
                    t.color = selected
                    positions.colour_var.set('Type colours')
                    position_colours.clear()
                    refresh_agent_colours()
                    _refresh_colour_controls()
            tk.Button(row, text=t.name[1:], width=2, bg=t.color, command=pick_colour).pack(side=tk.LEFT)

        def reset_type_colours():
            type_colours.clear()
            for t in all_types:
                t.color = TYPE_COLOURS[t.name]
            positions.colour_var.set('Type colours')
            position_colours.clear()
            refresh_agent_colours()
            _refresh_colour_controls()
        tk.Button(type_colours_frame, text='Reset type colours', command=reset_type_colours).pack(anchor='w')
    _refresh_colour_controls()
    storage = _section("Recording")
    record_buttons = tk.Frame(storage)
    record_buttons.pack(fill=tk.X)
    start_record_button = tk.Button(record_buttons, text="Start recording", command=_start_recording)
    start_record_button.pack(side=tk.LEFT)
    stop_record_button = tk.Button(record_buttons, text="Stop recording", command=_stop_recording)
    stop_record_button.pack(side=tk.LEFT)
    tk.Label(storage, textvariable=recording_status, anchor="w", fg="#777777",
             font=("TkDefaultFont", 10, "italic")).pack(fill=tk.X)
    export_button = tk.Button(storage, text="Export recording…", command=_store_simulation)
    export_button.pack(anchor="w", pady=3)
    speed_title = tk.StringVar(value="Speed (model pixels / step)")
    speed_scale = _slider_row(parameter_top, speed_title, speed_var, 0, max(20, speed_var.get()), .5)

    def _on_perception(value):
        radius = float(value)
        old = perception_base[0]
        for t in all_types:
            item = trait_controls.get(t.name, {}).get("r_a")
            if model_id(t.interaction_model) != "boids" or item is None:
                continue
            target = t.r_a * radius / old if old > 0 else radius
            item["factor"] = max(radius, 1e-10) if len(all_types) > 1 else 1.
            _trait_changed(t, "r_a", target)
            item["var"].set(t.r_a / item["factor"])
        perception_base[0] = radius
        draw()
    perception_scale = _slider_row(parameter_top, "Boids visual range", perception_var, 0,
                                  max(1000., perception_var.get()), 1, _on_perception)
    minimum_scale = _slider_row(parameter_top, "Minimum speed", min_speed_var, 0, speed_var.get(), .1)
    fov_scale = _slider_row(parameter_top, "Field of view (°)", fov_var, 0, 360, 10, lambda _: draw())
    repulsion_scale = _slider_row(parameter_top, "Repulsion field of view (°)", repulsion_fov_var, 0, 360, 10, lambda _: draw())
    range_scale = _slider_row(parameter_top, "Visual range cap", visual_range_var, 0, max(1000, visual_range_var.get()), 10, lambda _: draw())
    capture_scale = _slider_row(parameter_top, "Capture distance", capture_distance_var, 0, max(100, capture_distance_var.get()), 5)
    wall_options = tk.Frame(environment_section)
    wall_options.pack(fill=tk.X)
    feature_panel.structure_options = wall_options
    wall_radius_scale = _slider_row(wall_options, "Structure response radius", wall_ar_var, 0, max(150, wall_ar_var.get()), 5,
                lambda value: setattr(model.env, "avoid_radius", float(value)))
    wall_strength_scale = _slider_row(wall_options, "Structure strength", wall_as_var, min(-20, wall_as_var.get()), max(20, wall_as_var.get()), .5,
                lambda value: setattr(model.env, "avoid_strength", float(value)))
    follow_options = tk.Frame(wall_options)
    follow_options.pack(fill=tk.X)
    wall_follow_scale = _slider_row(follow_options, "Structure following", wall_thig_var, 0, max(3, wall_thig_var.get()), .05,
                lambda value: setattr(model.env, "thigmotaxis", float(value)))

    parameter_order = list(parameter_top.pack_slaves())

    def _wall_availability():
        enabled = model.env.bounded or model.env.has_mask
        if enabled and feature_panel.target.get() == "Structures" and not (restricted_var.get() and model_var.get() in {"boids", "vicsek", "ginelli2010", "ballerini2008"}):
            wall_options.pack(fill=tk.X)
        else:
            wall_options.pack_forget()
        for widget in _descendants(wall_options):
            if isinstance(widget, (tk.Scale, tk.Button)):
                widget.config(state=tk.NORMAL if enabled else tk.DISABLED)

    def _descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from _descendants(child)

    _wall_availability()
    simulation_menu = tk.Menu(menu, tearoff=False)
    for label, command in (("Start", start_sim), ("Pause", stop_sim), ("Reset", reset_arena), ("Exit", exit_sim)):
        simulation_menu.add_command(label=label, command=command)
    simulation_menu.insert_command(2, label="Play / Pause", accelerator="Space", command=_toggle_running)
    simulation_menu.insert_command(3, label="Step once", accelerator="Right Arrow", command=_single_step)
    root.bind("<space>", lambda event: _simulation_shortcut(event, _toggle_running))
    root.bind("<Right>", lambda event: _simulation_shortcut(event, _single_step))
    menu.add_cascade(label="Simulation", menu=simulation_menu)
    windows_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Windows", menu=windows_menu)

    def _refresh_windows_menu():
        windows_menu.delete(0, "end")
        window_menu_vars.clear()
        labels = {"controls": "Controls",
                  "information": _GROUP_METRICS_TITLE, "positions": POSITION_HISTORY_TITLE,
                  "custom_controller": "Custom controller"}
        labels.update({f"agent:{name}": f"Agents: {name}" for name in panels})
        for key, label in labels.items():
            window = windows[key]
            visible = tk.BooleanVar(value=window.state() != "withdrawn")
            window_menu_vars[key] = visible

            def toggle(key=key, window=window, visible=visible):
                if visible.get():
                    _show_positions() if key == "positions" else _show(window)
                else:
                    _hide(window, key)
            windows_menu.add_checkbutton(label=label, variable=visible, command=toggle)
        windows_menu.add_separator()
        for kind in ("Structures", "Zones", "Resources"):
            windows_menu.add_command(label=kind, command=lambda kind=kind: feature_panel.show(kind))
        windows_menu.add_separator()
        windows_menu.add_command(label="Show simulation only", command=_simulation_only)
        windows_menu.add_command(label="Save interface…", command=_save_interface)
        windows_menu.add_command(label="Open interface…", command=_open_interface)

    def _simulation_only():
        feature_panel.hide()
        for key, window in list(windows.items()):
            if key != "simulation" and window.winfo_exists():
                _hide(window, key)
        root.lift()

    def _save_interface():
        filename = filedialog.asksaveasfilename(parent=root, title="Save interface",
                    initialdir=str(library_location() / "Interfaces"), defaultextension=".json", initialfile="chimesim-interface.json",
                    filetypes=[("JSON settings", "*.json")])
        if filename:
            try:
                Path(filename).write_text(json.dumps(interface_configuration(_collect_settings()),
                                                     indent=2, allow_nan=False), encoding="utf-8")
            except (OSError, ValueError, TypeError) as exc:
                messagebox.showerror("Cannot save interface", str(exc), parent=root)

    def _open_interface(filename=None):
        if filename is None:
            filename = filedialog.askopenfilename(parent=root, title="Open interface", initialdir=str(library_location() / "Interfaces"),
                                               filetypes=[("JSON settings", "*.json")])
        if not filename:
            return
        try:
            preferences = load_interface(filename)
            # Keep the running model and recording while updating presentation.
            for key, variable in presentation_variables.items():
                if key in preferences:
                    variable.set(preferences[key])
            if "agent_variation_panels" in preferences:
                variation_visibility.update(preferences["agent_variation_panels"])
                for name, (_, refresh, visible) in variation_hosts.items():
                    if name in variation_visibility:
                        visible.set(variation_visibility[name])
                        refresh()
            if "variation_controls_enabled" in preferences:
                toggle_variation_controls()
            if "zone_panel" in preferences:
                zone_settings.update(copy.deepcopy(preferences["zone_panel"]))
                for name, panel in zone_panels.items():
                    values = {**zone_settings, **zone_settings.get("types", {}).get(name, {})}
                    panel.visible.set(values.get("visible", True))
                    panel.show_visual_range.set(values.get("show_visual_range", True))
                    panel._show_diagram()
            if "custom_controls" in preferences:
                custom_controller.selected = list(preferences["custom_controls"])
                custom_controller.labels = dict(preferences.get("custom_control_labels", {}))
            elif "custom_control_labels" in preferences:
                custom_controller.labels = dict(preferences["custom_control_labels"])
            if "custom_controls" in preferences or "custom_control_labels" in preferences:
                custom_controller.refresh()
            for key, value in preferences.get("information_plots", {}).items():
                if key in plot_choices:
                    plot_choices[key].set(value)
            for title, visible in preferences.get("controls_sections", {}).items():
                if title in section_refreshers:
                    section_visibility[title] = visible
                    section_refreshers[title]()
            previous_lock = lock_var.get()
            lock_var.set(True)
            for key, window_settings in preferences.get("window_layout", {}).items():
                if key not in windows and not key.startswith("agent:"):
                    continue
                window = windows.get(key)
                if window is None or not window.winfo_exists():
                    layout[key] = window_settings
                    continue
                if "geometry" in window_settings:
                    layout[key] = dict(window_settings)
                    window.geometry(window_settings["geometry"])
                if key != "simulation" and "visible" in window_settings:
                    if window_settings["visible"]:
                        _show(window)
                    else:
                        _hide(window, key)
            root.update_idletasks()
            state["canvas_size"] = (canvas.winfo_width(), canvas.winfo_height())
            lock_var.set(previous_lock)
            _toggle_trails()
            _change_position_colour(sync_view=False)
            _refresh_info(force=True)
            persist(_collect_settings())
        except (OSError, ValueError, TypeError, tk.TclError) as exc:
            messagebox.showerror("Cannot open interface", str(exc), parent=root)

    def _register_slider(key, label, source):
        custom_controller.register_slider(key, label, source, _slider_row)

    def _sync_custom_scales():
        custom_controller.sync_scales()

    def _register_toggle(key, label, variable, command):
        custom_controller.register_toggle(key, label, variable, command)

    def _register_choice(key, label, variable, options, command):
        custom_controller.register_choice(key, label, variable, options, command)

    def _refresh_custom_controls():
        custom_controller.controls.clear()
        for key, title, command in (("start", "Start", start_sim), ("pause", "Pause", stop_sim),
                                    ("reset", "Reset", reset_arena), ("step", "Step once", _single_step)):
            custom_controller.register("simulation." + key, "Simulation · " + title,
                lambda parent, label, action=command: tk.Button(parent, text=label, command=action).pack(fill=tk.X))
        _register_choice("model", "Model · Select model", model_label, tuple(MODELS.values()), _on_model)
        _register_choice("model.options", "Model · Parameter options", options_label,
                         (CORE_OPTIONS, ALL_OPTIONS), _select_model_options)
        _register_choice("agents.types", "Agents · Number of agent types", type_count_var,
                         ("1", "2", "3"), lambda _: _set_type_count())
        _register_choice("environment.cursor", "Environment · Cursor", cursor_label,
                         ("Off", "Repel", "Attract"), _set_cursor_mode)
        _register_choice("simulation.steps_per_frame", "Simulation · Steps per frame", steps_per_frame,
                         (1, 5, 20, 100), lambda _: _log_parameter_changes())
        for t in all_types:
            name = t.name
            _register_slider(f"{name}.count", f"Agent {name} · Number of agents", population_scales[name])
            for field, item in trait_controls[name].items():
                if field == "r_a" and model_var.get() == "boids" and len(all_types) == 1:
                    continue
                _register_slider(f"{name}.{field}", f"Agent {name} · {item['label'].get()}", item['scale'])
        for key, (label, scale) in agent_controls.items():
            _register_slider(key, label, scale)
        for key, (label, variable, callback) in relationship_controls.items():
            _register_toggle(key, label, variable, callback)
        for key, label, scale in (("speed", speed_title.get(), speed_scale),
                                  ("perception", "Boids visual range", perception_scale),
                                  ("min_speed", "Minimum speed", minimum_scale),
                                  ("fov", "Field of view", fov_scale),
                                  ("repulsion_fov", "Repulsion field of view", repulsion_scale),
                                  ("visual_range", "Visual range cap", range_scale),
                                  ("capture", "Capture distance", capture_scale)):
            if scale.control_row.winfo_manager() and scale.cget('state') != 'disabled':
                _register_slider("movement." + key, "Movement · " + label, scale)
        for key, label, scale in (("display.trail_length", "Display · Trail length", trail_scale),
                                  ("display.visible_fraction", "Display · Minimum visible fraction", visible_fraction_scale),
                                  ("display.size", "Display · Agent display size", display_size_scale)):
            _register_slider(key, label, scale)
        if wall_options.winfo_manager():
            for key, label, scale in (("environment.wall_radius", "Environment · Wall avoid radius", wall_radius_scale),
                                      ("environment.wall_strength", "Environment · Wall strength", wall_strength_scale),
                                      ("environment.wall_follow", "Environment · Wall follow", wall_follow_scale)):
                _register_slider(key, label, scale)
        _register_choice("display.colour", "Colours · Colour agents by", positions.colour_var,
                         ("Type colours", "Trait colours", "Spatial leadership", "Centre distance"), _change_position_colour)
        _register_toggle("display.trails", "Display · Trajectory trails", show_trails_var, _toggle_trails)
        _register_toggle("display.scale", "Display · Scale bar and FPS", show_scale_var, draw)
        _register_toggle("display.visual_neighbours", "Display · Visual neighbours", show_visual_var, draw)
        if model_var.get() in RANGE_CIRCLE_MODELS:
            _register_slider("display.range_visibility", "Display · Range circle visibility", range_visibility_scale)
            _register_toggle("display.ranges", "Display · Visual range circles", show_perception_var, draw)
        _register_toggle("agents.variation", "Agents · Individual variation controls", variation_enabled, toggle_variation_controls)
        custom_controller.refresh()

    presentation_variables = {
        "show_perception_circles": show_perception_var, "visual_range_visibility": range_visibility,
        "show_scale_bar": show_scale_var, "show_visual_neighbours": show_visual_var,
        "visual_fraction": visual_fraction_var, "display_size": display_size_var,
        "body_style": body_style, "show_edges": show_edges_var, "show_trails": show_trails_var,
        "trail_length": trail_length_var, "position_palette": positions.palette_var,
        "position_statistic": positions.statistic_var, "group_distance_multiplier": grouping_var,
        "position_colour": positions.colour_var, "position_order_by": positions.order_var,
        "position_view": positions.mode_var, "lock_arena_size": lock_var,
        "variation_controls_enabled": variation_enabled,
    }

    def _model_availability():
        kind = model_var.get()
        restricted = restricted_var.get()
        options_label.set(CORE_OPTIONS if restricted else ALL_OPTIONS)
        options_help.set(model_options_help(kind, restricted))
        speed_title.set("Maximum speed (model pixels / step)" if kind == "boids" else "Preferred speed (reference units)" if kind == "klamser2021" else "Speed (model pixels / step)")
        hide_environment = restricted and kind in {"boids", "vicsek", "klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"}
        if hide_environment:
            boundary_check.pack_forget()
            wall_tools.pack_forget()
            if feature_panel.target.get() == "Structures":
                drawing_tools.pack_forget()
            wall_editor.mode.set("Off")
            wall_editor.select("Off")
        else:
            boundary_check.pack(anchor="w")
            if feature_panel.target.get() == "Structures":
                wall_tools.pack(fill=tk.X)
                drawing_tools.pack(fill=tk.X)
        hidden = set()
        if kind != "boids":
            hidden.update((perception_scale.control_row, perception_scale.control_separator, minimum_scale.control_row, minimum_scale.control_separator))
        if kind in RANGE_CIRCLE_MODELS:
            range_display.pack(fill=tk.X, before=style_row)
        else:
            range_display.pack_forget()
        for scale, irrelevant in ((fov_scale, restricted and kind in {"boids", "vicsek", "couzin2005", "klamser2021", "ginelli2010", "ballerini2008"}),
                (repulsion_scale, restricted or kind in {"vicsek", "ginelli2010", "ballerini2008"}),
                (range_scale, restricted), (capture_scale, restricted)):
            if irrelevant:
                hidden.update((scale.control_row, scale.control_separator))
        for widget in parameter_order:
            widget.pack_forget()
        for widget in parameter_order:
            if widget not in hidden:
                widget.pack(fill=tk.X)
        for scale, disabled in ((fov_scale, restricted and kind in {"vicsek", "boids", "couzin2005", "klamser2021", "ginelli2010", "ballerini2008"}),
                (repulsion_scale, restricted or kind in {"vicsek", "ginelli2010", "ballerini2008"}),
                (range_scale, restricted and kind in {"vicsek", "couzin2002", "couzin2005", "boids", "ginelli2010", "ballerini2008"}),
                (capture_scale, restricted)):
            for widget in _descendants(scale.master):
                if isinstance(widget, (tk.Scale, tk.Button)):
                    widget.config(state=tk.DISABLED if disabled else tk.NORMAL)
        _wall_availability()
        if restricted and kind in {"vicsek", "ginelli2010", "ballerini2008"}:
            for widget in _descendants(wall_options):
                if isinstance(widget, (tk.Scale, tk.Button)):
                    widget.config(state=tk.DISABLED)

    def _refresh_speed_values(*_):
        minimum_scale.config(to=speed_var.get())
        if min_speed_var.get() > speed_var.get():
            min_speed_var.set(speed_var.get())
        _sync_custom_scales()
        if model_var.get() != "boids":
            return
        reference = max(speed_var.get(), 1e-10)
        for t in all_types:
            item = trait_controls.get(t.name, {}).get("speed_scale")
            if item:
                item["factor"] = 1. / reference
                item["var"].set(t.speed_scale * reference)
                item["scale"].configure(to=max(20., item["var"].get()))
        _sync_custom_scales()
    speed_var.trace_add("write", _refresh_speed_values)
    _model_availability()
    _rebuild_panels()
    root.update_idletasks()
    # macOS can move the left column away from the screen edge to clear the
    # Dock. Use its mapped position for both adjacent gaps.
    left_anchor = controls.winfo_x() if controls.winfo_ismapped() else left_x
    right_limit = screen_w - gap
    simulation_x = left_anchor + left_w + gap
    simulation_width = min(view_w, max(200, right_limit - simulation_x - gap - right_w))
    right_x = simulation_x + simulation_width + gap
    if not explicit_interface:
        root.geometry(f"{simulation_width}x{root.winfo_height()}+{simulation_x}+{top_y}")
    for index, window in enumerate(panels.values()):
        panel_x = right_x + index * (right_w + gap)
        if panel_x + right_w > screen_w:
            panel_x = max(left_x, right_x - index * (right_w + gap))
        if not explicit_interface or not geometry_pattern.fullmatch(str(saved.get("window_layout", {}).get(f"agent:{all_types[index].name}", {}).get("geometry", ""))):
            window.geometry(f"+{panel_x}+{window.winfo_y()}")
    root.update_idletasks()
    initial_size = (canvas.winfo_width(), canvas.winfo_height())
    state["canvas_size"] = initial_size if min(initial_size) > 1 else None
    _reset_recording()
    _redraw_arena()
    draw()
    _refresh_info(force=True)
    for window in (root, controls, info, positions.window, custom_window):
        window.bind("<Configure>", _on_window_change)
        window.bind("<ButtonRelease-1>", _on_release)
    canvas.bind("<Configure>", _on_window_change)
    root.protocol("WM_DELETE_WINDOW", exit_sim)
    root.after(200, _raise_windows)
    if measuring:
        def finish_benchmark():
            nonlocal benchmark_result
            elapsed = time.perf_counter() - benchmark_start
            benchmark_result = dict(elapsed_seconds=elapsed, completed_steps=state['step'],
                                    steps_per_second=state['step'] / elapsed,
                                    frames=benchmark_frames, fps=benchmark_frames / elapsed,
                                    viewport_width=canvas.winfo_width(), viewport_height=canvas.winfo_height())
            exit_sim()

        def start_benchmark():
            nonlocal benchmark_start
            if state['moving']:
                root.after(100, start_benchmark)
                return
            benchmark_start = time.perf_counter()
            start_sim()
            root.after(max(1, round(benchmark_seconds * 1000)), finish_benchmark)

        root.title(f"Benchmark — {len(model.all_agents)} agents")
        root.after(500, start_benchmark)
    try:
        root.mainloop()
    finally:
        # Close every resource even if another cleanup raises; destroy the
        # windows last and flush their native events before returning to Python.
        with ExitStack() as cleanup:
            cleanup.callback(destroy_window, root)
            cleanup.callback(recorder.close)
            cleanup.callback(visual_network.close)
            cleanup.callback(positions.close)
    if measuring:
        if benchmark_result is None:
            raise RuntimeError("Interactive benchmark ended before the timer completed")
        return benchmark_result, None
    return rows, state["reload_settings"]
