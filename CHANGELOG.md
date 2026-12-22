# Changelog

## [Unreleased]

- Fix background worker shutdown when closing and reopening Tk windows, and use Ubuntu 24.04 for the Python 3.9 compatibility job.

## [0.4.0] - 2026-12-21

- Replace the single tutorial notebook with six independent notebooks covering interactive exploration, movement models, individual variation, environments, batch simulations and analysis.

- Remove unused imports and retired open-space flags, and clean generated artifacts from the source tree.

- Separate the interactive settings panel from session orchestration, organise configuration sections and consolidate shared velocity movement in the simulation engine.

- Consolidate configuration library management, individual kinematics and perception circle drawing into their respective existing modules. Replace the standalone example benchmark script with the packaged benchmark command.

- Compact the Settings controls and load library configurations directly when selected.

- Keep Ballerini, Klamser and Hemelrijk agents inside the arena using shared boundary movement and consistent periodic geometry.

- Add Ballerini et al. (2008) planar alignment model and reference preset with metric or fixed-number neighbourhoods, optional weighting and cursor predator perturbation.

- Add Ginelli & Chaté (2010) metric-free alignment with vectorial noise, shared heading sums and visual neighbourhood selection in compatible Full-mode models.

- Consolidate overlapping zones into Couzin 2002 Full mode and move Voronoi selection into shared perception. Add nearest-neighbour filtering, the planar Hemelrijk & Hildenbrandt (2008) model and a draft scientific model framework.

- Remove the hybrid longitudinal speed extension from zonal models, retaining the published Klamser variable-speed model.

- Add the Klamser et al. (2021) variable-speed model, paper-based parameter preset, and collapsible agent interaction and movement sections.

- Name the Vicsek and Reynolds-inspired model source files `vicsek1995.py` and `reynolds1987.py`.

- Clarify movement model provenance in the selectors, model details and scientific source modules, including Reynolds-inspired Boids and the CHIMES Voronoi hybrid.

- Add a user-accessible settings library with scenario, movement, environment and interface categories, bundled startup files, configurable location and automatic discovery of saved configurations.

- Apply zone attraction to the accessible region and direct repelled agents towards its nearest exit, including from the centre.

- Separate zone gradient width from boundary steering radius and expose model-specific local Boids steering multipliers.

- Apply full environmental multipliers throughout gradient zones, fading only outside their borders.

- Clarify the resource response radius label and add Structures, Zones and Resources to the Windows menu.

- Apply settings to all resources at once, use current form values for new resources, and preserve the resource configuration window position.

- Add structures with signed steering, accessible environmental zones with local trait multipliers and distance gradients, and stationary resources with depletion, replenishment and informed goal-directed movement.

- Move pursuit, fleeing and capture rules into `core/predation.py`.

- Keep the macOS Simulation and Windows menus available when switching panels or reopening a scenario.

- Implement the Couzin 2005 informed-direction equation, per-type and individual preferences and information weights, and a bundled leadership example in both interfaces.

- Give Couzin 2002, the overlapping-zone variant and Couzin 2005 separate model modules with shared zonal calculations and explicit rule differences.

- Remove obsolete parameter and model aliases, use explicit named models and extension settings, and standardise Python source spacing.

- Integrate General movement into the collapsible Controls panel directly below Model, simplifying the window layout.

- Allow custom display labels for selected teaching-controller controls, saved with interface configurations.

- Reorganise source into core simulation, movement models, analysis, output and interface packages. Rename the individual state class to Agent, isolate trait heterogeneity, consolidate settings and benchmarking, and extract the scientific rules and interface components.

- Remove the obsolete acceleration-limit parameter from current configurations and trait exports.
- Use largest-group polarisation and cohesion consistently in simulation summaries, omit undefined observations from repeat means, and preserve the grouping threshold in scenarios. Correct positional scores for tied largest groups in post-processing.
- Share native-step trajectory and kinematics calculations between headless and interactive recording; retain interactive event columns.
- Centralise fallback settings and scientific validation, and fix automatic session saving with custom controller preferences.

- Accelerate movement by calculating viewing angles only for eligible neighbours, vectorising Voronoi edge selection and reducing Boids array operations. Skip distance-field setup for empty arenas.
- Warm up headless benchmarks before measuring recording throughput, with an option to include setup and burn-in for complete-run measurements.

- Shorten default benchmarks, report workload and estimated remaining time, save results incrementally and isolate interactive Tk measurements from plotting backends.

