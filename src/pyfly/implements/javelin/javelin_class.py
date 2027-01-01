"""The javelin as a rigid body with a tip and a tail."""

import numpy as np

from pyfly.core.aerodynamics import compute_aero_force
from pyfly.core.rigid_body import RigidBody


class Javelin(RigidBody):
    """
    A :class:`~pyfly.core.rigid_body.RigidBody` with a length and a tip.

    Parameters
    ----------
    length : float
        Total length [m].
    com_from_front : float
        Distance from front tip to COM [m].

    The other parameters are those of ``RigidBody``.
    """

    def __init__(self, mass, length, com_from_front, I_parallel, I_perp,
                 position, velocity, orientation, angular_velocity_body=None,
                 roll_angle=None):
        super().__init__(mass, I_parallel, I_perp, position, velocity,
                         orientation, angular_velocity_body, roll_angle)
        self.length = float(length)
        self.com_from_front = float(com_from_front)

    @classmethod
    def from_hollow_shell(cls, shell, position, velocity, orientation,
                          angular_velocity_body=None, roll_angle=None):
        """
        Construct a Javelin from a JavelinHollowShell geometry.

        Parameters
        ----------
        shell : JavelinHollowShell
            Pre-computed hollow shell with mass, COM, inertia.
        position, velocity, orientation, angular_velocity_body, roll_angle :
            Same as __init__.
        """
        return cls(
            mass=shell.mass,
            length=shell.length,
            com_from_front=shell.com_from_tip,
            I_parallel=shell.I_parallel,
            I_perp=shell.I_perp,
            position=position,
            velocity=velocity,
            orientation=orientation,
            angular_velocity_body=angular_velocity_body,
            roll_angle=roll_angle,
        )

    @classmethod
    def from_legacy_defaults(cls, position, velocity, orientation,
                             angular_velocity_body=None, roll_angle=None):
        """
        Construct a Javelin using the legacy hardcoded constants.

        Useful for backward compatibility testing.
        """
        return cls(
            mass=0.814, length=2.6, com_from_front=1.0,
            I_parallel=0.01, I_perp=0.428,
            position=position, velocity=velocity,
            orientation=orientation,
            angular_velocity_body=angular_velocity_body,
            roll_angle=roll_angle,
        )

    @classmethod
    def from_front_velocity(cls, mass, length, com_from_front, I_parallel, I_perp,
                            position, velocity, front_velocity, orientation,
                            roll_angle=None):
        """
        Alternative constructor computing angular velocity from front-end velocity.

        Spin about the longitudinal axis is set to zero.
        """
        obj = cls(mass, length, com_from_front, I_parallel, I_perp,
                  position, velocity, orientation, roll_angle=roll_angle)
        obj.set_angular_velocity_from_front(front_velocity)
        return obj

    @property
    def front_offset(self):
        """Vector from COM to front tip in world frame."""
        return self.orientation * self.com_from_front

    def front_position(self):
        """Position of the front tip in world coordinates."""
        return self.position + self.front_offset

    def front_velocity(self):
        """Velocity of the front tip in world coordinates."""
        omega_world = self.angular_velocity_world()
        return self.velocity + np.cross(omega_world, self.front_offset)

    def set_angular_velocity_from_front(self, front_velocity):
        """
        Set angular velocity from front-tip velocity (zero longitudinal spin).

        v_front = v_com + ω × r_front
        """
        front_vel = np.asarray(front_velocity, dtype=float).reshape(3)
        r = self.front_offset
        delta_v = front_vel - self.velocity
        r2 = np.dot(r, r)
        if r2 < 1e-12:
            raise ValueError("Front offset is zero; cannot determine angular velocity.")
        omega_perp_world = np.cross(r, delta_v) / r2
        self.angular_velocity_body = self.world_to_body(omega_perp_world)

    def aerodynamic_forces(self, wind_velocity, air_density,
                           drag_coefficient, lift_coefficient, reference_area):
        """
        Aerodynamic force and moment in body frame for given coefficients.

        The force geometry comes from :func:`pyfly.core.aerodynamics.compute_aero_force`,
        the same one the flight simulation uses.  Centre of pressure is assumed at the geometric centre.

        Parameters
        ----------
        wind_velocity : array_like, shape (3,)
            Wind velocity in world coordinates [m/s].
        air_density : float
            Air density [kg/m³].
        drag_coefficient : float
            Drag coefficient (dimensionless, positive).
        lift_coefficient : float
            Lift coefficient (dimensionless).
        reference_area : float
            Reference cross-sectional area [m²].

        Returns
        -------
        force_body : ndarray, shape (3,)
            Aerodynamic force in body frame [N].
        moment_body : ndarray, shape (3,)
            Aerodynamic moment about COM in body frame [N·m].
        """
        v_air = self.velocity - np.asarray(wind_velocity, dtype=float).reshape(3)
        speed = np.linalg.norm(v_air)
        if speed < 1e-12:
            return np.zeros(3), np.zeros(3)

        q = 0.5 * air_density * speed**2 * reference_area
        f_drag, f_lift = compute_aero_force(
            v_air / speed, self.orientation, drag_coefficient, lift_coefficient, q)
        force_body = self.world_to_body(f_drag + f_lift)

        # CP is aft of COM (towards tail) in the physical javelin.
        # Body z = COM → tip; CP position → negative z.
        d = self.com_from_front - (self.length / 2.0)
        cp_offset_body = np.array([0., 0., d])
        moment_body = np.cross(cp_offset_body, force_body)

        return force_body, moment_body

    def aerodynamic_forces_world(self, wind_velocity, air_density,
                                 drag_coefficient, lift_coefficient, reference_area):
        """
        Simplified aerodynamic force and moment in world frame.
        """
        force_body, moment_body = self.aerodynamic_forces(
            wind_velocity, air_density, drag_coefficient, lift_coefficient, reference_area)
        force_world = self.body_to_world(force_body)
        moment_world = self.body_to_world(moment_body)
        return force_world, moment_world

    def __repr__(self):
        return (
            f"Javelin(mass={self.mass:.3f}, L={self.length:.3f}, "
            f"COM={self.com_from_front:.3f} from front, "
            f"I_perp={self.I_perp:.4f})"
        )
