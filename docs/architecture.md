# Code organisation

CHIMES has four public entry points in `chimesim/__init__.py`. `settings()` builds validated scenarios. `simulate()` runs independent numerical experiments or launches the batch setup window. `interactive()` runs the live simulator. `benchmark()` measures headless and interactive performance. The other modules implement these operations.

## Source map

| Location | Responsibility |
|---|---|
| `configuration.py` | Default values, JSON schemas, scientific validation, presets, condition grids and session settings |
| `presets/` | JSON settings for each model and example patterns |
| `core/agents.py` | Individual state, type-level traits, colours and body geometry |
| `core/heterogeneity.py` | Trait distributions, constraints, sampling and explicit trait changes |
| `core/environment.py` | Arena dimensions, spawning, boundaries, walls, line-of-sight and movement constraints |
| `core/walls.py` | Rasterisation and filled wall regions in arena coordinates |
| `core/environment_features.py` | Zone geometry and gradients, signed target steering and resource quantities |
| `core/perception.py` | Metric distances and visibility for movement, plus body-occlusion perception |
| `core/simulation.py` | Population creation and synchronous movement updates |
| `models/` | Model identifiers, parameter availability and the scientific movement rules |
| `simulate.py` | Repeated and conditioned simulations, burn-in and sampling |
| `analysis/` | Individual kinematics, collective and spatial metrics, and optional post-processing |
| `output/` | Shared trajectory schema, batch dataset writing and plotting |
| `interface/` | Interactive and batch setup windows, agent controls, plots, drawing and recording |
| `benchmark.py` | Performance measurement and timing reports |

## How an agent moves

Start with `core/agents.py` and `core/simulation.py`. An `Agent` stores its identity, position, velocity, heading and individual trait values. Its `AgentType` provides the shared parameters. Individual heterogeneity refers to sampled trait values within one type, including speed, noise and interaction radii. Initial positions are sampled by the environment, or supplied explicitly when adding agents.

`Model.step()` in `core/simulation.py` advances the population together. It evaluates capture at the starting state, constructs a shared snapshot of surviving agents, and then updates each type from that snapshot. For each type, `_step_group()` follows this order:

1. Resolve shared and individual movement parameters and environmental multipliers.
2. Calculate relative positions, distances and visibility, including periodic wrapping and wall occlusion, in `core/perception.py`.
3. Evaluate the selected social rule in `models/`.
4. Apply directed pursuit, fleeing and cursor interactions, then calculate heading with the model's noise and turning rules.
5. Calculate speed according to the selected movement model.
6. Apply environmental steering and speed limits.
7. Move the agents, using the environment to enforce arena boundaries and wall collisions.

Once each type has been evaluated, the engine commits their new states together. This keeps update order from creating artificial leadership between types.

## Movement models

Read `models/couzin2002.py` for the disjoint-zone rule. Full mode exposes an independent attraction inner radius, and `models/couzin2005.py` uses identical alignment and attraction ranges and includes the focal heading and applies the informed preferred-direction rule. `models/reynolds1987.py`, `models/vicsek1995.py` and `models/hemelrijkhildenbrandt2008.py` contain the corresponding social rules. `core/predation.py` provides pursuit, fleeing and capture, with shared directional calculations for external targets. `models/klamser2021.py` implements the published variable-speed model. The model descriptions and parameter assumptions are in [models.md](models.md).

Interaction zones belong to movement models and use the agents' sampled radii; diagram rendering belongs to `interface/zones.py`. Solid structures, accessible zones and resources belong to the environment. The feature fields are cached and sampled at starting positions; resource consumption occurs after synchronous movement. The body-occlusion perception calculation is currently used for the directed visual-neighbour overlay and advanced analyses. The movement engine uses centre-based visual range, field of view and wall visibility.

## Measurements and output

`analysis/metrics.py` calculates individual speed, heading, displacement, acceleration and turning from native-step state, as well as polarisation, nearest-neighbour distance, group connectivity, positional scores and milling. `analysis/processing.py` joins saved trajectories and traits and calculates per-frame and time-averaged group and individual summaries. `output/trajectories.py` attaches identities and timestamps to the shared kinematics, `output/batch.py` streams CSV datasets, and `output/plotting.py` supplies optional plots for the tutorial and user scripts.

## Interface

`interface/interactive.py` coordinates live windows, simulation timing and shared controls. Agent panel construction, variation editing, numeric widgets, recording, wall editing, rendering, range overlays, position history, live plots and visual networks have their own modules. `interface/batch_setup.py` provides the separate batch configuration and progress window. Neither Tkinter nor Matplotlib is required to run an ordinary headless simulation.

The settings panel is built in `interface/settings_panel.py`, with callbacks to the interactive session for pausing, applying and restarting a run. Configuration categories, presets, validation and library persistence live in `configuration.py`. The simulation engine applies a common velocity movement and boundary update for Ballerini, Klamser and Hemelrijk, with their scientific response calculations in `models/`.