- Add a searchable, reorderable custom controller for teaching and demonstrations, window visibility checkmarks, simulation-only view, and independently saveable interface configurations.

- Add automatic simulation completion timing and an automated benchmark for headless throughput and interactive frame rates across model, population and arena settings, with CSV/JSON export and an example plotting script.

- Bundle JSON defaults for all six models and example scenarios for schooling and exploratory milling. Load model defaults on model selection and expose an example selector.

- Add Initial conditions controls for dispersed and clustered spawning, and click-to-place agents with random headings while paused or running.

- Add configurable simulation output intervals and export native-step displacement, acceleration, speed change and turning while preserving full-step repeat means.

- Save and open complete scenarios, agent configurations or simulation configurations independently in both interfaces. Validate combined settings before applying a partial configuration.

- Clarify scenario and model resets, streamline agent controls, and keep visual range caps from overwriting configured interaction radii.

- Give each agent type its own diagram and individual variation toggles. Mark the diagram’s visual range with a dashed outline and a numeric label.

- Group trait colouring with Individual variation, use type colours for uniform traits, and use full relative scales for centre distance and spatial leadership.

- Rename Information to Live group metrics.

- Rename Individual positions to Within-group position history and explain how to read its rows and colours.

- Reuse visual range circles as agents move and draw outlines only to reduce redraw work.

- Clip agent bodies to the arena and wrap parts of their silhouettes across periodic boundaries. Add a range circle visibility slider.

- Add collapsible Controls sections and remember which sections are expanded.

- Change the agent-type count by one per arrow click.

- Start interactive windows in a layout anchored near the upper-left corner of the screen.

- Copy the first active type’s current settings and population count whenever the agent-type count increases, including when adding a previously removed type.

- Use consistent Open, Save, Remove, Undo and Export labels. Show active colouring traits and position score ranges, and let users fit palette limits to the current scores.
- Add independent, saved visibility toggles for the five Information plots.

- Move the spatial grouping multiplier to Individual positions, explain how it links agents, and show the current link distance and group count.

- Move zoom and Fit arena to the Simulation toolbar and show the mouse and trackpad gestures beside them.

- Move the individual variation toggle to the top of General movement settings. It controls whether agent-type panels show their distribution editors.

- Replace model restriction checkboxes with a parameter options selector and explain the assumptions of each mode in both GUIs.

- Add an agent-type count box, a Controls visibility toggle and an optional spatial unit beside arena dimensions. Label the toggle for individual variation controls.

- Organise Controls into Settings, Simulation, Arena, Environment, Agents, Model, Display, Colours and Recording.

- Recheck current distances before drawing cached visual-neighbour links. Match the strict Boids range boundary and clarify visual range terminology.

- Show effective visual range circles for Boids and all zonal models, and use the same distance cutoff for visual-neighbour links. Label the Boids control Boids visual range.

- Put swaRmverse tracking columns first in simulation exports and provide `head` as a radians heading alongside `heading_rad`.

- Clip visual range circles at the arena border and show wrapped portions inside periodic arenas.

- Suppress visual-neighbour links when a wall blocks the current line between agents. Refresh visibility after wall edits.

- Copy the first active agent type’s settings and population count when adding a new type.

- Draw filled polygon walls by clicking their corners in the arena.

- Load a fresh scenario with built-in defaults from Controls. Press Space to play or pause and Right Arrow to advance one timestep while paused.

- Show the active cursor mode in an Off / Repel / Attract dropdown. Place Trail length directly below Show trajectory trails.
- Hide Controls and agent-type panels when closed. Reopen them from the Windows menu and use the agent-type checkboxes to change the population.

## [0.3.0] - 2026-10-25

### Compatibility and reproducibility

- The supported public interface is `settings()`, `interactive()` and `simulate()`. Migrate `run()` calls to `interactive()` and import advanced internal classes from their modules rather than the package root.
- Boids movement equations and speed controls have changed; saved parameter names remain loadable, but trajectories from earlier versions are not reproduced by reusing a seed.
- Live Information polarisation/cohesion now use the largest spatial group. Existing whole-type `metrics.compute()` and trajectory summaries retain their documented definitions.

### Schooling and interactive controls

