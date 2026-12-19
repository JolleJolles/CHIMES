"""Individual heterogeneity: distribution specifications and sampling.

Each agent inherits its type's defaults and stores sampled overrides in
Agent.individual. Samples are assigned at creation or explicit trait edits.
Radius distributions are conditioned on the selected model's zone ordering.
These distributions describe traits; arena spawning belongs to Environment.
"""
import math
import numpy as np
from chimesim.models import model_id

_PARAM_ALIASES = {
    "speed":     "speed_scale",
    "zor":       "r_r",
    "zoo":       "r_o",
    "zoa":       "r_a",
    "detect":    "flee_dist",
    "maxturn":   "max_turn",
}


def _resolve_param(name):
    """Return the internal AgentType attribute name for a user-provided alias."""
    name = name.lower()
    return _PARAM_ALIASES.get(name, name)


def set_distribution(agent_type, param, dist="normal", clip=None,
                     color_by=None, colormap="viridis", truncate=False, **kwargs):
    """Register a sampling distribution for one parameter.

    Friendly name aliases (case-insensitive) are accepted for param:
      "speed"    → speed multiplier on the global speed slider
      "zor"      → repulsion zone radius
      "zoo"      → orientation zone radius
      "zoa"      → attraction zone radius
      "detect"   → threat detection range
      "maxturn"  → maximum turn per step
      "noise"    → heading noise (already the right name)

    All distribution kwargs are optional — defaults are derived from the
    current type-level value of the parameter (mean = current value,
    spread = 20 % of that value).

    Parameters
    ----------
    param    : parameter to vary (friendly name or internal attribute)
    dist     : "normal"   — bell curve;   kwargs: mean, std
               "uniform"  — flat range;   kwargs: low, high
               "lognormal"— right-skewed; kwargs: mean, std (log-space)
               "bimodal"  — two peaks;    kwargs: means=[m1,m2],
                                          stds=[s1,s2], weights=[w1,w2]
    clip     : optional (min, max) bounds; physical bounds always apply
    truncate : for normal distributions, sample inside bounds instead of clipping
    color_by : True  → colour agents by this param (overrides any prior)
               None  → auto-enable if this is the first distribution added
               False → never colour by this param
    colormap : matplotlib colormap name ("viridis", "plasma", "RdYlGn", …)

    Minimal usage (all defaults — no kwargs needed)
    -----------------------------------------------
    fish.set_distribution("speed")          # normal centred on speed_scale
    fish.set_distribution("zoa")            # normal centred on r_a
    fish.set_distribution("zoa", dist="bimodal")   # two peaks at 0.6× and 1.4×
    fish.set_distribution("detect", dist="uniform") # flat range 0.5×–1.5×

    Full control
    ------------
    fish.set_distribution("speed",
        dist="normal", mean=1.0, std=0.3, clip=(0.2, 3.0),
        color_by=True, colormap="plasma")
    fish.set_distribution("zoa",
        dist="bimodal", means=[40, 120], stds=[10, 15], weights=[0.6, 0.4])
    """
    internal = _resolve_param(param)
    supported = {"vector_noise", "speed_scale", "r_r", "r_o", "r_a", "flee_dist", "max_turn", "noise",
                 "attraction_start",
                 "separation_weight", "alignment_weight", "cohesion_weight", "information_weight", "preferred_direction", 'force_alignment', 'force_distance', 'distance_slope', 'turn_friction', 'angular_diffusion', 'speed_diffusion', 'klamser_spacing', 'klamser_relaxation'}
    if internal not in supported:
        raise ValueError(f"Unsupported individual parameter {param!r}; choose {sorted(supported)}")
    allowed = {"normal": {"mean", "std"}, "uniform": {"low", "high"},
               "lognormal": {"mean", "std"}, "bimodal": {"means", "stds", "weights"}}
    if dist not in allowed:
        raise ValueError(f"Unknown distribution {dist!r}")
    if set(kwargs) - allowed[dist]:
        raise ValueError(f"Unknown {dist} parameters: {sorted(set(kwargs) - allowed[dist])}")
    if clip is not None:
        if len(clip) != 2:
            raise ValueError("clip must contain (minimum, maximum)")
        lower, upper = (-np.inf if clip[0] is None else clip[0], np.inf if clip[1] is None else clip[1])
        if np.isnan(lower) or np.isnan(upper) or lower > upper:
            raise ValueError("clip must contain ordered bounds; None means unbounded")
    spec = dict(kwargs)
    spec["_dist"] = dist
    spec["_clip"] = clip
    if truncate:
        if dist != "normal":
            raise ValueError("truncate is supported only for normal distributions")
        spec["_truncate"] = True
    agent_type._distributions[internal] = spec

    # Coloring: auto-enable for the FIRST distribution added (color_by=None),
    # force-enable if color_by=True, never enable if color_by=False.
    if color_by is not False:
        if color_by is True or agent_type.color_by is None:
            agent_type.color_by    = internal
            agent_type._color_label = param      # keep user's name for display
            agent_type.colormap    = colormap


