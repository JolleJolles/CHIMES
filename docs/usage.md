# CHIMES user guide

[Back to the overview](../README.md) · [Changelog](../CHANGELOG.md) · [Code organisation](architecture.md)

See the [movement-model guide](models.md) for the named 2D models, parameter options. Select **All parameter options** to enable compatible extensions such as heading-noise memory and directed relationships.

## Interactive exploration

```python
from chimesim import interactive

interactive(width=1200, height=800, window_width=900, window_height=600)
```

The GUI restores its last scientific scenario from `~/.chimesim/scenario.json` and its window/display preferences from `~/.chimesim/display.json`. Controls start at the top left, with the simulation to their right. Agent-type windows cascade on the right; Live group metrics opens near the top of the simulation. Each launch starts from the upper-left layout and restores window sizes and visibility, with height limited to fit the layout. Closing Simulation exits the session. Closing Controls or another panel hides it. Use **Windows → Controls** to show or hide Controls, and the other Windows menu items to reopen their panels. Choose **1**, **2** or **3** beside **Nr of agent types**. Select **Enable individual variation controls** in Agents to reveal each type’s variation section. Reducing the count removes the last type first. Increasing it copies the first active type’s current settings and configured population count, including when a previously removed type is added again. Each type keeps its own display colour.

Controls is organised into **Settings**, **Simulation**, **Arena**, **Environment**, **Agents**, **Initial conditions**, **Model**, **General movement**, **Display**, **Colours** and **Recording**. Click a section heading or its arrow to collapse or expand it. CHIMES remembers which sections are open. Arena sets the dimensions and boundary conditions. Enter an optional spatial unit beside Width and Height to label the scale bar and saved scenario. This labels the existing coordinates without rescaling them. Environment contains mask loading, wall drawing and wall response settings. Agents manages populations, while Model selects the interaction rules shared by all GUI agent types. General movement contains the shared movement parameters immediately below Model. Each agent window contains its own behavioural parameters. Use the **Plots** checkboxes at the top of Live group metrics to show or hide each plot independently. These preferences are saved. **Live group metrics** shows step count and FPS, current group scores and rolling plots for polarisation, cohesion, mean speed and milling. Polarisation and cohesion use only each type’s members in the largest spatial group across all types. Smaller groups and isolates are excluded; types with fewer than two members in that group have undefined scores, shown as gaps. Equal-size ties use the first component label. Cohesion uses within-type nearest-neighbour distance (lower means more cohesive); distances respect periodic boundaries. Speed is the mean magnitude of agent velocity per step. Each type retains its colour across the plots. A fifth plot shows spatial groups across all types (see below). Milling is sampled alongside spatial grouping at most 2.5 times per second: each type’s rotational order is measured around each physical group’s centroid, then magnitudes are averaged with member-count weights. Opposite rotations in separate groups therefore do not cancel. Isolates and ambiguous periodic centroids are excluded, with gaps when no valid grouped agents remain. M near 1 indicates consistent rotation within groups; M near 0 indicates little net rotation. The same values appear as M beside each type’s scores. Plot history contains the latest 180 display samples, sampled at most about seven times per second while steps advance; Reset clears it. Colour legends remain available for heterogeneous types. Scrollbars appear only when content needs them. Wall controls are disabled in periodic arenas without mask walls; wall-following is enabled for both outer walls and mask/drawn walls.

In Model, choose **Core model parameters** for the selected model’s core assumptions or **All parameter options** for compatible CHIMES extensions. Enable **Show model details** to read the assumptions of the selected mode. See the [movement-model guide](models.md) for details.

The geometric-neighbour overlay shows Delaunay geometry, not the complete directed interaction network after zone, visibility and relationship filters.

Use a shared scenario to start a custom population:

```python
import chimesim

scenario = chimesim.settings(source="defaults", agents={
    "A1": {"restricted": False, "n": 80, "speed_scale": 0.8, "color": "#56b1fc"},
    "A2": {"restricted": False, "n": 40, "speed_scale": 1.3, "color": "#f4a030"},
})
chimesim.interactive(settings=scenario, seed=42)
```

Types without pursuit, fleeing or capture relationships school together. Changing the steps-per-frame control advances more model steps between drawings. `interactive(log=True)` returns metrics for each model step after the window closes; resetting clears that session log. Moving or resizing windows temporarily suspends simulation updates; a running simulation resumes when window movement settles, while a paused simulation stays paused. By default, resizing the simulation window proportionally changes arena dimensions and agent positions after dragging settles, rebuilds wall geometry, and updates the Width/Height fields. Select **Lock arena size when resizing** to keep the simulated space fixed and only scale the view. Use the lock when comparing experiments. The arena boundary is redrawn when the view changes, including while paused.

Select **Default scenario** in the Complete scenario library to start a fresh, paused simulation with CHIMES’s built-in scenario, including its default model, while keeping display preferences. Use **Reset selected model…** in Model to start a new run with CHIMES’s core defaults for the model you selected. With the Simulation window focused, press **Space** to play or pause and **Right Arrow** to advance one model timestep while paused, regardless of Steps per frame. The same actions are available from the **Simulation** menu.

### Configuration files

The Settings library is created on first interactive launch at `~/CHIMESim/`.
Use **Change location…** to select another library, and **Open folder** to view
the library root in your file manager. CHIMES copies bundled starting
configurations into a new library without overwriting existing files.

| Category | Saved content |
|---|---|
| Complete scenario | Model, agent types, shared movement, arena, environment and initial conditions |
| Movement configuration | Model, agent types, behavioural rules and individual variation, including shared movement settings |
| Environment configuration | Arena dimensions, boundaries, structures, zones, resources and initial spatial arrangement |
| Interface configuration | Window layout, display preferences and custom controller |

Select the Settings type and then a named configuration to load it immediately. **Save as…**
opens the category folder and saves the current configuration under your chosen
name. Files saved in that folder immediately appear in the selection list.
**Open other file…** loads a JSON file from another location. Loading movement or
environment configurations combines them with your current scientific settings.
The combined settings must be valid; for example, core Boids requires a
periodic arena without structures. Scientific loads start a fresh paused run.
Interface configurations can be loaded during a running simulation.

The folders are `Scenarios`, `Movement`, `Environments` and `Interfaces`.
The separate dataset setup window retains its experiment configuration options.
In Python, `configuration_part(data, "movement")` and
`merge_configuration(current, source, "movement")` extract and combine the
movement settings. Use `"environment"` for environmental settings.

### Custom teaching controller and interface configurations

Open **Windows → Custom controller** to show the optional controller. Select **Configure…** to search for controls, add them, remove them or change their order. The list includes model and movement settings, per-type population and trait sliders, relationships (Pursues, Flees and Captures when all parameter options are enabled), and selected display controls. All controls share the existing simulation bindings. A selected control temporarily becomes unavailable when its model or agent type is absent.

Select a control in the right-hand list and edit **Display label** to give it your own wording. Click **Apply**, press Enter or click **Done** to save the label. **Reset label** restores the original wording. Custom labels are saved with interface preferences and shared through interface configuration files.

Each auxiliary window has a visibility checkmark in the Windows menu. **Show simulation only** hides the auxiliary windows. Open the custom controller again to create a compact teaching layout. Arrange the windows as needed and choose **Save interface…** to store presentation preferences and selected controls separately from the scientific scenario. **Open interface…** applies them to the live session. You can also launch directly with an interface file:

```python
chimesim.interactive(settings="schooling.json", interface="teaching.json")
```

For a schooling exercise, select A1 number of agents and repulsion, alignment and attraction radii in a zonal model. For predator–prey examples, create two agent types, enable all parameter options, and choose the population, speed and directed relationship controls for those types.

### Built-in model configurations

The packaged JSON library under `chimesim/presets/` contains a default configuration for each implemented model. Selecting a model in the interactive interface loads its core movement and agent parameters and starts a fresh run, retaining the current population counts and arena. Restricted Boids and Vicsek require periodic wall-free arenas; when walls are present the interface retains them in extension mode. **Reset selected model…** reapplies the same defaults.

Under Settings, choose **Complete scenario**, select an example to load its complete configuration. Boids schooling, Couzin 2005 informed leadership and an exploratory Couzin 2002-inspired milling scenario are included. These are documented CHIMES starting configurations; the milling example does not guarantee a mill or reproduce the Couzin 2005 leadership model. Additional JSON presets can be added to the library. In Python, use `from chimesim.configuration import load_preset` and pass `load_preset("boids_schooling")` to `interactive()` or `simulate()`.

### Initial conditions

Choose **Dispersed** or **Central cluster** under Initial conditions. For a cluster, specify its radius in arena units. The settings apply when resetting the run and are stored in the scientific scenario. Click **Apply initial positions & reset** to initialise a new population.