- Provide one simple 2D Boids model with separation, velocity alignment and cohesion, distance-sensitive repulsion, documented numerical gains, source-based regression checks and a schooling example. Keep the distinction from Reynolds' complete geometric-flight model explicit; expose no simulator-specific variants or steering-force control.
- Add independent Minimum speed and Maximum speed controls for Boids, with a zero minimum by default following Reynolds (1987), validated bounds and saved `movement.min_speed`. The schooling example explicitly opts into a positive minimum.
- Add very faint, thin-bordered perception circles with individual radii and periodic seam copies. Put the shared perception radius in General movement settings, with per-type modifiers only when multiple types are present.
- Hide irrelevant perception, capture, boundary and wall controls in restricted Boids mode. Move body size above Colour by, show actual per-type maximum speeds, and explain mean slider values once in the variation editor.
- Put settings load/save at the top of Controls. Make slider readouts editable, validate typed values and retain decimals independently of drag increments; round displayed values to avoid floating-point tails.
- Offer Off/Repel/Attract cursor buttons with red/green markers, camera-aware coordinates, wall-drawing/panning exclusion and recorded mode changes. Treat cursor responses as explicit external interventions, separate from the internal model rules.
- Hide individual-variation editors by default behind one Controls toggle; preserve loaded distributions and assigned traits when editors are hidden.
- Restore distinct A1/A2/A3 default colours and custom type-colour pickers. Separate Type colours from explicit trait/position overlays, update window headings immediately, add Reset type colours and preserve custom colours when types are re-enabled.

### Live information and individual positions

- Calculate Information polarisation and cohesion only from the largest physical spatial group, excluding smaller groups and isolates.
- Calculate position/group analysis on detached, sampled background snapshots, reuse completed results and rasterise row colours to reduce animation pauses.
- Add cumulative mean position scores since reset, excluding missing/out-of-group samples. Share position palettes and numeric colour ranges between agents and Individual positions; keep type/trait row swatches consistent and include means in history CSV exports.
- Persist the new display controls and cancel background/UI callbacks cleanly on shutdown, including Tcl's single-timer return format. Verify model, persistence, colour and cursor behaviour with numerical and live GUI regression checks.

### Movement models and earlier improvements

- Organise movement choices into explicitly named 2D Couzin 2002, overlapping-zone, uninformed Couzin 2005, Vicsek, Reynolds-style Boids and Voronoi-filtered zonal models, with saved model identifiers and backward-compatible legacy settings.
- Add model-dependent controls and a restriction toggle in both GUIs; enforce restrictions in the engine, use shared-zone and independent overlapping attraction rules, implement synchronous fixed-speed Vicsek with uniform angular noise and original position-update convention, and implement continuous three-rule steering for Boids.
- Document model assumptions and remaining reproduction limits; validate the different interaction rules, seeded dataset round trips, restrictions and GUI model switching.

- Use CHIMES as the public project name in the README, guides, tutorial and GUI, with chimesim as the distribution/import name.

- Add three compressed README screenshots, correct the acronym expansion to Collective, simplify compatibility information and update the creator/maintainer biography.

- Embed interaction-zone diagrams at the top of each type's settings window, retain independent visual-range toggles and global diagram visibility, cap example agents at 50 screen pixels while keeping zone proportions, and remove the separate zone window.
- Update the tutorial with the supplied predator/prey movement settings and a broad central spawn; retain explicit assumptions for counts, pursuit/fleeing and optional capture.

- Export a cursor trajectory companion CSV with sample/step alignment, interaction mode, activity, position, travel heading and model-step velocity; keep inactive gaps explicit and reset heading/velocity across gaps, mode changes or recording restarts.

- Add a saved per-type body-size multiplier in both GUIs and scripted settings; share it across rendering, zone examples and visual occlusion, refresh paused visual networks on changes, and keep movement/collision/capture rules independent of body size.

- Replace built-in prey/predator assumptions with directed pursuit, fleeing and opt-in capture; expose the choices in both GUIs and save/log explicit relationships.
- Batch between-type perception, respect FOV/range/walls/periodic seams and the heading turn limit, validate relationship targets and remove duplicate scalar interaction rules.
- Rename catch distance to capture distance; load legacy hunts as pursuit without automatic removal, and retain old saved distance keys as input aliases.
- Document the observed compact-initialisation and gradual-alignment sequence for interactive milling.

- Rework the tutorial around GUI-first dataset generation, preserve independent scenario cells, preview result tables, show grid row counts, compare repeats and clarify exploratory milling.
- Offer labelled condition-parameter selectors, accept comma-separated values, add Stop simulation and Exit controls, and return the latest saved-run information after closing the setup GUI for loading/plotting.
- Add optional per-repeat time-bin averaging and thinner time-series lines; document frame distributions versus repeat-level comparisons.