def _sample(agent_type, n, rng=None, parameters=None):
    """Sample all registered distributions for n agents.

    When a distribution-specific kwarg is omitted, a sensible default is
    derived from the current type-level value of the parameter:
      normal    — mean = current value,  std  = 20 % of mean
      uniform   — low  = 50 % of value,  high = 150 % of value
      lognormal — mean = ln(value),       std  = 0.3  (log-space)
      bimodal   — peaks at 60 % and 140 % of value,
                  each with std = 10 % of value, equal weights

    Returns dict of {param: np.ndarray(n, dtype=float)}.
    """
    rng = rng if rng is not None else np.random.default_rng()
    out = {}
    for param, spec in agent_type._distributions.items():
        if parameters is not None and param not in parameters:
            continue
        d = spec["_dist"]
        # Current type-level value used as the natural centre/scale
        val    = float(getattr(agent_type, param, 1.0))
        spread = max(abs(val) * 0.2, 1e-3)   # 20 % or tiny floor

        if d == "normal":
            mean = spec.get("mean", val)
            std  = spec.get("std",  spread)
            if not math.isfinite(mean) or not math.isfinite(std) or std < 0:
                raise ValueError("Normal mean must be finite and SD finite and nonnegative")
            if spec.get("_truncate"):
                from scipy.stats import truncnorm
                lower, upper = spec.get("_clip") or (-np.inf, np.inf)
                lower = -np.inf if lower is None else lower
                upper = np.inf if upper is None else upper
                lower = max(lower, {"preferred_direction": -np.inf}.get(param, 0.))
                upper = min(upper, {"max_turn": math.pi}.get(param, np.inf))
                if lower > upper or (std == 0 and not lower <= mean <= upper):
                    raise ValueError("Normal bounds must overlap physical limits and contain a constant value")
                if lower == upper or std == 0:
                    v = np.full(n, lower if lower == upper else mean)
                else:
                    v = truncnorm.rvs((lower - mean) / std, (upper - mean) / std,
                                      loc=mean, scale=std, size=n, random_state=rng)
            else:
                v = rng.normal(mean, std, n)

        elif d == "uniform":
            low  = spec.get("low",  val * 0.5)
            high = spec.get("high", val * 1.5)
            v = rng.uniform(low, high, n)

        elif d == "lognormal":
            # mean/std are in log-space
            mean = spec.get("mean", math.log(max(val, 1e-9)))
            std  = spec.get("std",  0.3)
            v = rng.lognormal(mean, std, n)

        elif d == "bimodal":
            means   = spec.get("means",   [val * 0.6, val * 1.4])
            stds    = spec.get("stds",    [spread * 0.5, spread * 0.5])
            weights = np.asarray(spec.get("weights", [0.5, 0.5]), dtype=float)
            weights /= weights.sum()
            idx = rng.choice(len(weights), size=n, p=weights)
            v = np.array([rng.normal(means[k], stds[k]) for k in idx])

        else:
            raise ValueError(f"Unknown distribution {d!r} for param {param!r}")

        clip = spec.get("_clip")
        if clip is not None and any(value is not None for value in clip):
            v = np.clip(v, clip[0], clip[1])
        upper = {"max_turn": math.pi}.get(param, np.inf)
        lower = {"preferred_direction": -np.inf}.get(param, 0.)
        v = np.clip(v, lower, upper)
        if not np.isfinite(v).all():
            raise ValueError(f"Distribution for {param} produced nonfinite values")
        out[param] = v.astype(float)
    return out


