"""Agent state, shared type parameters and body geometry.

Agent stores one individual's position, velocity, heading and trait overrides.
AgentType defines the population's shared movement and display parameters.
Heterogeneity sampling is implemented in core.heterogeneity. The engine in
core.simulation applies movement rules to agents from a common snapshot.
Body silhouettes are shared by drawing and visual detection.
"""
import math
import numpy as np
from chimesim.models import model_id
from chimesim.core import heterogeneity
from chimesim.core.heterogeneity import _resolve_param


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class Agent:
    """Per-agent state.  Behaviour comes from its AgentType + Model.step()."""

    __slots__ = ("unique_id", "x", "y", "dx", "dy", "type", "state", "individual", "color", "heading", "heading_error", "adaptive_radius")

    def __init__(self, unique_id, x, y, dx, dy, agent_type):
        self.unique_id  = unique_id
        self.x          = x
        self.y          = y
        self.dx         = dx
        self.dy         = dy
        self.heading    = math.atan2(dy, dx)
        self.heading_error = None
        self.adaptive_radius = None
        self.type       = agent_type
        self.state      = "calm"
        self.individual = {}    # {param: value} — per-agent overrides
        self.color      = None  # set to a hex string when color_by is active

    def distance(self, other):
        """Euclidean distance to another agent in unwrapped coordinates."""
        return math.hypot(self.x - other.x, self.y - other.y)


# ---------------------------------------------------------------------------
# Colour mapping helper
# ---------------------------------------------------------------------------

TYPE_COLOURS = {'A1': '#4c78a8', 'A2': '#fc9056', 'A3': '#56aa9a'}


def _values_to_colors(values, colormap_name):
    """Map a 1-D numpy array of floats to a list of '#rrggbb' hex strings.

    Uses matplotlib if available; falls back to a blue→red gradient.
    """
    values = np.asarray(values, dtype=float)
    vmin, vmax = values.min(), values.max()
    norm = (values - vmin) / (vmax - vmin) if vmax > vmin else np.full(len(values), 0.5)

    try:
        from matplotlib import colormaps
        cmap = colormaps[colormap_name]
        rgba = cmap(norm)
        return [
            "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))
            for r, g, b, _ in rgba
        ]
    except Exception:
        # Fallback: blue (#56b1fc) → red (#fc6056)
        r0, g0, b0 = 0x56, 0xb1, 0xfc
        r1, g1, b1 = 0xfc, 0x60, 0x56
        return [
            "#{:02x}{:02x}{:02x}".format(
                int(r0 + t * (r1 - r0)),
                int(g0 + t * (g1 - g0)),
                int(b0 + t * (b1 - b0)),
            )
            for t in norm.tolist()
        ]


# ---------------------------------------------------------------------------
# AgentType
# ---------------------------------------------------------------------------