- Flush native window-close events before `interactive()` returns to a notebook kernel, and ensure window destruction still runs if recording or visual-network cleanup raises.

- Repair invalid tiny saved window sizes, preserve hidden panels' last usable geometry, and reliably show/raise Information with its checkbox or menu command.
- Replace live GUI native option menus with read-only selectors, defer selection callbacks until popup closure, and avoid panel redraw/resize work while input is grabbed.
- Add a live 0–1 milling plot and per-type M readout, calculated within physical spatial groups before member-weighted averaging so separately rotating groups do not cancel; share rotation calculations with offline metrics and reuse the group-count sampling cadence.

- Add an independent universal repulsion field of view to zonal/Voronoi movement, GUI sliders, interaction-zone diagrams, saved settings and recordings; retain wall/range occlusion and legacy scripted defaults.
- Add optional circular compact initialisation for exploratory milling scenarios, preserving free-space spawning and saved/reset behaviour; document a Couzin-inspired 2D configuration and remaining reproduction differences.
- Add optional post-processing for physical-group milling, centroid distance/speed, NND, speed variation and shape, with largest-group selection including ties and per-individual time-averaged front/centre ranks.
- Add editable starter time-series, box, density and scatter plots with run/condition/type categories, optional analysis dependencies and repeat-level aggregation; keep trait relationships optional and omit all-pairs IID.
- Include optional analysis dependencies in automated compatibility checks.
- Focus the interactive spatial-position history on the largest physical groups; retain unavailable scores for ambiguous or poorly aligned groups.

- Clarify `burn_in` and add the preferred `output_dir` keyword for unique per-call run folders; retain `output` as an alias and explicit in-memory results when no directory is supplied.
- Export tracking-style trajectories with set/time/identity, positions, model velocities and radian headings; move effective individual trait assignments to a separate individuals table.
- Calculate online post-burn-in time means per repeat, preserve partial-repeat counts/cancellation, and save a versioned data-format description with streamed output; document R/swaRmverse input mapping and periodic-coordinate handling.

- Add optional `simulate(performance=True)` workload reports with wall/CPU timings, steps per minute, agent updates per second, per-condition/repeat detail and computer/software information; save reports with streamed output and offer the option in the setup GUI.

- Introduce a shared `settings()` scenario builder alongside `interactive()` and `simulate()`; remove legacy agent/model/environment classes and presets from top-level exports while retaining internal implementations.
- Reuse the last interactive scientific scenario by default, separate its persistence from window/display preferences, and retain loading of older flat settings files.
- Add validated Cartesian condition grids to dataset generation and its setup GUI, with condition/repeat identifiers, explicit resolved configurations and actual random seeds; support direct streaming output to run folders.
- Update the README, user guide and tutorial to the shared scenario interface.
- Collect closed Tk sessions on the main thread before launching simulation workers, preventing delayed Tk-variable cleanup in a worker.


### Clear public entry points
- Replace `chimesim.run()` with `chimesim.interactive()` without a compatibility alias; update tutorial examples and documentation.
- Add `simulate(gui=True, ...)` to open the separate setup/progress window with settings and explicit argument overrides prefilled; direct calls continue returning datasets.
- Rename the standalone launcher to `chimesim-simulate`, remove batch-labelled modules/entry points and document GUI disk output versus direct return values.

### Standalone experiment runner
- Add a separate setup/progress GUI with settings loading/saving, basic agent/arena/movement controls, repeats, burn-in, seed, output selection and cancellation.
- Reuse the shared simulation engine with progress, cancellation and streamed output callbacks, preserving seeded API behaviour and avoiding in-memory trajectory accumulation.
- Save unique run folders with resolved settings, summary/trajectory CSVs and completion/cancellation/failure metadata; save the generated seed when randomised.
- Add `simulate(gui=True)` and the `chimesim-simulate` entry point without importing Tk for headless use.

### Ordered ranges, simplified diagrams and heading persistence
- Simplify interaction-zone display to automatically fitted white diagrams, with no selectors, controls, reference dots or explanatory text; use FOV-limited solid visual-range boundaries.
- Dynamically constrain zone sliders to neighbouring radii and effective detection range; clip affected individuals/distribution bounds when limits shrink, avoiding invalid combinations from normal slider use.
- Apply global visual range and per-type multipliers to movement responses as well as perception; allow zero range and preserve the cap in headless configurations and parameter logs.
- Add optional exponentially correlated Gaussian heading errors through Noise memory (steps), keeping independent Gaussian errors as the default; document the distinction from angular-velocity OU models.