def constrain_zones(agent_type, maximum, agents=()):
    """Keep GUI radii, distributions and current individuals within detection.

    Tightening limits clips affected traits; it does not resample agents or
    alter their positions. Expanding limits does not restore clipped values.
    """
    agent_type.r_a = min(agent_type.r_a, maximum)
    agent_type.r_o = min(agent_type.r_o, agent_type.r_a)
    agent_type.r_r = min(agent_type.r_r, agent_type.r_o if model_id(agent_type.interaction_model) in {"couzin2002", "hemelrijkhildenbrandt2008"} else agent_type.r_a)
    agent_type.attraction_start = min(agent_type.r_a, max(agent_type.r_r, agent_type.attraction_start))
    ordered = model_id(agent_type.interaction_model) in {"couzin2002", "hemelrijkhildenbrandt2008"}
    bounds = dict(r_r=(0., agent_type.r_o if ordered else agent_type.r_a), r_o=(agent_type.r_r if ordered else 0., agent_type.r_a),
                  r_a=(agent_type.r_o if ordered else agent_type.r_r if model_id(agent_type.interaction_model) not in {"vicsek", "boids"} else 0., maximum),
                  attraction_start=(agent_type.r_r, agent_type.r_a))
    for key, (lower, upper) in bounds.items():
        spec = agent_type._distributions.get(key)
        if spec is None:
            continue
        old_lower, old_upper = spec.get('_clip') or (None, None)
        low = max(lower, lower if old_lower is None else min(old_lower, upper))
        high = min(upper, upper if old_upper is None else max(old_upper, low))
        spec['_clip'] = [low, high]
        if spec['_dist'] == 'normal':
            spec['mean'] = min(high, max(low, getattr(agent_type, key)))
        elif spec['_dist'] == 'uniform':
            spec['low'] = min(high, max(low, spec.get('low', lower)))
            spec['high'] = min(high, max(spec['low'], spec.get('high', upper)))
    for agent in agents:
        ra = min(maximum, agent.individual.get('r_a', agent_type.r_a))
        ro = min(ra, agent.individual.get('r_o', agent_type.r_o))
        rr = min(ro if ordered else ra, agent.individual.get('r_r', agent_type.r_r))
        start = min(ra, max(rr, agent.individual.get('attraction_start', agent_type.attraction_start)))
        for key, value in (('r_r', rr), ('r_o', ro), ('r_a', ra), ('attraction_start', start)):
            if key in agent.individual or value != getattr(agent_type, key):
                agent.individual[key] = float(value)
    agent_type.update_colors(agents) if agents else None


def _ordered_samples(agent_type, n, rng=None, parameters=None, agents=None):
    """Condition sampled zone radii on valid ordering without clipping or sorting.

    Retry only varied radii of rejected individuals; keep other traits and
    unedited individual radii unchanged. An incompatible configuration fails
    before assigning values to any agents.
    """
    rng = rng if rng is not None else np.random.default_rng()
    samples = _sample(agent_type, n, rng=rng, parameters=parameters)
    if model_id(agent_type.interaction_model) not in {"couzin2002", "hemelrijkhildenbrandt2008"}:
        if model_id(agent_type.interaction_model) not in {"vicsek", "boids"}:
            rr = samples.get("r_r", np.full(n, agent_type.r_r))
            ra = samples.get("r_a", np.full(n, agent_type.r_a))
            if np.any(rr > ra):
                raise ValueError("Sampled separation radius exceeds interaction radius; narrow the distributions")
        return samples
    keys = ("r_r", "r_o", "r_a")
    varied = set(keys) & samples.keys()
    for attempt in range(129):
        radii = []
        for key in keys:
            if key in samples:
                values = samples[key]
            elif agents is not None and parameters is not None and key not in parameters:
                values = np.array([a.individual.get(key, getattr(agent_type, key)) for a in agents])
            else:
                values = np.full(n, getattr(agent_type, key))
            radii.append(values)
        invalid = (radii[0] > radii[1]) | (radii[1] > radii[2])
        if not invalid.any():
            return samples
        if not varied or attempt == 128:
            raise ValueError("Cannot sample ordered zone radii: repulsion ≤ orientation ≤ attraction. "
                             "Adjust the radius distribution bounds or neighbouring radii; "
                             "no valid combination was found within 128 retries.")
        replacement = _sample(agent_type, int(invalid.sum()), rng=rng, parameters=varied)
        for key in varied:
            samples[key][invalid] = replacement[key]