class AgentType:
    """
    Configuration for one class of agents.

    All mutable attributes can be updated at runtime — GUI sliders write
    to these directly so changes take effect immediately.

    Individual variation
    --------------------
    Call set_distribution() to register a sampling distribution for supported
    movement parameters.  When agents are initialised (or reset), each one
    receives its own sampled value stored in Agent.individual.  Agents can
    optionally be coloured by their individual value on a colormap.

    Parameters
    ----------
    name, color, size, n_default   — display / spawning
    r_r, r_o, r_a                  — Interaction zone radii (repulsion / orientation / attraction)
    flee_dist                      — detection range for threats
    max_turn                       — max heading change per step (radians)
    speed_scale                    — multiplier on global speed slider
    preferred_direction            — informed travel direction (radians, Couzin 2005)
    information_weight             — relative weight of directional information (Couzin 2005)
    noise                          — Gaussian heading-noise standard deviation (radians)
    pursues, flees, captures       — directed cross-type relationships; capture is opt-in
    """

    def __init__(self, name, *,
                 color=None,
                 size=15,
                 size_multiplier=1.0,
                 n_default=100,
                 r_r=10.0,
                 r_o=30.0,
                 r_a=75.0,
                 flee_dist=100.0,
                 visual_range_multiplier=1.0,
                 max_turn=math.pi * 0.2,
                 speed_scale=1.0,
                 noise=0.1,
                 heading_noise_memory=0.0,
                 interaction_model="couzin2002",
                 restricted=True,
                 attraction_start=None,
                 separation_weight=1.5,
                 alignment_weight=1.0,
                 cohesion_weight=1.0,
                 preferred_direction=0.0,
                 information_weight=0.0,
                 force_alignment=2.0,
                 force_distance=2.0,
                 distance_slope=2.0,
                 turn_friction=1.0,
                 angular_diffusion=1.0,
                 speed_diffusion=0.4,
                 klamser_spacing=1.0,
                 klamser_relaxation=0.2,
                 neighbour_selection="model",
                 neighbour_count=7,
                 vector_noise=0.3,
                 ballerini_predator_strength=0.05,
                 ballerini_weighted=False,
                 visual_angle_threshold=0.5,
                 hh_relaxation=0.2,
                 hh_max_force=3.0,
                 hh_noise=0.5,
                 hh_density_weight=1.0,
                 hh_adaptation=1.0,
                 pursues=(),
                 flees=(),
                 captures=()):
        self.name              = name
        self.color             = TYPE_COLOURS.get(name, "#56b1fc") if color is None else color
        self.size              = size
        self.size_multiplier   = float(size_multiplier)
        self.n_default         = n_default
        self.r_r               = float(r_r)
        self.r_o               = float(r_o)
        self.r_a               = float(r_a)
        self.flee_dist         = float(flee_dist)
        self.visual_range_multiplier = float(visual_range_multiplier)
        self.max_turn          = float(max_turn)
        self.speed_scale       = float(speed_scale)
        self.noise             = float(noise)
        self.heading_noise_memory = float(heading_noise_memory)
        self.interaction_model = interaction_model
        self.restricted = restricted
        for key, value in (("attraction_start", r_o if attraction_start is None else attraction_start), ("separation_weight", separation_weight),
                           ("alignment_weight", alignment_weight), ("cohesion_weight", cohesion_weight),
                           ("preferred_direction", preferred_direction), ("information_weight", information_weight)):
            setattr(self, key, float(value))
        self.neighbour_selection = neighbour_selection
        self.neighbour_count = int(neighbour_count)
        self.vector_noise = float(vector_noise)
        self.ballerini_predator_strength = float(ballerini_predator_strength)
        self.ballerini_weighted = ballerini_weighted
        self.visual_angle_threshold = float(visual_angle_threshold)
        self.hh_relaxation = float(hh_relaxation)
        self.hh_max_force = float(hh_max_force)
        self.hh_noise = float(hh_noise)
        self.hh_density_weight = float(hh_density_weight)
        self.hh_adaptation = float(hh_adaptation)
        self.force_alignment = float(force_alignment)
        self.force_distance = float(force_distance)
        self.distance_slope = float(distance_slope)
        self.turn_friction = float(turn_friction)
        self.angular_diffusion = float(angular_diffusion)
        self.speed_diffusion = float(speed_diffusion)
        self.klamser_spacing = float(klamser_spacing)
        self.klamser_relaxation = float(klamser_relaxation)
        for key, value in (('pursues', pursues), ('flees', flees), ('captures', captures)):
            if isinstance(value, str):
                raise ValueError(f'{key} must be a collection of agent-type names, not a string')
            setattr(self, key, set(value))

        # Individual variation
        self._distributions: dict = {}   # param → spec dict
        self.color_by:  str | None = None
        self.colormap:  str        = "viridis"

    def validate(self):
        """Reject invalid physical parameters before agents are initialised."""
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Agent types need a nonempty name")
        if isinstance(self.n_default, bool) or not isinstance(self.n_default, int) or self.n_default < 0:
            raise ValueError("n_default must be a nonnegative integer")
        for param in ("size", "size_multiplier", "r_r", "r_o", "r_a", "flee_dist", "visual_range_multiplier", "speed_scale", "noise", "max_turn",
                      "heading_noise_memory",
                      "attraction_start", "separation_weight", "alignment_weight", "cohesion_weight", "information_weight", 'force_alignment', 'force_distance', 'distance_slope', 'turn_friction', 'angular_diffusion', 'speed_diffusion', 'klamser_spacing', 'klamser_relaxation'):
            value = getattr(self, param)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{self.name}: {param} must be finite and nonnegative")
        if not math.isfinite(self.preferred_direction):
            raise ValueError("preferred_direction must be finite")
        if self.size_multiplier <= 0:
            raise ValueError('size_multiplier must be positive')
        if model_id(self.interaction_model) in {"couzin2002", "hemelrijkhildenbrandt2008"} and not self.r_r <= self.r_o <= self.r_a:
            raise ValueError(f"{self.name}: require r_r <= r_o <= r_a")
        if not 0 <= self.max_turn <= math.pi:
            raise ValueError("max_turn must be in [0, pi]")
        if any(not math.isfinite(getattr(self, key)) or getattr(self, key) < 0 for key in ("hh_relaxation", "hh_max_force", "hh_noise", "hh_density_weight", "hh_adaptation")) or self.hh_relaxation == 0:
            raise ValueError("Invalid Hemelrijk movement parameters")
        if not math.isfinite(self.ballerini_predator_strength) or self.ballerini_predator_strength < 0 or not isinstance(self.ballerini_weighted, bool):
            raise ValueError("Invalid Ballerini parameters")
        if not math.isfinite(self.vector_noise) or self.vector_noise < 0 or not 0 <= self.visual_angle_threshold <= 360:
            raise ValueError("Invalid vector noise or visual angle threshold")
        if self.neighbour_selection not in {"model", "metric", "voronoi", "nearest", "visual"} or self.neighbour_count < 1:
            raise ValueError("Invalid neighbour selection or count")
        model_id(self.interaction_model)
        if not isinstance(self.restricted, bool):
            raise ValueError("restricted must be a boolean")
        if model_id(self.interaction_model) == "couzin2005" and self.r_r > self.r_a:
            raise ValueError("Repulsion/separation radius must not exceed the interaction radius")


        for key in ('pursues', 'flees', 'captures'):
            if any(not isinstance(name, str) or not name.strip() for name in getattr(self, key)):
                raise ValueError(f'{self.name}: {key} must contain nonempty agent-type names')
            if self.name in getattr(self, key):
                raise ValueError(f'{self.name}: {key} cannot target its own type')
        if self.pursues & self.flees:
            raise ValueError(f'{self.name}: cannot pursue and flee the same type')


    # ------------------------------------------------------------------ #
    # Distribution API
    # ------------------------------------------------------------------ #

    def clone(self, name=None):
        """Return an independent copy of this AgentType.

        Use this when you want to start from an existing preset and change
        a few things, without modifying the original:

            fast = DEFAULT_AGENT_TYPE.clone("fast")
            fast.speed_scale = 1.5
            fast.set_distribution("speed_scale", dist="normal")
        """
        import copy as _copy
        c = _copy.deepcopy(self)
        if name is not None:
            c.name = name
        return c

    def to_dict(self):
        """Return a JSON-compatible configuration; angles are in radians."""
        import copy
        fields = ("color", "size", "size_multiplier", "n_default", "r_r", "r_o", "r_a", "flee_dist", "visual_range_multiplier",
                  "max_turn", "speed_scale",
                  "noise", "heading_noise_memory", "interaction_model", "restricted",
                  "attraction_start", "separation_weight", "alignment_weight", "cohesion_weight",
                  "neighbour_selection", "neighbour_count", "vector_noise", "ballerini_predator_strength", "ballerini_weighted", "visual_angle_threshold", "hh_relaxation", "hh_max_force", "hh_noise", "hh_density_weight", "hh_adaptation", "preferred_direction", "information_weight", 'force_alignment', 'force_distance', 'distance_slope', 'turn_friction', 'angular_diffusion', 'speed_diffusion', 'klamser_spacing', 'klamser_relaxation')
        return {**{key: getattr(self, key) for key in fields},
                "pursues": sorted(self.pursues), "flees": sorted(self.flees), "captures": sorted(self.captures),
                "distributions": copy.deepcopy(self._distributions),
                "color_by": self.color_by, "colormap": self.colormap}

    @classmethod
    def from_dict(cls, name, values):
        """Read Python parameters or a saved GUI agent configuration."""
        import copy
        values = copy.deepcopy(values)
        for alias, key in (("n", "n_default"), ("repulsion", "r_r"),
                           ("orientation", "r_o"), ("attraction", "r_a")):
            if alias in values:
                values[key] = values.pop(alias)
        for key in ("max_turn", "noise", "preferred_direction"):
            if key + "_deg" in values:
                values[key] = math.radians(values.pop(key + "_deg"))
        old_model = values.get("interaction_model")
        if old_model in {"zonal_overlap", "voronoi"}:
            values.update(interaction_model="couzin2002", restricted=False)
            if old_model == "voronoi":
                values.update(neighbour_selection="voronoi", attraction_start=values.get("r_o", 30.))
        distributions = values.pop("distributions", {})
        # Discard retired hybrid speed controls from previously saved scenarios.
        for key in ("social_speed", "preferred_distance", "speed_relaxation", "speed_noise", "max_speed_scale"):
            values.pop(key, None)
            distributions.pop(key, None)
            if values.get("color_by") == key:
                values["color_by"] = None
        color_by = values.pop("color_by", None)
        colormap = values.pop("colormap", "viridis")
        agent_type = cls(name, **values)
        for param, spec in distributions.items():
            spec = dict(spec)
            dist = spec.pop("_dist", spec.pop("dist", "normal"))
            clip = spec.pop("_clip", spec.pop("clip", None))
            truncate = spec.pop("_truncate", spec.pop("truncate", False))
            agent_type.set_distribution(param, dist=dist, clip=clip, truncate=truncate, color_by=False, **spec)
        agent_type.color_by = _resolve_param(color_by) if color_by is not None else None
        agent_type.colormap = colormap
        agent_type._color_label = color_by
        return agent_type

    def set_distribution(self, param, dist="normal", clip=None,
                         color_by=None, colormap="viridis", truncate=False, **kwargs):
        """Register a distribution for an individual trait."""
        return heterogeneity.set_distribution(self, param, dist, clip, color_by, colormap, truncate, **kwargs)

    def _sample(self, n, rng=None, parameters=None):
        """Sample configured trait distributions."""
        return heterogeneity._sample(self, n, rng, parameters)

    def constrain_zones(self, maximum, agents=()):
        """Constrain interaction zone radii and assigned trait values."""
        return heterogeneity.constrain_zones(self, maximum, agents)

    def assign_individual(self, agents, rng=None):
        """Assign sampled traits to newly created agents."""
        return heterogeneity.assign_individual(self, agents, rng)

    def apply_variation(self, agents, param, rng=None):
        """Resample selected traits of existing agents."""
        return heterogeneity.apply_variation(self, agents, param, rng)

    def update_colors(self, agents):
        """Colour by an effective trait when its values vary within the type."""
        if not self.color_by or not agents:
            for a in agents:
                a.color = None
            return
        values = np.array([a.individual.get(self.color_by, getattr(self, self.color_by)) for a in agents])
        self._dist_min, self._dist_max = float(values.min()), float(values.max())
        if self._dist_min == self._dist_max:
            for a in agents:
                a.color = None
            return
        self._colorbar = _values_to_colors(np.linspace(self._dist_min, self._dist_max, 48), self.colormap)
        for a, colour in zip(agents, _values_to_colors(values, self.colormap)):
            a.color = colour

    @property
    def has_distributions(self):
        return bool(self._distributions)

    @property
    def has_colorbar(self):
        return (self.color_by is not None and hasattr(self, "_colorbar")
                and self._dist_max > self._dist_min)


