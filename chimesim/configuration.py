"""Build, validate, load and save scientific scenarios and interface settings.

This is the single entry point for defaults, JSON schema translation, parameter
validation, condition grids and packaged presets. The simulation engine and
both interfaces consume the resolved scientific settings. Presentation settings
are stored separately and do not enter movement rules.
"""
import copy
import json
from pathlib import Path
import warnings
import math
from importlib.resources import files
from chimesim.models import model_id, MODELS
from chimesim.core.agents import AgentType, DEFAULT_AGENT_TYPE, validate_relationships

WIDTH, HEIGHT = 1920, 1080
SPEED_LIMIT = 3.0
FOV = 270.0
CAPTURE_DISTANCE = 10.0

_STATE_DIRECTORY = Path.home() / ".chimesim"
_ENVIRONMENT = {"width", "height", "spatial_unit", "bounded", "mask", "wall_shapes", "spawn_radius",
                "wall_avoid_radius", "wall_strength", "thigmotaxis", "zones", "resources"}
_MOVEMENT = {"min_speed", "desired_speed", "fov_deg", "repulsion_fov_deg", "visual_range", "capture_distance"}
_RUN = {"record_every", "n_steps", "n_reps", "burn_in", "seed", "save_trajectories"}


# Shared fallback defaults for scientific and run settings. Model-specific
# selections use the packaged JSON presets.
DEFAULTS = dict(record_every=1, n_steps=1000, n_reps=1, burn_in=200,
                width=WIDTH, height=HEIGHT, bounded=True, mask=None,
                min_speed=0., desired_speed=SPEED_LIMIT, fov_deg=FOV,
                capture_distance=CAPTURE_DISTANCE, save_trajectories=False, seed=None,
                wall_avoid_radius=50., wall_strength=6., thigmotaxis=0.,
                visual_range=None, repulsion_fov_deg=None, spawn_radius=None,
                group_distance_multiplier=2.5)


# Starting choices for the standalone batch setup window. Explicit scenarios
# and run settings override these convenience defaults.
BATCH_SETUP_DEFAULTS = {**DEFAULTS, "width": 1200, "height": 800,
                        "n_reps": 5, "save_trajectories": True, "visual_range": 200.0}


# Packaged model and example configurations

EXAMPLES = {
    "Boids schooling": "boids_schooling",
    "Couzin 2005 informed leadership": "couzin2005_leadership",
    "Couzin 2002-inspired milling (exploratory)": "couzin2002_milling",
}


