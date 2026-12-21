"""Shot put and hammer: bodies with drag but without lift or moment.

The hammer is treated as a point mass whose drag area includes wire and
handle.  Head, wire and handle do not form a rigid body, but their rotation
hardly changes the path of the common centre of mass.

The drag coefficients are assumptions, not measurements of the implements:
a smooth sphere below the critical Reynolds number (0.47) and a cylinder
across the flow (1.1 to 1.2).
"""

from math import cos, pi, radians, sin

from pyfly.core.environment import Environment
from pyfly.core.flight import fly, make_state
from pyfly.core.implement import AeroModel, Implement

SPHERE_CD = 0.47
CYLINDER_CD = 1.1


def _constant(value):
    return lambda alpha_deg: value


def _ball(name, mass, diameter, drag_area, source):
    """Solid sphere with a given total drag area [m²]."""
    area = pi * diameter**2 / 4.0
    inertia = 0.1 * mass * diameter**2          # 2/5 m r²
    aero = AeroModel(
        name="constant drag", area=area, length=diameter,
        drag=_constant(drag_area / area), lift=_constant(0.0),
        valid_deg=(0.0, 180.0), source=source)
    radius = diameter / 2.0
    return Implement(name, mass, inertia, inertia, aero,
                     lowest_point=lambda axis_up: -radius)


def shot_put(sex="men", drag_coefficient=SPHERE_CD):
    """Shot: 7.26 kg and 120 mm (men), 4 kg and 103 mm (women)."""
    mass, diameter = {"men": (7.26, 0.120), "women": (4.0, 0.103)}[sex]
    drag_area = drag_coefficient * pi * diameter**2 / 4.0
    return _ball(f"shot put {sex}", mass, diameter, drag_area, "smooth sphere")


def hammer(sex="men", drag_coefficient=SPHERE_CD):
    """Hammer as a point mass: 7.26 kg (men), 4 kg (women) in total.

    Drag area: head, plus wire (3 mm x 1 m) and handle (about 0.11 m x 0.02 m)
    averaged over all directions of a rotating wire (mean of sin³ over the
    circle is 4/(3 pi)).
    """
    mass, diameter = {"men": (7.26, 0.120), "women": (4.0, 0.100)}[sex]
    wire_and_handle = CYLINDER_CD * (0.003 * 1.0 + 0.11 * 0.02) * 4.0 / (3.0 * pi)
    drag_area = drag_coefficient * pi * diameter**2 / 4.0 + wire_and_handle
    return _ball(f"hammer {sex}", mass, diameter, drag_area,
                 "smooth sphere, wire and handle as cylinders")


def simulate_ball(implement, speed, angle_deg, height, env=None, **options):
    """One throw of a ball: release speed [m/s], angle [deg] and height [m]."""
    a = radians(angle_deg)
    state = make_state([0.0, height, 0.0],
                       [speed * cos(a), speed * sin(a), 0.0], [0.0, 0.0, 1.0])
    return fly(implement, state, env or Environment(), **options)
