"""
Rigid body with a symmetry axis.

Holds mass, inertia, position, velocity, orientation, and angular velocity. Provides body↔world coordinate transformations
and kinematic computations.

Coordinate system (right-hand rule):
    X = horizontal throw direction
    Y = vertical (up)
    Z = lateral (right, when facing throw direction)

Body frame:
    z = longitudinal axis (symmetry axis, COM → leading end)
    x, y = lateral axes (perpendicular to z, symmetric)
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

from pyfly.core.transforms import orthonormal_basis_from_z


class RigidBody:
    """
    A rigid body with a symmetry axis: mass, attitude and motion.

    Parameters
    ----------
    mass : float
        Total mass [kg].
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
        If 4-element: quaternion [x, y, z, w] (scalar-last).
        If Rotation object: used directly.
    angular_velocity_body : array_like, shape (3,), optional
        Angular velocity in body frame [rad/s]. Defaults to zero.
    roll_angle : float, optional
        If orientation is a vector, specifies roll about the symmetry axis
        [rad], positive by the right-hand rule about COM→tip.

    Attributes
    ----------
    mass : float
    I_parallel : float
    I_perp : float
    rotation : Rotation
        Scipy Rotation object for body→world transforms.
    position : ndarray (3,)
    velocity : ndarray (3,)
    angular_velocity_body : ndarray (3,)
    """

    def __init__(self, mass, I_parallel, I_perp,
                 position, velocity, orientation, angular_velocity_body=None,
                 roll_angle=None):
        self.mass = float(mass)
        self.I_parallel = float(I_parallel)
        self.I_perp = float(I_perp)
        self.position = np.array(position, dtype=float).reshape(3)
        self.velocity = np.array(velocity, dtype=float).reshape(3)

        self._set_orientation(orientation, roll_angle)

        if angular_velocity_body is None:
            self.angular_velocity_body = np.zeros(3)
        else:
            self.angular_velocity_body = np.array(
                angular_velocity_body, dtype=float).reshape(3)

    # ------------------------------------------------------------------
    # Orientation
    # ------------------------------------------------------------------
    def _set_orientation(self, orientation, roll_angle=None):
        if isinstance(orientation, R):
            self.rotation = R.from_matrix(orientation.as_matrix())
        elif isinstance(orientation, (list, tuple, np.ndarray)):
            orientation = np.asarray(orientation, dtype=float)
            if orientation.shape == (3, 3):
                self.rotation = R.from_matrix(orientation)
            elif orientation.shape == (4,):
                self.rotation = R.from_quat(orientation)
            elif orientation.shape == (3,):
                z = orientation / np.linalg.norm(orientation)
                if roll_angle is None:
                    mat = orthonormal_basis_from_z(z)
                else:
                    R0 = orthonormal_basis_from_z(z)
                    c, s = np.cos(roll_angle), np.sin(roll_angle)
                    R_roll = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
                    mat = R0 @ R_roll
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
        """Unit vector from COM to the leading end (world frame)."""
        return self.rotation.as_matrix()[:, 2].copy()

    @property
    def orientation_quat(self):
        """Orientation as quaternion [x, y, z, w] (scalar-last)."""
        return self.rotation.as_quat()

    @property
    def rotation_matrix(self):
        """Rotation matrix body→world (3×3)."""
        return self.rotation.as_matrix().copy()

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
            Angle between symmetry axis and relative air velocity [rad].
        horizontal_angle : float
            Horizontal (azimuth) angle between projections onto the ground (XZ) plane [rad].
        vertical_angle : float
            Elevation difference: symmetry axis minus air velocity [rad].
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

        This is the angle between the symmetry axis and the relative wind.
        """
        return self.angles_of_attack(wind_velocity)[0]

    def get_sideslip_angle(self, wind_velocity):
        """
        Sideslip angle [rad] — horizontal component of AoA.

        The angle between the projection of the symmetry axis and the relative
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

        Pitch plane: vertical plane containing the symmetry axis.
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
