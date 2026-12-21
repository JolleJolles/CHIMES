# Movement models

Choose the model in Controls or the dataset setup GUI. The same identifiers work
with `chimesim.settings(model=...)`, saved JSON files and simulation conditions.
All implementations here operate in two dimensions, with one movement update per
model step. They are adaptations with explicit rules, not validated reproductions
of every figure in the cited papers.

| Identifier | Model and relevant controls |
| --- | --- |
| `couzin2002` | **Zonal - Couzin et al. 2002 - 2D.** Repulsion radius, orientation outer radius, attraction outer radius, speed, field of view, maximum turn and Gaussian heading-noise SD. Neighbours occupy disjoint annuli; any repulsion overrides orientation and attraction for that update. |
| `couzin2005` | **Zonal - Couzin et al. 2005 - 2D.** Repulsion radius and one shared alignment/attraction radius. Outside avoidance, neighbours contribute their unit headings and directions towards their positions, with the focal heading included in the orientation sum. Informed individuals combine the social direction and a preferred direction using an information weight. |
| `vicsek` | **Vicsek et al. 1995 - 2D.** One interaction radius, fixed speed and uniform angular noise. The noise value is the *full width* of the uniform distribution, so `noise=0.4` draws errors between −0.2 and +0.2 radians. The focal agent participates in the circular mean. All headings are calculated from one snapshot; positions advance using the old heading (the original backward update convention). No turn clipping, attraction or repulsion. |
| `ballerini2008` | Fixed-number or metric alignment, constant speed, optional external predator perturbation and rank/distance weighting. |
| `ginelli2010` | Metric-free topological alignment, vectorial noise and constant speed. |
| `boids` | **Boids - Reynolds 1987-inspired - 2D.** One simple schooling model with a shared perception radius, minimum/maximum speed and the three behaviour weights. Separation strengthens at short distances; alignment matches neighbour velocities; cohesion pulls towards the local centre. Fixed gains and configurable speed bounds are documented below. No steering-force slider or separate simulator variants. |

| `klamser2021` | **Variable speed - Klamser et al. 2021 - 2D.** Voronoi social neighbours, velocity alignment, preferred spacing, speed recovery and independent angular and speed diffusion. |

| `hemelrijkhildenbrandt2008` | Overlapping steering zones, adaptive perception and variable cruise speed. |

## Ballerini 2008

