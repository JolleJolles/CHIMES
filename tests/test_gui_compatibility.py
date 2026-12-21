"""Opt-in real-Tk compatibility checks (use Xvfb on headless Linux)."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class WindowCleanupTests(unittest.TestCase):
    def test_destruction_drains_events_without_reentering_mainloop(self):
        from unittest.mock import Mock
        try:
            from chimesim.interface.widgets import destroy_window
            from tkinter import TclError
        except ImportError:
            self.skipTest('Tk is not installed')
        root = Mock()
        root.tk.call.return_value = ('stale', 'pending')
        root.after_cancel.side_effect = [TclError('already cancelled'), None]
        root.tk.dooneevent.side_effect = [1, 1, 0]
        destroy_window(root)
        root.destroy.assert_called_once()
        self.assertEqual(root.after_cancel.call_count, 2)
        self.assertEqual(root.tk.dooneevent.call_count, 3)
        root.mainloop.assert_not_called()

    def test_destruction_cancels_single_timer_returned_as_tcl_string(self):
        from unittest.mock import Mock
        from chimesim.interface.widgets import destroy_window
        root = Mock()
        root.tk.call.return_value = 'after#1'
        root.tk.splitlist.return_value = ('after#1',)
        root.tk.dooneevent.return_value = 0
        destroy_window(root)
        root.after_cancel.assert_called_once_with('after#1')


@unittest.skipUnless(os.environ.get('CHIMESIM_GUI_TESTS') == '1', 'Set CHIMESIM_GUI_TESTS=1 with a graphical display')
class GUICompatibilityTests(unittest.TestCase):
    def test_session_recording_settings_visual_network_and_reopen(self):
        import tkinter as tk
        from tkinter import ttk
        import chimesim.interface.interactive as ui
        real_tk = tk.Tk
        errors, saved, roots = [], [], []

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)

            def factory(*args, **kwargs):
                root = real_tk(*args, **kwargs)
                roots.append(root)
                root.report_callback_exception = lambda kind, value, tb: (errors.append(value), root.quit())

                def exercise():
                    try:
                        widgets = list(descendants(root))
                        controls = next(w for w in widgets if isinstance(w, tk.Toplevel)
                                        and w.title() == 'Controls')
                        self.assertLess(controls.winfo_x(), 80)
                        self.assertLess(controls.winfo_y(), 100)
                        self.assertLess(root.winfo_y(), 100)
                        agent_panel = next(w for w in widgets if isinstance(w, tk.Toplevel)
                                           and w.title() == 'Agent type 1')
                        left_gap = root.winfo_x() - (controls.winfo_x() + controls.winfo_width())
                        right_gap = agent_panel.winfo_x() - (root.winfo_x() + root.winfo_width())
                        self.assertGreaterEqual(left_gap, 0)
                        self.assertGreaterEqual(right_gap, 0)
                        self.assertLessEqual(abs(left_gap - right_gap), 3)
                        buttons = {w.cget('text'): w for w in widgets if isinstance(w, tk.Button)}
                        checks = {w.cget('text'): w for w in widgets if isinstance(w, tk.Checkbutton)}
                        # Opposite steering choices are exclusive; capture is independent.
                        checks['Pursues A2'].invoke()
                        checks['Flees A2'].invoke()
                        self.assertFalse(root.getvar(checks['Pursues A2'].cget('variable')))
                        checks['Flees A2'].invoke()
                        checks['Captures A2'].invoke()
                        self.assertTrue(root.getvar(checks['Captures A2'].cget('variable')))
                        checks['Captures A2'].invoke()
                        canvas=next(w for w in widgets if isinstance(w,tk.Canvas) and w.master is root)
                        cursor = next(w for w in widgets if isinstance(w, ttk.Combobox)
                                      and tuple(w.cget('values')) == ('Off', 'Repel', 'Attract'))
                        def select_cursor(mode):
                            cursor.set(mode)
                            cursor.event_generate('<<ComboboxSelected>>')
                            root.update_idletasks()

                        def close_and_reopen(title, label):
                            window = next(w for w in widgets if isinstance(w, tk.Toplevel)
                                          and w.title() == title)
                            root.tk.call(window.protocol('WM_DELETE_WINDOW'))
                            self.assertEqual(window.state(), 'withdrawn')
                            menu = root.nametowidget(root.cget('menu'))
                            windows = root.nametowidget(menu.entrycget('Windows', 'menu'))
                            windows.invoke(label)
                            root.update_idletasks()
                            self.assertEqual(window.state(), 'normal')

                        close_and_reopen('Agent type 2', 'Agents: A2')
                        self.assertIn('A2', saved[-1]['agents'])
                        close_and_reopen('Controls', 'Controls')
                        information = next(w for w in widgets if isinstance(w, tk.Toplevel)
                                           and w.title() == 'Live group metrics')
                        info_canvas = next(w for w in descendants(information) if isinstance(w, tk.Canvas))
                        speed_plot = next(w for w in descendants(information) if isinstance(w, tk.Checkbutton)
                                          and w.cget('text') == 'Speed')
                        def plot_titles():
                            return {info_canvas.itemcget(item, 'text') for item in info_canvas.find_all()
                                    if info_canvas.type(item) == 'text'}
                        self.assertIn('Mean speed', plot_titles())
                        speed_plot.invoke()
                        self.assertNotIn('Mean speed', plot_titles())
                        self.assertIn('Polarisation (largest group)', plot_titles())
                        self.assertFalse(saved[-1]['information_plots']['speed'])
                        speed_plot.invoke()
                        self.assertIn('Mean speed', plot_titles())
                        select_cursor('Repel')
                        root.update_idletasks()
                        canvas.event_generate('<Enter>',x=canvas.winfo_width()//2,y=canvas.winfo_height()//2)
                        canvas.event_generate('<Motion>',x=canvas.winfo_width()//2,y=canvas.winfo_height()//2,state=0,warp=True)
                        root.update_idletasks()
                        self.assertTrue(canvas.find_withtag('mouse-predator'))
                        canvas.event_generate('<Leave>')
                        self.assertFalse(canvas.find_withtag('mouse-predator'))
                        select_cursor('Off')
                        size_label=next(w for w in widgets if isinstance(w,tk.Label) and w.cget('text')=='Body size ×')
                        size_scale=next(w for w in descendants(size_label.master) if isinstance(w,tk.Scale))
                        size_scale.set(1.5)
                        select_cursor('Repel')
                        root.update_idletasks()
                        canvas.event_generate('<Enter>',x=canvas.winfo_width()//2,y=canvas.winfo_height()//2)
                        canvas.event_generate('<Motion>',x=canvas.winfo_width()//2,y=canvas.winfo_height()//2,state=0,warp=True)
                        root.update_idletasks()
                        buttons['Start recording'].invoke()
                        buttons['Start'].invoke()
                        self.assertIs(buttons['Fit arena'].winfo_toplevel(), root)
                        arena = canvas.coords(canvas.find_withtag('arena')[0])
                        buttons['+'].invoke()
                        zoomed = canvas.coords(canvas.find_withtag('arena')[0])
                        self.assertGreater(zoomed[2] - zoomed[0], arena[2] - arena[0])
                        buttons['Fit arena'].invoke()
                        self.assertEqual(canvas.coords(canvas.find_withtag('arena')[0]), arena)
                        checks['Show visual neighbours (directed)'].invoke()
                        checks['Show live group metrics'].invoke()
                        checks['Show within-group position history'].invoke()
                        root.after(350, open_selector)
                    except BaseException as exc:
                        errors.append(exc)
                        root.quit()

                def open_selector():
                    try:
                        widgets=list(descendants(root))
                        window=next(w for w in widgets if isinstance(w,tk.Toplevel) and w.title()=='Within-group position history')
                        selector=next(w for w in descendants(window) if isinstance(w,ttk.Combobox) and 'All types' in w.cget('values'))
                        selector.tk.call('ttk::combobox::Post',selector._w)
                        root.after(100,lambda: select_agent(selector))
                    except BaseException as exc:
                        errors.append(exc);root.quit()

                def select_agent(selector):
                    try:
                        popup=str(selector.tk.call('ttk::combobox::PopdownWindow',selector._w))
                        listbox=popup+'.f.l'
                        selector.tk.call(listbox,'selection','clear',0,'end')
                        selector.tk.call(listbox,'selection','set',1)
                        selector.tk.call('ttk::combobox::LBSelected',listbox)
                        root.after(150,lambda: check_selection(selector))
                    except BaseException as exc:
                        errors.append(exc);root.quit()

                def check_selection(selector):
                    try:
                        self.assertEqual(selector.get(),'A1')
                        self.assertFalse(ui.popup_active(root))
                        root.after(900,finish)
                    except BaseException as exc:
                        errors.append(exc);root.quit()

                def finish():
                    try:
                        widgets = list(descendants(root))
                        buttons = {w.cget('text'): w for w in widgets if isinstance(w, tk.Button)}
                        canvas = next(w for w in widgets if isinstance(w, tk.Canvas) and w.master is root)
                        buttons['Pause'].invoke()
                        self.assertTrue(canvas.find_withtag('agents'))
                        information=next(w for w in widgets if isinstance(w,tk.Toplevel) and w.title()=='Live group metrics')
                        self.assertTrue(information.winfo_ismapped())
                        self.assertGreaterEqual(information.winfo_width(),340)
                        self.assertGreaterEqual(information.winfo_height(),280)
                        info_canvas=next(w for w in descendants(information) if isinstance(w,tk.Canvas))
                        self.assertTrue(info_canvas.find_withtag('milling-title'))
                        self.assertTrue(info_canvas.find_withtag('milling'))
                        self.assertFalse(ui.popup_active(root))
                        self.assertFalse(any(isinstance(w,tk.Toplevel) and w.title()=='Interaction zones' for w in widgets))
                        zone_window=next(w for w in widgets if isinstance(w,tk.Toplevel) and w.title()=='Agent type 1')
                        zone_canvas=next(w for w in descendants(zone_window) if isinstance(w,tk.Canvas) and w.find_withtag('example-agent'))
                        self.assertTrue(zone_canvas.winfo_ismapped())
                        self.assertTrue(zone_canvas.find_withtag('attraction'))
                        self.assertEqual(zone_canvas.type(zone_canvas.find_withtag('repulsion')[0]),'oval')
                        visual_toggle=next(w for w in descendants(zone_window) if isinstance(w,tk.Checkbutton) and w.cget('text')=='Show visual range outline (dashed)')
                        self.assertTrue(zone_canvas.find_withtag('visual-range'))
                        visual_toggle.invoke()
                        self.assertFalse(zone_canvas.find_withtag('visual-range'))
                        diagram_toggle = next(w for w in descendants(zone_window)
                                              if isinstance(w, tk.Checkbutton)
                                              and w.cget('text') == 'Show interaction zone diagram')
                        diagram_toggle.invoke()
                        self.assertFalse(zone_canvas.find_all())
                        self.assertFalse(saved[-1]['zone_panel']['types']['A1']['visible'])
                        diagram_toggle.invoke()
                        # Rebuilding type windows keeps each diagram's own preferences.
                        type_row = next(w.master for w in descendants(root) if isinstance(w, tk.Label)
                                        and w.cget('text') == 'Nr of agent types')
                        type_count = next(w for w in descendants(type_row) if isinstance(w, tk.Radiobutton))
                        arrows = {w.cget('text'): w for w in descendants(type_row) if isinstance(w, tk.Radiobutton)}
                        arrows['3'].invoke()
                        self.assertEqual(root.getvar(type_count.cget('variable')), '3')
                        arrows['2'].invoke()
                        self.assertEqual(root.getvar(type_count.cget('variable')), '2')
                        arrows['1'].invoke()
                        self.assertEqual(root.getvar(type_count.cget('variable')), '1')
                        count_label = next(w for w in descendants(root) if isinstance(w, tk.Label)
                                           and w.cget('text') == 'Nr of agents: [A1]')
                        count_scale = next(w for w in descendants(count_label.master)
                                           if isinstance(w, tk.Scale))
                        count_scale.value_entry.delete(0, tk.END)
                        count_scale.value_entry.insert(0, '6')
                        count_scale.value_entry.commit_value()
                        arrows['2'].invoke()
                        self.assertEqual(root.getvar(type_count.cget('variable')), '2')
                        first, second = (saved[-1]['agents'][name] for name in ('A1', 'A2'))
                        self.assertEqual(second['n_default'], 6)
                        self.assertNotEqual(first['color'], second['color'])
                        for key in ('size_multiplier', 'speed_scale', 'r_a', 'distributions', 'color_by', 'colormap'):
                            self.assertEqual(second[key], first[key], key)
                        root.update_idletasks()
                        rebuilt=next(w for w in descendants(root) if isinstance(w,tk.Toplevel) and w.title()=='Agent type 1')
                        visual_toggle=next(w for w in descendants(rebuilt) if isinstance(w,tk.Checkbutton) and w.cget('text')=='Show visual range outline (dashed)')
                        self.assertFalse(root.getvar(visual_toggle.cget('variable')))
                        buttons['Stop recording'].invoke()
                        buttons['Export recording…'].invoke()
                        unit_label = next(w for w in widgets if isinstance(w, tk.Label) and w.cget('text') == 'Unit')
                        unit_entry = next(w for w in reversed(unit_label.master.winfo_children())
                                          if isinstance(w, tk.Entry))
                        unit_entry.delete(0, tk.END)
                        unit_entry.insert(0, 'cm')
                        buttons['Save as…'].invoke()
                        import json
                        self.assertEqual(json.loads((target / 'settings.json').read_text())
                                         ['environment']['spatial_unit'], 'cm')
                        self.assertTrue((target / 'trajectory.csv').exists())
                        self.assertTrue((target / 'settings.json').exists())
                        import csv
                        with (target/'trajectory-mouse.csv').open() as source:
                            mouse=list(csv.DictReader(source))
                        with (target/'trajectory.csv').open() as source:
                            agents=list(csv.DictReader(source))
                        self.assertTrue(any(row['active']=='1' for row in mouse))
                        self.assertTrue(all(row['id']=='mouse' and row['group']=='mouse_predator' for row in mouse))
                        self.assertEqual({row['sample'] for row in mouse},{row['sample'] for row in agents})
                        self.assertEqual({row['step'] for row in mouse},{row['step'] for row in agents})
                        buttons['Exit'].invoke()
                    except BaseException as exc:
                        errors.append(exc)
                        root.quit()

                root.after(300, exercise)
                root.after(15000, lambda: (errors.append(TimeoutError('GUI session timed out')), root.quit()))
                return root

            def filename(**kwargs):
                return str(target / ('settings.json' if 'settings' in kwargs.get('title', '').lower() else 'trajectory.csv'))

            with patch.object(ui.tk, 'Tk', factory), patch.object(ui, '_save_settings', saved.append), \
                 patch.object(ui, 'display_preferences', return_value={}), \
                 patch.object(ui.filedialog, 'asksaveasfilename', filename):
                for _ in range(2):
                    ui.interactive(settings={'width': 300, 'height': 200, 'seed': 12, 'library_location':str(target/'library'),
                                     'agents': {'A1': {'n_default': 8, 'restricted':False}, 'A2': {'n_default': 2, 'restricted':False}}, 'repulsion_fov_deg':360, 'spawn_radius':20,
                                     'window_layout': {'general_movement': {'visible':False},
                                                       'controls': {'geometry':'460x320+170+210'},
                                                       'simulation': {'geometry':'440x340+480+210'},
                                                       'information': {'geometry':'1x1+99999+99999','visible':False},
                                                       'positions': {'geometry':'1x1+99999+99999','visible':False}},
                                     'wall_shapes': [{'kind': 'Rectangle', 'points': [[.45, .1], [.55, .35]]}]})
                    if errors:
                        raise errors[0]
                    root = roots[-1]
                    # Tk's interpreter survives root destruction, as in a kernel.
                    self.assertEqual(root.tk.call('info', 'commands', '.'), '')
                    self.assertIsNone(tk._default_root)
                    pending = root.tk.splitlist(root.tk.call('after', 'info'))
                    self.assertEqual(pending, (), repr([root.tk.call('after','info',item) for item in pending]))
            self.assertTrue(saved)
            self.assertEqual(saved[-1]['repulsion_fov_deg'],360)
            self.assertEqual(saved[-1]['spawn_radius'],20)
            self.assertEqual(saved[-1]['agents']['A1']['size_multiplier'],1.5)
            self.assertFalse(saved[-1]['window_layout']['information']['geometry'].startswith('1x1'))
            self.assertFalse(saved[-1]['window_layout']['positions']['geometry'].startswith('1x1'))


@unittest.skipUnless(os.environ.get('CHIMESIM_GUI_TESTS') == '1', 'Set CHIMESIM_GUI_TESTS=1 with a graphical display')
class SimulationSetupGUICompatibilityTests(unittest.TestCase):
    def test_public_simulate_gui_prefills_without_starting(self):
        import chimesim
        from chimesim.interface.batch_setup import SimulationSetup
        errors = []
        def factory(settings, conditions=None):
            app = SimulationSetup(settings=settings, conditions=conditions)
            def inspect():
                try:
                    self.assertEqual(app.values['n_reps'].get(), '7')
                    self.assertEqual(app.values['seed'].get(), '42')
                    self.assertEqual(app.agent_vars[0]['n_default'].get(), '6')
                    self.assertIsNone(app.worker)
                except BaseException as exc:
                    errors.append(exc)
                finally:
                    app.close()
            app.after(200, inspect)
            return app
        with patch('chimesim.interface.batch_setup.SimulationSetup', factory):
            result = chimesim.simulate(gui=True, settings={'n_reps':2, 'agents':{'fish':{'n_default':6}}},
                                      n_reps=7, seed=42)
        self.assertIsNone(result)
        if errors: raise errors[0]

    def test_setup_relationships_survive_loading_and_renaming(self):
        from chimesim.interface.batch_setup import SimulationSetup
        app=SimulationSetup(settings={'agents':{'A1':{'n':2,'restricted':False,'pursues':['A2']},'A2':{'n':2,'restricted':False,'flees':['A1']}}})
        try:
            self.assertTrue(app.relationship_vars[0,1]['pursues'].get())
            self.assertFalse(app.relationship_vars[0,1]['captures'].get())
            app.relationship_vars[0,1]['captures'].set(True)
            app.agent_vars[1]['name'].set('Other')
            app.agent_vars[0]['size_multiplier'].set('2')
            config=app.configuration()
            self.assertEqual(config['agents']['A1']['pursues'],['Other'])
            self.assertEqual(config['agents']['A1']['size_multiplier'],2)
            self.assertEqual(config['agents']['A1']['captures'],['Other'])
            self.assertEqual(config['agents']['Other']['flees'],['A1'])
            app.remove_agent()
            self.assertEqual(app.configuration()['agents']['A1']['pursues'],[])
        finally:
            app.destroy()

    def test_separate_runner_completion_settings_and_cancellation(self):
        import json
        from chimesim.interface.batch_setup import SimulationSetup
        errors = []
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            app = SimulationSetup()
            app.report_callback_exception = lambda kind, value, tb: (errors.append(value), app.destroy())
            app.values['output'].set(str(target))
            app.values['n_steps'].set('4');app.values['n_reps'].set('2');app.values['burn_in'].set('1')
            app.agent_vars[0]['n_default'].set('5')
            app.performance.set(True)
            app.add_condition('agents.A1.speed_scale', [.8, 1, 1.2])
            app.add_condition()
            from tkinter import ttk
            row=app.condition_body.winfo_children()[-1]
            selector=next(w for w in row.winfo_children() if isinstance(w,ttk.Combobox))
            app.update_idletasks()
            selector.set('A1 — Attraction radius')
            selector.event_generate('<<ComboboxSelected>>')
            self.assertEqual(app.condition_vars[-1][0].get(),'agents.A1.r_a')
            app.condition_vars[-1][1].set('90, 120, 150')
            app.check_conditions()
            self.assertEqual(app.condition_count.get(),'9 conditions × 2 repeats')
            phase = ['complete']
            def check():
                try:
                    if app.worker is not None:
                        app.after(50, check);return
                    folders = sorted(path for path in target.iterdir() if path.is_dir())
                    data = json.loads((folders[-1] / 'status.json').read_text())
                    if phase[0] == 'complete':
                        self.assertEqual(data['status'], 'complete')
                        self.assertEqual(data['completed_reps'], 18)
                        self.assertTrue((folders[-1]/'performance.json').exists())
                        self.assertEqual(len(json.loads((folders[-1]/'conditions.json').read_text())), 9)
                        self.assertEqual(float(app.bar['value']), 100)
                        self.assertTrue((folders[-1] / 'trajectories.csv').exists())
                        self.assertTrue((folders[-1] / 'individuals.csv').exists())
                        self.assertTrue((folders[-1] / 'repeats.csv').exists())
                        with patch('chimesim.interface.batch_setup.filedialog.asksaveasfilename', return_value=str(target/'settings.json')):
                            app.save()
                        app.values['width'].set('300')
                        with patch('chimesim.interface.batch_setup.filedialog.askopenfilename', return_value=str(target/'settings.json')):
                            app.load()
                        self.assertEqual(app.values['width'].get(), '1200')
                        self.assertEqual(len(app.condition_vars), 2)
                        self.assertEqual(Path(app.result['output_dir']),folders[-1].resolve())
                        self.assertEqual(str(app.cancel_button.cget('state')),'disabled')
                        self.assertEqual(str(app.exit_button.cget('state')),'normal')
                        self.assertEqual(app.cancel_button.cget('text'),'Stop simulation')
                        app.values['n_steps'].set('100000');app.values['burn_in'].set('0')
                        app.start();phase[0]='cancelled';app.after(100,app.cancel);app.after(200,check)
                    else:
                        self.assertEqual(data['status'], 'cancelled')
                        self.assertLess(data['completed_steps'], 100000)
                        app.exit_button.invoke()
                except BaseException as exc:
                    errors.append(exc);app.cancel_event.set();app.destroy()
            app.start()
            app.after(200, check)
            app.after(15000, lambda: (errors.append(TimeoutError('Batch GUI timed out')), app.cancel_event.set(), app.destroy()))
            app.mainloop()
            if errors: raise errors[0]
