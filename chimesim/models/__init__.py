"""Implemented movement models, identifiers, parameter visibility and reference assumptions."""
MODELS = {
    "couzin2002": "Zonal - Couzin et al. 2002 - 2D",
    "couzin2005": "Zonal - Couzin et al. 2005 - 2D",
    "vicsek": "Vicsek et al. 1995 - 2D",
    "ballerini2008": "Topological alignment - Ballerini et al. 2008 - 2D",
    "ginelli2010": "Topological alignment - Ginelli & Chaté 2010 - 2D",
    "boids": "Boids - Reynolds 1987-inspired - 2D",
    "hemelrijkhildenbrandt2008": "Hemelrijk & Hildenbrandt 2008 - 2D",
    "klamser2021": "Variable speed - Klamser et al. 2021 - 2D",
}

ZONAL_MODELS = frozenset({"couzin2002", "couzin2005"})
RANGE_CIRCLE_MODELS = ZONAL_MODELS | {"boids", "hemelrijkhildenbrandt2008"}
CORE_OPTIONS = "Core model parameters"
ALL_OPTIONS = "All parameter options"

_CORE_ASSUMPTIONS = {
    "ballerini2008": "Fixed-number or metric neighbours, angular averaging, constant speed, periodic arena and optional external predator perturbation.",
    "ginelli2010": "Metric-free Voronoi neighbours, vectorial noise, constant speed and periodic boundaries.",
    "hemelrijkhildenbrandt2008": "Overlapping steering zones, adaptive perception and cruise-speed recovery in a periodic arena.",
    "klamser2021": "Voronoi neighbours, variable speed and angular diffusion in a periodic arena.",
    "couzin2002": "Separate repulsion, alignment and attraction zones. Repulsion takes priority and acts in all directions. The outer zone sets the range.",
    "couzin2005": "Omnidirectional shared alignment and attraction zone. Information weight 0 gives uninformed agents; positive weights blend the social and preferred directions.",
    "vicsek": "One shared speed, uniform angular noise, full field of view and a periodic arena without walls.",
    "boids": "Separation, alignment and cohesion use one visual radius, full field of view and a periodic arena without walls.",
}


_MODEL_REFERENCES = {
    "ballerini2008": "Ballerini et al. (2008), Figure 4 and supplementary Figure S6.",
    "ginelli2010": "Ginelli & Chaté (2010), equations 1–2.",
    "hemelrijkhildenbrandt2008": "Hemelrijk & Hildenbrandt (2008), planar adaptation of equations 1–7.",
    "klamser2021": "Klamser et al. (2021), equations 8–11, doi:10.3389/fphy.2021.715996.",
    "couzin2002": "Couzin et al. (2002), planar adaptation.",
    "couzin2005": "Couzin et al. (2005), fixed-weight informed and uninformed rules.",
    "vicsek": "Vicsek et al. (1995), Eqs. 1–2, metric alignment.",
    "boids": "Reynolds (1987) three-rule concept; planar steering and gains from GeoPatternLab's flocking example.",
}


def model_options_help(value, restricted):
    """Summarise the selected mode in either GUI."""
    kind = model_id(value)
    if restricted:
        note = _MODEL_REFERENCES[kind] + " " + _CORE_ASSUMPTIONS[kind]
        if kind in ZONAL_MODELS:
            note += " Arena walls are a CHIMES extension available in this mode."
        return note
    note = _MODEL_REFERENCES[kind] + " CHIMES extensions can change which neighbours influence movement. This mode adds compatible field-of-view and range controls, and pursuit, fleeing and capture."
    if kind in ZONAL_MODELS:
        return note + " It also enables heading-noise memory."
    if kind == "klamser2021":
        return note + " Arena boundaries and external forces are extensions."
    if kind == "ballerini2008":
        return note + " The original simulation compares metric and fixed-number neighbourhoods in open space."
    if kind in {"vicsek", "ginelli2010"}:
        return note + " Per-type speeds and walls can depart from the fixed-speed, periodic reference setup."
    return note + " Walls and bounded arenas can change flocking while the three steering rules still apply."


def model_id(value):
    if value in MODELS:
        return value
    for key, label in MODELS.items():
        if value == label:
            return key
    raise ValueError(f"Unknown model {value!r}; choose from {', '.join(MODELS)}")


def zone_fields(value, restricted=True):
    model = model_id(value)
    if model == "hemelrijkhildenbrandt2008":
        return {"r_r": "Separation radius", "r_o": "Alignment radius", "r_a": "Maximum perception radius"}
    if model == "klamser2021":
        return {}
    if model == "ballerini2008":
        return {"r_a": "Metric interaction radius"}
    if model == "ginelli2010":
        return {} if restricted else {"r_a": "Metric interaction radius"}
    if model == "vicsek":
        return {"r_a": "Interaction radius"}
    if model == "couzin2005":
        return {"r_r": "Repulsion radius", "r_a": "Alignment + attraction radius"}
    fields = {"r_r": "Repulsion radius", "r_o": "Alignment outer radius", "r_a": "Attraction outer radius"}
    if model == "couzin2002" and not restricted:
        fields["attraction_start"] = "Attraction inner radius"
    if model == "boids":
        fields = {"r_a": "Boids visual range"}
    return fields


def effective_visual_range(agent_type, visual_range, outer_radius=None):
    """Outer social radius after applying any active visual range cap."""
    if outer_radius is None:
        outer_radius = agent_type.r_a
    if visual_range is None or agent_type.restricted:
        return outer_radius
    return min(outer_radius, visual_range * agent_type.visual_range_multiplier)
