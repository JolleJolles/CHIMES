"""CHIMES public entry points for scenarios, simulations and performance benchmarks."""
from chimesim.configuration import settings, settings as _make_settings
from chimesim.simulate import simulate
from chimesim.benchmark import benchmark

__all__ = ["settings", "interactive", "simulate", "benchmark"]


def interactive(agent_types=None, log=False, mask=None, bounded=None, settings=None, seed=None,
        width=None, height=None, window_width=None, window_height=None, interface=None):
    """Launch the GUI; Tkinter is only required when this function is called.

    Pass a scenario from settings(), a dictionary, or a JSON file path.
    With no settings argument the GUI restores its last session. Explicit
    agent_types, mask and bounded arguments override their saved equivalents.
    width/height fix the arena size; window_width/window_height size its view.
    Lock arena size prevents view resizing from changing the arena.
    interface accepts a separate presentation configuration (dict or JSON path).
    log=True returns per-step metrics; Export recorded data saves recorded trajectories.
    """
    try:
        from chimesim.interface.interactive import interactive as launch
    except ModuleNotFoundError as exc:
        if exc.name not in {"tkinter", "_tkinter"}:
            raise
        raise RuntimeError("The GUI requires Python with Tkinter installed. "
                           "Headless simulate() does not require Tkinter.") from exc
    from chimesim.configuration import flatten
    if settings is not None:
        settings = flatten(settings)
    elif any(v is not None for v in (agent_types, mask, bounded, width, height)):
        settings = flatten(_make_settings(source="defaults"))
    return launch(agent_types=agent_types, log=log, mask=mask, bounded=bounded,
                  settings=settings, seed=seed, width=width, height=height,
                  window_width=window_width, window_height=window_height, interface=interface)
