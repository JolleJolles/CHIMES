"""Shared scenarios, persistence, reproducible grids and streamed outputs."""
import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import chimesim
from chimesim.configuration import flatten, save_session, display_preferences


class ConfigurationTests(unittest.TestCase):
    def scenario(self):
        return chimesim.settings(source="defaults", model="couzin2002",
                                 environment={"width": 400, "height": 300, "bounded": False},
                                 agents={"A1": {"n": 3, "repulsion": 5, "orientation": 15, "attraction": 40}})

    def test_partial_configurations_preserve_other_parameters(self):
        from chimesim.configuration import configuration_part, merge_configuration
        first = self.scenario()
        second = chimesim.settings(source=first, environment={"width": 800},
                                   agents={"A1": {"n": 7}})
        agents = merge_configuration(first, configuration_part(second, "agents"), "agents")
        self.assertEqual(agents["width"], 400)
        self.assertEqual(agents["agents"]["A1"]["n_default"], 7)
        simulation = merge_configuration(first, configuration_part(second, "simulation"), "simulation")
        self.assertEqual(simulation["width"], 800)
        self.assertEqual(simulation["agents"]["A1"]["n_default"], 3)
        with self.assertRaises(ValueError):
            merge_configuration(first, configuration_part(second, "agents"), "simulation")

    def test_types_have_distinct_defaults_and_preserve_custom_colours(self):
        from chimesim.core.agents import TYPE_COLOURS
        scenario=chimesim.settings(source='defaults',agents={name:{'n':2} for name in TYPE_COLOURS})
        self.assertEqual({name:values['color'] for name,values in scenario['agents'].items()},TYPE_COLOURS)
        scenario['agents']['A2']['color']='#123456'
        self.assertEqual(chimesim.settings(source=scenario)['agents']['A2']['color'],'#123456')

    def test_boids_speed_bounds_round_trip_through_public_settings(self):
        scenario=chimesim.settings(source='defaults',model='boids',
                                  movement={'min_speed':1.25,'desired_speed':4.5},agents={'A1':{'n':2}})
        self.assertEqual(chimesim.settings(source=scenario)['movement']['min_speed'],1.25)
        result=chimesim.simulate(settings=scenario,n_steps=2,burn_in=0,seed=3,verbose=False)
        self.assertTrue(result)
        self.assertEqual(chimesim.settings(source='defaults',model='boids')['movement']['min_speed'],0)
        with self.assertRaisesRegex(ValueError,'min_speed'):
            chimesim.settings(source=scenario,movement={'min_speed':5})

    def test_new_display_preferences_survive_session_save(self):
        data=flatten(self.scenario())
        preferences=dict(cursor_mode='attract',variation_controls_enabled=True,show_perception_circles=True, boids_perception_radius=55,
                         position_palette='plasma',position_statistic='Mean since reset',
                         custom_controls=['A1.count'])
        data.update(preferences)
        with tempfile.TemporaryDirectory() as directory, patch('chimesim.configuration._STATE_DIRECTORY',Path(directory)):
            save_session(data)
            restored=display_preferences()
            for key,value in preferences.items():
                self.assertEqual(restored[key],value)

    def test_public_surface_and_scenario_independence(self):
        self.assertEqual(chimesim.__all__, ["settings", "interactive", "simulate", "benchmark"])
        for name in ("Model", "Agent", "DEFAULT_AGENT_TYPE", "PREY", "PREDATOR", "Environment", "AgentType"):
            self.assertFalse(hasattr(chimesim, name), name)
        source = self.scenario()
        original = copy.deepcopy(source)
        scenario = chimesim.settings(source=source, movement={"visual_range": 0})
        scenario["agents"]["A1"]["n_default"] = 9
        self.assertEqual(source, original)
        self.assertEqual(scenario["movement"]["visual_range"], 0)
        self.assertNotIn("seed", scenario)

    def test_session_separates_display_and_scenario_and_explicit_settings(self):
        with tempfile.TemporaryDirectory() as directory, patch('chimesim.configuration._STATE_DIRECTORY', Path(directory)):
            flat = flatten(self.scenario())
            flat.update(window_layout={"Simulation": {"x": 10}}, show_scale_bar=False, seed=87)
            save_session(flat)
            self.assertNotIn("window_layout", json.loads((Path(directory)/"scenario.json").read_text()))
            self.assertIn("window_layout", json.loads((Path(directory)/"display.json").read_text()))
            self.assertEqual(display_preferences()["window_layout"], {"Simulation": {"x": 10}})
            self.assertNotIn("width", display_preferences())
            self.assertEqual(chimesim.settings()["environment"]["width"], 400)
            restored = chimesim.simulate(n_steps=1, burn_in=0, seed=2, verbose=False)
            self.assertEqual(restored["settings"]["environment"]["width"], 400)
            independent = chimesim.simulate(settings={"agents": {"test": {"n": 1}}},
                                           n_steps=1, burn_in=0, seed=2, verbose=False)
            self.assertEqual(independent["settings"]["environment"]["width"], 1920)
            self.assertEqual(chimesim.settings(source="defaults")["environment"]["width"], 1920)

    def test_nested_relative_mask_and_flat_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"scenario.json"
            scenario = self.scenario()
            scenario["environment"]["mask"] = "wall.png"
            path.write_text(json.dumps(scenario))
            self.assertEqual(chimesim.settings(source=path)["environment"]["mask"], str((path.parent/"wall.png").resolve()))
            legacy = chimesim.settings(source={"width": 500, "agents": {"fish": {"n": 4}}})
            self.assertEqual(legacy["environment"]["width"], 500)

    def test_generated_seed_is_returned_and_reproduces_run(self):
        result = chimesim.simulate(settings=self.scenario(), n_steps=2, burn_in=0, verbose=False)
        self.assertIsInstance(result["run"]["seed"], int)
        again = chimesim.simulate(settings={"scenario": result["settings"], "run": result["run"]}, verbose=False)
        self.assertEqual(result["summary"], again["summary"])

    def test_grid_repeats_seeds_rows_and_streaming_agree(self):
        scenario = self.scenario()
        before = copy.deepcopy(scenario)
        conditions = {"agents.A1.speed_scale": [.5, 1, 1.5], "agents.A1.n": [2, 4]}
        events = []
        result = chimesim.simulate(settings=scenario, conditions=conditions, n_steps=2,
                                  n_reps=2, burn_in=0, seed=40, save_trajectories=True,
                                  progress=events.append, verbose=False)
        self.assertEqual(scenario, before)
        self.assertEqual(len(result["conditions"]), 6)
        self.assertEqual(len(result["summary"]), 24)
        self.assertEqual([c["run"]["seed"] for c in result["conditions"]], list(range(40,52,2)))
        self.assertEqual(events[-1]["completed"], events[-1]["total"])
        with tempfile.TemporaryDirectory() as directory:
            written = chimesim.simulate(settings=scenario, conditions=conditions, n_steps=2,
                                       n_reps=2, burn_in=0, seed=40, save_trajectories=True, output_dir=directory)
            folder = Path(written["output_dir"])
            self.assertEqual(written["completed_reps"], 12)
            self.assertEqual(len(json.loads((folder/"conditions.json").read_text())), 6)
            rows = list(csv.DictReader((folder/"summary.csv").read_text().splitlines()))
            self.assertEqual(len(rows),24)
            self.assertEqual([int(r["condition"]) for r in rows], [r["condition"] for r in result["summary"]])
            rerun = chimesim.simulate(settings=folder/"settings.json", verbose=False)
            self.assertEqual(rerun["summary"], result["summary"])

    def test_grid_validates_all_conditions_before_execution(self):
        with self.assertRaisesRegex(ValueError, "Unknown condition"):
            chimesim.simulate(settings=self.scenario(), conditions={"agents.A1.typo": [1]}, verbose=False)
        with self.assertRaises(ValueError):
            chimesim.simulate(settings=self.scenario(), conditions={"agents.A1.n": [1,-1]}, verbose=False)
        with self.assertRaises(ValueError):
            chimesim.settings(environment={"typo": 1})

    def test_grid_cancel_stops_before_later_conditions(self):
        rows = []
        result = chimesim.simulate(settings=self.scenario(), conditions={"agents.A1.n": [2,3]},
                                  n_steps=5, n_reps=2, burn_in=0, seed=3, verbose=False,
                                  on_row=lambda kind,row: rows.append(row) if kind=="summary" else None, should_cancel=lambda: len(rows)>=2)
        self.assertTrue(result["cancelled"])
        self.assertEqual(result["completed_steps"], 2)
        self.assertEqual({r["condition"] for r in rows}, {0})
        self.assertEqual(len(result["conditions"]), 2)

    def test_gui_receives_shared_scenario_and_grid(self):
        with patch("chimesim.output.batch.launch") as launch:
            chimesim.simulate(settings=self.scenario(), gui=True, conditions={"agents.A1.n": [2,3]})
        self.assertEqual(launch.call_args.kwargs["conditions"], {"agents.A1.n": [2,3]})
