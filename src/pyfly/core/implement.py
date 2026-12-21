"""What the simulator needs to know about a throwing implement.

An implement is a rigid body with an axis of symmetry (body z).  Everything
that differs between a javelin, a discus and a ball is described by the two
classes below; the equations of motion and the solver are the same for all.
"""

from bisect import bisect_right
from dataclasses import dataclass, replace
from typing import Callable, Optional, Tuple


class Table:
    """Coefficient as a function of the angle of attack, linear between points.

    Outside the table the end values are used; whether an angle is supported
    is decided by :attr:`AeroModel.valid_deg`, never by the table.
    """

    def __init__(self, alpha_deg, values):
        self.alpha = [float(a) for a in alpha_deg]
        self.values = [float(v) for v in values]
        if len(self.alpha) != len(self.values) or len(self.alpha) < 2:
            raise ValueError("a table needs at least two angle/value pairs")
        if any(b <= a for a, b in zip(self.alpha, self.alpha[1:])):
            raise ValueError("the angles must increase")

    def __call__(self, alpha_deg):
        x, a, v = float(alpha_deg), self.alpha, self.values
        if x <= a[0]:
            return v[0]
        if x >= a[-1]:
            return v[-1]
        i = bisect_right(a, x)
        return v[i - 1] + (v[i] - v[i - 1]) * (x - a[i - 1]) / (a[i] - a[i - 1])


@dataclass(frozen=True)
class AeroModel:
    """
    Aerodynamic coefficients together with the area and length they refer to.

    The angle of attack is measured either between the symmetry axis and the
    airflow (``angle="axis"``, slender bodies, 0° to 180°) or between the disc
    plane and the airflow (``angle="plane"``, −90° to 90°, positive when the
    air meets the lower side).  Tables for a disc cover 0° to 90°; lift and
    moment change sign with the angle.

    Parameters
    ----------
    area, length : float
        Reference area [m²] and length [m] of the coefficients.
    drag, lift : callable
        ``f(alpha_deg) -> float``.
    moment : callable, optional
        Pitching moment coefficient about the centre of mass, positive when
        it raises the leading end.
    cp_offset : float, optional
        Point on the body axis where the force acts [m], negative when behind
        the centre of mass.  Alone: a fixed centre of pressure.  With
        ``moment``: the moment refers to that point, and the force adds its
        moment about the centre of mass (a measured moment carried to a body
        with another centre of mass).  Without either there is no moment.
    damping : callable, optional
        ``f(v_air_body, omega_body, air_density) -> (Mx, My, Mz)``: additional
        moment [N·m] caused by the rotation of the body.
    valid_deg : tuple
        Range of angles for which the coefficients are supported.
    """

    name: str
    area: float
    length: float
    drag: Callable
    lift: Callable
    moment: Optional[Callable] = None
    cp_offset: Optional[float] = None
    angle: str = "axis"
    damping: Optional[Callable] = None
    valid_deg: Tuple[float, float] = (0.0, 90.0)
    source: str = ""

    def __post_init__(self):
        if self.angle not in ("axis", "plane"):
            raise ValueError("angle must be 'axis' or 'plane'")


@dataclass(frozen=True)
class Implement:
    """
    A throwing implement.

    Parameters
    ----------
    mass : float
        [kg]
    inertia_axial, inertia_transverse : float
        Moments of inertia about the symmetry axis and across it [kg·m²].
    aero : AeroModel
    lowest_point : callable
        ``f(axis_up) -> float``: height of the lowest point of the body
        relative to the centre of mass [m], as a function of the vertical
        component of the body axis.
    check_landing : callable, optional
        ``f(impact_state) -> list of str`` with the broken landing rules.
    measure : callable, optional
        ``f(impact_state) -> float``: distance of the throw [m].  Default:
        horizontal distance between release point and centre of mass.
    """

    name: str
    mass: float
    inertia_axial: float
    inertia_transverse: float
    aero: AeroModel
    lowest_point: Callable
    check_landing: Optional[Callable] = None
    measure: Optional[Callable] = None

    def with_aero(self, aero):
        """The same body with another aerodynamic model."""
        return replace(self, aero=aero)
