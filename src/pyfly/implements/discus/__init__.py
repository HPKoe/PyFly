"""Discus: properties, aerodynamic models, release and rules.

Release angles follow Hubbard & Cheng (2007): flight angle of the velocity,
then pitch (leading edge up) and roll (right edge down for a positive angle)
of the disc.  Their frame has z pointing down; here Y points up and Z to the
right, so all published angles can be used unchanged.

Spin of a right-handed thrower is clockwise seen from above.  A left-handed
throw is the mirror image: roll and spin change sign, see ``hand``.
"""

from dataclasses import dataclass, replace
from math import atan2, cos, degrees, hypot, pi, radians, sin

import numpy as np

from pyfly.core.environment import Environment
from pyfly.core.flight import body_axis, fly, make_state, time_step_for_spin
from pyfly.core.implement import Implement
from pyfly.implements.discus.models import DEFAULT_MODEL, build_model

SECTOR_DEG = 34.92          # landing sector of discus and hammer
CIRCLE_RADIUS = 1.25        # [m] inner radius of the throwing circle


@dataclass(frozen=True)
class DiscusProperties:
    """Mass [kg], diameter [m], moments of inertia [kg m²], rim thickness [m]."""

    mass: float
    diameter: float
    inertia_axial: float
    inertia_transverse: float
    rim_thickness: float
    typical_spin: float     # [rad/s]


# Hubbard & Cheng (2007).  Other sources differ, mostly for the women's
# discus: axial 0.0044 (Hildebrand et al.) and 0.0055-0.0060 (Seo et al.).
MEN = DiscusProperties(2.0, 0.221, 0.0149, 0.0075, 0.012, 42.0)
WOMEN = DiscusProperties(1.0, 0.182, 0.00549, 0.00275, 0.012, 60.0)


def seo_transverse_inertia(axial):
    """Transverse moment of inertia from the axial one, fit by Seo et al. (2015)
    for women's discs [kg m²]."""
    return 1.92 * axial - 0.00813


def discus(sex="men", model=DEFAULT_MODEL, properties=None, measure="release",
           release_offset=0.0):
    """Describe a discus for the general simulator.

    Parameters
    ----------
    sex : "men" or "women" — selects the default properties.
    model : str — aerodynamic model, see :mod:`pyfly.implements.discus.models`.
    properties : DiscusProperties, optional — replaces the default values.
    measure : "release" or "circle"
        ``"release"``: horizontal distance from the release point, as in the
        papers.  ``"circle"``: by the rules, from the inside of the throwing
        circle along the line to its centre; the release point lies
        ``release_offset`` metres in front of the centre.
    """
    p = properties or {"men": MEN, "women": WOMEN}[sex]
    aero = build_model(model, p.diameter)
    radius, half_rim = p.diameter / 2.0, p.rim_thickness / 2.0

    def lowest_point(axis_up):
        flat = max(0.0, 1.0 - axis_up * axis_up) ** 0.5
        return -(radius * flat + half_rim * abs(axis_up))

    def from_centre(state):
        return state[0] + release_offset, state[2]

    def check_landing(state):
        x, z = from_centre(state)
        if abs(degrees(atan2(z, x))) > SECTOR_DEG / 2.0:
            return ["landed outside the sector"]
        return []

    def distance(state):
        if measure == "release":
            return float(hypot(state[0], state[2]))
        return float(hypot(*from_centre(state)) - CIRCLE_RADIUS)

    if measure not in ("release", "circle"):
        raise ValueError("measure must be 'release' or 'circle'")
    return Implement(f"discus {sex}", p.mass, p.inertia_axial,
                     p.inertia_transverse, aero, lowest_point, check_landing,
                     distance)


def release_attitude(pitch_deg, roll_deg, direction_deg=0.0):
    """Body axes (columns: x forward along the disc, y, z normal) in world
    coordinates for pitch, roll and the horizontal direction of the throw."""
    th, ph, ps = radians(pitch_deg), radians(roll_deg), radians(direction_deg)
    # Hubbard & Cheng: body axes in their frame (x forward, y right, z down)
    rows = np.array([
        [cos(th), 0.0, -sin(th)],
        [sin(th) * sin(ph), cos(ph), cos(th) * sin(ph)],
        [sin(th) * cos(ph), -sin(ph), cos(th) * cos(ph)],
    ])
    to_world = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
    turn = np.array([[cos(ps), 0.0, -sin(ps)], [0.0, 1.0, 0.0], [sin(ps), 0.0, cos(ps)]])
    x_axis = turn @ to_world @ rows[0]
    z_axis = -(turn @ to_world @ rows[2])         # their z is down
    return x_axis, z_axis


