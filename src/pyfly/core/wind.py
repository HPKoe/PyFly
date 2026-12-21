"""Wind vectors from a direction and a speed."""

import numpy as np


def wind_velocity_from_direction(phi_deg, speed):
    """World-frame wind velocity for azimuth ``phi_deg``.

    0° = headwind, 90° = blowing towards +Z (from the thrower's left),
    180° = tailwind, 270° = from the right.
    """
    r = np.radians(phi_deg)
    return np.array([-speed * np.cos(r), 0.0, speed * np.sin(r)])


def wind_from_hildebrand(gamma_deg, speed):
    """Wind velocity for the angle used by Hildebrand et al. (2009).

    There 0° is a tailwind; the conversion is ``phi = 180° - gamma``.
    """
    return wind_velocity_from_direction(180.0 - gamma_deg, speed)
