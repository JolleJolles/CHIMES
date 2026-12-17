"""Interactive trajectory, cursor and parameter-event recording.

The recorder owns temporary streaming buffers and exports them together.
Trajectory kinematics use the same schema as batch output. The session owns
start/stop controls and supplies current setting values and native-step state.
"""
import csv
import math
import shutil
import tempfile
from pathlib import Path
from chimesim.output.trajectories import TRAJECTORY_COLUMNS, trajectory_row
from chimesim.interface.widgets import MouseTrajectory
from chimesim.interface.agent_variation import _TRAIT_LABELS


class InteractiveRecorder:
    """Store the interactive run and its event timeline without keeping rows in memory."""

    def __init__(self):
        self.files = {name: tempfile.TemporaryFile(mode='w+', newline='', encoding='utf-8')
                      for name in ('trajectories', 'mouse', 'parameters', 'traits', 'resources')}
        self.writers = {name: csv.writer(handle) for name, handle in self.files.items()}
        self.mouse_trajectory = MouseTrajectory()
        self.previous_parameters = {}
        self.recorded_traits = {}
        self.traits_dirty = set()
        self.samples = 0
        self.recorded_rows = 0

    def reset(self):
        """Clear the recording and initialise all file headers."""
        headers = {
            'trajectories': TRAJECTORY_COLUMNS + ('sample', 'step', 'group', 'heading_deg', 'dx', 'dy', 'width', 'height'),
            'mouse': ('sample', 'step', 'id', 'group', 'active', 'x', 'y', 'heading_deg', 'dx', 'dy', 'width', 'height'),
            'parameters': ('step', 'applies_from_step', 'sample', 'event', 'parameter', 'old_value', 'new_value'),
            'traits': ('step', 'applies_from_step', 'sample', 'event', 'id', 'group', 'parameter', 'value'),
            'resources': ('sample', 'step', 'resource', 'x', 'y', 'capacity', 'remaining'),
        }
        for name, handle in self.files.items():
            handle.seek(0)
            handle.truncate()
            self.writers[name].writerow(headers[name])
        self.samples = self.recorded_rows = 0
        self.mouse_trajectory.reset()
        self.previous_parameters.clear()
        self.recorded_traits.clear()
        self.traits_dirty.clear()

    def record_state(self, model, step, previous, mouse_position, cursor_mode):
        """Append a trajectory sample and its corresponding mouse observation."""
        count = 0
        for group, agents in model.groups.items():
            for agent in agents:
                row = trajectory_row(agent, previous or {}, model.env, step, set_id='interactive')
                self.writers['trajectories'].writerow([row[key] for key in TRAJECTORY_COLUMNS] +
                    [self.samples, step, group, math.degrees(row['head']), agent.dx, agent.dy,
                     model.env.width, model.env.height])
                count += 1
        mouse_row = self.mouse_trajectory.sample(mouse_position, step)
        self.writers['mouse'].writerow((self.samples, step, 'mouse',
            'mouse_attractor' if cursor_mode == 'attract' else 'mouse_predator',
            *mouse_row, model.env.width, model.env.height))
        for i, resource in enumerate(model.env.features.resources):
            x, y = resource["position"]
            self.writers["resources"].writerow((self.samples,step,i+1,x*model.env.width,y*model.env.height,
                resource["quantity"],model.env.features.remaining[i] if resource["quantity"] else ""))
        self.samples += 1
        self.recorded_rows += count + int(bool(mouse_row[0]))

    def record_traits(self, model, step):
        """Write new or changed individual trait assignments."""
        for name, agents in model.groups.items():
            atype = model.agent_types[name]
            for agent in agents:
                previous = self.recorded_traits.get(agent.unique_id)
                if previous is not None and name not in self.traits_dirty:
                    continue
                values = {key: float(agent.individual.get(key, getattr(atype, key))) for key in _TRAIT_LABELS}
                for key, value in values.items():
                    if previous is None or value != previous[key]:
                        self.writers['traits'].writerow((step, step + 1, self.samples,
                            'initial' if previous is None else 'change', agent.unique_id, name, key, value))
                self.recorded_traits[agent.unique_id] = values
        self.traits_dirty.clear()

    def parameter_event(self, step, event, parameter, old_value, new_value):
        self.writers['parameters'].writerow((step, step + 1, self.samples, event, parameter, old_value, new_value))

    def log_changes(self, step, current):
        """Record changed values in the parameter timeline."""
        initial = not self.previous_parameters
        for key in sorted(current.keys() | self.previous_parameters.keys()):
            old = self.previous_parameters.get(key, 'null')
            new = current.get(key, 'null')
            if initial or old != new:
                self.parameter_event(step, 'initial' if initial else 'change', key, old, new)
        self.previous_parameters = dict(current)

    def export(self, filename):
        """Copy the recording buffers to their corresponding CSV files."""
        path = Path(filename)
        for name, handle in self.files.items():
            target = path if name == 'trajectories' else path.with_name(path.stem + '-' + name + '.csv')
            handle.flush()
            handle.seek(0)
            try:
                with target.open('w', newline='', encoding='utf-8') as output:
                    shutil.copyfileobj(handle, output)
            finally:
                handle.seek(0, 2)

    def close(self):
        """Release all temporary files."""
        for handle in self.files.values():
            handle.close()
