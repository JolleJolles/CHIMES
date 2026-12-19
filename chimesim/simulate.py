"""Reproducible headless simulations from keyword arguments, dictionaries or JSON."""

import math
import time
from pathlib import Path

from chimesim.core.environment import Environment
from chimesim.core.simulation import Model
from chimesim.analysis import metrics
from chimesim.output.trajectories import agent_snapshot, trajectory_row
from chimesim.configuration import load_file as _load_file, _resolve_settings, _condition_grid


def _simulate_single(n_steps=None, n_reps=None, burn_in=None, agent_types=None,
             width=None, height=None, bounded=None, mask=None,
             desired_speed=None, fov_deg=None, capture_distance=None,
             save_trajectories=None, settings=None, seed=None, verbose=True,
             wall_avoid_radius=None, wall_strength=None, thigmotaxis=None, visual_range=None, repulsion_fov_deg=None, spawn_radius=None,
             progress=None, should_cancel=None, on_row=None, collect_results=True, performance=False, min_speed=None, record_every=None, group_distance_multiplier=None):
    """Shared step engine for one resolved condition, with streaming/cancellation."""
    configuration = locals().copy()
    for key in ('progress', 'should_cancel', 'on_row', 'collect_results', 'performance'):
        configuration.pop(key)
    resolved, agent_types = _resolve_settings(**configuration)
    seed = resolved['seed']
    summary_rows, traj_rows, individual_rows, repeat_rows = [], [], [], []
    started = time.perf_counter()
    cpu_started = time.process_time() if performance else None
    repeat_reports = []
    agent_updates = 0
    completed = 0
    completed_reps = 0
    cancelled = False
    last_progress = -float('inf')
    total = resolved['n_reps'] * (resolved['burn_in'] + resolved['n_steps'])

    def report(rep, phase, step, force=False):
        nonlocal last_progress
        now = time.perf_counter()
        if progress is not None and (force or now - last_progress >= .1):
            progress(dict(completed=completed, total=total, repeat=rep + 1,
                          repeats=resolved['n_reps'], phase=phase, step=step,
                          elapsed=now - started))
            last_progress = now

    def stopping():
        return should_cancel is not None and should_cancel()
    report(0, 'Preparing', 0, True)
    for rep in range(resolved["n_reps"]):
        if stopping():
            cancelled = True
            break
        if performance:
            repeat_started, repeat_cpu = time.perf_counter(), time.process_time()
            previous_steps, previous_updates = completed, agent_updates
        env = Environment(resolved["width"], resolved["height"], bounded=resolved["bounded"],
                          mask=resolved["mask"], avoid_radius=resolved["wall_avoid_radius"],
                          avoid_strength=resolved["wall_strength"], thigmotaxis=resolved["thigmotaxis"], wall_shapes=resolved["wall_shapes"], spawn_radius=resolved["spawn_radius"], zones=resolved["zones"], resources=resolved["resources"])
        model = Model(agent_types=[t.clone() for t in agent_types],
                      seed=None if seed is None else seed + rep)
        model.env = env
        for t in model.agent_types.values():
            model.init_agents(t.name, t.n_default)
        set_id = f"c0_r{rep}"
        # Static assignments are written once, including agents lost during burn-in.
        for name, agents in model.groups.items():
            traits = {key: value for key, value in model.agent_types[name].to_dict().items()
                      if isinstance(value, (int, float)) and not isinstance(value, bool) and key != 'n_default'}
            for agent in agents:
                individual = dict(set=set_id, condition=0, rep=rep, id=agent.unique_id, agent_type=name,
                                  **{key: agent.individual.get(key, value) for key, value in traits.items()})
                if collect_results:
                    individual_rows.append(individual)
                if on_row is not None:
                    on_row('individuals', individual)
        metric_totals = {key: 0. for key in metrics.compute({name: [] for name in model.groups}, env)}
        metric_totals.update({f"resource_{i+1}_remaining": 0. for i in range(len(env.features.resources))})
        metric_counts = dict.fromkeys(metric_totals, 0)
        recorded_steps = 0
        step_args = dict(min_speed=resolved["min_speed"], capture_distance=resolved["capture_distance"], desired_speed=resolved["desired_speed"],
                         fov_deg=resolved["fov_deg"], visual_range=resolved["visual_range"], repulsion_fov_deg=resolved["repulsion_fov_deg"])
        for step in range(resolved["burn_in"]):
            if stopping():
                cancelled = True
                break
            agent_updates += sum(len(agents) for agents in model.groups.values())
            model.step(**step_args)
            completed += 1
            report(rep, 'Burn-in', step + 1)
        if not cancelled:
            report(rep, 'Recording', 0, True)
        if performance:
            recording_started, recording_cpu = time.perf_counter(), time.process_time()
            recording_updates = agent_updates
        for step in range(0 if cancelled else resolved["n_steps"]):
            if stopping():
                cancelled = True
                break
            agent_updates += sum(len(agents) for agents in model.groups.values())
            sample = step % resolved["record_every"] == 0
            previous = {}
            if sample and resolved["save_trajectories"]:
                previous = agent_snapshot(model.all_agents)
            model.step(**step_args)
            completed += 1
            values = metrics.compute(model.groups, env, resolved["group_distance_multiplier"])
            values.update({f"resource_{i+1}_remaining": float(value) for i, value in enumerate(env.features.remaining)})
            recorded_steps += 1
            for key, value in values.items():
                if math.isfinite(value):
                    metric_totals[key] += value
                    metric_counts[key] += 1
            frame = resolved["burn_in"] + step + 1
            row = dict(set=set_id, condition=0, rep=rep, step=step, frame=frame, t=frame,
                       **{key: value if math.isfinite(value) else None for key, value in values.items()})
            if sample and collect_results:
                summary_rows.append(row)
            if sample and on_row is not None:
                on_row('summary', row)
            if sample and resolved["save_trajectories"]:
                for name, agents in model.groups.items():
                    for agent in agents:
                        row = trajectory_row(agent, previous, env, frame, set_id, rep=rep)
                        if collect_results:
                            traj_rows.append(row)
                        if on_row is not None:
                            on_row('trajectories', row)
            report(rep, 'Recording', step + 1)
        if performance:
            from chimesim.benchmark import workload
            recording_timing = workload(time.perf_counter() - recording_started,
                                        time.process_time() - recording_cpu, recorded_steps,
                                        agent_updates - recording_updates)
        repeat_row = dict(set=set_id, condition=0, rep=rep, seed=seed + rep if seed is not None else None,
                          recorded_steps=recorded_steps, cancelled=cancelled,
                          **{key + '_mean': value / metric_counts[key] if metric_counts[key] else None for key, value in metric_totals.items()})
        if collect_results:
            repeat_rows.append(repeat_row)
        if on_row is not None:
            on_row('repeats', repeat_row)
        if performance:
            from chimesim.benchmark import workload
            repeat_reports.append(workload(time.perf_counter()-repeat_started, time.process_time()-repeat_cpu,
                                           completed-previous_steps, agent_updates-previous_updates,
                                           rep=rep, seed=seed+rep, cancelled=cancelled,
                                           recording=recording_timing))
        if cancelled:
            break
        completed_reps += 1
        report(rep, 'Repeat complete', resolved['n_steps'], True)
        if verbose:
            print(f"Completed repeat {rep + 1}/{resolved['n_reps']}")
    elapsed = time.perf_counter() - started
    from chimesim.benchmark import print_completion
    timing = dict(elapsed_seconds=elapsed, completed_steps=completed,
                  steps_per_second=completed / elapsed if elapsed > 0 else 0.,
                  agent_updates=agent_updates,
                  agent_updates_per_second=agent_updates / elapsed if elapsed > 0 else 0.)
    if verbose:
        print_completion(timing)
    report(min(completed_reps, resolved['n_reps'] - 1), 'Cancelled' if cancelled else 'Complete', 0, True)
    result = {"summary": summary_rows, "individuals": individual_rows, "repeats": repeat_rows, "settings": resolved, "timing": timing}
    if progress is not None or should_cancel is not None or on_row is not None:
        result.update(cancelled=cancelled, completed_reps=completed_reps, completed_steps=completed)
    if resolved["save_trajectories"]:
        result["trajectories"] = traj_rows
    if performance:
        from chimesim.benchmark import workload
        result['_performance'] = workload(time.perf_counter()-started, time.process_time()-cpu_started,
                                          completed, agent_updates, completed_reps=completed_reps,
                                          cancelled=cancelled, repeats=repeat_reports,
                                          initial_agents=sum(t.n_default for t in agent_types))
    return result