def load_preset(name):
    """Return a fresh JSON configuration from the packaged library."""
    key = EXAMPLES.get(name, name)
    if key not in MODELS and key not in EXAMPLES.values():
        raise ValueError(f"Unknown preset: {name}")
    path = files("chimesim").joinpath("presets").joinpath(key + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def model_defaults(model):
    """Return the configuration used when selecting a model."""
    return load_preset(model_id(model))



# JSON loading and schema translation

def load_file(path):
    path = Path(path).expanduser().resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Settings must contain a JSON object")
    scenario = data.get("scenario", data)
    if not isinstance(scenario, dict):
        raise ValueError("scenario must contain a JSON object")
    environment = scenario.get("environment", scenario)
    if not isinstance(environment, dict):
        raise ValueError("environment must contain a JSON object")
    if environment.get("mask"):
        mask = Path(environment["mask"]).expanduser()
        environment["mask"] = str(mask if mask.is_absolute() else path.parent / mask)
    return data


def flatten(data):
    """Translate the public scenario schema into flat simulation settings internally."""
    data = load_file(data) if isinstance(data, (str, Path)) else copy.deepcopy(data)
    if not isinstance(data, dict):
        raise TypeError("settings must be a dictionary or JSON file path")
    if "scenario" in data:
        unknown = set(data) - {"scenario", "run", "conditions"}
        if unknown:
            raise ValueError(f"Unknown configuration sections: {sorted(unknown)}")
        result = flatten(data["scenario"])
        run = data.get("run", {})
        if not isinstance(run, dict) or set(run) - _RUN:
            raise ValueError("run contains unknown simulation controls")
        result.update(run)
        return result
    result = dict(data)
    for section, allowed in (("environment", _ENVIRONMENT), ("movement", _MOVEMENT)):
        if section in result:
            values = result.pop(section)
            if not isinstance(values, dict) or set(values) - allowed:
                raise ValueError(f"Unknown {section} settings")
            result.update(values)
    if "model" in result:
        result["interaction_model"] = result.pop("model")
    if result.get("interaction_model") in {"zonal_overlap", "voronoi"}:
        old = result.pop("interaction_model")
        for agent in result.get("agents", {}).values():
            agent["interaction_model"] = old
    return result


def scenario_from_flat(data):
    """Keep scientific scenario fields, excluding run and display preferences."""
    agents = copy.deepcopy(data["agents"])
    models = {agent.get("interaction_model", "couzin2002") for agent in agents.values()}
    model = data.get("interaction_model", next(iter(models)) if len(models) == 1 else None)
    return dict(model=model, environment={k: copy.deepcopy(data[k]) for k in _ENVIRONMENT if k in data},
                movement={k: data[k] for k in _MOVEMENT if k in data}, agents=agents,
                group_distance_multiplier=data.get("group_distance_multiplier", DEFAULTS["group_distance_multiplier"]))



# Scientific validation and scenario construction

def _apply_model_constraints(resolved, agent_types, bounded, saved):
    """Apply reference-model constraints after resolving the shared settings."""
    if any(model_id(t.interaction_model) in {"vicsek", "boids", "ginelli2010"} and t.restricted for t in agent_types):
        if bounded is None and "bounded" not in saved:
            resolved["bounded"] = False
        if resolved["bounded"] or resolved["mask"] or resolved["wall_shapes"]:
            raise ValueError("Restricted Vicsek/Boids uses a periodic arena without walls; set bounded=False or restricted=False")
        resolved["fov_deg"] = 360.0
    if all(model_id(t.interaction_model) in {"klamser2021", "hemelrijkhildenbrandt2008", "ballerini2008"} and t.restricted for t in agent_types):
        resolved["bounded"] = False
        resolved["fov_deg"] = 360.
        if resolved["mask"] or resolved["wall_shapes"]:
            raise ValueError("Core Klamser, Hemelrijk and Ballerini models require a periodic arena without structures")
    if all(model_id(t.interaction_model) == "couzin2005" and t.restricted for t in agent_types):
        resolved["fov_deg"] = 360.0


def _resolve_settings(n_steps=None, n_reps=None, burn_in=None, agent_types=None,
             width=None, height=None, bounded=None, mask=None,
             desired_speed=None, fov_deg=None, capture_distance=None,
             save_trajectories=None, settings=None, seed=None, verbose=True,
             wall_avoid_radius=None, wall_strength=None, thigmotaxis=None, visual_range=None, repulsion_fov_deg=None, spawn_radius=None, min_speed=None, record_every=None, group_distance_multiplier=None):
    """Resolve configuration without running any simulation steps."""
    if settings is None:
        saved = {}
    elif isinstance(settings, (str, Path)):
        saved = flatten(settings)
    elif isinstance(settings, dict):
        saved = flatten(settings)
    else:
        raise TypeError("settings must be a dictionary or a JSON file path")

    defaults = DEFAULTS
    arguments = locals().copy()
    unknown = set(saved) - set(defaults) - _INTERFACE_FIELDS - {"spatial_unit", "wall_shapes", "zones", "resources", "agents", "interaction_model"}
    if unknown:
        raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
    resolved = {key: arguments[key] if arguments[key] is not None else saved.get(key, value)
                for key, value in defaults.items()}
    for key in ("record_every", "n_steps", "n_reps", "burn_in", "width", "height"):
        value = resolved[key]
        minimum = 0 if key == "burn_in" else 2 if key in {"width", "height"} else 1
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError(f"{key} must be an integer >= {minimum}")
    for key in ("min_speed", "desired_speed", "capture_distance", "wall_avoid_radius", "thigmotaxis"):
        if not math.isfinite(resolved[key]) or resolved[key] < 0:
            raise ValueError(f"{key} must be finite and nonnegative")
    if not math.isfinite(resolved["wall_strength"]):
        raise ValueError("Structure strength must be finite")
    if not math.isfinite(resolved["fov_deg"]) or not 0 <= resolved["fov_deg"] <= 360:
        raise ValueError("fov_deg must be between 0 and 360 degrees")
    if (isinstance(resolved["group_distance_multiplier"], bool) or
            not math.isfinite(resolved["group_distance_multiplier"]) or resolved["group_distance_multiplier"] <= 0):
        raise ValueError("group_distance_multiplier must be finite and positive")
    if resolved["min_speed"] > resolved["desired_speed"]:
        raise ValueError("min_speed must not exceed maximum speed (desired_speed)")
    for key in ("bounded", "save_trajectories"):
        if not isinstance(resolved[key], bool):
            raise ValueError(f"{key} must be a boolean")
    if resolved["visual_range"] is not None and (not math.isfinite(resolved["visual_range"]) or resolved["visual_range"] < 0):
        raise ValueError("visual_range must be finite and nonnegative or None")
    if resolved['repulsion_fov_deg'] is not None and (not math.isfinite(resolved['repulsion_fov_deg']) or not 0 <= resolved['repulsion_fov_deg'] <= 360):
        raise ValueError('repulsion_fov_deg must be between 0 and 360 or None')
    if resolved['spawn_radius'] is not None and (not math.isfinite(resolved['spawn_radius']) or resolved['spawn_radius'] <= 0):
        raise ValueError('spawn_radius must be finite and positive or None')
    seed = resolved["seed"]
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ValueError("seed must be a nonnegative integer or None")
    if agent_types is None:
        if "agents" in saved:
            agent_types = [AgentType.from_dict(name, values) for name, values in saved["agents"].items()]
        else:
            agent_types = [DEFAULT_AGENT_TYPE.clone("A1")]
    else:
        agent_types = [agent.clone() for agent in agent_types]
    if not agent_types or len({t.name for t in agent_types}) != len(agent_types):
        raise ValueError("Provide at least one agent type with unique names")
    if saved.get("interaction_model") is not None:
        model_id(saved["interaction_model"])
        for t in agent_types:
            t.interaction_model = saved["interaction_model"]
            if "restricted" not in saved.get("agents", {}).get(t.name, {}):
                t.restricted = True
    resolved["wall_shapes"] = saved.get("wall_shapes", [])
    from chimesim.core.environment_features import validate_features
    resolved["zones"], resolved["resources"] = validate_features(saved.get("zones", []), saved.get("resources", []))
    if "spatial_unit" in saved:
        if not isinstance(saved["spatial_unit"], str):
            raise ValueError("spatial_unit must be text")
        resolved["spatial_unit"] = saved["spatial_unit"].strip()
    _apply_model_constraints(resolved, agent_types, bounded, saved)
    resolved["agents"] = {t.name: t.to_dict() for t in agent_types}
    if resolved["mask"] is not None:
        resolved["mask"] = str(Path(resolved["mask"]).expanduser().resolve())

    for agent_type in agent_types:
        agent_type.validate()
    validate_relationships(agent_types)
    return resolved, agent_types


def settings(source="last", *, model=None, environment=None, movement=None, agents=None, group_distance_multiplier=None):
    """Build a validated, independent scenario dictionary.

    source="last" restores the last interactive scenario, or package defaults.
    source="defaults" starts fresh. A dictionary or JSON path starts from that
    configuration, without inheriting the last session. Supplied agent types
    replace the population; environment and movement fields override the source.
    """
    if isinstance(source, str) and source in {"last", "defaults"}:
        base = last_scenario() if source == "last" else {}
    else:
        base = source
    if source == "defaults" and model in {"klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"}:
        base = model_defaults(model)
    flat = flatten(base)
    # Match the interactive starting range for independent scripted scenarios.
    flat.setdefault("visual_range", 200.0)
    if model is not None:
        flat["interaction_model"] = model
    if group_distance_multiplier is not None:
        flat["group_distance_multiplier"] = group_distance_multiplier
    for section, values, allowed in (("environment", environment, _ENVIRONMENT),
                                      ("movement", movement, _MOVEMENT)):
        if values is not None:
            if not isinstance(values, dict) or set(values) - allowed:
                raise ValueError(f"Unknown {section} settings")
            values = copy.deepcopy(values)
            flat.update(values)
    if agents is not None:
        flat["agents"] = copy.deepcopy(agents)
        if model == "hemelrijkhildenbrandt2008":
            template = model_defaults(model)["agents"]["A1"]
            flat["agents"] = {name: {**template, **values} for name, values in agents.items()}
    elif "agents" not in flat:
        flat["agents"] = {"A1": DEFAULT_AGENT_TYPE.clone("A1").to_dict()}
    resolved, _ = _resolve_settings(settings=flat)
    return scenario_from_flat(resolved)


def _condition_grid(scenario, conditions):
    """Resolve and validate every Cartesian-grid combination without mutations."""
    import copy
    import itertools
    if conditions is None or conditions == {}:
        return [(scenario, {})]
    if not isinstance(conditions, dict):
        raise TypeError("conditions must map dotted parameter paths to lists of values")
    for path, values in conditions.items():
        if not isinstance(path, str) or not isinstance(values, (list, tuple)) or not values:
            raise ValueError("Each condition needs a dotted parameter path and a nonempty list")
    result = []
    for combination in itertools.product(*conditions.values()):
        candidate = copy.deepcopy(scenario)
        values = dict(zip(conditions, combination))
        for path, value in values.items():
            parts = path.split(".")
            if len(parts) == 3 and parts[0] == "agents":
                parts[-1] = {"n": "n_default", "repulsion": "r_r", "orientation": "r_o", "attraction": "r_a"}.get(parts[-1], parts[-1])
            target = candidate
            for part in parts[:-1]:
                if isinstance(target, list) and part.isdigit() and int(part) < len(target):
                    target = target[int(part)]
                elif isinstance(target, dict) and part in target:
                    target = target[part]
                else:
                    raise ValueError(f"Unknown condition parameter: {path}")
            if not isinstance(target, dict) or parts[-1] not in target:
                raise ValueError(f"Unknown condition parameter: {path}")
            target[parts[-1]] = copy.deepcopy(value)
        result.append((settings(source=candidate), values))
    return result


# Partial scenario configurations

def configuration_part(data, kind):
    """Extract a portable scenario, agent population or simulation configuration."""
    resolved, _ = _resolve_settings(settings=data)
    scenario = scenario_from_flat(resolved)
    if kind == "movement":
        return {key: scenario[key] for key in ("agents", "model", "movement")}
    if kind == "environment":
        return {"environment": scenario["environment"]}
    if kind == "agents":
        return {"agents": scenario["agents"], "model": scenario["model"]}
    if kind == "simulation":
        return {key: scenario[key] for key in ("environment", "movement", "group_distance_multiplier")}
    if kind == "scenario":
        return scenario
    raise ValueError(f"Unknown configuration kind: {kind}")


def merge_configuration(current, source, kind):
    """Apply a selected part of a JSON configuration to an existing scenario."""
    incoming = flatten(source)
    base = flatten(current)
    if kind in {"agents", "movement"}:
        if not isinstance(incoming.get("agents"), dict) or not incoming["agents"]:
            raise ValueError("This file has no agent configuration")
        base["agents"] = incoming["agents"]
        models = {values.get("interaction_model", "couzin2002") for values in incoming["agents"].values()}
        selected = incoming.get("interaction_model")
        if selected is None and len(models) == 1:
            selected = next(iter(models))
        base.pop("interaction_model", None)
        if selected is not None:
            base["interaction_model"] = selected
        base.pop("boids_perception_radius", None)
        if kind == "movement":
            base.update({key: value for key, value in incoming.items() if key in _MOVEMENT})
    elif kind == "environment":
        updates = {key: value for key, value in incoming.items() if key in _ENVIRONMENT}
        if not updates:
            raise ValueError("This file has no environment configuration")
        base.update(updates)
    elif kind == "simulation":
        fields = _ENVIRONMENT | _MOVEMENT | _RUN | {"group_distance_multiplier"}
        updates = {key: value for key, value in incoming.items() if key in fields}
        if not updates:
            raise ValueError("This file has no simulation parameters")
        base.update(updates)
    elif kind == "scenario":
        if "agents" not in incoming:
            raise ValueError("Select an agent or simulation configuration using the matching file type")
        base = incoming
    else:
        raise ValueError(f"Unknown configuration kind: {kind}")
    resolved, _ = _resolve_settings(settings=base)
    return resolved


# Interface configuration

_INTERFACE_FIELDS = {
    "window_layout", "window_width", "window_height", "library_location", "custom_controls", "custom_control_labels",
    "controls_sections", "zone_panel", "agent_variation_panels", "variation_controls_enabled",
    "show_perception_circles", "visual_range_visibility", "show_scale_bar",
    "show_visual_neighbours", "visual_fraction", "display_size", "body_style",
    "show_edges", "show_trails", "trail_length", "position_palette", "position_statistic",
    "group_distance_multiplier", "position_colour", "position_order_by", "position_view",
    "information_plots", "lock_arena_size", "cursor_mode", "boids_perception_radius",
}




def interface_configuration(data):
    """Extract presentation preferences for a portable interface file."""
    return {"interface": {key: copy.deepcopy(value) for key, value in data.items()
                          if key in _INTERFACE_FIELDS and key != "library_location"}}


def load_interface(source):
    """Read and validate a separate interface configuration."""
    data = load_file(source) if isinstance(source, (str, Path)) else copy.deepcopy(source)
    if not isinstance(data, dict):
        raise ValueError("Interface settings must be a JSON object")
    values = data.get("interface", data)
    if not isinstance(values, dict) or set(values) - _INTERFACE_FIELDS:
        raise ValueError("Interface settings must contain only presentation preferences")
    for key in ("window_width", "window_height"):
        if key in values and (isinstance(values[key], bool) or not isinstance(values[key], int) or values[key] < 2):
            raise ValueError(f"{key} must be an integer >= 2")
    for key in ("information_plots", "controls_sections", "agent_variation_panels"):
        if key in values and (not isinstance(values[key], dict) or any(not isinstance(v, bool) for v in values[key].values())):
            raise ValueError(f"{key} must map names to booleans")
    controls = values.get("custom_controls", [])
    if not isinstance(controls, list) or any(not isinstance(key, str) or not key for key in controls):
        raise ValueError("custom_controls must be a list of control names")
    if len(set(controls)) != len(controls):
        raise ValueError("custom_controls must not contain duplicates")
    labels = values.get("custom_control_labels", {})
    if not isinstance(labels, dict) or any(not isinstance(key, str) or not key or
            not isinstance(label, str) or not label.strip() for key, label in labels.items()):
        raise ValueError("custom_control_labels must map control names to nonempty text")
    layout = values.get("window_layout", {})
    if not isinstance(layout, dict) or any(not isinstance(v, dict) for v in layout.values()):
        raise ValueError("window_layout must contain window layout objects")
    for key, window in layout.items():
        if "visible" in window and not isinstance(window["visible"], bool):
            raise ValueError(f"Window visibility must be boolean: {key}")
        if key == "simulation" and window.get("visible") is False:
            raise ValueError("The simulation window must remain visible")
        if "geometry" in window:
            import re
            geometry = window["geometry"]
            if not isinstance(geometry, str) or not re.fullmatch(r"[1-9]\d*x[1-9]\d*[+-]\d+[+-]\d+", geometry):
                raise ValueError(f"Invalid window geometry: {key}")
    return values


# User configuration library

CATEGORIES = {'Complete scenario': ('Scenarios', 'Model, agents, movement, arena and initial conditions.'),
              'Movement configuration': ('Movement', 'Model, agent types, shared movement and individual variation.'),
              'Environment configuration': ('Environments', 'Arena, structures, zones, resources and initial positions.'),
              'Interface configuration': ('Interfaces', 'Window layout, display preferences and custom controls.')}


def initialise_library(root):
    """Populate missing starter files without replacing user configurations."""
    root = Path(root).expanduser()
    for folder, _ in CATEGORIES.values():
        (root / folder).mkdir(parents=True, exist_ok=True)
    marker = root / '.chimesim-library'
    if marker.exists():
        for kind in ("klamser2021", "hemelrijkhildenbrandt2008", "ginelli2010", "ballerini2008"):
            path = root / "Movement" / (MODELS[kind] + ".json")
            if not path.exists():
                path.write_text(json.dumps(configuration_part(model_defaults(kind), "movement"), indent=2), encoding="utf-8")
        return root
    scenarios = {'Default scenario': settings(source='defaults')}
    scenarios.update({label: settings(source=load_preset(key)) for label, key in EXAMPLES.items()})
    entries = [('Scenarios', label, value) for label, value in scenarios.items()]
    entries += [('Movement', label, configuration_part(model_defaults(key), 'movement')) for key, label in MODELS.items()]
    entries += [('Environments', 'Default arena', configuration_part(scenarios['Default scenario'], 'environment')),
                ('Interfaces', 'Simulation only', {'interface': {'window_layout': {key: {'visible': False} for key in ('controls','information','positions','custom_controller','agent:A1','agent:A2','agent:A3')}}})]
    for folder, label, value in entries:
        path = root / folder / (label + '.json')
        if not path.exists():
            path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding='utf-8')
    marker.touch()
    return root


