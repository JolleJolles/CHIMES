"""Reusable Tk widgets, numeric controls, window lifecycle and cursor tracking."""
import math
import tkinter as tk


def bind_wheel(widget, callback):
    widget.bind("<MouseWheel>", callback)
    # Button 4/5 wheel events belong to X11; do not register them on Aqua/Win32.
    if widget.tk.call("tk", "windowingsystem") == "x11":
        widget.bind("<Button-4>", callback)
        widget.bind("<Button-5>", callback)


def wheel_units(event):
    number = getattr(event, "num", None)
    if number in (4, 5):
        return -1 if number == 4 else 1
    delta = getattr(event, "delta", 0)
    return -int(delta / 120) if abs(delta) >= 120 else -int(delta)


def popup_active(widget):
    """Also recognise internal ttk popdowns without Python widget wrappers."""
    return bool(widget.tk.call('grab', 'current', widget._w))


def choice(parent, variable, *values, command=None):
    """Read-only selector; defer mutations until the popup selection has ended."""
    from tkinter import ttk
    widget = ttk.Combobox(parent, textvariable=variable, values=values, state='readonly',
                          width=min(32, max(len(str(v)) for v in values)+1))
    if command is not None:
        def selected(_event):
            value = variable.get()

            def apply():
                if widget.winfo_exists():
                    command(value)
            parent.winfo_toplevel().after_idle(apply)
        widget.bind('<<ComboboxSelected>>', selected)
    return widget


def show_window(window):
    """Map before raising, and bring restored windows back onto the screen."""
    window.deiconify()

    def present():
        if not window.winfo_exists() or window.state()=='withdrawn':
            return
        left, top = window.winfo_vrootx(), window.winfo_vrooty()
        width, height = window.winfo_vrootwidth(), window.winfo_vrootheight()
        x = max(left, min(window.winfo_x(), left+width-min(window.winfo_width(),width)))
        y = max(top+25, min(window.winfo_y(), top+height-min(window.winfo_height(),height)))
        if (x,y)!=(window.winfo_x(),window.winfo_y()):
            window.geometry(f'{x:+d}{y:+d}')
        window.lift()
        window.focus_set()
    window.after_idle(present)


def destroy_window(root):
    """Destroy this Tk session and flush native window closure in notebook kernels."""
    from contextlib import suppress
    from tkinter import TclError
    from _tkinter import DONT_WAIT
    callbacks = root.tk.call('after', 'info')
    if isinstance(callbacks, str):
        callbacks = root.tk.splitlist(callbacks)
    for callback in callbacks:
        with suppress(TclError):
            root.after_cancel(callback)
    try:
        root.destroy()
    finally:
        # Cocoa can leave windows on screen until its queued events are handled.
        # A notebook keeps Python alive without necessarily entering Tk again.
        # Tcl's `update` command may already be unavailable after destruction;
        # use the interpreter event pump directly, without waiting for new input.
        while root.tk.dooneevent(DONT_WAIT):
            pass


def arena_pointer(pointer, transform, arena_size, viewport_size):
    """Convert a pointer inside the viewport and arena to model coordinates."""
    if pointer is None:
        return None
    px, py = pointer
    if not (0 <= px < viewport_size[0] and 0 <= py < viewport_size[1]):
        return None
    scale, ox, oy = transform
    x, y = (px-ox)/scale, (py-oy)/scale
    return (x, y) if 0 <= x < arena_size[0] and 0 <= y < arena_size[1] else None


