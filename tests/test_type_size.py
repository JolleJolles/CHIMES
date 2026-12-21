"""Type-specific silhouettes affect perception, but leave movement unchanged."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from chimesim import settings, simulate
from chimesim.core.agents import AgentType, Agent
from chimesim.core.agents import body_size, body_geometry
from chimesim.core.environment import Environment
from chimesim.core.perception import perceive
from chimesim.interface.visual_network import VisualNetwork


class TypeSizeTests(unittest.TestCase):
    def test_boids_overlay_rechecks_strict_range_at_current_periodic_positions(self):
        canvas = Mock()
        network = VisualNetwork(canvas, lambda: None)
        kind = AgentType('A1', interaction_model='boids', size=6)
        scene = [Agent(0, 95, 50, 1, 0, kind), Agent(1, 4, 50, 1, 0, kind)]
        env = Environment(100, 100, bounded=False)

        def draw():
            network.draw(scene, env, (1, 0, 0), True, 'Circle with tail', 360, (10, 4), 0, 0)

        try:
            draw()
            network.pending.result(timeout=3)
            draw()
            self.assertEqual(canvas.create_line.call_count, 3)  # Two seam segments, one arrow.
            for x in (5, 6, 95):  # Exactly on the boundary, outside, and coincident.
                canvas.create_line.reset_mock()
                scene[1].x = x
                draw()
                canvas.create_line.assert_not_called()
        finally:
            network.close()

    def test_full_body_and_circle_scale_by_type(self):
        t=AgentType('A1',size=12,size_multiplier=2)
        self.assertEqual(body_size(t),24)
        self.assertEqual(body_size(SimpleNamespace(size=12)),12)
        circle=body_geometry(0,0,0,body_size(t),'Circle with tail')['circle']
        self.assertEqual(circle,(-8,-8,8,8))
        polygon=body_geometry(0,0,0,body_size(t))['polygon']
        self.assertEqual(max(polygon[::2])-min(polygon[::2]),24)

    def test_movement_is_identical_and_effective_traits_are_saved(self):
        scenario=settings(source='defaults',agents={'A1':{'n':5,'size_multiplier':1},'A2':{'n':2}})
        larger=settings(source=scenario,agents={**scenario['agents'],'A1':{**scenario['agents']['A1'],'size_multiplier':3}})
        a=simulate(settings=scenario,n_steps=4,burn_in=0,seed=12,save_trajectories=True,verbose=False)
        b=simulate(settings=larger,n_steps=4,burn_in=0,seed=12,save_trajectories=True,verbose=False)
        self.assertEqual(a['trajectories'],b['trajectories'])
        self.assertEqual({r['size_multiplier'] for r in b['individuals'] if r['agent_type']=='A1'},{3})
        self.assertEqual(settings(source=larger),larger)
        with self.assertRaises(ValueError):
            settings(source='defaults',agents={'A1':{'size_multiplier':-1}})

    def test_larger_body_has_more_angular_extent(self):
        a=Agent(0,20,50,1,0,AgentType('A1',size=6))
        b=Agent(1,80,50,1,0,AgentType('A2',size=6))
        first=perceive([a,b],body_style='Circle with tail')
        b.type.size_multiplier=3
        second=perceive([a,b],body_style='Circle with tail')
        self.assertGreater(second.angular_extent[0,1],first.angular_extent[0,1]*2)

    def test_paused_visual_network_recomputes_after_size_change(self):
        canvas=Mock()
        network=VisualNetwork(canvas,lambda:None)
        scene=[Agent(0,20,50,1,0,AgentType('A1',size=6)),Agent(1,80,50,1,0,AgentType('A2',size=6))]
        env=Environment(200,100)
        def draw():network.draw(scene,env,(1,0,0),True,'Circle with tail',270,100,0,0)
        try:
            draw();network.pending.result(timeout=3);draw()
            original=network.result.angular_extent[0,1]
            scene[1].type.size_multiplier=3
            draw()
            self.assertIsNotNone(network.pending)
            network.pending.result(timeout=3);draw()
            self.assertGreater(network.result.angular_extent[0,1],original*2)
        finally:
            network.close()

    def test_visual_links_stop_at_walls_even_with_partial_or_stale_visibility(self):
        canvas = Mock()
        network = VisualNetwork(canvas, lambda: None)
        scene = [Agent(0, 20, 25, 1, 0, AgentType('A1', size=30)),
                 Agent(1, 80, 25, 1, 0, AgentType('A2', size=30))]
        wall = dict(kind='Rectangle', points=[[.46, 0], [.54, .48]])
        env = Environment(100, 100)

        def draw():
            network.draw(scene, env, (1, 0, 0), True, 'Circle with tail', 360, 100, 0, 0)

        try:
            draw()
            network.pending.result(timeout=3)
            draw()
            canvas.create_line.assert_called()
            canvas.create_line.reset_mock()
            env.set_walls(shapes=[wall])
            draw()
            canvas.create_line.assert_not_called()
            network.pending.result(timeout=3)
            draw()
            self.assertFalse(network.result.visible.any())

            # At the wall tip a sliver is visible, but the centres are blocked.
            scene[0].y = scene[1].y = 47
            env.set_walls(shapes=[wall])
            draw()
            network.pending.result(timeout=3)
            draw()
            self.assertGreater(network.result.visible_fraction[0, 1], 0)
            canvas.create_line.assert_not_called()

            scene[0].y = scene[1].y = 70
            draw()
            canvas.create_line.assert_called()
            canvas.create_line.reset_mock()
            scene[0].y = scene[1].y = 25
            draw()
            canvas.create_line.assert_not_called()
        finally:
            network.close()