# Automatic session persistence

def last_scenario():
    """Read the last interactive scenario."""
    path = _STATE_DIRECTORY / "scenario.json"
    if path.exists():
        try:
            resolved, _ = _resolve_settings(settings=load_file(path))
            return scenario_from_flat(resolved)
        except (OSError, ValueError, TypeError) as exc:
            warnings.warn(f"Could not restore scenario from {path}: {exc}", RuntimeWarning)
    return {}


def display_preferences():
    """Restore presentation independently of whichever scenario was selected."""
    path = _STATE_DIRECTORY / "display.json"
    if path.exists():
        try:
            return {k: v for k, v in load_file(path).items() if k in _INTERFACE_FIELDS}
        except (OSError, ValueError) as exc:
            warnings.warn(f"Could not restore display preferences: {exc}", RuntimeWarning)
    return {}


def save_session(data):
    """Persist scenario and display preferences in separate files."""
    resolved, _ = _resolve_settings(settings=data)
    scenario = scenario_from_flat(resolved)
    scientific = _ENVIRONMENT | _MOVEMENT | _RUN | {"agents", "interaction_model", "group_distance_multiplier"}
    preferences = {k: v for k, v in data.items() if k in _INTERFACE_FIELDS and k not in scientific}
    _STATE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, values in (("scenario.json", scenario), ("display.json", preferences)):
        target = _STATE_DIRECTORY / name
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(values, indent=2, allow_nan=False), encoding="utf-8")
        temporary.replace(target)