class MouseTrajectory:
    """Sample cursor motion in model coordinates without bridging inactive gaps."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.previous = None
        self.heading = None

    def sample(self, point, step):
        if point is None:
            self.reset()
            return (0, None, None, None, None, None)
        x, y = point
        dx = dy = None
        if self.previous is not None:
            old_step, old_x, old_y = self.previous
            if step > old_step:
                dx, dy = (x-old_x)/(step-old_step), (y-old_y)/(step-old_step)
                if math.hypot(dx, dy) > 1e-10:
                    self.heading = math.degrees(math.atan2(dy, dx)) % 360
        self.previous = (step, x, y)
        return (1, x, y, self.heading, dx, dy)


def _nudge(var, delta, lo, hi, cb=None, *, on_change):
    v = float(f"{max(lo, min(hi, var.get() + delta)):.12g}")
    var.set(v)
    if cb:
        cb(v)
    on_change()


def slider_row(parent, label, var, lo, hi, res, cb=None, *, on_change, is_closing):
    """Create a synchronized numeric entry, slider and increment buttons."""
    row = tk.Frame(parent)
    row.pack(fill=tk.X)
    label_options = {"textvariable": label} if isinstance(label, tk.StringVar) else {"text": label}
    tk.Label(row, **label_options, anchor=tk.W, justify=tk.LEFT,
             wraplength=110, width=15).pack(side=tk.LEFT)
    slider_area = tk.Frame(row)
    slider_area.pack(side=tk.LEFT, fill=tk.X, expand=True)
    slider_area.columnconfigure(1, weight=1)
    slider_var = tk.DoubleVar(value=var.get())
    entry_var = tk.StringVar(value=f"{var.get():.10g}")
    value_entry = tk.Entry(slider_area, textvariable=entry_var, width=12, justify=tk.CENTER)
    value_entry.grid(row=0, column=1)

    def refresh_entry(*_):
        if not math.isclose(slider_var.get(), var.get(), rel_tol=0, abs_tol=1e-10):
            slider_var.set(var.get())
        if value_entry.focus_get() is not value_entry:
            entry_var.set(f"{var.get():.10g}")
    trace_id = var.trace_add('write', refresh_entry)

    def remove_trace(_):
        try:
            var.trace_remove('write', trace_id)
        except tk.TclError:
            pass
    value_entry.bind('<Destroy>', remove_trace)

    def commit_entry(_=None):
        if is_closing():
            return "break"
        try:
            entered = float(entry_var.get())
            if not math.isfinite(entered) or not float(scale_widget.cget('from')) <= entered <= float(scale_widget.cget('to')):
                raise ValueError()
            if isinstance(var, tk.IntVar):
                if not entered.is_integer():
                    raise ValueError()
                entered = int(entered)
            if entered == var.get():
                entry_var.set(f"{entered:.10g}")
                return "break"
            var.set(entered)
            entry_var.set(f"{entered:.10g}")
            if cb:
                cb(entered)
            on_change()
        except (ValueError, tk.TclError):
            entry_var.set(f"{var.get():.10g}")
            value_entry.bell()
        return 'break'
    value_entry.commit_value = commit_entry
    value_entry.bind('<Return>', commit_entry)
    value_entry.bind('<FocusOut>', commit_entry)
    value_entry.bind('<Escape>', lambda _: entry_var.set(f"{var.get():.10g}"))
    tk.Button(slider_area, text="◀", width=2,
              command=lambda: _nudge(var, -res, float(scale_widget.cget('from')), float(scale_widget.cget('to')), cb, on_change=on_change)).grid(row=1, column=0)

    def changed(value):
        if math.isclose(float(value), var.get(), rel_tol=0, abs_tol=1e-10):
            refresh_entry()
            return
        rounded = float(f"{round(float(value) / res) * res:.12g}")
        rounded = max(float(scale_widget.cget('from')), min(float(scale_widget.cget('to')), rounded))
        target = int(rounded) if isinstance(var, tk.IntVar) else rounded
        if var.get() != target:
            var.set(target)
        refresh_entry()
        if cb:
            cb(rounded)
        on_change()
    scale_widget = tk.Scale(slider_area, from_=lo, to=hi, resolution=-1, orient=tk.HORIZONTAL,
                            variable=slider_var, digits=12, length=80, showvalue=False, command=changed)
    scale_widget.grid(row=1, column=1, sticky="ew")
    tk.Button(slider_area, text="▶", width=2,
              command=lambda: _nudge(var, +res, float(scale_widget.cget('from')), float(scale_widget.cget('to')), cb, on_change=on_change)).grid(row=1, column=2)
    separator = tk.Frame(parent, height=1, bg="#cccccc")
    separator.pack(fill=tk.X, pady=2)
    scale_widget.value_entry = value_entry
    scale_widget.control_row = row
    scale_widget.control_separator = separator
    scale_widget.control_binding = (var, res, cb)
    return scale_widget


def disclosure(parent, command):
    arrow = tk.Label(parent, font=("TkDefaultFont", 30), padx=0, pady=0,
                     cursor="hand2", takefocus=True)
    for event in ("<ButtonRelease-1>", "<space>", "<Return>"):
        arrow.bind(event, lambda _: command())
    arrow.pack(side=tk.LEFT, padx=(0, 2), pady=(0, 4))
    return arrow


def scrollable(window, screen_w, screen_h, top_y):
    """Create a vertically scrolling frame that fits its content."""
    outer = tk.Frame(window)
    outer.pack(fill=tk.BOTH, expand=True)
    scroll = tk.Scrollbar(outer)
    area = tk.Canvas(outer, highlightthickness=0, yscrollcommand=scroll.set)
    area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scroll.config(command=area.yview)

    def _scroll_visibility(first, last):
        scroll.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            scroll.pack_forget()
        elif not scroll.winfo_manager():
            scroll.pack(side=tk.RIGHT, fill=tk.Y, before=area)
    area.config(yscrollcommand=_scroll_visibility)
    frame = tk.Frame(area, padx=8, pady=6)
    item = area.create_window(0, 0, window=frame, anchor="nw")

    def fit_content(_):
        area.config(scrollregion=area.bbox("all"))
        window.maxsize(screen_w, max(120, min(frame.winfo_reqheight(), screen_h - top_y - 40)))
    frame.bind("<Configure>", fit_content)
    area.bind("<Configure>", lambda event: area.itemconfig(item, width=event.width))

    bind_wheel(window, lambda event: area.yview_scroll(wheel_units(event), "units"))
    return frame
