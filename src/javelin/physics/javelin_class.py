"""
Javelin rigid body class.

Represents the javelin as a rigid body with mass, inertia, position, velocity,
orientation, and angular velocity. Provides body↔world coordinate transformations
and kinematic computations.

Coordinate system (right-hand rule):
    X = horizontal throw direction
    Y = vertical (up)
    Z = lateral (right, when facing throw direction)

Body frame:
    z = longitudinal axis (COM → front tip)
    x, y = lateral axes (perpendicular to z, symmetric)
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

from javelin.physics.transforms import orthonormal_basis_from_z
from javelin.geometry.hollow_shell import JavelinHollowShell, HollowShellSegment


class Javelin:
    """
    A javelin rigid body for flight simulation.

    Parameters
    ----------
    mass : float
        Total mass [kg].
    length : float
        Total length [m].
    com_from_front : float
        Distance from front tip to COM [m].
    I_parallel : float
        Moment of inertia about the longitudinal axis [kg·m²].
    I_perp : float
        Moment of inertia about any transverse axis through COM [kg·m²].
    position : array_like, shape (3,)
        COM position in world coordinates [m].
    velocity : array_like, shape (3,)
        COM velocity in world coordinates [m/s].
    orientation : array_like or Rotation, shape (3,) or (3,3) or (4,)
        If 3-element: unit vector (COM→front) in world frame.
        If 3×3 matrix: rotation matrix body→world.
        If 4-element: quaternion [w, x, y, z].
        If Rotation object: used directly.
    angular_velocity_body : array_like, shape (3,), optional
        Angular velocity in body frame [rad/s]. Defaults to zero.
    roll_angle : float, optional
        If orientation is a vector, specifies roll about the javelin axis [rad].

    Attributes
    ----------
    mass : float
    length : float
    com_from_front : float
    I_parallel : float
    I_perp : float
    rotation : Rotation
        Scipy Rotation object for body→world transforms.
    position : ndarray (3,)
    velocity : ndarray (3,)
    angular_velocity_body : ndarray (3,)
    """

    def __init__(self, mass, length, com_from_front, I_parallel, I_perp,
                 position, velocity, orientation, angular_velocity_body=None,
                 roll_angle=None):
        self.mass = float(mass)
        self.length = float(length)
        self.com_from_front = float(com_from_front)
        self.I_parallel = float(I_parallel)
        self.I_perp = float(I_perp)
        self.position = np.asarray(position, dtype=float).reshape(3)
        self.velocity = np.asarray(velocity, dtype=float).reshape(3)

        self._set_orientation(orientation, roll_angle)

        if angular_velocity_body is None:
            self.angular_velocity_body = np.zeros(3)
        else:
            self.angular_velocity_body = np.asarray(
                angular_velocity_body, dtype=float).reshape(3)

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

    # ------------------------------------------------------------------
    # Orientation
    # ------------------------------------------------------------------
    def _set_orientation(self, orientation, roll_angle=None):
        if isinstance(orientation, R):
            self.rotation = R.from_matrix(orientation.as_matrix())
        elif isinstance(orientation, np.ndarray) and orientation.shape == (3, 3):
            self.rotation = R.from_matrix(orientation)
        elif isinstance(orientation, (list, tuple, np.ndarray)):
            orientation = np.asarray(orientation)
            if orientation.shape == (4,):
                self.rotation = R.from_quat(orientation)
            elif orientation.shape == (3,):
                z = orientation / np.linalg.norm(orientation)
                if roll_angle is None:
                    mat = orthonormal_basis_from_z(z)
                else:
                    R0 = orthonormal_basis_from_z(z)
                    c, s = np.cos(roll_angle), np.sin(roll_angle)
                    R_roll = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
                    mat = R0 @ R_roll.T
                self.rotation = R.from_matrix(mat)
            else:
                raise ValueError(
                    "orientation must be 3-vector, 4-quat, 3x3 matrix, or Rotation")
        else:
            raise ValueError(
                "orientation must be 3-vector, 4-quat, 3x3 matrix, or Rotation")

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def orientation(self):
        """Unit vector from COM to front tip (world frame)."""
        return self.rotation.as_matrix()[:, 2].copy()

    @property
    def orientation_quat(self):
        """Orientation as quaternion [w, x, y, z]."""
        return self.rotation.as_quat()

    @property
    def rotation_matrix(self):
        """Rotation matrix body→world (3×3)."""
        return self.rotation.as_matrix().copy()

    @property
    def front_offset(self):
        """Vector from COM to front tip in world frame."""
        return self.orientation * self.com_from_front

    # ------------------------------------------------------------------
    # Transform methods
    # ------------------------------------------------------------------
    def body_to_world(self, v_body):
        """
        Transform a vector from body frame to world frame.

        Parameters
        ----------
        v_body : array_like, shape (3,)
            Vector in body coordinates.

        Returns
        -------
        v_world : ndarray, shape (3,)
        """
        return self.rotation.apply(np.asarray(v_body))

    def world_to_body(self, v_world):
        """
        Transform a vector from world frame to body frame.

        Parameters
        ----------
        v_world : array_like, shape (3,)
            Vector in world coordinates.

        Returns
        -------
        v_body : ndarray, shape (3,)
        """
        return self.rotation.inv().apply(np.asarray(v_world))

    def inertia_tensor_world(self):
        """
        Inertia tensor about COM expressed in world frame.

        Returns
        -------
        I_world : ndarray, shape (3, 3)
        """
        I_body = np.diag([self.I_perp, self.I_perp, self.I_parallel])
        R_mat = self.rotation.as_matrix()
        return R_mat @ I_body @ R_mat.T

    def moment_about_axis(self, axis):
        """
        Moment of inertia about an arbitrary axis through COM.

        Parameters
        ----------
        axis : array_like, shape (3,)
            Unit vector in world coordinates.

        Returns
        -------
        float
        """
        axis = np.asarray(axis, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
        I_world = self.inertia_tensor_world()
        return axis @ I_world @ axis

    def angular_velocity_world(self):
        """Angular velocity expressed in world frame."""
        return self.body_to_world(self.angular_velocity_body)

    def angular_velocity_component(self, axis):
        """Component of angular velocity along an arbitrary world axis."""
        axis = np.asarray(axis, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
        return np.dot(self.angular_velocity_world(), axis)

    # ------------------------------------------------------------------
    # Kinematics
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # Aerodynamic angles
    # ------------------------------------------------------------------
    def angles_of_attack(self, wind_velocity):
        """
        Compute total, horizontal, and vertical angles of attack.

        Parameters
        ----------
        wind_velocity : array_like, shape (3,)
            Wind velocity in world coordinates [m/s].

        Returns
        -------
        total_angle : float
            Angle between javelin axis and relative air velocity [rad].
        horizontal_angle : float
            Horizontal (azimuth) angle between projections onto the ground (XZ) plane [rad].
        vertical_angle : float
            Elevation difference: javelin axis minus air velocity [rad].
        """
        v_air = self.velocity - np.asarray(wind_velocity, dtype=float).reshape(3)
        v_norm = np.linalg.norm(v_air)
        if v_norm < 1e-12:
            return 0.0, 0.0, 0.0

        u = self.orientation
        v_dir = v_air / v_norm

        cos_total = np.clip(np.dot(u, v_dir), -1.0, 1.0)
        total = np.arccos(cos_total)

        k = np.array([0., 1., 0.])   # up
        u_horiz = u - np.dot(u, k) * k
        v_horiz = v_dir - np.dot(v_dir, k) * k

        norm_u_h = np.linalg.norm(u_horiz)
        norm_v_h = np.linalg.norm(v_horiz)
        if norm_u_h < 1e-12 or norm_v_h < 1e-12:
            horiz_angle = 0.0
        else:
            u_h_unit = u_horiz / norm_u_h
            v_h_unit = v_horiz / norm_v_h
            cos_h = np.clip(np.dot(u_h_unit, v_h_unit), -1.0, 1.0)
            horiz_angle = np.arccos(cos_h)

        elev_u = np.arcsin(np.clip(u[1], -1.0, 1.0))
        elev_v = np.arcsin(np.clip(v_dir[1], -1.0, 1.0))
        vert_angle = elev_u - elev_v

        return total, horiz_angle, vert_angle

    def get_angle_of_attack(self, wind_velocity):
        """
        Total angle of attack (scalar) [rad].

        This is the angle between the javelin axis and the relative wind.
        """
        return self.angles_of_attack(wind_velocity)[0]

    def get_sideslip_angle(self, wind_velocity):
        """
        Sideslip angle [rad] — horizontal component of AoA.

        The angle between the projection of the javelin axis and the relative
        wind onto the horizontal (XZ) plane.
        """
        return self.angles_of_attack(wind_velocity)[1]

    # ------------------------------------------------------------------
    # Pitch / sideslip decomposition (T5)
    # ------------------------------------------------------------------
    def pitch_sideslip_decomposition(self, wind_velocity):
        """
        Decompose the relative airflow into pitch and sideslip components
        in a body-aligned frame.

        Pitch plane: vertical plane containing the javelin axis.
            ŷ_p = normalize(up × ẑ_b)   (horizontal, to the left of the nose)
            x̂_p = ŷ_p × ẑ_b             (perpendicular to axis, belly side)
        Body-aligned flow components:
            u = v̂ · ẑ_b   (axial component)
            w = v̂ · x̂_p   (pitch component, perpendicular to axis in pitch plane)
            s = v̂ · ŷ_p   (sideslip component, lateral)

        Angles:
            α_p = atan2(w, u)   — positive when the nose points above the airflow
            β   = arcsin(s)     — positive when the nose points to the right of it

        They satisfy cos(α_total) = cos(α_p) · cos(β).

        Singularity: when ẑ_b is vertical (parallel to up), the pitch
        plane is undefined. In that case, we set β = total AoA and α_p = 0.

        Parameters
        ----------
        wind_velocity : array_like, shape (3,)
            Wind velocity in world coordinates [m/s].

        Returns
        -------
        alpha_pitch : float
            Pitch angle of attack [rad].
        beta_sideslip : float
            Sideslip angle [rad].
        alpha_total : float
            Total angle of attack (for verification of identity) [rad].
        """
        v_air = self.velocity - np.asarray(wind_velocity, dtype=float).reshape(3)
        speed = np.linalg.norm(v_air)
        if speed < 1e-12:
            return 0.0, 0.0, 0.0

        v_hat = v_air / speed
        z_b = self.orientation  # body z in world
        up = np.array([0.0, 1.0, 0.0])

        # Check singularity: z_b parallel to up
        cross_axis = np.cross(up, z_b)
        if np.linalg.norm(cross_axis) < 1e-12:
            # ẑ_b is vertical — pitch plane undefined
            alpha_total = np.arccos(np.clip(np.dot(z_b, v_hat), -1.0, 1.0))
            # In this degenerate case, all transverse flow is sideslip
            return 0.0, float(alpha_total), float(alpha_total)

        # Pitch plane basis
        y_p = cross_axis / np.linalg.norm(cross_axis)  # horizontal, lateral
        x_p = np.cross(y_p, z_b)                         # in pitch plane, ⟂ to axis
        x_p = x_p / np.linalg.norm(x_p)

        # Flow components
        u = float(np.dot(v_hat, z_b))   # axial
        w = float(np.dot(v_hat, x_p))   # pitch (perpendicular to axis in pitch plane)
        s = float(np.dot(v_hat, y_p))   # sideslip (lateral)

        alpha_pitch = np.arctan2(w, u)
        beta_sideslip = np.arcsin(np.clip(s, -1.0, 1.0))

        # Total AoA for verification
        cos_total = np.clip(np.dot(z_b, v_hat), -1.0, 1.0)
        alpha_total = np.arccos(cos_total)

        return float(alpha_pitch), float(beta_sideslip), float(alpha_total)

    # ------------------------------------------------------------------
    # Aerodynamic forces (simplified — enhanced version in aerodynamics.py)
    # ------------------------------------------------------------------
    def aerodynamic_forces(self, wind_velocity, air_density,
                           drag_coefficient, lift_coefficient, reference_area):
        """
        Simplified aerodynamic force and moment in body frame.

        Centre of pressure is assumed at the geometric centre.
        Enhanced model in `javelin.physics.aerodynamics`.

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

        v_air_body = self.world_to_body(v_air)
        v_air_body_dir = v_air_body / speed
        q = 0.5 * air_density * speed**2 * reference_area

        force_body = -drag_coefficient * q * v_air_body_dir

        z_body = np.array([0., 0., 1.])
        lift_dir = np.cross(v_air_body_dir, z_body)
        lift_norm = np.linalg.norm(lift_dir)
        if lift_norm > 1e-12:
            lift_dir /= lift_norm
            force_body += lift_coefficient * q * lift_dir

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