The [Figure 4 model](https://arxiv.org/pdf/0709.1916) of Ballerini et al. (2008) averages headings including the focal individual and moves along the resulting heading at constant speed. CHIMES unwraps angles relative to the focal heading to avoid a discontinuity at ±π. Core mode allows metric or fixed-number selection. CHIMES uses periodic boundaries for the interactive and batch arena, whereas the paper uses open space. Supplementary Figure S6 provides optional inverse distance or neighbour-rank weighting. An external cursor repeller applies the published transverse inverse-distance term. The preset follows the demonstration's 200 particles, three neighbours, metric cutoff 0.15 and predator strength 0.05, with 100 arena pixels per reference unit. It starts a cohesive, aligned population in a central circle of diameter one reference unit. The paper reports robustness over alternative parameters and estimates six to seven interacting neighbours in the empirical 3D flocks. The 2D simulation is a conceptual test of cohesion. The automatic predator trajectory, obstacle perturbation and published fragmentation statistics remain to be reproduced.

## Ginelli & Chaté 2010

The [reference model](https://doi.org/10.1103/PhysRevLett.105.168103) uses first-shell Voronoi neighbours without an interaction distance. The heading sum is perturbed by a random unit vector multiplied by the number of neighbours and the dimensionless noise strength. Positions advance along the new heading at constant speed. This differs from Vicsek 1995's angular noise and old-heading position update.

The packaged preset uses 256 agents in a square periodic domain at reference density one, with 30 arena pixels per reference length unit and speed 0.5 reference units per step (15 arena pixels per step). Noise strength starts at 0.3. The simulation panel allows arena size and agent count to vary independently; reproducing the paper's fixed density requires setting these consistently. With a single isolated agent, the heading is retained. The model's phase transition results remain to be validated.

Full mode supports alternative neighbourhood selection. For Vicsek and Ginelli, Voronoi and nearest-neighbour selection discard the model's metric interaction radius, while an explicitly enabled visual range cap still limits perception. Visual selection applies a minimum visible angular width and accounts for body and wall occlusion; CHIMES uses planar triangular body geometry for this calculation. Zonal models retain their zone radii.

## Hemelrijk & Hildenbrandt 2008

This planar adaptation implements equations 1–7 of the [reference paper](https://doi.org/10.1111/j.1439-0310.2007.01459.x). The model combines normalised separation, alignment and cohesion forces, cruise-speed recovery, a random force and an acceleration cap. Separation has inverse-distance weighting; alignment and cohesion use the published directional averages. The perception radius responds to neighbour density. Planar geometry omits pitch and roll. The time step is 0.05 s, and 20 arena units represent one body length. The two perception adaptation coefficients are configurable CHIMES choices, because their numerical values are not provided in Table 1. Reference figure reproduction remains to be validated.

## Klamser 2021

The model in `models/klamser2021.py` implements equations 8–11 of
[Klamser et al. (2021)](https://doi.org/10.3389/fphy.2021.715996).
Alignment uses relative velocities, and the distance force changes sign at
the preferred spacing with a hyperbolic tangent response. The longitudinal
force changes speed and the transverse force changes heading, with turning
friction and independent Gaussian diffusion terms.

The preset uses the paper's Table 2 parameters: preferred speed 1,
speed recovery 0.2, turning friction 1, angular diffusion 1, speed diffusion
0.4, alignment and distance strengths 2, distance steepness 2 and preferred
spacing 1. Core mode uses periodic boundaries in CHIMES and no metric social cutoff. The reference paper uses open space.
CHIMES uses Euler–Maruyama with a step of 0.05 reference time units,
20 arena pixels per reference length unit, and clips negative speeds to zero.
Degenerate triangulations use all other agents as neighbours.
Arena sizing and initial placement remain configurable; the selected model
starts with 400 agents when loaded as a complete preset. Zonal models use fixed individual speeds.

## Couzin model differences

Couzin 2002 gives repulsion priority. In the absence of repulsion, alignment
and attraction contribute together whenever both zones contain neighbours.
The two-dimensional implementation uses a sum because the factor of one half
in the published combined direction does not alter its angle. The outer
attraction boundary in CHIMES is exclusive, whereas the paper includes it.

Full mode for Couzin 2002 changes the attraction inner radius while keeping
the other 2002 rules. Couzin 2005 shares a single alignment/attraction zone and
includes the focal agent’s heading in the alignment sum. Its published informed
rule (Eq. 3) combines a unit social direction with a unit preferred direction
weighted by omega, then normalises the result. Informed and uninformed agents
coexist within the same model. In Core mode the social range is omnidirectional.

The corresponding files are `models/couzin2002.py` and `models/couzin2005.py`. Vicsek and Boids are implemented in
`models/vicsek1995.py` and `models/reynolds1987.py`, respectively. All models use
the common movement-update engine.

### Informed leadership in Couzin 2005

Every agent has an actual movement heading and an optional preferred direction.
The latter is an absolute arena direction: 0° points right, 90° down, 180° left
and −90° up. Information weight (ω) is zero for uninformed agents, one gives
both unit direction vectors equal weight, and values above one give the
preferred direction more influence. The combined direction is normalised
before heading noise and turn clipping. A cancelled vector retains the
current heading. In the absence of neighbours, the current heading provides
the social-direction term. Preferred directions may be sampled once from a
normal distribution to represent uncertain knowledge, as described in the
paper’s Methods. The same population can include multiple directional
preferences. The current model uses fixed information weights over a run.

In the interactive interface select Couzin 2005, then set **Information weight
(ω)** and **Preferred direction (°)** in each agent type window. Both are
available in the custom controller and individual variation editor. The batch
setup uses radians for direction and supports parameter grids. In Python,
`preferred_direction` is in radians, or use `preferred_direction_deg` in
agent definitions. Both variables are exported in individual assignments.

The bundled **Couzin 2005 informed leadership** example starts 90 uninformed
agents and 10 informed agents with weight 0.5 and a rightward preference.
It is an exploratory planar configuration, not a reconstruction of Figure 1.

The preferred direction represents knowledge about which way to travel.
A finite spatial destination or depletable resource would instead provide a
position-dependent direction, outside the fixed-direction reference rule.

## Parameter options

Both GUIs offer **Core model parameters** and **All parameter options**.
Core is the default for new named models and corresponds to `restricted=True`
in settings. The engine suppresses compatible CHIMES extensions in Core mode,
even if their values are present in the settings file. All parameter options
makes those extensions available for the selected model.

| Model | Core mode | What All parameter options adds |
| --- | --- | --- |
| Couzin 2002, Couzin 2005  | Omnidirectional repulsion and the model’s own interaction radii. Couzin 2002 uses separate zones, Couzin 2005 shares alignment and attraction, . | A separate repulsion field of view, visual range cap, heading-noise memory, neighbour selection and adjustable attraction inner radius for Couzin 2002. |
| Vicsek | One speed for all agents, uniform angular noise, full field of view, one interaction radius and a periodic arena without walls. | Per-type speed, restricted fields of view, a visual range cap, walls and bounded arenas. Heading updates still use the Vicsek rule and uniform noise. |
| Boids | Three steering rules with one visual radius, full field of view, and a periodic arena without walls. Minimum and maximum speed remain configurable. | A field-of-view limit, a visual range cap, walls and bounded arenas. The three-rule steering still applies. |

All parameter options also makes directed pursuit, fleeing and optional capture
available. These settings can change who interacts with whom, so report the
options used when comparing a run with a reference scenario. Core describes
the CHIMES implementation. For example, zonal models can still use walls, and
individual variation and interactive cursor interventions are available in Core.

Selecting Core for Boids or Vicsek switches a wall-free arena to periodic
boundaries. When walls are present the GUI keeps them by using All parameter
options. Scripted Core settings reject walls and bounded arenas for these two
models. A new `settings(source="defaults", model="vicsek")` scenario defaults
to periodic.

Use `restricted=False` in an agent configuration to enable extensions. Packaged model presets provide the core settings for each model.

## Scripted settings

```python
import chimesim

scenario = chimesim.settings(source="defaults", model="couzin2002",
    environment={"bounded": False},
    agents={"A1": {"n": 100, "r_r": 10, "r_o": 60, "r_a": 120,
                    "attraction_start": 25, "restricted": False}})
chimesim.interactive(settings=scenario)
```

Individual variation continues to work for the exposed parameters. An overlapping
model still requires `r_r <= r_o <= r_a`; `attraction_start` lies between `r_r` and
`r_a`. The shared-zone model uses `r_r` and `r_a`. Vicsek and Boids use a single visual radius `r_a`. Its speed multiplier sets a ceiling, not a compulsory speed. Its parameter names
are `separation_weight`, `alignment_weight`, `cohesion_weight`.

## Implementation references and limits

- [Couzin et al. (2002), Collective memory and spatial sorting](https://doi.org/10.1006/jtbi.2002.3065).
  The original model was three dimensional. CHIMES retains its planar direction
  sums, Gaussian heading perturbation, repulsion priority and turn clipping.
- [Couzin et al. (2005), Effective leadership and decision-making](https://doi.org/10.1038/nature03236).
  Implements the social and informed-direction equations (1–3) with fixed or individually distributed information weights. The optional time-dependent reinforcement of information weighting used in some of the paper’s experiments is a further extension.
- [Vicsek et al. (1995), Novel type of phase transition](https://doi.org/10.1103/PhysRevLett.75.1226).
  The periodic geometry, inclusion of self, uniform angular noise, fixed speed and
  snapshot/position update convention are explicit. Interaction radius and noise
  may be varied among types as an extension to homogeneous reference scenarios.
- [Kolpas et al. (2013), Spatial position and influence on swarms](https://doi.org/10.1371/journal.pone.0058525).
  Provides a closely related comparison of metric and Delaunay neighbours.
  Their Delaunay model has unbounded attraction and different alignment weighting.
  CHIMES instead combines Delaunay neighbourhood selection with Couzin 2002's finite zones.
- [Ginelli and Chaté (2010), Relevance of metric-free interactions](https://doi.org/10.1103/PhysRevLett.105.168103).
  A reference for metric-free Voronoi alignment, distinct from the finite-range CHIMES hybrid.
- [Reynolds (1987), Flocks, herds, and schools](https://www.red3d.com/cwr/papers/1987/SIGGRAPH87.pdf)
  provides the flocking background, rather than a claim to reproduce 3D flight.
- [GeoPatternLab's published flocking implementation](https://geopatternlab.com/assets/Flocking-BjiUDGEy.js)
  supplies a checked example of the simple distance-based three-rule equations
  below. This is an implementation reference, not a separate selectable model
  or a claim to reproduce Reynolds' complete 3D flight mechanics.

## Boids: one simple schooling model

The controls are **Boids visual range**, **Minimum speed**, **Maximum speed**,
**Separation**, **Alignment** and **Cohesion**. There are no named online-simulator variants.
For perceived neighbours at strictly positive distance below `r_a`, acceleration
is the sum of three documented terms:

- `0.008 * cohesion_weight * mean(neighbour displacement)`;
- `0.05 * alignment_weight * (mean(neighbour velocity) - own velocity)`;
- `12 * separation_weight * sum(away displacement / squared distance)`.

Separation retains its distance-dependent magnitude, so repulsion grows as
neighbours get closer instead of becoming a constant-strength steering request.
The terms are combined synchronously and added to existing velocity. Speed
is clipped to the configured minimum and maximum; minimum speed defaults to
zero, as stated in Reynolds' 1987 paper, page 3, Geometric Flight. The minimum
is independent of the maximum, not a fixed 45% ratio. With a positive minimum,
a stationary agent starts along its retained heading. Coincident neighbours
are excluded because their separation direction is undefined.

The gains are documented numerical choices from the checked example, not
newly fitted rules. This remains a simplified planar three-rule model: the
1987 paper also describes damping, banking and prioritised allocation of a
maximum acceleration. Those full geometric-flight mechanics are not reproduced
here. Removing a force-limit slider is a simplification, not evidence that
acceleration limits are absent from the original paper. `r_r` and `r_o` do not affect this Boids implementation.

`movement.min_speed` and `movement.desired_speed` set the global speed interval
in model pixels per step. Both bounds use the same per-type/individual
`speed_scale` multiplier. Invalid bounds (negative/nonfinite minimum or minimum
above maximum) are rejected by the interface and scripted configuration.

Restricted mode uses full angular perception, its own radius and a periodic,
wall-free arena. Boundary, wall, capture and redundant visual-range controls
are hidden. Extension mode exposes the CHIMES field-of-view, detection cutoff,
wall and relationship features explicitly. Body size remains a separate
visual/perception setting above Colour by, not a personal-space force.

Select **Boids schooling** from the Complete scenario library for a starting example:
160 agents, radius 55, minimum speed 2.025, maximum speed 4.5, separation 0.35, alignment 1 and
cohesion 2, in a 1000 × 1000 periodic arena. Its positive minimum is explicit in the preset and is
not the model default or tied automatically to maximum speed. It is a starting
configuration, not a promise of one particular flock shape. Density, initial headings and
interaction weights determine which schools form.

Initialisation retains CHIMES spawning and random-number generation. Cursor interaction defaults to Off. Selecting Repel or Attract opts into an
explicit external intervention, separate from the internal Boids equations. The comparison website's screenshot has Attract selected, which affects
motion while its pointer is over the canvas. Matching those six parameters
therefore does not imply matching that entire animation or its `FLOCK` seed.

Numerical fixtures execute the reference's original step closure from identical
initial states. Its source URL and SHA-256 are recorded in
`tests/fixtures/boids_reference.json`. The companion generator recreates the
fixtures from a local copy of the source module. Tests cover multi-step flocking,
periodic seams and exact overlaps, with the reference speed floor requested
explicitly for comparison. Separate tests verify the zero default and
independent configurable bounds. Independent schooling checks
verify that the model maintains travel and spacing instead of collapsing.

Per-type speed is displayed as **Maximum speed** in model pixels per step,
with the internal multiplier converted for display and editing. When agents
vary, sliders show means, explained once in the variation editor. With multiple
types, the perception control in each type window is a modifier relative to the
general radius; with one type it appears only in Controls → General movement.

See [model framework](model_framework.md) for the modular comparison design.