Select an agent type under **Place agents by click**, then click free space in the simulation. Each click adds one agent at that position with a random heading and traits sampled from its type. This works while paused or running. Wall drawing takes precedence and cursor attraction/repulsion is suspended while placing agents. Select Off to finish. Population counts update and placement events are logged when recording. Manual positions are part of the current run, and scenario files retain the population and spawn rule rather than the exact placed positions.

### Cursor interaction

Choose **Off**, **Repel** or **Attract** from the **Cursor (external)** dropdown in Controls → Environment. Repel shows a red target and agents flee it; Attract shows a green
one and agents seek it. The cursor is an explicit external intervention,
available even with model restrictions enabled; it is not an extra internal
flocking rule. With Off selected, movement follows the unmodified model.

Repulsion uses each type's threat-detection distance; attraction uses its outer
interaction/perception radius. Both respect applicable FOV, detection cutoffs,
periodic distances and wall visibility. Fleeing takes priority over attraction.
Boids uses the target direction at its configured maximum speed while responding;
the zonal models retain their turn limits. Cursor points never count as agents,
participate in grouping or capture anyone.

Leaving the arena, drawing walls, panning, or selecting Off suspends the effect.
Moving the cursor while paused changes only the marker. Cursor mode is saved
with display preferences and included in recording parameter changes. Dataset runs have no live cursor.

Exporting writes `<name>-mouse.csv` beside trajectories, matched by `sample`
and `step`, with `id=mouse`, `group=mouse_predator` for repulsion or inactive
samples and `group=mouse_attractor` for attraction. Other columns are `active`,
`x`, `y`, `heading_deg`, `dx`, `dy`, `width`, and `height`. Heading and velocity
come from recorded model-step displacement. Inactive samples have blank
position/motion fields; re-entry, recording restarts and mode changes do not
infer movement across gaps. Mouse rows remain separate from agent trajectories
and group metrics.

Interactive agent exports also use the trajectory columns described below, with the original interactive `sample`, `step`, `group`, `heading_deg`, `dx`, `dy`, `width` and `height` used for event matching. Initial or manually placed snapshots without a preceding movement step have blank derivative fields. Interactive parameter and trait changes remain in the companion event files.

### Showing individual variation

Select **Enable individual variation controls** in Controls → Agents, then expand **Individual variation** in an agent-type window to edit that type’s distributions. Choose trait colouring separately in Controls → Colours. Each type saves its own visibility preference. Hiding the editor preserves its distributions and assigned traits.

### Speed controls and spatial groups

**Speed multiplier** sets each agent's speed as global speed × multiplier. Zonal models use a fixed individual speed, with optional environmental multipliers. Individual distributions can give agents different fixed speeds. Select Klamser 2021 to explore temporal speed variation through social forces, speed recovery and diffusion. See the [movement-model guide](models.md).


In **Within-group position history → Spatial grouping (fission–fusion)**, **Link distance multiplier** sets how close two agents must be to link them. The cutoff is the multiplier (default **2.5**) times the median positive nearest-neighbour distance in that snapshot. Higher values allow links over larger gaps. Linked chains of two or more agents form a group, and singletons are isolated. The window shows the current cutoff and group count, and the same grouping feeds the **Spatial groups** plot in Live group metrics. All types contribute, periodic distances wrap across edges, and walls block direct links. This is an analysis setting. Changing it starts fresh plot histories so their samples use the same grouping rule. The multiplier is saved as `group_distance_multiplier`.

### Within-group position history and spatial leadership

In **Display**, enable **Show within-group position history**. The **Within-group position history** window has one horizontal colour strip per agent over time. Choose **Spatial leadership** (rear → front) or **Centre distance** (centroid → outermost member), and order rows by an assigned trait such as Speed multiplier or attraction range. Low trait values are at the top. Rows keep their agent IDs and ordering values; **Reorder rows** uses the latest trait values without recolouring or resampling agents. The Agents filter changes which types are displayed, not which members define a spatial group.

The view retains the latest 180 display samples, collected at most 2.5 times per second while this view, positional colouring or Live group metrics is active. Position/group calculations run on one detached background snapshot at a time; newer frames never queue behind pending calculations, and the UI reuses completed results. Columns represent successive samples; displayed steps and CSV step values retain their simulation-step timing. Reset and changing the grouping threshold clear history. **Export history** saves the retained samples, raw and relative position scores, sample-local spatial component labels and actual individual traits. It is separate from full trajectory recording.

**Spatial leadership** is signed displacement from the physical group's centroid along its mean unit heading: positive means in front. Its display score divides by the largest absolute projection in that group, giving −1 to +1. **Centre distance** is ordinary radial distance from that centroid, displayed relative to the most distant member (0–1). A member need not sit at the centroid, so the smallest radial score need not be zero. These quantify spatial position, not causal influence.

Position scores use only the largest group, found with the same all-type spatial connectivity and multiplier as the group-count plot. Smaller groups and isolates have unavailable instantaneous scores. Periodic groups are unwrapped across edges/corners before the centroid is calculated. Isolates have no within-group score. Front/back is unavailable for stationary or weakly aligned groups (polarisation below 0.2); radial distance remains available. Groups spanning half or more of a periodic dimension, or with an ambiguous circular centre, also receive unavailable positions. Grey marks these cases instead of inventing a leader or centroid.

The **Colour agents by** menu in Controls → Colours offers **Type colours**, **Trait colours**, **Spatial leadership** and **Centre distance**. These overlays preserve individual trait values. Trait selectors and palettes appear in Controls → Colours according to the selected colour mode. Calculations live in `analysis/metrics.py`; the optional history renderer is in `interface/positions.py`. `metrics.within_group_positions(agents, environment, multiplier=2.5)` exposes the same per-agent values for analysis, and `metrics.compute()` now includes mean speed for each type. Nearest-neighbour metrics use periodic-aware spatial trees rather than allocating a dense distance matrix.

### Arena dimensions versus window dimensions

| Parameter | Meaning |
|---|---|
| `width`, `height` | Actual simulation arena dimensions in model pixels; defaults are 1920 × 1080 without saved settings |
| `window_width`, `window_height` | Initial visualisation window dimensions in screen pixels; defaults fit the arena view to the screen |

All four values can be supplied to `interactive()` or in its settings dictionary/JSON. Explicit arguments override saved values. The arena follows simulation-window resizing unless **Lock arena size when resizing** is selected. Other windows never change the arena. To set exact dimensions, edit **Width** and **Height** in the Controls window and click **Apply size & reset**. This rebuilds walls at the new arena size, resets the population, metrics log and recorded trajectories, and leaves the simulation paused.

Saved GUI settings retain both arena and display sizes. `simulate()` uses the arena width/height and ignores the display dimensions, so a configuration keeps the same physical space in GUI and headless runs.

### Storing simulations

**Start recording** collects agent positions and headings from that moment, including every model step between drawings. **Stop recording** ends collection; starting again appends to the same recording. Recording is off when the GUI opens. **Export recording…** saves everything collected so far to CSV without clearing it or starting recording. Reset and Exit discard the temporary recording, so export first. Data are buffered to a temporary file rather than accumulated in memory.

Export also writes `<trajectory-name>-traits.csv`, containing each agent’s actual trait assignments at recording start and subsequent changes/new agents. Rows identify agent ID, group, parameter, value, step, next effective step and sample; angles use radians. This complements distribution settings with the values actually used.

Export also writes `<trajectory-name>-parameters.csv`, with the initial configuration and subsequent parameter changes while recording. Each row includes the completed `step`, the next `applies_from_step`, recording `sample`, event, parameter path and old/new JSON values. Recording start/stop events identify gaps; resuming records the current configuration differences. Settings changed while recording is off are captured on resuming, not at their original change time. This is an audit of effective parameter changes, not an exact replay file.

Interactive CSV exports include the shared trajectory columns described below and the additional fields `sample`, `step`, `group`, `heading_deg`, `dx`, `dy`, `width` and `height`. Headings use degrees; positions and velocities use model pixels and pixels per step. `sample` distinguishes additional snapshots at the same step. **Open other file…** opens a JSON file picker and starts a fresh paused session with that configuration. Invalid files leave the current session intact; cancel the picker to continue. If recorded data exist, loading asks before clearing them so you can cancel and export first. Relative mask paths resolve beside the selected JSON file. **Save as…** writes a JSON configuration for `interactive()` or `simulate()`; it recreates parameters, not the exact agent state. Window sizes, positions and visibility save automatically after moves settle and on exit, independently of this button.

The **Display** section toggles neighbours, Live group metrics, Within-group position history and trajectory trails. **Trail length** controls the visible history; trails are independent of data recording.

## Scenarios and dataset generation

