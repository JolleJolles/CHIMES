"""Configure accessible zones and stationary resources using shared drawing tools."""
import copy
import tkinter as tk
import numpy as np
from tkinter import ttk, messagebox
from chimesim.core.environment_features import EnvironmentFeatures, ZONE_TRAITS, validate_features


class EnvironmentPanel:
    def __init__(self, parent, environment, pause, redraw, save, editor, *, drawing_tools, structure_tools, slider, structure_settings, structures_allowed, scrollable, model_kind):
        self.parent, self.environment, self.pause, self.redraw, self.save = parent, environment, pause, redraw, save
        self.editor = editor
        self.slider = slider
        self.structure_settings = structure_settings
        self.structures_allowed = structures_allowed
        self.scrollable = scrollable
        self.model_kind = model_kind
        self.drawing_tools = drawing_tools
        self.structure_tools = structure_tools
        self.structure_options = None
        self.target = tk.StringVar(value='Structures')
        self.zone_index = 0
        self.window = None
        self.selected = tk.IntVar(value=1)
        self.resource_placement = tk.BooleanVar(value=False)
        self.resource_values = {}
        self.resource_scale_entries = {}
        self.resource_types = None
        self.random_count = tk.IntVar(value=5)
        row = tk.Frame(parent)
        row.pack(fill=tk.X)
        ttk.Combobox(row, textvariable=self.target, values=('Structures','Zones','Resources'), state='readonly', width=12).pack(side=tk.LEFT)
        tk.Button(row, text='Configure…', command=lambda: self.show(self.target.get())).pack(side=tk.LEFT)
        self.target.trace_add('write', self.changed_target)

    def changed_target(self, *_):
        self.editor.mode.set('Off')
        self.editor.select('Off')
        self.resource_placement.set(False)
        self.structure_tools.pack_forget()
        self.drawing_tools.pack_forget()
        if self.structure_options is not None:
            self.structure_options.pack_forget()
        if self.target.get() == "Structures" and self.structures_allowed():
            self.structure_tools.pack(fill=tk.X)
            if self.structure_options is not None:
                self.structure_options.pack(fill=tk.X)
        if self.target.get() == "Zones" or (self.target.get() == "Structures" and self.structures_allowed()):
            self.drawing_tools.pack(fill=tk.X)
        self.editor.set_fill_available(self.target.get() == "Structures")
        if self.window is not None and self.window.winfo_exists():
            self.open()

    def shapes(self):
        env = self.environment()
        if self.target.get() == 'Zones':
            return env.features.zones[self.zone_index]['shapes'] if env.features.zones else []
        return env.wall_shapes

    def commit_zones(self, shapes):
        env = self.environment()
        zones = copy.deepcopy(env.features.zones)
        if not zones:
            zones.append({})
        zones[self.zone_index]['shapes'] = shapes
        self.replace(zones, env.features.resources)
        if self.window is not None and self.window.winfo_exists():
            self.open()

    def replace(self, zones, resources):
        env = self.environment()
        previous = env.features
        updated = EnvironmentFeatures(env, zones, resources)
        unmatched = list(range(len(previous.resources)))
        for i, resource in enumerate(updated.resources):
            match = next((j for j in unmatched if resource["position"] == previous.resources[j]["position"] and resource["quantity"] == previous.resources[j]["quantity"]), None)
            if match is not None:
                updated.remaining[i] = previous.remaining[match]
                unmatched.remove(match)
        env.features = updated
        self.redraw()
        self.save()

    def open(self):
        kind = self.target.get()
        if self.window is None or not self.window.winfo_exists():
            self.window = tk.Toplevel(self.parent.winfo_toplevel())
            if self.window.tk.call('tk','windowingsystem') == 'aqua':
                self.window.configure(menu=self.parent.winfo_toplevel().cget('menu'))
            self.window.protocol('WM_DELETE_WINDOW', self.hide)
        window = self.window
        for child in window.winfo_children():
            child.destroy()
        window.title(kind)
        self.resource_values = {}
        self.resource_scale_entries = {}
        self.resource_types = None
        if kind == 'Structures':
            if not self.structures_allowed():
                tk.Label(window,text='Select All parameter options to use solid structures with this model.').pack(padx=8,pady=8)
                return
            for label, variable, lo, hi, resolution, callback in self.structure_settings():
                self.slider(window, label, variable, lo, hi, resolution, callback)
            tk.Label(window,text='Positive strength repels; negative attracts. Structures remain solid.').pack(padx=8,pady=5)
            return
        env = self.environment()
        items = env.features.zones if kind == 'Zones' else env.features.resources
        self.selected.set(min(max(1, self.selected.get()), max(1,len(items))))
        row = tk.Frame(window); row.pack(fill=tk.X,padx=8,pady=5)
        tk.Label(row,text='Zone' if kind == 'Zones' else 'Resource').pack(side=tk.LEFT)
        selector = ttk.Combobox(row, textvariable=self.selected, values=list(range(1,len(items)+1)), state='readonly',width=4)
        selector.pack(side=tk.LEFT)
        selector.bind('<<ComboboxSelected>>', lambda _: window.after_idle(self.open))
        tk.Button(row,text='Add',command=self.add).pack(side=tk.LEFT)
        tk.Button(row,text='Remove',command=self.remove).pack(side=tk.LEFT)
        if kind == 'Resources':
            tk.Checkbutton(window,text='Place resource by click',variable=self.resource_placement).pack(anchor='w',padx=8)
            placement = tk.Frame(window); placement.pack(fill=tk.X,padx=8)
            tk.Spinbox(placement,from_=1,to=1000,textvariable=self.random_count,width=5).pack(side=tk.LEFT)
            tk.Button(placement,text='Place randomly',command=lambda: self.place_random(self.random_count.get())).pack(side=tk.LEFT)
        else:
            tk.Label(window,text='Select a drawing tool in Controls to draw the selected zone.').pack(anchor='w',padx=8)
        if not items and kind == "Zones":
            return
        index = self.selected.get()-1
        if kind == "Zones":
            self.editor.cancel()
            self.zone_index = index
        if items:
            item = items[index]
        else:
            _, defaults = validate_features([], [{"position": [.5, .5]}])
            item = defaults[0]
        values = {}
        draft_entries = []
        gradient=tk.BooleanVar(value=item.get('gradient',False));flip=tk.BooleanVar(value=item.get('flip',False))
        show_edges=tk.BooleanVar(value=item.get('show_edges',True))
        if kind == 'Zones':
            kind_id = self.model_kind()
            if kind_id == "boids":
                available = {"speed_scale", "r_a", "separation_weight", "alignment_weight", "cohesion_weight"}
            elif kind_id == "vicsek":
                available = {"speed_scale", "noise", "r_a"}
            elif kind_id == "couzin2005":
                available = {"speed_scale", "noise", "max_turn", "r_r", "r_a"}
            else:
                available = {"speed_scale", "noise", "max_turn", "r_r", "r_o", "r_a"}
            fields = [(k, label+' ×') for k, label in ZONE_TRAITS.items() if k in available]
            fields += [('gradient_radius', 'Gradient width'), ('radius', 'Zone response radius'),
                       ('strength', 'Zone steering strength')]
        else:
            fields = [('radius','Response radius'), ('strength','Strength (+ repel, − attract)'),
                       ('quantity','Capacity (0 = unlimited)'), ('consume_radius','Consumption radius'),
                       ('consumption','Consumption / agent / step'), ('replenishment','Replenishment / step')]
        body = self.scrollable(window) if kind == "Zones" else window
        for key,label in fields:
            value = item.get('multipliers', {}).get(key, 1.) if key in ZONE_TRAITS else item[key]
            var = tk.DoubleVar(value=value)
            if kind == 'Zones' and key == fields[0][0]:
                tk.Label(body, text='Local parameter multipliers', font=('TkDefaultFont',12,'bold')).pack(anchor='w', padx=8)
            if kind == 'Zones' and key == 'gradient_radius':
                tk.Label(body, text='Gradient outside the zone', font=('TkDefaultFont',12,'bold')).pack(anchor='w', padx=8, pady=(8,0))
            if kind == 'Zones' and key == 'radius':
                tk.Label(body, text='Optional zone attraction / repulsion', font=('TkDefaultFont',12,'bold')).pack(anchor='w', padx=8, pady=(8,0))
            if key in ZONE_TRAITS or key in {'radius','strength','gradient_radius'}:
                low = min(-20.,value) if key == 'strength' else 0.
                high = max(20.,value) if key == 'strength' else max(5.,value) if key in ZONE_TRAITS else max(1000.,value)
                scale = self.slider(body,label,var,low,high,.05 if key in ZONE_TRAITS else .5 if key=='strength' else 1.)
                draft_entries.append(scale.value_entry)
                if kind == "Resources":
                    self.resource_scale_entries[key] = scale.value_entry
            else:
                row=tk.Frame(body);row.pack(fill=tk.X,padx=8,pady=2)
                tk.Label(row,text=label).pack(side=tk.LEFT)
                tk.Entry(row,textvariable=var,width=9).pack(side=tk.RIGHT)
            values[key]=var
            if kind == "Zones" and key == "gradient_radius":
                tk.Checkbutton(body,text="Extend multipliers outside zone",variable=gradient).pack(anchor="w",padx=8)
                tk.Checkbutton(body,text="Flip gradient",variable=flip).pack(anchor="w",padx=8)
                tk.Checkbutton(body,text="Show gradient edges",variable=show_edges).pack(anchor="w",padx=8)
        if kind=='Zones':
            tk.Label(body, text='Negative strength attracts agents into the zone; positive strength drives them away, including from inside. Zero leaves only the parameter multipliers.',
                     wraplength=320, justify=tk.LEFT).pack(anchor='w', padx=8)
        types=tk.StringVar(value=','.join(item.get('types',[])))
        if kind=='Resources':
            row=tk.Frame(window);row.pack(fill=tk.X,padx=8);tk.Label(row,text='Agent types (blank = all)').pack(side=tk.LEFT);tk.Entry(row,textvariable=types,width=12).pack(side=tk.RIGHT)
        if kind == 'Resources':
            self.resource_values = values
            self.resource_types = types
            tk.Label(window, text='New resources use the values entered below the placement controls.',
                     wraplength=320, justify=tk.LEFT).pack(anchor='w', padx=8)

        def apply(all_resources=False):
            try:
                current = self.environment().features
                zones, resources = copy.deepcopy(current.zones), copy.deepcopy(current.resources)
                if kind == 'Resources':
                    template = self.resource_template()
                    targets = resources if all_resources else resources[index:index+1]
                    for resource in targets:
                        resource.update(template)
                else:
                    for entry in draft_entries:
                        entry.commit_value()
                    candidate = zones[index]
                    for key, var in values.items():
                        if key in ZONE_TRAITS:
                            candidate['multipliers'][key] = float(var.get())
                        else:
                            candidate[key] = float(var.get())
                    if candidate['strength'] != 0 and candidate['radius'] == 0:
                        raise ValueError('Set a positive response radius to enable zone attraction or repulsion.')
                    candidate.update(gradient=gradient.get(), flip=flip.get(), show_edges=show_edges.get())
                self.replace(zones, resources)
            except (ValueError, TypeError, tk.TclError) as exc:
                messagebox.showerror('Invalid environment settings', str(exc), parent=window)

        actions = tk.Frame(body)
        actions.pack(anchor='e', padx=8, pady=5)
        if kind == 'Resources':
            tk.Button(actions, text='Apply to all', command=lambda: apply(True),
                      state=tk.NORMAL if items else tk.DISABLED).pack(side=tk.LEFT, padx=4)
        tk.Button(actions, text='Apply', command=apply,
                  state=tk.NORMAL if items else tk.DISABLED).pack(side=tk.LEFT)

    def show(self, kind):
        """Open the requested environment editor from the window menu."""
        if self.target.get() != kind:
            self.target.set(kind)
        if self.window is None or not self.window.winfo_exists():
            self.open()
        self.window.deiconify()
        self.window.lift()
        self.window.focus_set()

    def hide(self):
        """Hide the environment editor and stop object placement."""
        self.resource_placement.set(False)
        self.editor.mode.set('Off')
        self.editor.select('Off')
        if self.window is not None and self.window.winfo_exists():
            self.window.withdraw()

    def resource_template(self):
        """Read and validate the currently edited resource settings for placement."""
        for entry in self.resource_scale_entries.values():
            entry.commit_value()
        template = {key: float(var.get()) for key, var in self.resource_values.items()}
        if self.resource_types is not None:
            template['types'] = [name.strip() for name in self.resource_types.get().split(',') if name.strip()]
        _, resources = validate_features([], [{**template, 'position': [.5, .5]}])
        resources[0].pop('position')
        return resources[0]

    def place_random(self, count):
        self.pause()
        env = self.environment()
        resources = copy.deepcopy(env.features.resources)
        try:
            if not 1 <= count <= 1000:
                raise ValueError("Resource count must be between 1 and 1000")
            template = self.resource_template()
        except (ValueError, TypeError, tk.TclError) as exc:
            messagebox.showerror("Invalid resource settings", str(exc), parent=self.window)
            return
        positions = env.sample_positions(count, np.random.default_rng())
        for point in positions:
            resources.append({**template, 'position': (point / [env.width,env.height]).tolist()})
        self.replace(env.features.zones,resources)
        self.selected.set(len(resources))
        self.open()

    def add(self):
        env=self.environment();zones,resources=copy.deepcopy(env.features.zones),copy.deepcopy(env.features.resources)
        if self.target.get()=='Zones':
            zones.append({});self.selected.set(len(zones))
        else:
            try:
                template = self.resource_template()
            except (ValueError, TypeError, tk.TclError) as exc:
                messagebox.showerror('Invalid resource settings', str(exc), parent=self.window)
                return
            resources.append({**template, 'position': [.5,.5]})
            self.selected.set(len(resources))
        self.replace(zones,resources);self.open()

    def remove(self):
        env=self.environment();zones,resources=copy.deepcopy(env.features.zones),copy.deepcopy(env.features.resources)
        items=zones if self.target.get()=='Zones' else resources
        if items:items.pop(self.selected.get()-1)
        self.zone_index=0
        self.replace(zones,resources);self.open()

    def place(self,event):
        if self.target.get()!='Resources' or not self.resource_placement.get():return
        scale, ox, oy = self.editor.transform()
        env = self.environment()
        if not (ox <= event.x < ox + env.width * scale and oy <= event.y < oy + env.height * scale):
            return "break"
        self.pause()
        point=self.editor.point(event)
        features=self.environment().features
        resources=copy.deepcopy(features.resources)
        try:
            template = self.resource_template()
        except (ValueError, TypeError, tk.TclError) as exc:
            messagebox.showerror("Invalid resource settings", str(exc), parent=self.window)
            return "break"
        resources.append({**template,'position':point})
        self.replace(features.zones,resources)
        self.selected.set(len(resources));self.open()
        return 'break'
