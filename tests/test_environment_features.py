"""Environmental multipliers, signed steering and resource accounting."""
import unittest
import numpy as np
import chimesim
from chimesim.core.environment import Environment
from chimesim.core.environment_features import distance_steering
from chimesim.core.agents import AgentType, Agent
from chimesim.core.simulation import Model


class EnvironmentFeaturesTests(unittest.TestCase):
    def test_signed_point_response(self):
        positions = np.array([[0., 0.], [3., 0.]])
        attraction = distance_steering(positions, [[1., 0.]], 2, -2)
        np.testing.assert_allclose(attraction, [[1., 0.], [0., 0.]])
        np.testing.assert_allclose(distance_steering(positions, [[1., 0.]], 2, 2), -attraction)

    def test_local_zone_multiplier_and_gradient(self):
        zone = dict(shapes=[dict(kind='Rectangle', points=[[.25,.25],[.75,.75]])],
                    multipliers={'speed_scale':.5})
        env = Environment(200, 200, zones=[zone])
        positions = np.array([[100.,100.],[10.,10.]])
        np.testing.assert_allclose(env.features.multipliers(positions)['speed_scale'], [.5,1.])
        zone.update(radius=20, gradient=True)
        env = Environment(200, 200, zones=[zone])
        positions = np.array([[50.,100.],[100.,100.],[40.,100.],[10.,100.]])
        factors = env.features.multipliers(positions)['speed_scale']
        np.testing.assert_allclose(factors[:2], [.5,.5])
        self.assertGreater(factors[2], .5)
        self.assertLess(factors[2], 1.)
        self.assertEqual(factors[3], 1.)
        zone['flip'] = True
        env = Environment(200, 200, zones=[zone])
        flipped = env.features.multipliers(positions)['speed_scale']
        np.testing.assert_allclose(flipped, 1.5 - factors)

    def test_resource_goal_and_depletion(self):
        resource = dict(position=[.5,.75], radius=200, strength=-1, quantity=3, consume_radius=200, consumption=1)
        agent_type = AgentType('A1', interaction_model='couzin2005', information_weight=1, noise=0, max_turn=np.pi)
        model = Model([agent_type],seed=1)
        model.env = Environment(200,200,bounded=False,resources=[resource])
        model.groups['A1']=[Agent(0,100,100,1,0,agent_type)]
        model.step(desired_speed=1)
        self.assertAlmostEqual(model.all_agents[0].heading,np.pi/4)
        self.assertEqual(model.env.features.remaining[0],2)
        model.step(desired_speed=1)
        model.step(desired_speed=1)
        self.assertEqual(model.env.features.remaining[0],0)

    def test_zone_attraction_enters_and_repulsion_escapes(self):
        zone = dict(shapes=[dict(kind='Rectangle', points=[[.25,.25],[.75,.75]])],
                    radius=20, strength=-10)
        positions = np.array([[40.,100.],[60.,100.],[100.,100.]])
        env = Environment(200, 200, zones=[zone])
        force = env.features.force(positions, 'A1')
        self.assertGreater(force[0,0], 0.)
        np.testing.assert_array_equal(force[1:], 0.)
        zone['strength'] = 10
        env = Environment(200, 200, zones=[zone])
        force = env.features.force(positions, 'A1')
        self.assertLess(force[0,0], 0.)
        self.assertLess(force[1,0], 0.)
        np.testing.assert_allclose(np.linalg.norm(force[2]), 10.)
        # A repelled agent at the centre leaves the rectangle even though
        # its initial distance to the edge exceeds the response radius.
        agent_type = AgentType('A1', noise=0)
        model = Model([agent_type], seed=1)
        model.env = Environment(200, 200, bounded=False, zones=[zone])
        model.groups['A1'] = [Agent(0,100,100,1,0,agent_type)]
        for _ in range(25):
            model.step(desired_speed=3)
        agent = model.all_agents[0]
        self.assertFalse(50 < agent.x < 150 and 50 < agent.y < 150)

    def test_zone_and_resource_headless_output(self):
        scenario = chimesim.settings(source='defaults', environment={'bounded':False,
            'zones':[dict(shapes=[dict(kind='Rectangle', points=[[0,0],[1,1]])], multipliers={'speed_scale':.5})],
            'resources':[dict(position=[.5,.5],quantity=10,consume_radius=2000)]},agents={'A1':{'n':2}})
        result = chimesim.simulate(settings=scenario, n_steps=3,burn_in=0,seed=1,verbose=False,save_trajectories=True)
        np.testing.assert_allclose([r['speed'] for r in result['trajectories']],1.5)
        self.assertEqual([r['resource_1_remaining'] for r in result['summary']], [8,6,4])
