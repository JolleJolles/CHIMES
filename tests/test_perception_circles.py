import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from chimesim.core.agents import AgentType
from chimesim.core.environment import Environment
from chimesim.interface.arena import RangeCircles


class PerceptionCirclesTests(unittest.TestCase):
    def canvas(self):
        canvas = Mock()
        canvas.winfo_width.return_value = 500
        canvas.winfo_height.return_value = 500
        canvas.winfo_rgb.return_value = (0x5656, 0xb1b1, 0xfcfc)
        return canvas

    def test_motion_reuses_existing_item(self):
        canvas = self.canvas()
        canvas.create_oval.return_value = 7
        t = AgentType('A1', interaction_model='boids', r_a=20)
        agent = SimpleNamespace(unique_id=1, type=t, individual={}, x=100, y=100)
        env = Environment(500, 500)
        circles = RangeCircles(canvas)
        circles.draw([agent], env, (1, 0, 0), True, 200)
        agent.x += 5
        circles.draw([agent], env, (1, 0, 0), True, 200)
        canvas.create_oval.assert_called_once()
        canvas.coords.assert_called_once_with(7, 85, 80, 125, 120)
        canvas.itemconfigure.assert_not_called()

    def test_uses_individual_radius_and_view_transform(self):
        canvas = self.canvas()
        t = AgentType('A1', interaction_model='boids', r_a=75)
        agent = SimpleNamespace(unique_id=1, type=t, individual={'r_a': 20}, x=100, y=100)
        RangeCircles(canvas).draw([agent], Environment(500,500,bounded=True),
                                (2,10,15), True, 1)
        args, options = canvas.create_oval.call_args
        self.assertEqual(args, (170,175,250,255))
        self.assertEqual(options['width'], .5)
        self.assertNotIn('fill', options)
        self.assertTrue(options['outline'])

    def test_wraps_at_seam_and_toggle_clears_overlay(self):
        canvas = self.canvas()
        t = AgentType('A1', interaction_model='boids', r_a=20)
        agent = SimpleNamespace(unique_id=1, type=t, individual={}, x=5, y=250)
        env = Environment(500,500,bounded=False)
        overlay = RangeCircles(canvas)
        overlay.draw([agent], env, (1,0,0), True, 1)
        centres = [(call.args[0]+call.args[2])/2 for call in canvas.create_oval.call_args_list]
        self.assertEqual(centres, [5,505])
        canvas.reset_mock()
        overlay.draw([agent], env, (1,0,0), False, 1)
        canvas.delete.assert_called_once_with('perception-circles')
        canvas.create_oval.assert_not_called()

    def test_letterboxed_arena_covers_overflow_but_keeps_wrapped_copy(self):
        canvas = self.canvas()
        t = AgentType('A1', interaction_model='boids', r_a=20)
        agent = SimpleNamespace(unique_id=1, type=t, individual={}, x=5, y=150)
        env = Environment(300, 300, bounded=False)
        RangeCircles(canvas).draw([agent], env, (1, 100, 100), True, 1)
        centres = [(call.args[0] + call.args[2]) / 2 for call in canvas.create_oval.call_args_list]
        self.assertEqual(centres, [105, 405])
        self.assertEqual([call.args for call in canvas.create_rectangle.call_args_list],
                         [(0, 0, 100, 500), (400, 0, 500, 500),
                          (100, 0, 400, 100), (100, 400, 400, 500)])
        self.assertTrue(all('perception-circles' in call.kwargs['tags']
                            for call in canvas.create_rectangle.call_args_list))

    def test_zonal_circles_use_individual_radius_and_only_active_caps(self):
        env = Environment(500, 500)
        for kind in ('couzin2002', 'couzin2005'):
            for restricted in (True, False):
                with self.subTest(kind=kind, restricted=restricted):
                    canvas = self.canvas()
                    t = AgentType('A1', interaction_model=kind, restricted=restricted,
                                  r_a=75, visual_range_multiplier=.5)
                    agent = SimpleNamespace(unique_id=1, type=t, individual={'r_a': 60}, x=250, y=250)
                    RangeCircles(canvas).draw([agent], env, (1, 0, 0), True, 80)
                    radius = 60 if restricted else 40
                    canvas.create_oval.assert_called_once()
                    self.assertEqual(canvas.create_oval.call_args.args,
                                     (250-radius, 250-radius, 250+radius, 250+radius))
