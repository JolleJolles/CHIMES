"""Reproducible, sequential headless and interactive performance measurements."""
import copy
import os
import platform
from importlib.metadata import PackageNotFoundError, version
import csv
import itertools
import json
import math
import subprocess
import sys
import time
from pathlib import Path

from chimesim.configuration import settings as make_settings
from chimesim.configuration import model_defaults


def _sysctl(key):
    try:
        result = subprocess.run(["/usr/sbin/sysctl", "-n", key], capture_output=True,
                                text=True, timeout=2, check=True)
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def system_info():
    """Best-effort machine details; unavailable fields remain None."""
    memory = None
    try:
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        if memory <= 0:
            memory = None
    except (AttributeError, OSError, ValueError):
        pass
    if platform.system() == "Darwin" and memory is None:
        value = _sysctl("hw.memsize")
        memory = int(value) if value and value.isdigit() else None
    if platform.system() == "Windows":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total_physical", "available_physical", "total_page", "available_page",
                 "total_virtual", "available_virtual", "available_extended")]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        try:
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                memory = status.total_physical
        except (AttributeError, OSError):
            pass
    packages = {}
    for name in ("chimesim", "numpy", "scipy"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return dict(computer_name=platform.node(), operating_system=platform.platform(),
                architecture=platform.machine(), processor=platform.processor() or None,
                logical_cpu_count=os.cpu_count(), total_memory_bytes=memory,
                python_version=platform.python_version(), packages=packages)


def workload(elapsed, cpu, steps, updates, **details):
    """Rates include setup, burn-in, metrics, output and callback costs."""
    return dict(**details, elapsed_seconds=elapsed, process_cpu_seconds=cpu,
                completed_steps=steps, agent_updates=updates,
                steps_per_second=steps / elapsed if elapsed > 0 else 0.,
                steps_per_minute=60 * steps / elapsed if elapsed > 0 else 0.,
                agent_updates_per_second=updates / elapsed if elapsed > 0 else 0.)


def report(conditions, elapsed, cpu, *, verbose):
    result = workload(elapsed, cpu, sum(c['completed_steps'] for c in conditions),
                      sum(c['agent_updates'] for c in conditions),
                      system=system_info(), conditions=conditions,
                      timing_scope="Wall time includes setup, burn-in, metrics, data collection/writing and callbacks; excludes GUI setup and configuration validation.",
                      workload_definition="One step updates the whole population; agent updates count live agents before each step, including burn-in. CPU time covers this process and its threads, not other processes.")
    if verbose:
        print("Performance (including setup, burn-in and output):")
        for condition in conditions:
            print(f"  Condition {condition['condition']}: N={condition['initial_agents']}, "
                  f"{condition['completed_steps']:,} steps in {condition['elapsed_seconds']:.2f}s, "
                  f"{condition['steps_per_minute']:,.0f} steps/min, "
                  f"{condition['agent_updates_per_second']:,.0f} agent updates/s")
    return result


def print_completion(timing):
    print(f"Completed {timing['completed_steps']:,} steps in "
          f"{timing['elapsed_seconds']:.2f}s "
          f"({timing['steps_per_second']:,.1f} steps/s, "
          f"{timing['agent_updates_per_second']:,.1f} agent updates/s)")


GROUP_SIZES = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512)


def _interactive_measurement(config, seed, seconds):
    """Use a fresh process for Tk, including when called from a plotting session."""
    worker = """
import json, sys
sys.path.insert(0, sys.argv[1])
from chimesim.interface.interactive import _interactive_session
options = json.load(sys.stdin)
result, _ = _interactive_session(**options)
print(json.dumps(result), flush=True)
"""
    options = dict(settings=config, seed=seed, window_width=800, window_height=600,
                   benchmark_seconds=seconds)
    try:
        result = subprocess.run([sys.executable, "-c", worker, str(Path(__file__).resolve().parent.parent)],
                                input=json.dumps(options), text=True, capture_output=True,
                                timeout=seconds + 60, check=True)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Interactive benchmark did not finish within its time limit") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Interactive benchmark process failed (exit {exc.returncode}):\n{exc.stderr}") from exc
    return json.loads(result.stdout.strip().splitlines()[-1])


