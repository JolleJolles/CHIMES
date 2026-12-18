"""Settings library controls and loading/saving actions for the interactive UI.

Session callbacks handle pausing, recording confirmation, and restarting.
Scientific settings and file validation remain in configuration.py.
"""
import json
import warnings
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from chimesim.configuration import (
    CATEGORIES, initialise_library, configuration_part, interface_configuration,
    merge_configuration, load_file, _resolve_settings,
)
from chimesim.interface.widgets import choice


def build_settings_panel(parent, controls, location, *, measuring, is_running,
                         is_closing, stop_sim, start_sim, collect_settings,
                         persist, open_interface, prepare_model, has_recording,
                         reload_session):
    """Build the controls and return a callable giving the current library path."""
    def _save_configuration():
        was_running = is_running()
        stop_sim()
        try:
            filename = filedialog.asksaveasfilename(parent=controls, title="Save simulation settings",
                                                   defaultextension=".json", initialdir=str(library_folder()), initialfile="",
                                                   filetypes=[("JSON settings", "*.json")])
            if filename:
                with open(filename, "w", encoding="utf-8") as output:
                    json.dump(interface_configuration(collect_settings()) if settings_kind.get() == "interface" else configuration_part(collect_settings(), settings_kind.get()), output, indent=2, allow_nan=False)
                refresh_library()
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("Cannot save settings", str(exc), parent=controls)
        finally:
            if was_running:
                start_sim()

    def _load_configuration(filename=None):
        was_running = is_running()
        stop_sim()
        try:
            if filename is None:
                filename = filedialog.askopenfilename(parent=controls, title="Browse configurations",
                    initialdir=str(library_folder()), filetypes=[("JSON settings", "*.json")])
            if not filename:
                return
            if settings_kind.get() == "interface":
                open_interface(filename)
                return
            loaded = merge_configuration(collect_settings(), load_file(filename), settings_kind.get())
            loaded["library_location"] = str(library_root)
            window_layout = loaded.get("window_layout", {})
            if not isinstance(window_layout, dict) or any(not isinstance(v, dict) for v in window_layout.values()):
                raise ValueError("window_layout must map window names to layout objects")
            for key in ("bounded", "show_edges", "show_trails", "lock_arena_size", "show_perception_circles"):
                if key in loaded and not isinstance(loaded[key], bool):
                    raise ValueError(f"{key} must be a boolean")
            for key in ("window_width", "window_height"):
                value = loaded.get(key, 400)
                if isinstance(value, bool) or not isinstance(value, int) or value < 2:
                    raise ValueError(f"{key} must be an integer >= 2")
            _resolve_settings(settings=loaded)
            prepare_model(loaded)
            if settings_kind.get() in {"movement", "scenario"}:
                loaded["boids_perception_radius"] = next(iter(loaded["agents"].values()))["r_a"]
            if has_recording() and not messagebox.askokcancel(
                    "Load settings", "Loading starts a new simulation and clears the current recording.\n"
                    "Cancel to export your data first.", parent=controls):
                return
            reload_session(loaded)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            messagebox.showerror("Cannot load settings", str(exc), parent=controls)
        finally:
            if was_running and not is_closing():
                start_sim()

    settings_section = parent
    library_root = Path(location).expanduser()
    if not measuring:
        try:
            initialise_library(library_root)
        except OSError as exc:
            warnings.warn(f"Cannot initialise settings library: {exc}")
    settings_kind = tk.StringVar(value="scenario")
    category = tk.StringVar(value="Complete scenario")
    library_label = tk.StringVar(value=str(library_root))
    library_selection = tk.StringVar()
    description = tk.StringVar()

    def library_folder():
        return library_root / CATEGORIES[category.get()][0]

    def refresh_library():
        paths = sorted(library_folder().glob("*.json"))
        names = [path.stem for path in paths]
        library_selector.configure(values=names)
        library_selection.set("Select a saved file…" if names else "No saved files")
        library_selector.configure(state="readonly" if names else "disabled")
        description.set("Includes: " + CATEGORIES[category.get()][1])
        settings_kind.set({"Complete scenario":"scenario", "Movement configuration":"movement",
                           "Environment configuration":"environment", "Interface configuration":"interface"}[category.get()])

    def change_library():
        nonlocal library_root
        selected = filedialog.askdirectory(parent=controls, initialdir=str(library_root))
        if selected:
            try:
                library_root = initialise_library(selected)
                library_label.set(str(library_root))
                refresh_library()
                persist()
            except OSError as exc:
                messagebox.showerror("Cannot open library", str(exc), parent=controls)

    def open_library_folder():
        import subprocess, sys, os
        if sys.platform == "darwin": subprocess.Popen(["open", str(library_root)])
        elif sys.platform == "win32": os.startfile(str(library_root))
        else: subprocess.Popen(["xdg-open", str(library_root)])

    library_row = tk.Frame(settings_section)
    library_row.pack(fill=tk.X)
    tk.Label(library_row, text="Library:").pack(side=tk.LEFT)
    library_entry = tk.Entry(library_row, textvariable=library_label, state="readonly", width=12)
    library_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
    tk.Button(library_row, text="Open folder", command=open_library_folder).pack(side=tk.RIGHT)
    tk.Button(settings_section, text="Change location…", command=change_library).pack(anchor="w")

    category_row = tk.Frame(settings_section)
    category_row.pack(fill=tk.X)
    tk.Label(category_row, text="Settings type:").pack(side=tk.LEFT)
    choice(category_row, category, *CATEGORIES, command=lambda _: refresh_library()).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(4, 0))
    tk.Label(settings_section, textvariable=description, wraplength=270, justify=tk.LEFT,
             anchor="w", fg="#555555").pack(fill=tk.X)

    def select_library_file(name):
        filename = library_folder() / (name + ".json")
        if filename.is_file():
            _load_configuration(filename)
        if not is_closing():
            refresh_library()

    library_selector = choice(settings_section, library_selection, "Select a saved file…", command=select_library_file)
    library_selector.configure(width=22)
    library_selector.pack(fill=tk.X)
    refresh_library()
    settings_files = tk.Frame(settings_section)
    settings_files.pack(fill=tk.X)
    tk.Button(settings_files, text="Save as…", command=_save_configuration).pack(side=tk.LEFT)
    tk.Button(settings_files, text="Open other file…", command=_load_configuration).pack(side=tk.LEFT)
    return lambda: library_root
