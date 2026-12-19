"""Simulation engine: initialise agents and advance a synchronous time step.

Each step takes a common snapshot, evaluates capture, computes social rules for
each type, applies directed interactions, noise, speed and walls, then commits
all new positions and headings together. Scientific rules are in models/.
"""
import math
from types import SimpleNamespace
import numpy as np
from chimesim.models.couzin2002 import couzin2002
from chimesim.models.couzin2005 import couzin2005
from chimesim.core.perception import voronoi_neighbours
from chimesim.models.hemelrijkhildenbrandt2008 import hemelrijkhildenbrandt2008, initial_perception_radii
from chimesim.models.vicsek1995 import vicsek
from chimesim.models.ginelli2010 import ginelli2010
from chimesim.models.ballerini2008 import update_velocity as ballerini_velocity
from chimesim.models.reynolds1987 import boids
from chimesim.models.klamser2021 import klamser2021
from chimesim.core.perception import interaction_geometry
from chimesim.configuration import WIDTH, HEIGHT, CAPTURE_DISTANCE, SPEED_LIMIT, FOV
from chimesim.models import model_id
from chimesim.core.agents import Agent, DEFAULT_AGENT_TYPE, validate_relationships
from chimesim.core.predation import captured_mask, target_direction


class Model:
    """
    Agent-based collective-behaviour simulation.

    Named 2D movement rules are implemented in models/ and described in docs/models.md.
    Reference rules default to restricted controls. Boids is a Reynolds-style
    steering adaptation, rather than a reproduction of the original 3D flight.

    Cross-group schooling: types with no adversarial relationship are
    included in each other's social computation.
    Pursuit/fleeing use directed perception and the same heading turn limit.
    Capture is a separate opt-in relationship, evaluated before movement.
    """

    def __init__(self, agent_types=None, seed=None):
        if agent_types is None:
            agent_types = [DEFAULT_AGENT_TYPE.clone("A1")]
        if not agent_types or len({t.name for t in agent_types}) != len(agent_types):
            raise ValueError("Provide agent types with unique names")
        for agent_type in agent_types:
            agent_type.validate()
        validate_relationships(agent_types)
        self.agent_types: dict[str, object] = {t.name: t for t in agent_types}
        self.groups: dict[str, list[Agent]]  = {t.name: [] for t in agent_types}
        self.width = WIDTH
        self.height = HEIGHT
        self.rng = np.random.default_rng(seed)
        self.env      = None   # set to an Environment instance to enable walls
        self._next_id = 0      # monotonically increasing; never reused


    # ------------------------------------------------------------------ #
    # Population management
    # ------------------------------------------------------------------ #

    def init_agents(self, type_name, n, *, positions=None):
        """Create agents with initial positions, velocities and sampled traits."""
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ValueError("Agent count must be a nonnegative integer")
        atype  = self.agent_types[type_name]
        atype.validate()
        agents = self.groups[type_name]
        manual = positions is not None
        if manual:
            positions = np.asarray(positions, dtype=float)
            if positions.shape != (n, 2) or not np.isfinite(positions).all():
                raise ValueError("Provide one finite x/y position per agent")
            if np.any(positions < 0) or np.any(positions >= [self.arena_width, self.arena_height]):
                raise ValueError("Agent placement must be inside the arena")
            if self.env is not None and not np.array_equal(self.env.project_free(positions.copy()), positions):
                raise ValueError("Cannot place an agent inside a wall")
        else:
            if self.env is not None:
                x0, x1, y0, y1 = self.env.spawn_bounds
            else:
                x0, x1 = self.arena_width * .1, self.arena_width * .9
                y0, y1 = self.arena_height * .1, self.arena_height * .9
            positions = (self.env.sample_positions(n, self.rng) if self.env is not None else
                         self.rng.uniform([x0, y0], [x1, y1], size=(n, 2)))
        new_agents = []
        for x, y in positions:
            if model_id(atype.interaction_model) == "ballerini2008" and atype.restricted and not manual:
                dx, dy = 1., 0.
            elif manual or model_id(atype.interaction_model) in {"couzin2005", "klamser2021", "hemelrijkhildenbrandt2008"}:
                heading = self.rng.uniform(0, 2 * np.pi)
                initial_speed = 1 if model_id(atype.interaction_model) == "klamser2021" else 2 if model_id(atype.interaction_model) == "hemelrijkhildenbrandt2008" else 3
                dx, dy = initial_speed * np.cos(heading), initial_speed * np.sin(heading)
            else:
                dx, dy = self.rng.uniform(-3, 3), self.rng.uniform(-3, 3)
            new_agents.append(Agent(
                unique_id=self._next_id,
                x=float(x),
                y=float(y),
                dx=dx,
                dy=dy,
                agent_type=atype,
            ))
            self._next_id += 1
        atype.assign_individual(new_agents, rng=self.rng)
        agents.extend(new_agents)
        atype.update_colors(agents)

    @property
    def arena_width(self):
        return self.env.width if self.env is not None else self.width

    @property
    def arena_height(self):
        return self.env.height if self.env is not None else self.height

    @property
    def all_agents(self):
        return [a for group in self.groups.values() for a in group]

    def clear(self):
        """Remove all agents while retaining type definitions and the ID counter."""
        for agents in self.groups.values():
            agents.clear()

    def _move_velocity_group(self, agents, positions, velocity, headings=None):
        """Apply shared arena physics to a model's computed velocity and commit it."""
        if self.env is not None:
            self.env.apply_forces(positions, velocity, self.arena_width, self.arena_height)
            positions = self.env.move(positions, velocity)
        else:
            positions = (positions + velocity) % [self.arena_width, self.arena_height]
        for i, agent in enumerate(agents):
            agent.x, agent.y = map(float, positions[i])
            agent.dx, agent.dy = map(float, velocity[i])
            agent.heading = float(headings[i]) if headings is not None else math.atan2(agent.dy, agent.dx)


    def _step_group(self, agents, atype, flee_targets, pursuit_targets,
                    school_targets, desired_speed, fov_deg, visual_range=None, repulsion_fov_deg=None, min_speed=0., cursor_repellers=(), cursor_attractors=()):
        n_self  = len(agents)
        n_total = n_self + len(school_targets)

        # 1. Resolve effective traits, including environmental zone multipliers.
        modifiers = self.env.features.multipliers(np.array([[a.x, a.y] for a in agents])) if self.env is not None and self.env.features.zones and not (atype.restricted and model_id(atype.interaction_model) in {"klamser2021", "ginelli2010", "ballerini2008"}) else {}
        def _arr(param, default):
            if atype.has_distributions and any(param in a.individual for a in agents):
                values = np.array([a.individual.get(param, default) for a in agents])
            else:
                values = np.full(n_self, default)
            return values * modifiers[param] if param in modifiers else values

        eff_speeds   = desired_speed * _arr("speed_scale", atype.speed_scale)
        r_r_arr      = _arr("r_r",      atype.r_r)
        r_o_arr      = _arr("r_o",      atype.r_o)
        r_a_arr      = _arr("r_a",      atype.r_a)
        max_turn_arr = _arr("max_turn", atype.max_turn)
        noise_arr    = _arr("noise",    atype.noise)

        imodel = model_id(atype.interaction_model)
        if modifiers:
            max_turn_arr = np.minimum(max_turn_arr, np.pi)
            if imodel in {"couzin2002", "hemelrijkhildenbrandt2008"}:
                r_o_arr = np.maximum(r_o_arr, r_r_arr)
                r_a_arr = np.maximum(r_a_arr, r_o_arr)
            elif imodel == "couzin2005":
                r_a_arr = np.maximum(r_a_arr, r_r_arr)
        if atype.restricted and imodel in {"couzin2002", "couzin2005", "boids"}:
            visual_range = None
        if imodel == "couzin2005" and atype.restricted:
            fov_deg = 360.
        if imodel == "boids" and atype.restricted:
            fov_deg = 360.
            if self.env is not None and (self.env.bounded or self.env.has_mask):
                raise ValueError("Restricted Boids requires a periodic arena without walls")
        if imodel in {"vicsek", "ginelli2010"} and atype.restricted:
            eff_speeds = np.full(n_self, desired_speed) * modifiers.get("speed_scale", 1.)
            if self.env is not None and (self.env.bounded or self.env.has_mask):
                raise ValueError("Restricted Vicsek requires a periodic arena without walls")
            fov_deg = 360.
            visual_range = None  # The interaction radius is its only distance cutoff.

        if imodel == "ballerini2008" and atype.restricted:
            eff_speeds = np.full(n_self, desired_speed)
            fov_deg = 360.
            visual_range = None

        # Combined position / velocity arrays (self agents first, then school)
        pos = np.empty((n_total, 2))
        vel = np.empty((n_total, 2))
        for i, a in enumerate(agents + school_targets):
            pos[i, 0] = a.x;  pos[i, 1] = a.y
            vel[i, 0] = a.dx; vel[i, 1] = a.dy

        if imodel == "klamser2021":
            headings = np.array([a.heading for a in agents])
            periodic = None if self.env is not None and self.env.bounded else np.array([self.arena_width, self.arena_height])
            visible = None
            force = None
            if not atype.restricted:
                geometry = interaction_geometry(agents + school_targets, pos, n_self, self.env,
                    self.arena_width, self.arena_height, r_r_arr, r_o_arr,
                    np.full(n_self, np.inf), fov_deg, fov_deg,
                    np.inf if visual_range is None else visual_range * atype.visual_range_multiplier)
                visible = geometry[4]
                force = np.zeros((n_self, 2))
                for targets, away in ((pursuit_targets, False), (flee_targets, True)):
                    if targets:
                        direction, seen = target_direction(agents, targets, r_a_arr, self.env, fov_deg, away=away)
                        force += direction * seen[:, None]
            for targets, away in ((cursor_attractors, False), (cursor_repellers, True)):
                if targets:
                    direction, seen = target_direction(agents, targets, r_a_arr, self.env, 360., away=away)
                    if force is None:
                        force = np.zeros((n_self, 2))
                    force += direction * seen[:, None]
            velocity, new_heading = klamser2021(pos, vel, headings, n_self, eff_speeds,
                lambda key: _arr(key, getattr(atype, key)), self.rng, periodic, visible, force)
            if self.env is not None and not atype.restricted:
                velocity += self.env.features.force(pos[:n_self], atype.name)
            self._move_velocity_group(agents, pos[:n_self], velocity, headings=new_heading)
            return

        if imodel == "hemelrijkhildenbrandt2008" and atype.restricted:
            fov_deg = 360.
            visual_range = None

        selection = "voronoi" if imodel == "ginelli2010" else "nearest" if imodel == "ballerini2008" else "metric"
        if (not atype.restricted or (imodel == "ballerini2008" and atype.neighbour_selection in {"metric", "nearest"})) and atype.neighbour_selection != "model":
            selection = atype.neighbour_selection
        metric_free = imodel in {"vicsek", "ginelli2010", "ballerini2008"} and selection in {"voronoi", "nearest", "visual"}
        social_radius = np.full(n_self, np.inf) if metric_free else r_a_arr

        # 2. Determine which neighbours can be perceived.
        detection_range = np.inf if visual_range is None else visual_range * atype.visual_range_multiplier
        repulsion_fov = (360. if atype.restricted and imodel in {"couzin2002", "couzin2005"}
                         else fov_deg if atype.restricted or repulsion_fov_deg is None else repulsion_fov_deg)
        diff, dists, headings_all, headings, in_fov, repulsion_visible, bounded = interaction_geometry(
            agents + school_targets, pos, n_self, self.env, self.arena_width, self.arena_height,
            r_r_arr, r_o_arr, social_radius, fov_deg, repulsion_fov, detection_range)

        # Optional neighbour selection precedes the model-specific response.
        if selection in {"voronoi", "nearest"}:
            if selection == "voronoi":
                neighbours = voronoi_neighbours(pos, n_self, None if bounded else np.array([self.arena_width, self.arena_height]))
            else:
                eligible = in_fov | repulsion_visible
                ordered = np.argsort(np.where(eligible, dists, np.inf), axis=1)
                neighbours = np.zeros_like(eligible)
                np.put_along_axis(neighbours, ordered[:, :atype.neighbour_count], True, axis=1)
            in_fov &= neighbours
            repulsion_visible &= neighbours
        elif selection == "visual":
            from chimesim.core.perception import perceive
            from chimesim.core.environment import Environment
            environment = self.env or Environment(self.arena_width, self.arena_height, bounded=False)
            vision = perceive(agents + school_targets, environment, fov_deg=360.)
            visible = vision.visible_angle[:n_self] > np.deg2rad(atype.visual_angle_threshold)
            in_fov &= visible
            repulsion_visible &= visible

        if imodel == "ballerini2008":
            velocity = ballerini_velocity(pos[:n_self], headings_all, headings, in_fov, dists,
                                          selection, atype.ballerini_weighted, eff_speeds,
                                          cursor_repellers, atype.ballerini_predator_strength)
            self._move_velocity_group(agents, pos[:n_self], velocity)
            return

        if imodel == "hemelrijkhildenbrandt2008":
            radius = initial_perception_radii(agents, r_a_arr)
            velocity, radius = hemelrijkhildenbrandt2008(vel, diff, dists, headings_all, in_fov,
                radius, lambda key: _arr(key, getattr(atype, key)), eff_speeds, self.rng)
            self._move_velocity_group(agents, pos[:n_self], velocity)
            for agent, adaptive_radius in zip(agents, radius):
                agent.adaptive_radius = float(adaptive_radius)
            return

        # 3. Apply the selected social interaction rule.
        if imodel == "couzin2002":
            soc = couzin2002(vel, diff, dists, in_fov, n_self,
                                     r_r_arr, r_o_arr, r_a_arr, headings_all=headings_all, repulsion_visible=repulsion_visible,
                                     attraction_start=None if atype.restricted else np.clip(_arr("attraction_start", atype.attraction_start), r_r_arr, r_a_arr))
        elif imodel == "couzin2005":
            preferred = _arr("preferred_direction", atype.preferred_direction)
            if self.env is not None and self.env.features.resources:
                preferred = self.env.features.resource_direction(pos[:n_self], atype.name, preferred)
            soc = couzin2005(vel, diff, dists, in_fov, n_self, r_r_arr, r_a_arr,
                             headings_all, headings, repulsion_visible,
                             preferred, _arr("information_weight", atype.information_weight))
        elif imodel == "vicsek":
            soc = vicsek(dists, social_radius, in_fov, n_self, headings_all)
        elif imodel == "ginelli2010":
            soc = ginelli2010(in_fov, headings_all, _arr("vector_noise", atype.vector_noise), self.rng)
        elif imodel == "boids":
            soc, steered_velocity = boids(vel, diff, dists, in_fov, n_self, r_a_arr,
                                          _arr("cohesion_weight", atype.cohesion_weight),
                                          _arr("alignment_weight", atype.alignment_weight),
                                          _arr("separation_weight", atype.separation_weight))
        des_x = soc["des_x"]
        des_y = soc["des_y"]

        # 4. Apply directed relationships and calculate the new heading.
        # Directed relationships share perception and the social turn limit.
        # Fleeing takes priority; pursuit yields to same-school repulsion.
        if atype.restricted:
            pursuit_targets, flee_targets = [], []
        if pursuit_targets:
            direction, seen = target_direction(agents, pursuit_targets, np.minimum(r_a_arr, detection_range), self.env, fov_deg)
            use = seen & (soc['n_repulsion'] == 0) & (np.linalg.norm(direction, axis=1) > 0)
            des_x = np.where(use, direction[:, 0], des_x)
            des_y = np.where(use, direction[:, 1], des_y)
        fleeing = np.zeros(n_self, dtype=bool)
        if flee_targets:
            direction, fleeing = target_direction(agents, flee_targets, np.minimum(_arr('flee_dist', atype.flee_dist), detection_range), self.env, fov_deg, away=True)
            use = fleeing & (np.linalg.norm(direction, axis=1) > 0)
            des_x = np.where(use, direction[:, 0], des_x)
            des_y = np.where(use, direction[:, 1], des_y)
        # Explicit external interaction is independent of the selected model's
        # internal social rules. Repulsion (including predators) wins over seek.
        for targets, away in ((cursor_attractors, False), (cursor_repellers, True)):
            if not targets:
                continue
            radius = _arr('flee_dist', atype.flee_dist) if away else r_a_arr
            direction, seen = target_direction(agents, targets, np.minimum(radius, detection_range), self.env, fov_deg, away=away)
            use = seen & (np.linalg.norm(direction, axis=1) > 0)
            if not away:
                use &= ~fleeing
            if imodel == 'boids':
                norm = np.linalg.norm(direction, axis=1, keepdims=True)
                desired = np.divide(direction, norm, out=np.zeros_like(direction), where=norm > 0) * eff_speeds[:, None]
                steered_velocity = np.where(use[:, None], desired, steered_velocity)
                direction = desired
            des_x = np.where(use, direction[:, 0], des_x)
            des_y = np.where(use, direction[:, 1], des_y)
            if away:
                fleeing |= use
        for agent, alarm in zip(agents, fleeing):
            agent.state = 'alarm' if alarm else 'calm'

        if atype.restricted and imodel in {"couzin2002", "couzin2005"}:
            repulsion_fov_deg = 360.

        # ── Noise + heading update (same for all models) ────────────────
        des_h = np.where(np.hypot(des_x, des_y) > 1e-10, np.arctan2(des_y, des_x), headings)
        noise = (self.rng.uniform(-noise_arr / 2, noise_arr / 2) if imodel == "vicsek" else
                 np.zeros(n_self) if imodel in {"boids", "ginelli2010"} else self.rng.normal(0, noise_arr))
        memory = 0. if atype.restricted or imodel in {"vicsek", "boids", "ginelli2010"} else atype.heading_noise_memory
        if memory > 0:
            rho = math.exp(-1. / memory)
            for i, agent in enumerate(agents):
                if noise_arr[i] == 0:
                    agent.heading_error = None
                    noise[i] = 0.
                    continue
                previous = agent.heading_error
                if previous is not None:
                    noise[i] = rho * previous + math.sqrt(1 - rho * rho) * noise[i]
                agent.heading_error = float(noise[i])
        else:
            for agent in agents:
                agent.heading_error = None
        dh    = (des_h - headings + np.pi) % (2 * np.pi) - np.pi
        new_h = des_h + noise if imodel in {"vicsek", "boids", "ginelli2010"} else headings + np.clip(dh + noise, -max_turn_arr, max_turn_arr)

        # 5. Update speed according to the selected model.
        speed = eff_speeds
        if imodel == "boids":
            raw_speed = np.linalg.norm(steered_velocity, axis=1)
            speed = np.minimum(raw_speed, eff_speeds)
            speed = np.maximum(speed, min_speed * _arr("speed_scale", atype.speed_scale))
        vel[:n_self, 0] = speed * np.cos(new_h)
        vel[:n_self, 1] = speed * np.sin(new_h)

        # 6. Apply wall forces and enforce the speed bounds.
        environment_force = None
        if self.env is not None:
            if (self.env.features.zones or self.env.features.resources) and not (atype.restricted and imodel == "ginelli2010"):
                environment_force = self.env.features.force(pos[:n_self], atype.name, skip_attraction=imodel == "couzin2005")
                vel[:n_self] += environment_force
            self.env.apply_forces(pos[:n_self], vel[:n_self],
                                  self.arena_width, self.arena_height)

        # ── Speed renormalisation ────────────────────────────────────────
        sp = np.hypot(vel[:n_self, 0], vel[:n_self, 1])
        sp = np.maximum(sp, 1e-10)
        if imodel == "boids":
            scale = np.minimum(eff_speeds / sp, 1.)
        else:
            scale = eff_speeds / sp
        vel[:n_self, 0] *= scale
        vel[:n_self, 1] *= scale

        # 7. Move the agents, retaining their updated heading and velocity.
        displacement = (eff_speeds[:, None] * np.column_stack((np.cos(headings), np.sin(headings)))
                        if imodel == "vicsek" else vel[:n_self])
        if imodel == "vicsek" and environment_force is not None:
            displacement = np.where(np.any(environment_force != 0, axis=1)[:, None], vel[:n_self], displacement)
        if self.env is not None:
            pos[:n_self] = self.env.move(pos[:n_self], displacement)
        else:
            pos[:n_self] = (pos[:n_self] + displacement) % [self.arena_width, self.arena_height]
        for i, a in enumerate(agents):
            a.dx = float(vel[i, 0]); a.dy = float(vel[i, 1])
            a.x  = float(pos[i, 0]); a.y  = float(pos[i, 1])
            a.heading = math.atan2(a.dy, a.dx) if math.hypot(a.dx, a.dy) > 1e-10 else float(new_h[i])


    # ------------------------------------------------------------------ #
    # Main step
    # ------------------------------------------------------------------ #

    def step(self, capture_distance=CAPTURE_DISTANCE, desired_speed=SPEED_LIMIT, fov_deg=FOV, visual_range=None, repulsion_fov_deg=None, external_threats=None, min_speed=0., external_attractors=None):
        """Advance all surviving agents together from a common starting state."""
        if not math.isfinite(min_speed) or min_speed < 0 or min_speed > desired_speed:
            raise ValueError('min_speed must be finite and between zero and maximum speed')
        if not math.isfinite(capture_distance) or capture_distance < 0:
            raise ValueError('capture_distance must be finite and nonnegative')
        if repulsion_fov_deg is not None and (not math.isfinite(repulsion_fov_deg) or not 0 <= repulsion_fov_deg <= 360):
            raise ValueError("repulsion_fov_deg must be between 0 and 360 or None")
        if visual_range is not None and (not math.isfinite(visual_range) or visual_range < 0):
            raise ValueError("visual_range must be finite and nonnegative or None")
        import copy
        # External points never enter populations, schooling or capture.
        def external_points(values, label):
            if values is None:
                return []
            points = np.asarray(values, dtype=float).reshape(-1,2)
            if not np.isfinite(points).all():
                raise ValueError(f'{label} must contain finite x/y positions')
            return [SimpleNamespace(x=float(x),y=float(y)) for x,y in points]
        threats = external_points(external_threats, 'external_threats')
        attractors = external_points(external_attractors, 'external_attractors')
        original = self.groups
        starting = original
        survivors = {}
        for type_name in sorted(starting):
            captors = [
                a
                for tn, t in self.agent_types.items()
                if type_name in t.captures
                for a in self.groups.get(tn, [])
            ]
            if self.agent_types[type_name].restricted:
                captors = []
            captors = [a for a in captors if not a.type.restricted]
            caught = captured_mask(starting[type_name], captors, capture_distance, self.env) if captors and capture_distance > 0 else np.zeros(len(starting[type_name]), dtype=bool)
            survivors[type_name] = [a for a, removed in zip(starting[type_name], caught) if not removed]
        snapshot = survivors
        next_groups = {name: [copy.copy(a) for a in agents]
                       for name, agents in survivors.items()}

        for type_name in sorted(next_groups):
            agents = next_groups[type_name]
            if not agents:
                continue
            atype = self.agent_types[type_name]

            flee_targets = [a for fn in sorted(atype.flees) for a in snapshot.get(fn, [])]
            pursuit_targets = [a for hn in sorted(atype.pursues) for a in snapshot.get(hn, [])]

            def adversarial(source, target):
                return not source.restricted and target in (source.pursues | source.flees | source.captures)
            school_targets = [a for other_name, other_agents in sorted(snapshot.items())
                              if other_name != type_name and not adversarial(atype, other_name)
                              and not adversarial(self.agent_types[other_name], type_name)
                              for a in other_agents]

            self._step_group(
                agents, atype, flee_targets, pursuit_targets, school_targets,
                desired_speed, fov_deg, visual_range, repulsion_fov_deg, min_speed, threats, attractors,
            )

        # Commit all next states together, retaining public agent object identity.
        for name, agents in next_groups.items():
            by_id = {a.unique_id: a for a in original[name]}
            for index, updated in enumerate(agents):
                agent = by_id[updated.unique_id]
                agent.x, agent.y = updated.x, updated.y
                agent.dx, agent.dy, agent.state = updated.dx, updated.dy, updated.state
                agent.heading = updated.heading
                agent.heading_error = updated.heading_error
                agent.adaptive_radius = updated.adaptive_radius
                agents[index] = agent
        self.groups = next_groups
        if self.env is not None and self.env.features.resources:
            self.env.features.consume(self.all_agents)