def simulate(settings=None, *, n_steps=None, n_reps=None, burn_in=None, seed=None,
             save_trajectories=None, record_every=None, conditions=None, gui=False, output_dir=None, performance=False, **overrides):
    """Generate datasets, open setup with gui=True, or run a condition grid.

    gui=True returns the latest saved-run information after Exit, or None if no
    simulation ran. The return value or its output_dir can be loaded or plotted.
    With no explicit scenario, reuse the last interactive scenario. Explicit
    settings or scenario overrides start independently of that session. Repeats
    use consecutive seeds; conditions form a Cartesian grid of parameter values.
    output_dir selects a parent directory; each call creates a unique run folder
    containing CSVs/configuration/status instead of holding
    datasets in memory. performance=True adds per-condition/repeat timings,
    workload rates and computer details; output mode also saves performance.json.
    burn_in (default 200) precedes n_steps recorded updates. Trajectories contain
    dynamic state; individuals store assigned traits once, and repeats store
    time-averaged metrics.
    """
    if not isinstance(performance, bool):
        raise TypeError("performance must be True or False")
    import secrets
    from chimesim.configuration import settings as make_settings, scenario_from_flat, _RUN
    runtime_names = {"progress", "should_cancel", "on_row", "collect_results", "verbose"}
    runtime = {k: overrides.pop(k) for k in list(overrides) if k in runtime_names}
    if settings is None:
        settings = make_settings(source="defaults" if overrides else "last")
    if conditions is None and isinstance(settings, (dict, str, Path)):
        supplied = _load_file(settings) if isinstance(settings, (str, Path)) else settings
        conditions = supplied.get("conditions")
    arguments = dict(settings=settings, n_steps=n_steps, n_reps=n_reps, burn_in=burn_in,
                     seed=seed, save_trajectories=save_trajectories, record_every=record_every, **overrides)
    resolved, _ = _resolve_settings(**arguments)
    if not isinstance(gui, bool):
        raise TypeError("gui must be True or False")
    # Validate all grid combinations before creating files or opening a GUI.
    scenarios = _condition_grid(scenario_from_flat(resolved), conditions)
    if gui:
        if any(k != "verbose" for k in runtime) or output_dir is not None:
            raise ValueError("Use callback/streaming and output options in direct simulate() mode; the GUI manages its own worker")
        from chimesim.output.batch import launch
        return launch(settings=resolved, conditions=conditions, **({"performance": True} if performance else {}))
    if resolved["seed"] is None:
        resolved["seed"] = secrets.randbits(32)
    if output_dir is not None:
        if "on_row" in runtime or "collect_results" in runtime:
            raise ValueError("output manages streaming and collection itself")
        from chimesim.output.batch import run_experiment
        result = run_experiment(resolved, output_dir, conditions=conditions,
                                progress=runtime.get("progress"), should_cancel=runtime.get("should_cancel"), performance=performance)
        if runtime.get("verbose", True):
            from chimesim.benchmark import print_completion
            print_completion(result)
        return result
    performance_started = time.perf_counter() if performance else None
    performance_cpu = time.process_time() if performance else None
    run = {k: resolved[k] for k in _RUN}
    if not conditions:
        result = _simulate_single(settings=resolved, performance=performance, **runtime)
        result["settings"] = scenario_from_flat(resolved)
        result["run"] = run
        if performance:
            from chimesim.benchmark import report as performance_report
            entry = dict(condition=0, values={}, **result.pop('_performance'))
            result['performance'] = performance_report([entry], time.perf_counter()-performance_started,
                                           time.process_time()-performance_cpu, verbose=runtime.get('verbose', True))
        return result
    started = time.perf_counter()
    total_per = run["n_reps"] * (run["burn_in"] + run["n_steps"])
    summary, trajectories, individuals, repeats = [], [], [], []
    configurations = [dict(condition=i, values=values, scenario=scenario,
                           run=dict(run, seed=run["seed"] + i * run["n_reps"]))
                      for i, (scenario, values) in enumerate(scenarios)]
    condition_reports = []
    completed_steps = completed_reps = agent_updates = 0
    cancelled = False
    progress = runtime.pop("progress", None)
    on_row = runtime.pop("on_row", None)
    for index, (scenario, values) in enumerate(scenarios):
        condition_run = dict(run, seed=run["seed"] + index * run["n_reps"])
        config = dict(scenario=scenario, run=condition_run)

        def report(update):
            if progress:
                progress({**update, "condition": index, "conditions": len(scenarios),
                          "completed": completed_steps + update["completed"],
                          "total": len(scenarios) * total_per, "elapsed": time.perf_counter()-started})

        def row(kind, value):
            if on_row:
                on_row(kind, indexed(value))

        def indexed(value):
            value = dict(value, condition=index)
            if 'set' in value:
                value['set'] = f"c{index}_r{value['rep']}"
            return value
        result = _simulate_single(settings=config, progress=report, on_row=row, performance=performance, **runtime)
        if performance:
            condition_reports.append(dict(condition=index, values=values, **result.pop("_performance")))
        summary.extend(indexed(v) for v in result["summary"])
        trajectories.extend(indexed(v) for v in result.get("trajectories", []))
        individuals.extend(indexed(v) for v in result["individuals"])
        repeats.extend(indexed(v) for v in result["repeats"])
        agent_updates += result["timing"]["agent_updates"]
        completed_steps += result["completed_steps"]
        completed_reps += result["completed_reps"]
        cancelled = result["cancelled"]
        if cancelled:
            break
    result = dict(summary=summary, individuals=individuals, repeats=repeats, settings=scenario_from_flat(resolved), run=run,
                  conditions=configurations, cancelled=cancelled,
                  completed_steps=completed_steps, completed_reps=completed_reps)
    elapsed = time.perf_counter() - started
    result["timing"] = dict(elapsed_seconds=elapsed, completed_steps=completed_steps,
                            steps_per_second=completed_steps / elapsed if elapsed > 0 else 0.,
                            agent_updates=agent_updates,
                            agent_updates_per_second=agent_updates / elapsed if elapsed > 0 else 0.)
    if runtime.get("verbose", True):
        from chimesim.benchmark import print_completion
        print_completion(result["timing"])
    if run["save_trajectories"]:
        result["trajectories"] = trajectories
    if performance:
        from chimesim.benchmark import report as performance_report
        result['performance'] = performance_report(condition_reports, time.perf_counter()-performance_started,
                                                    time.process_time()-performance_cpu, verbose=runtime.get('verbose', True))
    return result