def benchmark(*, mode="headless", models=None, n_agents=None, settings=None,
              arena_scales=(1,), repeats=1, n_steps=20, seconds=2., seed=42,
              save_trajectories=False, record_every=1, burn_in=10, include_setup=False, output=None):
    """Measure standard models or a supplied scenario, returning one row per run.

    Headless runs execute burn_in followed by n_steps, with normal group metrics
    and optional trajectory collection. By default only recording steps are timed.
    include_setup=True counts initialisation and burn-in in headless rates.
    Interactive runs automatically render for seconds
    at the normal GUI cadence (one simulation step per frame).
    arena_scales multiply both dimensions; interaction distances stay fixed.
    output optionally saves CSV and a companion JSON with settings and metadata.
    """
    from chimesim.simulate import simulate

    if mode not in {"headless", "interactive"}:
        raise ValueError("mode must be headless or interactive")
    if output is not None and Path(output).suffix.lower() != ".csv":
        raise ValueError("output must be a CSV file path")
    if settings is not None and models is not None:
        raise ValueError("Choose settings or models")
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats must be a positive integer")
    if isinstance(burn_in, bool) or not isinstance(burn_in, int) or burn_in < 0:
        raise ValueError("burn_in must be a nonnegative integer")
    if not isinstance(include_setup, bool):
        raise TypeError("include_setup must be boolean")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("seconds must be positive and finite")
    if settings is None:
        models = ("couzin2002", "boids", "klamser2021") if models is None else models
        scenarios = [make_settings(source=model_defaults(model)) for model in models]
        counts = GROUP_SIZES if n_agents is None else tuple(n_agents)
    else:
        scenarios = [make_settings(source=settings)]
        counts = (None,) if n_agents is None else tuple(n_agents)
    scales = tuple(arena_scales)
    if not scenarios or not counts or not scales:
        raise ValueError("Provide at least one model, population and arena scale")
    if any(n is not None and (isinstance(n, bool) or not isinstance(n, int) or n < 1) for n in counts):
        raise ValueError("Population sizes must be positive integers")
    if any(not math.isfinite(scale) or scale <= 0 for scale in scales):
        raise ValueError("Arena scales must be positive and finite")
    cases = []
    for scenario, count, scale in itertools.product(scenarios, counts, scales):
        config = copy.deepcopy(scenario)
        if count is not None:
            if len(config['agents']) != 1:
                raise ValueError("Population sweeps require one agent type; omit n_agents for a multi-type scenario")
            next(iter(config['agents'].values()))['n_default'] = count
        env = config['environment']
        if scale != 1 and (env.get('mask') or env.get('wall_shapes')):
            raise ValueError("Arena scaling requires an arena without drawn walls or masks")
        for dimension in ('width', 'height'):
            env[dimension] = round(env[dimension] * scale)
        config = make_settings(source=config)
        cases.append((config, scale))
    rows = []
    metadata = system_info()
    total = len(cases) * repeats
    workload = (f"{n_steps} recorded steps + {burn_in} burn-in steps/run, trajectories {'on' if save_trajectories else 'off'}, "
                f"record every {record_every} steps, "
                f"setup and burn-in {'included in' if include_setup else 'excluded from'} rates" if mode == "headless" else
                f"{seconds:g} seconds/run, one step per frame, GUI setup excluded")
    print(f"\n{mode.capitalize()} benchmark: {total} runs ({len(cases)} configurations × {repeats} repeats)", flush=True)
    print(f"  {workload}", flush=True)
    if mode == "interactive":
        print(f"  At least {total * seconds:g}s of measurement, plus window startup and shutdown.", flush=True)
    started = time.perf_counter()
    if output is not None:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        details = dict(system=metadata, mode=mode, n_steps=n_steps, seconds=seconds,
                       save_trajectories=save_trajectories, record_every=record_every,
                       burn_in=burn_in if mode == "headless" else None,
                       include_setup=include_setup if mode == "headless" else False,
                       cases=[dict(case=i, settings=config, arena_scale=scale)
                              for i, (config, scale) in enumerate(cases)])
        path.with_suffix('.json').write_text(json.dumps(details, indent=2, allow_nan=False), encoding='utf-8')
        path.write_text('', encoding='utf-8')
    for case, (config, scale) in enumerate(cases):
        count = sum(agent['n_default'] for agent in config['agents'].values())
        for rep in range(repeats):
            run_seed = seed + rep
            print(f"[{mode.capitalize()} {len(rows) + 1}/{total}] repeat {rep + 1}/{repeats}: "
                  f"{config['model']}, N={count}, arena ×{scale}", flush=True)
            run_started = time.perf_counter()
            if mode == "headless":
                result = simulate(settings=config, n_steps=n_steps, burn_in=burn_in, n_reps=1,
                                  seed=run_seed, save_trajectories=save_trajectories,
                                  record_every=record_every, verbose=False, performance=True)
                report = result['performance']
                if not include_setup:
                    report = report["conditions"][0]["repeats"][0]["recording"]
                timing = {key: report[key] for key in ('elapsed_seconds', 'completed_steps',
                                                       'steps_per_second', 'agent_updates_per_second')}
            else:
                timing = _interactive_measurement(config, run_seed, seconds)
            row = dict(case=case, mode=mode, model=config['model'], n_agents=count,
                       total_duration_seconds=time.perf_counter() - run_started,
                       timing_scope=("setup_and_burn_in" if include_setup else "recording_only")
                       if mode == "headless" else "rendering_only",
                       arena_scale=scale, width=config['environment']['width'],
                       height=config['environment']['height'], repeat=rep, seed=run_seed,
                       **timing)
            rows.append(row)
            if output is not None:
                with path.open('a', newline='', encoding='utf-8') as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(row))
                    if len(rows) == 1:
                        writer.writeheader()
                    writer.writerow(row)
            elapsed = time.perf_counter() - started
            remaining = elapsed / len(rows) * (total - len(rows))
            print(f"  {row['steps_per_second']:,.1f} steps/s" +
                  (f", {row['fps']:.1f} FPS" if mode == 'interactive' else '') +
                  f" | elapsed {elapsed:.1f}s, estimated remaining {remaining:.1f}s", flush=True)
    print(f"{mode.capitalize()} benchmark completed in {time.perf_counter() - started:.1f}s", flush=True)
    if output is not None:
        print(f"Results: {path.resolve()}", flush=True)
    return rows