def assign_individual(agent_type, agents, rng=None):
    """Sample distributions and write individual values + colours into agents.

    Called automatically by Model.init_agents() on every newly created Agent.
    Also pre-generates the colorbar gradient so the HUD can draw it cheaply.
    """
    if not agent_type._distributions or not agents:
        return
    n = len(agents)
    samples = _ordered_samples(agent_type, n, rng=rng)

    for i, a in enumerate(agents):
        for param, vals in samples.items():
            a.individual[param] = float(vals[i])
    agent_type.update_colors(agents)


def apply_variation(agent_type, agents, param, rng=None):
    """Apply one trait to existing agents without moving them or resampling other traits.

    Removing its distribution first makes that trait fixed at the type value.
    Samples are conditioned on valid zone ordering before individual values change.
    """
    params = {_resolve_param(p) for p in ([param] if isinstance(param, str) else param)}
    if not agents:
        return
    agent_type.validate()
    samples = _ordered_samples(agent_type, len(agents), rng=rng, parameters=params, agents=agents)
    values = {key: samples.get(key, np.full(len(agents), getattr(agent_type, key))) for key in params}
    for i, a in enumerate(agents):
        for key in params:
            if key in samples:
                a.individual[key] = float(values[key][i])
            else:
                a.individual.pop(key, None)
    agent_type.update_colors(agents)


def change_trait_values(atype, agents, field, value, old, rng, callback=None):
    """Change a type-level value, shift its distributions and resample affected traits.

    Return False if the change has no effect. Restore type values and distribution
    specifications when validation fails, allowing the caller to update its controls.
    """
    import copy
    old_specs = copy.deepcopy(atype._distributions)
    if callback:
        callback(value)
    else:
        setattr(atype, field, float(value))
    changed = {key for key in old if getattr(atype, key) != old[key]}
    if not changed:
        return False
    try:
        for key in changed:
            spec = atype._distributions.get(key)
            if not spec:
                continue
            centre = getattr(atype, key)
            kind = spec["_dist"]
            if kind == "uniform":
                half = (spec.get("high", old[key] * 1.5) - spec.get("low", old[key] * .5)) / 2
                lower = {"preferred_direction": -np.inf}.get(key, 0.)
                upper = {"max_turn": math.pi}.get(key, float("inf"))
                half = max(0., min(half, centre - lower, upper - centre))
                spec.update(low=centre - half, high=centre + half)
            elif kind == "normal":
                bounds = spec.get("_clip")
                if key in {"r_r", "r_o", "r_a"} and bounds:
                    bounds = [min(centre, bounds[0]) if bounds[0] is not None else None,
                              max(centre, bounds[1]) if bounds[1] is not None else None]
                    spec['_clip'] = bounds
                if bounds and not (bounds[0] if bounds[0] is not None else -np.inf) <= centre <= (bounds[1] if bounds[1] is not None else np.inf):
                    raise ValueError("Keep the mean inside its distribution bounds, or edit those bounds first.")
                spec["mean"] = centre
            elif kind == "lognormal":
                spec["mean"] = math.log(max(centre, 1e-9))
            elif kind == "bimodal":
                spec["means"] = [v + centre - old[key] for v in spec.get("means", [old[key] * .6, old[key] * 1.4])]
        if changed <= {"r_r", "r_o", "r_a"}:
            samples = atype._sample(len(agents), rng=rng, parameters=changed)
            for i, agent in enumerate(agents):
                for key in changed:
                    if key in samples:
                        agent.individual[key] = float(samples[key][i])
                    else:
                        agent.individual.pop(key, None)
            atype.constrain_zones(max(1000., atype.r_a), agents)
        else:
            atype.apply_variation(agents, changed, rng=rng)
    except (ValueError, TypeError):
        atype._distributions = old_specs
        for key, previous in old.items():
            setattr(atype, key, previous)
        raise
    return True