The supported top-level interface includes `settings()`, `interactive()`, `simulate()` and `benchmark()`. A scenario is an ordinary JSON-compatible dictionary containing `model`, `environment`, `movement` and `agents`. No construction of `Model`, `Agent` or `Environment` objects is required.

```python
import chimesim

scenario = chimesim.settings(
    source="defaults", model="couzin2002",
    environment={"width": 1200, "height": 800, "bounded": True},
    movement={"desired_speed": 3, "fov_deg": 270, "visual_range": 200},
    agents={"A1": {"restricted": False, "n": 100, "repulsion": 10, "orientation": 30,
                   "attraction": 75, "speed_scale": 1}},
)
chimesim.interactive(settings=scenario)
results = chimesim.simulate(settings=scenario, n_steps=1000, burn_in=200,
                            n_reps=5, seed=42, save_trajectories=True)
```

`settings(source="defaults")` starts from package defaults. `settings()` restores the last interactive scenario, falling back to defaults. Pass a dictionary or JSON path as `source` to edit that configuration; supplied environment/movement fields override the source, and supplied agents replace the population. Returned dictionaries are independent copies, so modifying one does not modify the source. `model` accepts `"couzin2002"`, `"couzin2005"`, `"vicsek"`, `"boids"` `"klamser2021"` and `"hemelrijkhildenbrandt2008"`. Set `restricted=False` in each agent type to enable CHIMES extensions. For model-specific starting parameters use `settings(source=model_defaults(model))` after importing `model_defaults` from `chimesim.configuration`. Population counts accept `n` or `n_default`; zone radii accept the descriptive names above or `r_r`, `r_o`, `r_a`. Angles use radians in agent definitions, with `noise_deg` and `max_turn_deg` aliases available.

With no explicit scenario, `simulate()` and `simulate(gui=True)` reuse the last interactive scenario. Explicit settings are combined only with package defaults, never with an unrelated previous session. For existing scripts, explicit scenario keyword overrides such as `width=800` also start from package defaults. Explicit run controls override any controls saved in an experiment file. Last-session window geometry and diagnostic display settings are not simulation inputs.

`burn_in=200` is the default; set `burn_in=0` to record immediately. `n_steps` counts model updates **after** burn-in, per repeat. `n_reps` sets repeats per condition. If no seed is supplied, one is generated and returned; repeat `rep` uses `seed + rep`. Runs use their own random generator.

Results contain:

- `summary`: one dictionary per recorded step and repeat, containing group metrics.
- `trajectories`: when requested, tracking-style dynamic states; one row per surviving agent per recorded frame.
- `individuals`: one row per initialised agent, with its type and effective assigned traits; includes agents lost during burn-in.
- `repeats`: one row per attempted repeat, with seed, recorded-step count, cancellation flag and time-averaged metrics. A repeat cancelled before recording has missing means. Online means exclude burn-in and do not require trajectories in memory.
- `settings`: the fully resolved scientific scenario.
- `run`: run controls including the actual seed.
- `conditions`: for a parameter grid, each condition's values, resolved scenario and starting seed; conditions and repeats are numbered from zero in data.

```python
import json
from pathlib import Path

configuration = {"scenario": results["settings"], "run": results["run"]}
Path("experiment.json").write_text(json.dumps(configuration, indent=2))
repeated = chimesim.simulate(settings="experiment.json")
```

Save a scenario alone to reuse its scientific settings with different run controls. Save the envelope shown above to reproduce both. Relative mask paths resolve beside the JSON file. Unknown fields raise errors. Reproducibility requires the same package implementation and numerical dependencies.

### Conditions and streaming output

```python
grid = chimesim.simulate(
    settings=scenario,
    conditions={"agents.A1.speed_scale": [0.5, 1, 1.5], "agents.A1.n": [50, 100]},
    n_steps=1000, n_reps=5, burn_in=200, seed=42,
)
```

All combinations are run: here six conditions and five repeats each. Conditions use dotted scenario paths, including `movement.visual_range`, `environment.bounded`, `model`, agent traits and distribution fields. All combinations are validated before any simulation starts. Condition `c`, repeat `r` uses `seed + c*n_reps + r`. Distribution parameters take precedence over type defaults; vary `agents.A1.distributions.speed_scale.low`, for example, to change a configured distribution rather than its fixed default.

For larger datasets, use `output_dir="results"`. This streams CSV files into a new uniquely named run folder rather than retaining all rows in memory, and returns the folder and completion status. The folder contains configuration/status files and datasets described below; grids also include `conditions.json`. The experiment settings file can be passed back to `simulate(settings=...)` to repeat the same grid. Cancelled/failed runs preserve already written rows and record their status. Direct mode also supports progress and cancellation callbacks.

Use `chimesim.simulate(gui=True, settings=scenario)` or the installed `chimesim-simulate` command for the separate setup/progress GUI. Configure steps, repeats, output, population and arena, or load a saved experiment. The **Conditions** tab offers labelled parameter dropdowns (including loaded distribution fields) and comma-separated values or JSON lists; **Check combinations** reports the grid size. Three speeds and three attraction radii create nine conditions, with repeats for every condition. **Simulate** starts a background worker; **Stop simulation** stops between model steps and preserves written data. **Exit** closes the window and offers to stop an active run. After exit, `simulate(gui=True)` returns the most recent run information, or `None` if nothing ran. Closing this window does not open or control the interactive visualiser.

To plot a GUI run after exiting, use `saved = chimesim.simulate(gui=True)`, then `plot(saved, "polarisation", category="rep", time_bin=25)` after importing `plot` from `chimesim.output.plotting`. Existing run folders work directly too: `plot("/path/to/run-folder", "polarisation", category="rep")`; `analysis.load("/path/to/run-folder")` exposes all saved tables without rerunning the simulation.

Rows returned to Python can be converted with `pandas.DataFrame(results["summary"])`. In-memory trajectories can become large; prefer streaming output for long experiments.

### Output folders and data formats

`output_dir` is a **parent directory**, not a CSV filename. Relative paths are relative to Python's current working directory (`Path.cwd()`), which may differ from the notebook's location. Absolute paths make the destination explicit. Every call creates its own `run-<timestamp>` subfolder without overwriting earlier runs; all conditions and repeats of that call share the folder.

```python
from pathlib import Path

run = chimesim.simulate(
    settings=scenario, conditions={"agents.A1.n": [50, 100, 200, 400]},
    burn_in=200, n_steps=1000, n_reps=3, seed=42,
    save_trajectories=True, output_dir=Path.home() / "CHIMESim-results",
)
print(run["output_dir"])  # Absolute path to the new run folder
```

Omitting `output_dir` returns Python datasets without writing files. For large runs and R workflows, prefer streaming to disk. Returned metadata contains the run-folder path and status; it does not retain copies of streamed datasets.

| File | Rows and contents |
|---|---|
| `trajectories.csv` | Optional; dynamic state per individual per recorded frame |
| `individuals.csv` | Initialised individual IDs, types and actual effective traits, sampled or fixed |
| `summary.csv` | Group metrics at each recorded step |
| `repeats.csv` | Arithmetic time means of those metrics for each repeat, with seed and completion information |
| `settings.json` | Resolved scenario, run controls, seed and requested condition grid |
| `conditions.json` | For grids, resolved scenario and starting seed per condition |
| `data_format.json` | Format version, identity keys, units and time conventions |
| `status.json` | Completion/cancellation/failure and completed workload |
| `performance.json` | Optional timings, throughput and computer details |

CSV files appear when their first rows are available. A repeat cancelled during burn-in can still have individual assignments and a repeat row, but no trajectories or per-frame summaries. Static traits are written once, rather than repeated millions of times. Join trajectories to individuals using **`set` and `id`**, or equivalently condition/repeat/id. `set` is `c<condition>_r<repeat>` and is unique within one run folder; prefix it with the folder/run identifier when combining separate runs.

Use **Save every N steps** in the Simulation setup window, or `simulate(record_every=10, ...)`, to save one trajectory and group-summary snapshot every ten model updates. The first snapshot is the first step after burn-in, followed by every Nth step. The default is 1. Repeat means use every valid post-burn-in observation, and changing the recording interval does not change trajectories or random seeds. Polarisation and nearest-neighbour distance are calculated within the largest spatial group across all types, with the first component chosen on ties. Types with fewer than two members in that group have missing values (blank CSV fields). Counts and mean speeds describe the whole type. The scenario saves `group_distance_multiplier` (default 2.5), which is shared by the live GUI and batch summaries and used by post-processing unless overridden.

The exported kinematics use the immediately previous model step, even when intermediate frames are omitted. Displacement follows the shortest periodic displacement, and acceleration and turning use the stored model velocity and heading. These are in model units per step (or per step squared for acceleration). They describe the native update, not an average over the recording interval. For analyses that reconstruct movements from retained positions, account for the longer sampling interval and periodic boundaries.