def release_state(speed, flight_angle_deg, pitch_deg, roll_deg, spin=None,
                  height=1.8, direction_deg=0.0, hand="right", sex="men",
                  implement=None, env=None):
    """State vector of a discus at release.

    Parameters
    ----------
    speed : float — [m/s]
    flight_angle_deg : float — elevation of the velocity [deg].
    pitch_deg, roll_deg : float — attitude of the disc [deg].
    spin : float, optional — [rad/s], default: typical value for ``sex``.
    height : float — [m]
    direction_deg : float — horizontal direction of the throw, positive to
        the right [deg].
    hand : "right" or "left" — a left-handed throw is the mirror image.
    implement, env : optional — used to choose the rotation across the axis
        that avoids wobble (Hubbard & Cheng 2007, Appendix A).
    """
    if hand not in ("right", "left"):
        raise ValueError("hand must be 'right' or 'left'")
    sign = 1.0 if hand == "right" else -1.0
    if spin is None:
        spin = {"men": MEN, "women": WOMEN}[sex].typical_spin
    b, ps = radians(flight_angle_deg), radians(direction_deg)
    velocity = speed * np.array([cos(b) * cos(ps), sin(b), cos(b) * sin(ps)])
    _, axis = release_attitude(pitch_deg, sign * roll_deg, sign * direction_deg)
    velocity[2] *= sign
    # Clockwise from above for a right-handed thrower: spin vector points down.
    state = make_state([0.0, height, 0.0], velocity, axis, spin=-sign * spin)
    implement = implement or discus(sex)
    return without_wobble(state, implement, env or Environment())


def without_wobble(state, implement, env):
    """Add the transverse rotation that lets the axis follow the moment.

    For a fast top the moment M turns the axis at ``M / (I_axial * spin)``;
    starting with this rate avoids a nutation that a thrown discus does not
    show.
    """
    from pyfly.core.flight import make_derivative
    state = state.copy()
    spin = state[12]
    if abs(spin) < 1e-9:
        return state
    probe = state.copy()
    probe[10:12] = 0.0
    rates = make_derivative(implement, env)(0.0, probe)
    moment = rates[10:12] * implement.inertia_transverse
    state[10] = -moment[1] / (implement.inertia_axial * spin)
    state[11] = moment[0] / (implement.inertia_axial * spin)
    return state


def simulate_throw(speed, flight_angle_deg, pitch_deg, roll_deg, spin=None,
                   height=1.8, direction_deg=0.0, hand="right", sex="men",
                   implement=None, env=None, dt=None, t_max=15.0):
    """One discus throw.  Returns the result of :func:`pyfly.core.flight.fly`."""
    implement = implement or discus(sex)
    env = env or Environment(air_density=1.23, gravity=9.81)
    state = release_state(speed, flight_angle_deg, pitch_deg, roll_deg, spin,
                          height, direction_deg, hand, sex, implement, env)
    if dt is None:
        dt = time_step_for_spin(state[12], 0.01)
    return fly(implement, state, env, dt=dt, t_max=t_max)


#: Search limits for flight angle, pitch and roll [deg].
RELEASE_BOUNDS = [(20.0, 50.0), (0.0, 50.0), (-30.0, 120.0)]


def best_release(speed=25.0, sex="men", spin=None, implement=None, env=None,
                 height=1.8, hand="right", n_starts=8, seed=0, dt=None):
    """Flight angle, pitch and roll with the longest valid throw.

    Returns
    -------
    SearchResult — ``x`` = (flight angle, pitch, roll) [deg], ``value`` =
    distance [m]; ``optima`` lists every distinct optimum found.
    """
    from pyfly.optimization.search import maximize
    implement = implement or discus(sex)
    env = env or Environment(air_density=1.23, gravity=9.81)

    def distance(x):
        res = simulate_throw(speed, *x, spin=spin, height=height, hand=hand,
                             sex=sex, implement=implement, env=env, dt=dt)
        return res["distance"] if res["valid"] else -np.inf

    return maximize(distance, RELEASE_BOUNDS, n_starts=n_starts, seed=seed)
