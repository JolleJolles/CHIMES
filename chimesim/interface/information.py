"""Render live collective-metric plots and trait colour legends.

The interactive session supplies sampled observations and plot selections.
This renderer only draws them; scientific computations live in analysis.metrics.
"""
import math
from chimesim.interface.positions import POSITION_HISTORY_TITLE


def draw_information(info_canvas, agent_types, step, fps, values, info_history,
                     cluster_state, plot_choices, plot_titles, colour_mode):
    """Draw one view of the metric history and current values."""
    info_canvas.create_text(12,12,anchor='nw',text=f"Step {step:,}    {fps:.0f} fps",
                            font=('TkDefaultFont',16,'bold'))
    y=48
    for name, atype in agent_types.items():
        pol, nnd, speed, milling = values[name]
        milling_text = f"{milling:.2f}" if math.isfinite(milling) else "—"
        pol_text = f"{pol:.2f}" if math.isfinite(pol) else "—"
        nnd_text = f"{nnd:.1f}" if math.isfinite(nnd) else "—"
        info_canvas.create_text(12, y, anchor="nw", fill=atype.color,
                                text=f"{name}:  P {pol_text}   NND {nnd_text}   Speed {speed:.2f}   M {milling_text}",
                                font=("TkDefaultFont", 11))
        y += 25
    plot_width = max(220, info_canvas.winfo_width() - 65)
    first_step = info_history[0][0]
    last_step = max(first_step + 1, info_history[-1][0])
    for metric, key in enumerate(("polarisation", "cohesion", "speed", "milling")):
        if not plot_choices[key]:
            continue
        title = plot_titles[key]
        info_canvas.create_text(12, y, anchor="nw", text=title, font=("TkDefaultFont", 12, "bold"), tags="milling-title" if metric==3 else "metric-title")
        y += 28
        left, bottom, height = 45, y + 85, 85
        maximum = 1. if metric in (0,3) else max(
            (v[name][metric] for _, v in info_history for name in agent_types if name in v and math.isfinite(v[name][metric])), default=1.)
        maximum = max(maximum, 1e-6)
        info_canvas.create_line(left, y, left, bottom, left + plot_width, bottom, fill="#bbbbbb")
        info_canvas.create_text(left - 5, y, anchor="e", text=f"{maximum:.2g}", fill="#777777")
        info_canvas.create_text(left - 5, bottom, anchor="e", text="0", fill="#777777")
        for name, atype in agent_types.items():
            segment = []
            for step, observed in info_history:
                if name not in observed or not math.isfinite(observed[name][metric]):
                    if len(segment) >= 4:
                        info_canvas.create_line(*segment, fill=atype.color, width=2, tags="milling" if metric==3 else "history")
                    segment = []
                    continue
                segment.extend((left + plot_width * (step - first_step) / (last_step - first_step),
                                bottom - height * observed[name][metric] / maximum))
            if len(segment) >= 4:
                info_canvas.create_line(*segment, fill=atype.color, width=2, tags="milling" if metric==3 else "history")
        info_canvas.create_text(left, bottom + 5, anchor="nw", text=str(first_step), fill="#777777")
        info_canvas.create_text(left + plot_width, bottom + 5, anchor="ne",
                                text=str(info_history[-1][0]), fill="#777777")
        y = bottom + 32
    if plot_choices["spatial"]:
        info_canvas.create_text(12, y, anchor="nw", text=plot_titles["spatial"],
                                font=("TkDefaultFont", 12, "bold"))
        y += 28
        group_max = max(1, max(v.get("spatial", (0,))[0] for _, v in info_history))
        left, bottom = 45, y + 85
        info_canvas.create_line(left, y, left, bottom, left + plot_width, bottom, fill="#bbbbbb")
        info_canvas.create_text(left - 5, y, anchor="e", text=str(group_max), fill="#777777")
        info_canvas.create_text(left - 5, bottom, anchor="e", text="0", fill="#777777")
        points = []
        for step, observed in info_history:
            points.extend((left + plot_width * (step - first_step) / (last_step - first_step),
                           bottom - 85 * observed.get("spatial", (0,))[0] / group_max))
        if len(points) >= 4:
            info_canvas.create_line(*points, fill="#444444", width=2, tags="clusters")
        info_canvas.create_text(left, bottom + 5, anchor="nw", text=str(first_step), fill="#777777")
        info_canvas.create_text(left + plot_width, bottom + 5, anchor="ne", text=str(info_history[-1][0]), fill="#777777")
        y = bottom + 28
        info_canvas.create_text(12, y, anchor="nw", text=f"Adjust grouping in {POSITION_HISTORY_TITLE}.",
                                fill="#777777")
        y += 18
    info_canvas.create_text(12, y, anchor="nw",
                            text=f"Groups: {cluster_state['groups']}   Isolated: {cluster_state['isolated']}   Link: {cluster_state['link_distance']:.1f}",
                            fill="#777777")
    y += 30
    # Keep colour legends for heterogeneous types without repeating population counts.
    for name, atype in agent_types.items():
        if not atype.has_colorbar or colour_mode != "Trait colours":
            continue
        label = getattr(atype, "_color_label", None) or atype.color_by
        info_canvas.create_text(12, y, anchor="nw", text=f"{name}: {label.replace('_', ' ')}")
        y += 20
        for i, colour in enumerate(atype._colorbar):
            info_canvas.create_rectangle(12 + i * 5, y, 17 + i * 5, y + 10, fill=colour, outline="")
        y += 16
        factor = 180 / math.pi if atype.color_by in {"max_turn", "noise"} else 1.
        info_canvas.create_text(12, y, anchor="nw", text=f"{atype._dist_min * factor:.3g}")
        info_canvas.create_text(252, y, anchor="ne", text=f"{atype._dist_max * factor:.3g}")
        y += 25
    info_canvas.config(scrollregion=(0, 0, max(300, info_canvas.winfo_width()), y + 12))