def main():
    """Run the standard benchmark workload and save a PDF comparison."""
    import argparse
    from statistics import median
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interactive', action='store_true', help='Include timed GUI measurements')
    parser.add_argument('--full', action='store_true', help='Run the full repeated three-workload comparison')
    parser.add_argument('--output', type=Path, default=Path('benchmark_results'), help='Results directory')
    args = parser.parse_args()

    folder = args.output
    counts = GROUP_SIZES
    scales = [1, 2] if args.full else [1]
    options = dict(n_agents=counts, arena_scales=scales, repeats=3 if args.full else 1, seed=42,
                   include_setup=args.full, burn_in=20 if args.full else 10)
    workloads = [('Headless', dict(n_steps=100 if args.full else 20, save_trajectories=False), 'steps_per_second')]
    if args.full:
        workloads.append(('Headless with trajectories', dict(n_steps=100, save_trajectories=True), 'steps_per_second'))
    if args.interactive or args.full:
        workloads.append(('Interactive', dict(mode='interactive', seconds=5 if args.full else 2), 'fps'))
    runs = 3 * len(counts) * len(scales) * options['repeats'] * len(workloads)
    print(f"{'Full' if args.full else 'Quick'} benchmark: {runs} runs across {len(workloads)} workloads.", flush=True)
    results = []
    for index, (title, overrides, measure) in enumerate(workloads, 1):
        print(f"\nWorkload {index}/{len(workloads)}: {title}", flush=True)
        rows = benchmark(**options, **overrides,
                                  output=folder / (title.lower().replace(' ', '_') + '.csv'))
        results.append((title, measure, rows))

    # Use a non-interactive plotting backend to avoid macOS native GUI conflicts.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(workloads), figsize=(4.5 * len(workloads), 4),
                             squeeze=False, layout='constrained')
    for ax, (title, measure, rows) in zip(axes[0], results):
        for model in dict.fromkeys(row['model'] for row in rows):
            for scale, style in zip(scales, ['-', '--']):
                values = [median(row[measure] for row in rows
                                 if row['model'] == model and row['arena_scale'] == scale
                                 and row['n_agents'] == count) for count in counts]
                ax.plot(counts, values, style, marker='o', label=f'{model}, arena ×{scale}')
        ax.set_xscale('log', base=2)
        ax.set_xticks(counts, labels=[str(n) for n in counts], rotation=45)
        ax.set_xlabel('Number of agents')
        ax.set_ylabel('Frames/s' if measure == 'fps' else 'Steps/s')
        ax.set_title(title)
        if measure == 'fps':
            for fps in (30, 60):
                ax.axhline(fps, color='grey', linewidth=.7, linestyle=':')
        ax.legend(fontsize=7)
    fig.savefig(folder / 'performance.pdf')
    print(f"Figure: {(folder / 'performance.pdf').resolve()}")