Trajectory columns are:

| Columns | Meaning |
|---|---|
| `set`, `condition`, `rep`, `id` | Independent recording, zero-based condition/repeat and individual identity |
| `frame`, `t` | Completed model-step count, including burn-in; first exported frame is `burn_in + 1` |
| `x`, `y` | Model coordinates; y increases downwards when rendered |
| `vx`, `vy`, `speed` | Model velocity components and magnitude, in model units per step |
| `displacement_x`, `displacement_y`, `distance` | Position change and its magnitude over one native step |
| `acceleration_x`, `acceleration_y`, `acceleration` | Change in velocity components and magnitude of that change per step |
| `speed_change` | Signed change in speed over one native step |
| `turn_rad`, `turn_rate` | Signed wrapped heading change, radians per native step |
| `head`, `heading_rad` | Same agent heading in radians, modulo 2π; zero points along +x, increasing towards +y |

Here `t` is numeric simulation time in model steps, not measured seconds. No calendar timestamps or physical calibration are invented. In periodic arenas, positions are wrapped. Recorded model velocity includes post-collision reflection and can differ from displacement-derived velocity at a wall. External analyses must account for periodic boundaries when calculating positional differences or distances; a generic tracking analysis may otherwise infer false jumps at arena edges.

The `set`, `t`, `id`, `x`, `y` structure follows the raw-input structure described in [swaRmverse's data-preparation vignette](https://marinapapa.github.io/swaRmverse/articles/step1_data_preparation.html). This is a plain CSV, not an R `trackdf` object; use its documented formatting step and specify the sampling period/context. Keep each simulation repeat separate when converting to tracks. The first seven columns are `set`, `t`, `id`, `x`, `y`, `head` and `speed`, as used by swaRmverse’s metric functions. CHIMES also retains its run identifiers and velocity columns. To use the simulator’s own headings and speeds with [`group_metrics_per_set()`](https://cran.r-project.org/web/packages/swaRmverse/refman/swaRmverse.html), split by `set` and convert `t` to an R datetime. This example uses one second per step as a synthetic analysis clock. Substitute a calibrated timestep if you have one and divide speed by that interval to express it per second.

```r
run_folder <- "/absolute/path/to/CHIMESim-results/run-..."
tracks <- read.csv(file.path(run_folder, "trajectories.csv"))
seconds_per_step <- 1
tracks$t <- as.POSIXct(tracks$t * seconds_per_step, origin = "1970-01-01", tz = "UTC")
tracks$speed <- tracks$speed / seconds_per_step
tracks <- tracks[order(tracks$set, tracks$t, tracks$id), ]
group_metrics <- swaRmverse::group_metrics_per_set(
  split(tracks, tracks$set), mov_av_time_window = 5, geo = FALSE,
  step2time = seconds_per_step * 1  # Replace 1 with record_every for subsampled tracks
)
```

Use bounded runs for this example. For periodic runs, adapt positional analyses to the wrapped arena before interpreting distances or group shape. Direct R import and trait joining need no package-specific loader:

```r
run_folder <- "/absolute/path/to/CHIMESim-results/run-..."
tracks <- read.csv(file.path(run_folder, "trajectories.csv"))
individuals <- read.csv(file.path(run_folder, "individuals.csv"))
repeat_summary <- read.csv(file.path(run_folder, "repeats.csv"))
tracks_with_traits <- merge(tracks, individuals, by = c("set", "id", "condition", "rep"),
                            all.x = TRUE, sort = FALSE)
```

CHIMES provides simulation outputs and a small set of online diagnostic metrics. Subsequent scientific analysis and plots can stay in R, Python or another package. Use `save_trajectories=False` for summaries without raw tracks; `repeats.csv` is still calculated during the run. Keeping trajectories supports later analyses that were not anticipated when the simulation was configured. No full analysis pipeline is required inside the simulator.

### Timing and performance comparisons

All simulations report completed steps, elapsed time, steps per second and agent updates per second, including burn-in. Direct runs return these values in `results["timing"]`; streamed runs store them in `status.json` and the setup GUI shows them on completion. Add `performance=True` to `simulate()` for detailed timings and `results["performance"]`. With `verbose=False` the report is still returned. Streaming output also saves `performance.json`; the setup GUI offers **Save performance report**.

```python
timed = chimesim.simulate(
    settings=scenario, conditions={"agents.A1.n": [50, 100, 200, 400]},
    n_steps=1000, burn_in=200, n_reps=3, seed=42, performance=True,
)
for condition in timed["performance"]["conditions"]:
    print(condition["initial_agents"], condition["steps_per_minute"])
```

Each condition reports elapsed wall time, process CPU time, completed steps, initial population, agent updates and throughput, with repeat-level timings and seeds. One step advances the whole population; agent updates count live agents before each completed step. Burn-in counts towards both workloads. Cancellation includes only work completed, including partial repeats.

Rates include population/environment setup, burn-in, group metrics, data collection/writing and callbacks. They exclude GUI setup, configuration validation and final report/file finalisation. Keep recording/output options the same across comparisons. Small runs are strongly affected by setup costs; longer runs and repeat-level rates help assess variability. CPU time covers this process and its threads; wall time measures how long the user waits.

The report includes computer name, operating system, processor/architecture, logical CPU count, total physical RAM when available, Python and package versions. Unavailable hardware fields are `None`. RAM describes installed memory, not simulation memory usage, and CPU count does not imply that the simulator uses all cores. No extra reporting dependency is required.

### Automated benchmarks

```python
import chimesim

# Quick headless benchmark (30 runs, 10 burn-in and 20 measured steps each).
chimesim.benchmark(output="headless.csv")

# Automatically start, time and close each interactive simulation.
chimesim.benchmark(mode="interactive", models=["boids"],
                   n_agents=[1, 8, 64], seconds=2, output="interactive.csv")

# Estimate throughput for your own configuration.
chimesim.benchmark(settings=scenario, n_steps=1000,
                   save_trajectories=True, record_every=10)
```

The default benchmark uses Couzin 2002, Boids and Klamser 2021, with one repeat per case, 10 burn-in steps, 20 measured headless steps and group sizes 1, 2, 4, 8, 16, 32, 64, 128, 256 and 512. Set `models`, `n_agents`, `repeats` and `seed` to customise it. `arena_scales=[1, 2]` compares the default arena with twice its width and height, keeping interaction distances fixed. Quick headless rates measure the recording phase after setup and burn-in, including group metrics and in-memory data collection. Trajectories are disabled by default. Set `burn_in` to choose the warm-up length and `include_setup=True` to include initialisation and burn-in in the throughput calculation. CSV rows also include total wall duration for each run. Interactive measurements use the standard GUI frame pacing, one step per frame, a fixed requested window size, and optional visual overlays disabled. Actual viewport dimensions are recorded. Leave the GUI windows undisturbed during measurement. Each interactive case runs automatically for the requested duration, excluding initial window setup.

The return value contains a row per measured run. Output creates a CSV and companion JSON containing the resolved scenarios and machine/software information. Each completed run is saved immediately, so partial results survive interruptions. The console reports the workload, progress and an approximate remaining time. Interactive measurements run in fresh Python processes to isolate native GUI state.

Run `chimesim-benchmark` for a quick headless comparison and PDF figure. Add `--interactive` to include the timed GUI comparison, or `--full` for the larger paper workload (540 runs, all powers of two through 512, two arena sizes and three repeats). Full headless runs include setup and 20 burn-in steps in the timing, followed by 100 recorded steps. Interactive FPS measures the rendering interval, with the complete process duration also exported.

## Starter processing and plots

Optional dependencies: `python -m pip install -e '.[analysis]'`. The existing notebook extra also includes them. Core simulation and Tk windows do not import pandas or Matplotlib.

```python
from chimesim import analysis
from chimesim.output.plotting import plot

processed = analysis.process(results)  # Or analysis.process(run["output_dir"])
plot(processed, "polarisation", kind="time", category=["condition", "agent_type"])
plot(processed, "centroid_distance", kind="box", category=["condition", "agent_type"])
plot(processed, "speed", kind="density", category="condition")
plot(processed, "front_rank", kind="scatter", x="speed_scale", table="individuals")
```

`analysis.process` needs saved trajectories and individual assignments. It reconstructs physical groups across all types with the existing wall- and periodic-aware proximity rule. By default it selects the largest group in each frame; **ties include all equally large groups**, and isolated individuals are excluded. Set `groups="all"` to include every component of at least two members. `multiplier` and optional fixed `link_distance` control the grouping rule. Component numbers are frame-local, so they should not be interpreted as persistent group IDs.

The returned tables are:

- `groups`: per-frame polarisation, NND, mean centroid distance, mean speed, speed SD, actual centroid speed, milling, signed rotation and elongation. Type-specific rows describe each type within a selected physical group; mixed groups also have an `All` row. Centroid speed is measured from consecutive recorded centroids and requires unchanged membership. Its first value and values following membership changes are missing. Periodic centroids that cannot be unambiguously unwrapped are also missing.
- `positions`: each selected individual's front–back and centre rank, physical centroid distance and sample context. Scores are relative to the whole physical group, across types. Front rank is rear **0** to front **1**, using average ranks for ties. Centre rank is innermost **0** to outermost **1**. Front rank is missing for weakly polarised/stationary groups; centre distance/rank can still be available.
- `individuals`: each individual's mean ranks/distances over valid selected-group observations, observation counts, type and assigned traits. `front_rank` is the time-averaged spatial-leadership score, independent of whether a trait is heterogeneous. `front_samples` distinguishes unavailable front scores from actual observations.
- `structuring`: per-repeat SD among individuals' mean front ranks, plus the number of included individuals. This is descriptive, not a significance test; sparse or unequal coverage and temporal autocorrelation affect it.

For exchangeable identical agents that thoroughly mix over a long run, each individual's mean front rank is expected to approach **0.5**. Identical rules do not force equal realised positions, especially over finite runs. The mean of a complete frame's individual ranks is always 0.5, so that group average cannot measure structuring. Persistent differences among individuals' time averages are the useful result. No split-window consistency statistic or trait correlation is imposed.

**Mean centroid distance** is the arithmetic mean distance to the physical centroid, not a radius-of-gyration/RMS statistic. IID is not calculated. Milling is the absolute mean signed cross-product of unit centroid-relative positions and unit velocities: approximately 1 for a coherent mill and 0 for little net rotation. A coherent stationary-centroid mill can have high individual speed but near-zero centroid speed. Multiple counter-rotating vortices can cancel in a whole-group rotation score.

`plot` accepts processed results, ordinary simulation results, a run-folder path, or a pandas table. Use `table="positions"` for individual histories, `table="individuals"` for their time averages/traits, or `table="groups"` for processed physical-group metrics. With ordinary results it uses existing per-type summary columns, so new centroid/milling metrics require processing trajectories first. `time_bin=25` averages time plots into 25-unit bins of the plotted time coordinate, independently within repeats; omit it for raw values. Pass a Matplotlib `ax` to choose figure dimensions. `category` accepts `"rep"`, `"run"`, `"condition"`, `"agent_type"` (or `"type"`), any other table column, or a list. Processed condition labels include the parameter values.

Plot kinds are `"time"`, `"box"`, `"density"` and `"scatter"` (the latter needs `x=`). Time plots show separate repeat lines; tied largest-group values are averaged within each displayed type/time. Boxes and densities use one mean per repeat by default. Choose `unit="individual"` for distributions of individual averages, or explicitly `unit="frame"` for distributions of frame observations. Individuals sharing a group and consecutive frames are not independent experimental repeats. A constant/one-value density is displayed as a vertical line. All functions return editable Matplotlib axes; they do not add figure titles or save files automatically.

```python
plot(processed, "front_rank", kind="box", table="individuals",
     category="agent_type", unit="individual")
plot(processed, "milling", kind="scatter", x="polarisation", category="condition")
processed["individuals"].to_csv("individual_positions.csv", index=False)
```

Processing currently loads datasets into pandas memory, so large trajectory exports require sufficient RAM; it does not stream the post-processing itself. These are starter analyses and plots, not automatic interpretations. Tables can be exported to R for subsequent analysis. The new physical-group/positional metrics are calculated on demand after simulation; the existing live information panel and default simulation summaries retain their established lightweight measures.

## Trying Couzin-inspired milling interactively

The [Couzin et al. (2002) model](https://jmvidal.cse.sc.edu/library/couzin02a.pdf) has an omnidirectional repulsion zone and direction-limited orientation/attraction. CHIMES now provides **Repulsion field of view (°)** in Controls → General movement, independent of the existing FOV slider. Set it to **360°**, while keeping the main FOV at **270°**. Repulsion still respects the detection-distance cap and intervening walls. The visual-neighbour overlay keeps using visual FOV; repulsion sensing is not automatically added to that graph. Interaction-zone diagrams show the independent repulsion sector. With no explicit repulsion FOV, scripted simulations retain the previous behaviour of using the main FOV. The interactive slider starts at that value and can then be changed independently.

This starting configuration maps the Fig. 4 parameters to ten model units per published length unit and one update per published 0.1-s timestep:

```python
milling = chimesim.settings(
    source="defaults", model="couzin2002",
    environment={"width": 1600, "height": 1000, "bounded": False, "spawn_radius": 70},
    movement={"desired_speed": 3, "fov_deg": 270, "repulsion_fov_deg": 360, "visual_range": 140},
    agents={"A1": {"restricted": False, "n": 100, "repulsion": 10, "orientation": 20, "attraction": 140,
                   "max_turn_deg": 4, "noise": 0.05, "heading_noise_memory": 0}},
)
chimesim.interactive(settings=milling, seed=42)
```

Select **Lock arena size when resizing**, then Start. Explore orientation radii **15–35** and maximum turns **4–8°** separately and allow time for the group to organise; explore changes in both directions while retaining the evolving group. `spawn_radius` starts agents uniformly within a central circle; it is optional and capped to fit the arena, with wall cells excluded. It persists through GUI Reset and saved scenarios. This initial circle is an exploratory choice, not a calibrated reproduction of the paper's initial-condition distribution. Removing the key restores the usual dispersed initialisation.

A compact swarm with counter-rotating individuals is not necessarily coherent milling: look for low polarisation and sustained high milling within a physical group. At speed 3 and a 4° turn limit, the minimum steady-turn radius is approximately 43 model units; very tight clusters cannot form a coherent ring at that scale. Milling is not guaranteed for this preset or seed. CHIMES remains a 2D adaptation, while the paper is 3D, and its open domain is only approximated here by a large periodic arena. Avoid interpreting boundary-wrap interactions as open-domain behaviour. The original paper's hysteresis requires parameter continuation within the same group; independent condition-grid runs reset the group and do not reproduce that protocol. No long milling experiment has been run automatically for this example.

[Calovi et al. (2014)](https://doi.org/10.1088/1367-2630/16/1/015026) instead studies a 2D data-driven **angular-velocity model**, derived from Gautrais et al.: constant forward speed, a stochastic turning-rate process, Voronoi neighbours, and summed alignment/attraction steering. Their added frontal weighting favours neighbours ahead and enables pronounced milling. This needs a distinct implementation; selecting CHIMES's current `voronoi` mode or heading-noise memory does not reproduce those equations.

## Individual variation and agent parameters

Enable individual variation controls in Controls → Agents and expand the editor in an agent-type window. Choose a trait, then:

- **Fixed**: all agents use the main slider value.
- **Normal**: the main slider sets the bell curve's centre, **Spread (SD)** its width, and optional minimum/maximum bound it. Draws come from a bounded normal distribution instead of being pushed onto the endpoints. With asymmetric bounds, the resulting mean can differ from the bell curve's centre.
- **Uniform**: enter a minimum and maximum; applying sets the main slider to their midpoint. Moving that slider shifts the range; near physical limits the symmetric range narrows.

**Apply variation** updates the selected trait for existing agents, keeping their positions, headings and other traits. Moving a main slider subsequently updates that trait's central value and resamples it; the slider represents the distribution centre (mean for Normal, midpoint for Uniform). Grey preview bars show current agents and the line shows the proposed distribution. Multiple traits can vary independently. Zone radii must remain ordered per individual; bounds are restricted by adjacent radii, and invalid changes leave the previous configuration intact.

Select **Trait colours** in Controls → Colours to choose a trait for each type. A uniform trait uses the type colour.

Saved settings retain distribution definitions and colour selection; starting or resetting a simulation samples new individuals. Existing Python configurations with lognormal/bimodal distributions remain supported; choosing Fixed, Normal or Uniform in the GUI replaces the selected distribution.

```python
scenario = chimesim.settings(source="defaults", agents={
    "A1": {"restricted": False, "n": 100, "distributions": {
        "speed_scale": {"dist": "uniform", "low": 0.8, "high": 1.2},
        "r_a": {"dist": "normal", "mean": 75, "std": 10,
                "clip": [40, 110], "truncate": True},
    }},
})
results = chimesim.simulate(settings=scenario, n_steps=500, seed=42)
```

Distributions support normal, uniform, lognormal and bimodal sampling. Supported individual parameters are `speed_scale`, `r_r`, `r_o`, `r_a`, `flee_dist`, `max_turn`, `noise` and the model-specific force and diffusion parameters listed in the movement-model guide. Aliases include `speed`, `zor`, `zoo`, `zoa`, `detect`, `maxturn`.

API distributions retain their existing clipping semantics by default. For a bounded normal without endpoint piles, use `set_distribution("speed", mean=1, std=.2, clip=(.5, 1.5), truncate=True)`. Physical limits still apply: nonnegative values, and `max_turn <= π`. Sampled radii must satisfy `r_r <= r_o <= r_a`; use suitable bounds. Individual values stay fixed between explicit GUI changes or calls to `apply_variation`; they override type defaults during movement. Resetting samples new individuals.

| Parameter | Meaning |
|---|---|
| `n_default` | Initial agent count |
| `r_r`, `r_o`, `r_a` | Ordered repulsion, orientation and attraction outer radii |
| `speed_scale` | Multiplier on `desired_speed` |
| `size_multiplier` | Per-type body-size multiplier, default 1; affects drawing and visual occlusion only |
| `max_turn` | Maximum social heading update per step, radians |
| `noise` | Gaussian heading-noise standard deviation, radians; applied before turn clipping |
| `flee_dist` | Threat detection distance |
| `interaction_model` | Model identifier (see [movement models](models.md)) |
| `restricted` | `True` uses core model parameters, `False` enables compatible extensions |
| `pursues`, `flees`, `captures` | Directed target-type names; capture/removal is separate and off by default |

Positions, radii and distances use pixels; speeds use pixels per model step. Python parameters use radians for `noise` and `max_turn`; the GUI displays degrees. `fov_deg` always uses degrees. Pursuit and fleeing share the social turn limit; wall steering is applied afterwards.

## Informed leadership

Select Couzin 2005 and configure each type’s **Information weight (ω)** and
**Preferred direction (°)**. A zero weight gives uninformed agents. Positive
weights combine the unit social direction with the preferred travel direction.
Agents can school together regardless of their information. Set different
preferred directions for two informed types to investigate conflicting goals.
The direction is fixed in arena coordinates (0° right, 90° down), and does not
require a resource or destination. Individual variation can represent differences
in information strength or uncertainty in preferred directions.

```python
from chimesim.configuration import load_preset

leadership = load_preset("couzin2005_leadership")
chimesim.interactive(settings=leadership, seed=42)
```

The same scenario works with `simulate()` and conditions such as
`{"agents.A2.information_weight": [0, 0.5, 1, 2]}`. See the
[model guide](models.md#informed-leadership-in-couzin-2005) for the published rule.

## Relationships between agent types

All types are general agent types; there are no built-in prey/predator roles. For example:

```python
relationships = chimesim.settings(source="defaults",
    movement={"visual_range": 200, "capture_distance": 10},
    agents={"A1": {"restricted": False, "n": 100, "flees": ["A2"]},
            "A2": {"restricted": False, "n": 5, "pursues": ["A1"], "captures": []}})
```

Pursuit alone never removes agents. Add `"captures": ["A1"]` to A2 to enable removal explicitly. Capture can also be configured without pursuit. The GUI exposes **Pursues**, **Flees** and **Captures** independently in each type's Relationships section, and the dataset setup GUI provides the same choices in Agents. Pursuing and fleeing the same target type are mutually exclusive. Relationships are directed: A2 pursuing A1 does not automatically make A1 flee. Unknown targets and self-targets are rejected.

Pursuit steers toward the centroid of perceived targets within the attraction radius. Fleeing steers away from the centroid of perceived threats within `flee_dist`. Both also respect visual range, its per-type multiplier, field of view, periodic distances and intervening walls. Fleeing takes priority over other steering; pursuit yields to same-school repulsion. Both pass through heading noise and the maximum-turn limit. The relationship rules are simple configurable steering, not a calibrated predator–prey model.

Capture uses `movement.capture_distance` (default 10 model units) and positions at the start of each step; it does not sweep movement paths. It requires a clear line of sight through walls, handles periodic seams and is independent of FOV or visual range. Set its distance to zero to disable it. All capture decisions use the shared starting snapshot; mutual capture can remove both agents. Removed individuals remain in `individuals.csv`, while their trajectories end and summary counts decrease.

Use `restricted=False` for all types participating in directed relationships.

## Interaction models and environments

The **zonal** model gives repulsion priority; otherwise agents combine neighbour headings in the orientation zone and attraction toward neighbours in the outer zone. The **Voronoi** model restricts those rules to geometric neighbours, with `r_a` as the maximum interaction distance. Small populations remain interactive; degenerate triangulations fall back to zonal rules. Periodic arenas use tiled triangulation. Agent movement is calculated from a shared starting state and applied together.

Bounded arenas have outer walls; periodic arenas wrap at their edges. Metrics and directed interactions use the same boundary convention. Optional capture is evaluated at the starting snapshot, before movement; crossing paths within a step does not itself trigger capture.

For image walls, install the `masks` extra and provide `mask="arena.png"`. Dark source pixels become solid grid cells. Walls use an approximately four-pixel grid, so thin walls are preserved but may be widened. Visibility checks traverse the complete segment through that grid, and movement is stopped before crossing a solid cell. A blocked move reverses the heading; the agent is treated as a point for collisions, regardless of its drawn size.

Smooth wall avoidance is controlled by `wall_avoid_radius` and `wall_strength`. `thigmotaxis` adds a tangential steering force near both outer rectangular walls and mask/drawn walls, aligned with the current direction of travel. It acts within the wall-avoidance radius and requires positive wall strength; it does not attract agents towards walls. At outer corners the nearest edge determines the tangent. Hard collision handling remains a fallback if an agent reaches a wall. Mask geometry is stretched to fit the arena.

For lower-level work, import `Model` from `chimesim.core.simulation`, `Environment` from `chimesim.core.environment`, `AgentType` and `Agent` from `chimesim.core.agents`, and `metrics` from `chimesim.analysis`. Attach an environment before initialising agents, and pass it to standalone metrics: `metrics.compute(model.groups, model.env)`. A model without an environment uses periodic boundaries. Direct nearest-neighbour metrics without an environment retain the default periodic convention.

## Tutorial and development

[The tutorial notebooks](../tutorials/README.md) provides interactive examples, scenarios, batch simulations, analysis, recording intervals and benchmarks. Start with the examples above for repeatable headless experiments.

Run the focused model checks with `python -m unittest discover -s tests`. These cover social acceleration/braking, temporal noise, heterogeneity, speed limits and periodic grouping.

Recent changes are listed in the [changelog](../CHANGELOG.md).

## Maintainer and licence

Developed and maintained by Jolle Jolles. Ruiheng Jin contributed implementation work during an internship. Earlier contributions remain recorded in the Git history.

Released under the [MIT licence](../LICENSE).

## Environmental structures, zones and resources

In Controls → Environment, select **Structures**, **Zones** or **Resources** and
open **Configure…** (or open the corresponding entry in the **Windows** menu). Structures are solid and block movement and sight. Zones
are accessible regions that modify local behaviour. Resources are stationary
locations and can be consumed or replenished. Their response settings are
CHIMES environmental extensions to the selected movement model.

**Strength** is signed: positive values repel, negative values attract and
zero has no directional effect. Response radius controls the range over which
this steering declines linearly with distance. Structure attraction leaves
physical collisions and occlusion active. The scenario schema retains the
existing `wall_shapes`, `wall_avoid_radius` and `wall_strength` keys for solid
structure geometry and response.

For zones, add a zone in its configuration window and select Rectangle,
Ellipse, Brush or Polygon in the drawing controls. All multipliers default to
1. A speed multiplier of 0.5 halves preferred speed whenever an agent starts
a step inside the zone; leaving it restores its usual speed. Noise, turning
limit and repulsion, alignment and attraction radii can also be modified.
Overlapping zones multiply their effects. Turning is capped at π radians per
step, and ordered interaction radii remain valid. Sampled individual traits
are preserved.

Enable **Extend multipliers outside zone** to apply the full multiplier
throughout the drawn zone and interpolate back to 1 outside it, reaching 1 at
the Gradient width from the nearest boundary. **Flip gradient** reverses the
weight, giving no effect inside and full effect beyond the transition band.
The coloured field displays its influence, and **Show gradient edges** toggles the dashed distance contours. Non-gradient
zones apply multipliers inside the shape. The separate Zone steering strength and Zone response radius controls apply attraction into or repulsion away from the whole zone. Attraction stops inside the zone, while repulsion continues at full strength towards the nearest exit. Outside the zone both effects fade to zero over the response radius. These controls are independent of parameter multipliers. For tighter Boids schools, try a lower Boids separation multiplier, stronger cohesion and a lower speed multiplier. For zonal models, try smaller repulsion and alignment radii with a larger attraction radius.

For resources, add a point or enable **Place resource by click**. **Place
randomly** places resources at random free positions using the values currently
entered in the configuration window. The same values apply to Add and click
placement, including before the first resource is created. **Apply** updates
the selected resource, and **Apply to all** updates every existing resource
while retaining its position. Set the response radius, strength, consumption radius, capacity and
replenishment. Capacity 0 represents an unlimited resource. Finite resources
lose the specified quantity per eligible agent within consumption radius each
step, and replenish up to their capacity. Depletion disables their attraction
or repulsion until resources replenish. Specify eligible agent types by name,
or leave the field blank for all types. In Couzin 2005, informed agents use the
nearest available attractive resource within range to determine their preferred
direction, weighted by their information weight. Negative resource strength selects attraction in this model, and the magnitude of the directional preference is controlled by the information weight. Other models use signed
resource steering. Depleted resources are grey. Reset restores initial quantities.

A scientific scenario retains the drawn regions, resource configuration and
all environmental settings. Headless `simulate()` applies the same effects.
Resource quantities are recorded in summary columns and in the interactive
`-resources.csv` companion file. Resource numbers identify positions in the
configured list, and parameter events record edits to that list.

```python
scenario = chimesim.settings(source="defaults", environment={
    "zones": [{"shapes": [{"kind": "Rectangle", "points": [[0.2, 0.2], [0.6, 0.8]]}],
               "multipliers": {"speed_scale": 0.5}}],
    "resources": [{"position": [0.8, 0.5], "radius": 150, "strength": -2,
                   "quantity": 100, "consume_radius": 15, "consumption": 1}],
})
chimesim.interactive(settings=scenario)
```

Coordinates in drawing and resource settings are fractions of the arena size.
Response and consumption distances are in model units. In Python condition grids, use paths such as `environment.resources.0.quantity` to vary the first resource’s capacity.

### Drawing solid structures

In **Controls → Environment**, **Open mask…** opens an image picker. Choose whether to resize the arena to the image dimensions or stretch the image to the current arena. Dark pixels are solid, opaque walls. **Remove mask** removes the image layer and preserves drawn walls.

Choose **Draw objects: Brush, Rectangle or Ellipse**, then drag in the simulation window. Rectangles and ellipses are filled obstacles; Width sets brush thickness in arena pixels. These tools pause the simulation and commit each gesture on release. To draw a filled polygon, choose **Polygon**, click each corner, then click **Finish polygon** or press **Enter** after placing at least three corners. While drawing a polygon, **Undo** removes the last corner and **Cancel polygon** or **Esc** discards the draft. Agents covered by new walls move to nearby free space. Select **Off** when finished, then Start to resume. **Undo** removes the last drawing; **Clear drawings** preserves the image layer. Drawings scale with arena size and are stored in settings as normalised `wall_shapes`; saved settings also work with `simulate()`. Image masks remain external files. Environment edits appear in the recording parameter log.

Spatial groups only link nearby agents when the direct, shortest periodic sight line is clear. This also affects within-group centroids and spatial leadership. Agents connected around the end of a wall can still form one group.

Zone-radius distributions are sampled conditional on repulsion ≤ orientation ≤ attraction for every individual. Overlapping distributions therefore have effective means and spreads that can differ from their requested values. Rejected individuals resample only the edited radius traits; no clipping or sorting is used. Configurations with no valid samples within 128 retries raise an error.

## Related software to review

- Compare scope, interfaces and model implementations in [ninjahawk/swarmsim](https://github.com/ninjahawk/swarmsim), [malintha/swarmsim](https://github.com/malintha/swarmsim), [diBernardoGroup/SwarmSimPublic](https://github.com/diBernardoGroup/SwarmSimPublic) and [yxiao1996/SwarmSim](https://github.com/yxiao1996/SwarmSim); identify useful ideas and differences before considering code reuse.

## Camera and agent shapes

Use the **−** and **+** buttons in the Simulation toolbar, the mouse wheel, or a two-finger scroll over the arena to zoom. Pan with the scrollbars or drag with the right or middle mouse button. **Fit arena** in the Simulation toolbar shows the whole arena again. Zooming and panning change only the view. Select **Lock arena size when resizing** explicitly if window resizing should also preserve the physical arena. Drawing continues to use arena coordinates at every zoom level. Agent bodies are clipped to the arena border. In periodic arenas, pieces that cross an edge or corner appear on the corresponding opposite side.

**Agent shape** selects Triangle or Circle with tail and is saved in settings. Both use the existing body-size parameter in model coordinates. The circle is the body silhouette; its tail indicates heading. The independent perception API uses the same unscaled body geometry for agent occlusion. Current movement models still use point-to-point wall visibility; they do not yet use that perception API.

Choose **Draw objects → Fill** and click a region to toggle it between solid black and white free space. Brush walls and arena edges enclose regions; the fill tool treats edges as closed even in periodic arenas. Clicking a filled region again restores its previous footprint to white without erasing its enclosing strokes. Fills use the collision grid, so small gaps must be closed at that resolution. Undo removes the last fill or drawing. An edit that leaves no free cells is rejected. Agents start only in white cells; existing agents covered by edits are relocated to free space. Fills persist in saved settings.

## Visual perception (Python API)

Perception is opt-in and does not change movement or grouping. The GUI offers a visual-neighbour overlay. Advanced development can use internal implementation modules for a custom step-by-step experiment; these are outside the four-function public interface and may change. For example:

```python
from chimesim.core import perception
from chimesim.core.agents import DEFAULT_AGENT_TYPE
from chimesim.core.simulation import Model
from chimesim.core.environment import Environment

fish = DEFAULT_AGENT_TYPE.clone("fish")
model = Model([fish], seed=42)
model.env = Environment(800, 600, bounded=True)
model.init_agents("fish", 30)
view = perception.perceive(model.all_agents, model.env,
                          body_style="Circle with tail", fov_deg=270,
                          max_distance=200)
```

All output matrices use observer rows and target columns, aligned with `view.ids`:

| Output | Meaning |
|---|---|
| `distance` | Centre-to-centre distance, minimum-image in periodic arenas |
| `angular_extent` | Full apparent body width in radians, before occlusion/FOV |
| `in_fov_angle` | Body width within the observer's field of view, before occlusion |
| `visible_angle` | Angular width remaining after FOV, walls and nearer bodies |
| `visible_fraction` | `visible_angle / angular_extent`, or zero for no angular extent |
| `visible` | Whether any sampled portion is visible |

Triangle is the default; `body_style` can also be a per-agent list. Body size comes from `agent.type.size × agent.type.size_multiplier`. The per-type **Body size ×** slider scales the entire body, including the circle in circle-with-tail mode. It also updates visual occlusion and the interaction-zone example while paused. It does not change speed, zone/detection radii, wall collisions or capture distance. The global triangle/tail display control remains independent and does not affect perception; tails are not opaque bodies. Each observer looks along its movement heading, retaining its stored heading while stationary. `fov_deg` can be scalar or per-observer. All types can occlude one another regardless of directed relationships. No behavioural weights are inferred from visibility.

The calculation integrates target-centred angular rays, defaulting to at least 32 samples per in-FOV silhouette segment and a maximum angular spacing of 0.5 degrees. Increase `samples_per_body` or decrease `angular_resolution_deg` to resolve narrower occlusions. This is a numerical approximation, not an exact visibility polygon. Without occlusion, angular widths/FOV clipping are geometric; occlusion fractions converge with sampling resolution. Use `agent_occlusion=False` to inspect wall/FOV effects alone.

`max_distance` is an optional scalar or per-observer centre-distance cutoff for targets and body occluders; omitted means unlimited. Angular outputs outside it are zero. Use a cutoff for large snapshots; this API is not run automatically every simulation frame. Matrix outputs use O(N²) memory; temporary ray/body matrices are processed in batches. Walls retain the existing computational grid. Without an environment, coordinates are ordinary nonperiodic space. With a periodic environment, only the nearest image of each body is considered, appropriate for local perception rather than arena-spanning bodies/views. Equal-depth overlapping bodies do not occlude each other; overlapping eyes/bodies are degenerate scenes, not a contact model.

### Visual-neighbour overlay

In **Display**, select **Show visual neighbours (directed)**. Arrows run from observer to observed neighbour. Darker links indicate a greater visible fraction, and **Minimum visible fraction** filters displayed links.

For Boids and zonal models, both **Show visual range circles** and the directed overlay use each observer’s effective outer radius, including individual variation. **Boids visual range** is the outer Boids neighbourhood radius. **Visual range cap** and the per-type **Visual range cap ×** multiplier impose an additional limit where the model uses that cap. Restricted Boids and the restricted Couzin and overlapping-zone models use their own radii without the cap. A zero effective range disables visual links.

The circle shows the distance limit in all directions. Visual links additionally depend on the observer’s field of view, body silhouettes and wall occlusion. Restricted Boids uses 360° vision. Its overlay and movement rules both require a centre distance strictly greater than zero and strictly less than the effective radius. Periodic arenas use the shortest wrapped distance.

The overlay shows visibility. Zonal models use separate repulsion, alignment and attraction rules within their outer radius, and Voronoi-filtered movement also selects geometric neighbours. Pursuit and fleeing have their own rules, including a separate threat range. The visual overlay’s body occlusion and visible-fraction threshold do not determine steering.

Body visibility is calculated in the background, at most twice per second. A link can appear after the next snapshot, but immediately disappears if the current centre-to-centre line crosses a wall or the target leaves range. The standalone perception API can still report partial visibility of a body around a wall. Pausing lets the pending snapshot complete.

### Display scale and frame rate

**Show scale bar and FPS** toggles both overlays: FPS at the top left and a single 100-unit bar at the bottom left, with ticks at 0, 25, 50, 75 and 100. The bar follows zoom. **Triangle size / tail length ×** is visual only: triangle length matches circle diameter plus tail at the same setting, while the circle radius stays fixed.

**Trait colours** shows a trait selector for each type and a shared **Palette** control. The same palette control serves Centre distance and Spatial leadership. Type colour pickers appear in **Type colours** mode.

**Centre distance** divides an agent’s distance from its spatial group centroid by the largest such distance in that group in the same frame. A score of 0 is at the centroid and 1 is the outermost member. Scores are ratios rather than percentiles. A few distant members can set a large denominator while the rest of the scores occupy a narrow band, so a 0–1 viridis palette may yield similar colours for most agents. Averaging over time can compress the spread further. The palette spans the full relative scale. Spatial leadership uses −1 to +1 after dividing each agent’s front–back displacement by the largest absolute displacement along the group heading.

## Interaction-zone panel

Use **Show interaction zone diagram** in an agent-type window to show or hide that type’s diagram. CHIMES skips diagram rendering while it is hidden. Repulsion is red, alignment is green, and attraction is blue. **Show visual range outline (dashed)** marks the type’s effective outer visual limit in dark blue and displays its value. This line can coincide with the outer zone edge, as it does with restricted Boids. The toggle affects the diagram. **Show visual range circles** in Controls → Display draws each individual’s range in the arena. Both diagram preferences are saved per type.

All zone values are **outer radii from the stored agent position**, not diameters or distances from the body's edge. A repulsion radius of 21 therefore spans a diameter of 42. The triangle's rendered total length is `type.size × (2 + display_scale) / 3`, matching circle diameter plus tail length. For example, size 15 and display scale 3.4 give a drawn length of 27 model units. Display scaling changes neither interaction radii nor perception body geometry.

## Ordered interaction ranges and detection

The GUI orders the interaction radii where required by the model. The visual range cap limits detection without changing those radii or their distributions. Core Couzin uses the configured interaction zones and ignores the cap.

Visual range now caps actual zonal/Voronoi social responses, hunting and fleeing as well as the diagnostic visual network. At zero effective range, agents have no neighbour-induced steering; independent movement noise and walls still operate. The current movement models retain their existing point-to-point wall checks, not body-to-body occlusion from the separate perception module. Threat detection remains a separate distance with the effective visual range as an additional cap. Captures retain their existing contact-distance rule.

Headless `simulate(visual_range=...)` and `Model.step(..., visual_range=...)` accept the same cap. Omitted/None sets no extra detection cap for headless code; GUI settings save an explicit range, initially 200 for sessions without one.

## Heading noise and temporal persistence

**Heading noise (SD, °)** controls Gaussian error on the desired social direction before the maximum-turn limit. **Noise memory (steps)** defaults to zero, preserving independent errors and existing seeded trajectories. Positive values introduce exponentially correlated Gaussian heading errors: `error_next = exp(-1/memory) × error_previous + sqrt(1-exp(-2/memory)) × SD × normal(0,1)`. Initial errors use the stationary Gaussian distribution. The parameter is a correlation time in simulation steps, not seconds; ten steps means a lag-one correlation of about 0.905 before turn clipping. Setting noise SD to zero removes the error immediately.

This is an optional correlated-heading-error adaptation. It is not a reproduction of [Gautrais et al. (2012)](https://doi.org/10.1371/journal.pcbi.1002678), whose data-driven fish model puts an Ornstein–Uhlenbeck process on angular velocity/curvature. That distinction matters: persistence here reduces rapid random reversals, but social or wall steering can still change abruptly. [Couzin et al. (2002)](https://doi.org/10.1006/jtbi.2002.3065) uses independent wrapped-Gaussian desired-direction error followed by a turning-rate limit in 3D. The default CHIMES rule retains that broad ordering in 2D without claiming exact model reproduction. There is no display-only heading smoothing.

## Advanced callbacks and implementation access

The Python API supports `simulate(progress=callback, should_cancel=callable, on_row=callback, collect_results=False)`. Progress receives completed/total steps, repeat, phase and elapsed time, plus condition information for grids. `on_row(kind, row)` receives `summary`, `trajectories`, `individuals` or `repeats` rows. Callbacks execute in the simulation thread and must not manipulate Tk widgets. With `output_dir=...`, streaming is managed by the package; progress and cancellation remain available, while `on_row` and `collect_results` should be omitted.

The supported top-level functions are `settings`, `interactive`, `simulate` and `benchmark`. Advanced code uses `chimesim.core.agents`, `chimesim.core.simulation` and `chimesim.core.environment` for agent state, model stepping and arena geometry. The generic agent preset is `DEFAULT_AGENT_TYPE`. The source layout and movement update order are described in [Code organisation](architecture.md).

### Boids perception display

In Controls → General movement, **Boids visual range** sets the Boids neighbourhood
size. With multiple agent types, each type has a **Boids visual range modifier**
relative to that shared radius; loaded differences between types are preserved.
The effective radii remain stored in each type's `r_a` parameter.

Enable **Show visual range circles** in Display to draw thin outlines around
the agents. **Range circle visibility (%)** adjusts the outline contrast. The default 10% gives a faint overlay and 0% hides it.
Circles use each agent's effective radius, including individual variation and
any extra detection cutoff in extension mode. Periodic
neighbourhoods are also drawn across the arena seam. Restricted Boids ignores
neighbours at or beyond its radius; extension-mode field of view and walls may
exclude neighbours inside a circle too. The overlay does not change movement.

### Editable values, colours and running position means

All slider readouts are editable: enter a finite value within the slider bounds
and press Enter or leave the field. Typed decimals are retained even when finer
than the slider’s drag increment. Invalid entries restore the current value.
Readouts use rounded text to avoid floating-point tails. Population counts and
other integer controls require integer input.

Controls → Colours shows the controls for the selected arena colour mode. The arena and position history use the same relative position scales.

In Within-group position history, **Values → Mean since reset** shows each individual’s
cumulative mean of valid sampled position scores since Reset or a grouping
threshold change. Missing samples, time in smaller groups or isolation, and
undefined headings/centroids do not count. The mean persists through missing
samples; an individual with no valid samples remains grey. This is a mean over
display samples, not an integration over every simulation step. Only the latest
180 columns are displayed, but means retain earlier valid samples since reset.
Export history includes both instantaneous and cumulative relative scores.
Headless summaries and live metrics use the same largest-group polarisation and cohesion rule. Counts and mean speed cover all members of each type.

Boids is one simple separation/alignment/cohesion model. Load
the bundled **Boids schooling** configuration in the Complete scenario library for a schooling starting
configuration. There is no steering-force slider or menu of simulator variants.
**Minimum speed** sits beside **Maximum speed** in Controls → General movement.
It defaults to zero, independently of maximum speed. The schooling preset sets
an explicit minimum of 2.025; increasing maximum speed does not increase it
proportionally. Typed entries and sliders reject minimum speed above maximum;
lowering maximum below the current minimum lowers the minimum to match.
Both bounds scale with a type's speed multiplier. See `docs/models.md` for the
rules and the distinction from the full 1987 geometric-flight model.

### Type colours versus value scales

**Type colours** is the default: A1 is blue, A2 orange and A3 green. The colour
pickers in Colours set these identity colours and immediately update agents,
agent-window headings, Live group metrics plots and Within-group position history row swatches.
Picking a type colour switches back to Type colours, so a value overlay cannot
hide the result. **Reset type colours** restores the three defaults. Custom
colours survive toggling a type off and on and saving/loading settings.

**Trait colours** uses the chosen trait for each type and a shared trait palette. Spatial leadership and Centre distance are separate explicit value
overlays. Under value colouring, equal values can share a colour across types;
headings always retain the type's identity colour. Selecting a palette alone
does not activate a value overlay or replace the default type colours.
