"""Shared trajectory schema and individual native-step kinematics."""
from chimesim.analysis.metrics import individual_kinematics

TRAJECTORY_COLUMNS = ('set', 't', 'id', 'x', 'y', 'head', 'speed', 'condition', 'rep',
                      'frame', 'vx', 'vy', 'heading_rad', 'displacement_x', 'displacement_y',
                      'distance', 'acceleration_x', 'acceleration_y', 'acceleration',
                      'speed_change', 'turn_rad', 'turn_rate')


def agent_snapshot(agents):
    """Capture the state immediately before a model step."""
    return {a.unique_id: (a.x, a.y, a.dx, a.dy, a.heading) for a in agents}


def trajectory_row(agent, previous, environment, frame, set_id='c0_r0', condition=0, rep=0):
    """Combine identity and time with shared scientific movement measurements."""
    measurements = individual_kinematics(agent, previous, environment)
    row = dict(set=set_id, t=frame, id=agent.unique_id, x=agent.x, y=agent.y,
               head=measurements.pop('head'), speed=measurements.pop('speed'),
               condition=condition, rep=rep, frame=frame)
    row.update(measurements)
    return row
