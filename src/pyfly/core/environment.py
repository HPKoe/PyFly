"""Surroundings of a flight: gravity, air density and wind."""

from dataclasses import dataclass

GRAVITY = 9.81267          # Local gravitational acceleration [m/s²]
RHO_AIR = 1.18             # Air density at 25 °C [kg/m³]


@dataclass(frozen=True)
class Environment:
    """
    Parameters
    ----------
    gravity : float
        Gravitational acceleration [m/s²].
    air_density : float
        Air density [kg/m³]; 0 gives a flight in a vacuum.
    wind : tuple of 3 floats
        Wind velocity in world coordinates [m/s], the same at every height.
        Use :func:`pyfly.core.wind.wind_velocity_from_direction` for angles.
    """

    gravity: float = GRAVITY
    air_density: float = RHO_AIR
    wind: tuple = (0.0, 0.0, 0.0)

    def __post_init__(self):
        wind = tuple(float(w) for w in self.wind)
        if len(wind) != 3:
            raise ValueError("wind must have three components")
        if self.air_density < 0:
            raise ValueError("air_density must not be negative")
        object.__setattr__(self, "wind", wind)