### Python and platform compatibility checks
- Add model-test matrices for Python 3.11–3.14 on Windows/Linux/macOS, a legacy 3.9 check and an exploratory 3.15 check.
- Add opt-in real-Tk smoke tests for recording/export, camera, visual-network display, reopening and shutdown; configure all three platforms with Linux Xvfb.
- Centralise native mouse-wheel bindings so X11 wheel-button events are registered only on X11.
- Record successful macOS Sequoia GUI checks on Python 3.9/3.11/3.12, document verification limits and pending remote checks, and preserve the existing environment and declared Python minimum.
- Align slider nudge arrows with the slider track by placing the numeric value in a separate row.

## [0.2.0] - 2026-10-19

### Models, individuality and metrics

- Add preferred-speed recovery, social acceleration/braking, temporal speed noise and speed ceilings to zonal/Voronoi movement; keep a full force-based model as future work.
- Support targeted individual-trait updates, bounded normal sampling, fixed/normal/uniform variation and reliable ordered radius sampling without changing unrelated traits.
- Centralise periodic-aware group metrics, adaptive spatial grouping, wall-aware connectivity and within-group front/back and centroid-distance measures.
- Add independent body-aware perception with FOV, partial wall/body occlusion, visible angular extent/fraction and observer-specific ranges; movement rules do not yet use it.
- Add reusable body geometry, serialisable drawn/filled wall definitions, outer-wall following and free-space spawning; filter wall checks to relevant pairs and compact ray traversal.

### Interactive exploration and environments

- Add trait-distribution editors/previews, trait colours, advanced speed controls and individual-position histories ordered by traits.
- Reorganise controls and A1–A3 panels, add live group plots and trails, and fix window shutdown and foreground behaviour.
- Add explicit recording start/stop/export, actual-trait and parameter-change audit files, plus validated settings loading.
- Add mask loading/removal, brush/rectangle/ellipse drawing, reversible fills and near-loop closure, with smooth cached display contours kept separate from the computational wall grid.
- Add zoom/pan/scrollbars, explicit arena locking, correct unlocked resize fit and triangle/circle-with-tail display controls.
- Add an asynchronous directed visual-neighbour overlay, range/multiplier controls and paused refresh, plus a shared scale-bar/FPS toggle.

### Documentation and checks

- Shorten the README, move detailed guidance into docs/usage.md and consolidate the roadmap here.
- Add focused tests for speed, heterogeneity, position metrics, walls and perception; check GUI recording, masks, camera, asynchronous links and shutdown separately.

## [0.1.0] — CHIMESim foundation

Development baseline recorded in the existing Git history; no separate GitHub release is implied.

- Rename ABSim to CHIMESim, retain contribution history and update maintainer/licence metadata.
- Stabilise configurations, seeded headless batches, synchronous updates, periodic geometry, wall collision/visibility and optional Tkinter imports.
- Introduce separate simulation, controls, information and agent-type windows, persisted layouts, arena sizing and trajectory/settings export.

## [0.0.3] - 2026-05-21
### Added
- Refactored the model into a modular framework. Three scenario toggles in `config.py` control which rules agents follow.
- Rule registries for boids and predators in `functions/agent_rules.py` and `functions/predator_rules.py`.
- `Model.compile_rules()` dynamically selects rule groups based on the three toggles.
### Changed
- Signaling functions disabled in the hunting scenario for simplicity.

## [0.0.2] - 2026-03-23
### Added
- Exit button to terminate the application.
### Changed
- Rearranged widget order; widgets are now more clearly separated.
- Refuge geometry disabled (commented out) for now.

## [0.0.1] - 2026-03-16
### Added
- Two sliders for `CATCH_DIST` and `SPEED_LIMIT`; values are passed live into `model.step()` via `loop()`.
- Two input boxes for customising number of boids and predators, with an apply button.
- Start, pause, and reset buttons for simulation control.

## [0.0.0] - 2026-02-14
### Added
- Installation and run instructions in README.
- Brief model description (WIP).
### Changed
- Moved original single-file model `boid_predator_v3.py` and run scripts into `temp/`.

---