# ---------------------------------------------------------------------------
# Built-in presets
# ---------------------------------------------------------------------------

DEFAULT_AGENT_TYPE = AgentType(
    "A1",
    interaction_model="couzin2002",
    color=TYPE_COLOURS["A1"],
    size=12,
    n_default=100,
    r_r=10.0, r_o=30.0, r_a=75.0,
    flee_dist=100.0,
    max_turn=math.pi * 0.2,
    speed_scale=1.0,
    noise=0.09,
)


def validate_relationships(agent_types):
    """Reject misspelled or missing target types before starting a simulation."""
    names = {t.name for t in agent_types}
    for agent_type in agent_types:
        agent_type.validate()
        for key in ('pursues', 'flees', 'captures'):
            unknown = getattr(agent_type, key) - names
            if unknown:
                raise ValueError(f"{agent_type.name}: unknown {key} targets: {sorted(unknown)}")


def body_size(agent_type):
    """Per-type silhouette size; movement distances remain independent."""
    return agent_type.size * getattr(agent_type, 'size_multiplier', 1.)


def body_geometry(x, y, heading, size, style="Triangle", display_scale=1.):
    """Optional display scaling affects triangles/tails only, never circle radius."""
    ca, sa = math.cos(heading), math.sin(heading)
    if style == "Circle with tail":
        radius = size / 3
        return dict(circle=(x - radius, y - radius, x + radius, y + radius),
                    tail=(x - radius * ca, y - radius * sa,
                          x - (radius + size / 3 * display_scale) * ca,
                          y - (radius + size / 3 * display_scale) * sa))
    # Match circle diameter plus scaled tail: 2*size/3 + size/3*scale.
    size *= (2 + display_scale) / 3
    front, back, half_width = 2 * size / 3, size / 3, size / 3
    return dict(polygon=(x + front * ca, y + front * sa,
                         x - back * ca + half_width * sa, y - back * sa - half_width * ca,
                         x - back * ca - half_width * sa, y - back * sa + half_width * ca))
