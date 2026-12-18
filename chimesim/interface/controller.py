"""User-selected controls, backed by the same Tk variables as the main UI."""
import tkinter as tk
from tkinter import ttk
from chimesim.interface.widgets import choice


class CustomController:
    def __init__(self, window, body, selected, on_change, labels=None):
        self.window = window
        self.selected = list(selected)
        self.labels = dict(labels or {})
        self.on_change = on_change
        self.controls = {}
        self.dialog = None
        self.mirrors = []
        bar = tk.Frame(body)
        bar.pack(fill=tk.X)
        tk.Button(bar, text="Configure…", command=self.configure).pack(side=tk.RIGHT)
        self.content = tk.Frame(body)
        self.content.pack(fill=tk.BOTH, expand=True)

    def register(self, key, label, build):
        self.controls[key] = (label, build)

    def refresh(self):
        for child in self.content.winfo_children():
            child.destroy()
        self.mirrors.clear()
        if not self.selected:
            tk.Label(self.content, text="Choose controls using Configure…", anchor="w").pack(fill=tk.X)
        for key in self.selected:
            item = self.controls.get(key)
            if item is None:
                tk.Label(self.content, text=f"{self.labels.get(key, key)} (unavailable in this model or population)",
                         wraplength=250, fg="#777777", justify=tk.LEFT).pack(anchor="w")
            else:
                label, build = item
                build(self.content, self.labels.get(key, label))
        if self.dialog is not None and self.dialog.winfo_exists():
            self.update_lists()

    def configure(self):
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        self.dialog = dialog = tk.Toplevel(self.window)
        dialog.title("Configure custom controller")
        if dialog.tk.call("tk", "windowingsystem") == "aqua":
            dialog.configure(menu=self.window.cget("menu"))
        dialog.geometry("700x440")
        dialog.minsize(480, 300)
        dialog.transient(self.window)
        self.search = tk.StringVar(master=dialog)
        search_row = tk.Frame(dialog, padx=8, pady=8)
        search_row.pack(fill=tk.X)
        tk.Label(search_row, text="Search controls").pack(side=tk.LEFT)
        entry = ttk.Entry(search_row, textvariable=self.search)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        lists = tk.Frame(dialog, padx=8)
        lists.pack(fill=tk.BOTH, expand=True)
        lists.columnconfigure(0, weight=1)
        lists.columnconfigure(2, weight=1)
        lists.rowconfigure(1, weight=1)
        for column, title in ((0, "Available controls"), (2, "Selected controls")):
            tk.Label(lists, text=title, anchor="w").grid(row=0, column=column, sticky="ew")

        def make_list(column):
            frame = tk.Frame(lists)
            frame.grid(row=1, column=column, sticky="nsew")
            scrollbar = ttk.Scrollbar(frame)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            box = tk.Listbox(frame, exportselection=False, yscrollcommand=scrollbar.set)
            box.pack(fill=tk.BOTH, expand=True)
            scrollbar.config(command=box.yview)
            return box
        self.available = make_list(0)
        self.chosen = make_list(2)
        buttons = tk.Frame(lists, padx=5)
        buttons.grid(row=1, column=1)
        for label, action in (("Add →", self.add), ("← Remove", self.remove),
                              ("↑ Up", lambda: self.move(-1)), ("↓ Down", lambda: self.move(1))):
            ttk.Button(buttons, text=label, command=action).pack(fill=tk.X, pady=3)
        label_row = tk.Frame(dialog, padx=8, pady=6)
        label_row.pack(fill=tk.X)
        tk.Label(label_row, text="Display label").pack(side=tk.LEFT)
        self.label_text = tk.StringVar(master=dialog)
        self.label_entry = ttk.Entry(label_row, textvariable=self.label_text)
        self.label_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        self.label_apply = ttk.Button(label_row, text="Apply", command=self.apply_label)
        self.label_apply.pack(side=tk.LEFT)
        self.label_reset = ttk.Button(label_row, text="Reset label", command=self.reset_label)
        self.label_reset.pack(side=tk.LEFT, padx=(4, 0))
        self.label_entry.bind("<Return>", lambda _: self.apply_label())
        self.chosen.bind("<<ListboxSelect>>", lambda _: self.update_label_editor())

        def finish():
            self.apply_label()
            dialog.destroy()
        ttk.Button(dialog, text="Done", command=finish).pack(anchor="e", padx=8, pady=8)
        self.available.bind("<Double-Button-1>", lambda _: self.add())
        self.chosen.bind("<Double-Button-1>", lambda _: self.remove())
        self.search.trace_add("write", lambda *_: self.update_lists())
        self.update_lists()
        entry.focus_set()

    def update_lists(self):
        selection = self.chosen.curselection()
        query = self.search.get().casefold().split()
        self.available_keys = [key for key, (label, _) in self.controls.items()
                               if key not in self.selected and all(word in (label + " " + key).casefold() for word in query)]
        self.available.delete(0, tk.END)
        for key in self.available_keys:
            self.available.insert(tk.END, self.controls[key][0])
        self.chosen.delete(0, tk.END)
        for key in self.selected:
            label = self.labels.get(key, self.controls.get(key, (key, None))[0])
            self.chosen.insert(tk.END, label if key in self.controls else label + " (unavailable)")
        if selection and selection[0] < len(self.selected):
            self.chosen.selection_set(selection[0])
        self.update_label_editor()

    def update_label_editor(self):
        selection = self.chosen.curselection()
        state = "normal" if selection else "disabled"
        for widget in (self.label_entry, self.label_apply, self.label_reset):
            widget.configure(state=state)
        if selection:
            key = self.selected[selection[0]]
            self.label_text.set(self.labels.get(key, self.controls.get(key, (key, None))[0]))
        else:
            self.label_text.set("")

    def apply_label(self):
        selection = self.chosen.curselection()
        if selection:
            key = self.selected[selection[0]]
            label = self.label_text.get().strip()
            original = self.controls.get(key, (key, None))[0]
            if label and label != original:
                self.labels[key] = label
                self.changed(selection[0])
            else:
                self.reset_label()

    def reset_label(self):
        selection = self.chosen.curselection()
        if selection:
            self.labels.pop(self.selected[selection[0]], None)
            self.changed(selection[0])

    def changed(self, index=None):
        self.refresh()
        if index is not None and self.selected:
            self.chosen.selection_clear(0, tk.END)
            self.chosen.selection_set(min(index, len(self.selected) - 1))
            self.update_label_editor()
        self.on_change()

    def add(self):
        selection = self.available.curselection()
        if selection:
            self.selected.append(self.available_keys[selection[0]])
            self.changed(len(self.selected) - 1)

    def remove(self):
        selection = self.chosen.curselection()
        if selection:
            key = self.selected.pop(selection[0])
            self.labels.pop(key, None)
            self.changed(selection[0])

    def move(self, offset):
        selection = self.chosen.curselection()
        if selection:
            old = selection[0]
            new = old + offset
            if 0 <= new < len(self.selected):
                self.selected[old], self.selected[new] = self.selected[new], self.selected[old]
                self.changed(new)

    def register_slider(self, key, label, source, slider_row):
        def build(parent, title):
            var, resolution, callback = source.control_binding
            mirror = slider_row(parent, title, var, float(source.cget('from')),
                                 float(source.cget('to')), resolution, callback)
            self.mirrors.append((source, mirror))
        self.register(key, label, build)

    def sync_scales(self):
        for source, mirror in self.mirrors:
            if not source.winfo_exists() or not mirror.winfo_exists():
                continue
            for option in ('from', 'to'):
                value = float(source.cget(option))
                if float(mirror.cget(option)) != value:
                    mirror.configure(**{option: value})

    def register_toggle(self, key, label, variable, command):
        def build(parent, title):
            tk.Checkbutton(parent, text=title, variable=variable, command=command,
                           wraplength=275, justify=tk.LEFT).pack(anchor="w")
        self.register(key, label, build)

    def register_choice(self, key, label, variable, options, command):
        def build(parent, title):
            tk.Label(parent, text=title, anchor="w").pack(fill=tk.X)
            choice(parent, variable, *options, command=command).pack(fill=tk.X)
        self.register(key, label, build)
