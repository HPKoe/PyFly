import numpy as np


def _orthonormal_basis_from_z(z_axis, reference=np.array([0., 0., 1.])):
    """
    Construct an orthonormal basis (3x3 rotation matrix) given the z-axis.
    The x-axis is chosen perpendicular to both z_axis and a reference vector,
    falling back to another reference if necessary. The y-axis completes the
    right‑handed system.

    Parameters
    ----------
    z_axis : array_like, shape (3,)
        Unit vector defining the third column of the rotation matrix
        (body z‑axis in world coordinates).
    reference : array_like, shape (3,), optional
        A vector used to define the x‑axis direction. If the reference is
        parallel to z_axis, a default reference (1,0,0) is used.

    Returns
    -------
    R : np.ndarray, shape (3,3)
        Rotation matrix from body to world: v_world = R @ v_body.
        The body axes are [x_body, y_body, z_body] = R[:,0], R[:,1], R[:,2].
    """
    z = np.asarray(z_axis, dtype=float).flatten()
    z = z / np.linalg.norm(z)

    ref = np.asarray(reference, dtype=float).flatten()
    ref = ref / np.linalg.norm(ref)

    # Compute x as cross(ref, z), normalize; if collinear, use (1,0,0)
    x = np.cross(ref, z)
    if np.linalg.norm(x) < 1e-12:
        x = np.cross(np.array([1., 0., 0.]), z)
        if np.linalg.norm(x) < 1e-12:  # z parallel to (1,0,0) as well
            x = np.cross(np.array([0., 1., 0.]), z)
    x = x / np.linalg.norm(x)

    y = np.cross(z, x)  # right‑handed: z = x × y  =>  y = z × x
    y = y / np.linalg.norm(y)

    R = np.column_stack((x, y, z))
    return R


class Javelin:
    """
    A class representing a javelin for mathematical modelling and flight simulation.

    The javelin is modelled as a rigid body with cylindrical symmetry. Its
    orientation is stored as a rotation matrix from the body‑fixed frame to the
    world frame. The body frame is defined with:
        - z‑axis : along the javelin axis, pointing from the centre of mass (COM)
                   to the front end.
        - x‑axis, y‑axis : any two orthogonal directions perpendicular to the
                   z‑axis (identical moments of inertia due to symmetry).

    Attributes
    ----------
    mass : float
        Total mass of the javelin [kg].
    length : float
        Total length of the javelin [m].
    com_from_front : float
        Distance from the front tip to the centre of mass [m].
    I_parallel : float
        Moment of inertia about the longitudinal (z) axis [kg·m²].
    I_perp : float
        Moment of inertia about any transverse axis through the COM [kg·m²].
    R : np.ndarray, shape (3,3)
        Rotation matrix from body to world.
    position : np.ndarray, shape (3,)
        Position of the COM in world coordinates [m].
    velocity : np.ndarray, shape (3,)
        Velocity of the COM in world coordinates [m/s].
    angular_velocity_body : np.ndarray, shape (3,)
        Angular velocity vector expressed in the body frame [rad/s].
    """

    def __init__(self, mass, length, com_from_front, I_parallel, I_perp,
                 position, velocity, orientation, angular_velocity_body=None,
                 roll_angle=None):
        """
        Initialize a Javelin instance.

        Parameters
        ----------
        mass, length, com_from_front, I_parallel, I_perp : float
            Physical parameters as described in the class docstring.
        position : array_like, shape (3,)
            COM position in world coordinates.
        velocity : array_like, shape (3,)
            COM velocity in world coordinates.
        orientation : array_like or np.ndarray, shape (3,) or (3,3)
            If a 3‑element vector, it is interpreted as the unit vector
            pointing from COM to the front end (z‑axis in body frame).
            If a 3x3 matrix, it is assumed to be a valid rotation matrix
            from body to world.
        angular_velocity_body : array_like, shape (3,), optional
            Angular velocity in the body frame. If not provided, defaults to zero.
        roll_angle : float, optional
            If `orientation` is a vector, this angle [rad] specifies a rotation
            about that axis (i.e., the roll). The resulting body x‑axis is then
            obtained by rotating a reference vector by this angle around the
            z‑axis. If omitted, a default basis (with x perpendicular to world
            vertical) is built.
        """
        self.mass = float(mass)
        self.length = float(length)
        self.com_from_front = float(com_from_front)
        self.I_parallel = float(I_parallel)
        self.I_perp = float(I_perp)
        self.position = np.asarray(position, dtype=float).reshape(3)
        self.velocity = np.asarray(velocity, dtype=float).reshape(3)

        # --- Set rotation matrix R ---
        orientation = np.asarray(orientation)
        if orientation.shape == (3, 3):
            # Already a matrix: verify orthonormality (optional)
            self.R = orientation.copy()
        elif orientation.shape == (3,):
            # Unit vector: build basis
            z = orientation / np.linalg.norm(orientation)
            if roll_angle is None:
                # Use default reference (world vertical) to define x
                self.R = _orthonormal_basis_from_z(z)
            else:
                # Build a basis with a specific roll angle:
                # First construct a basis without roll, then rotate about z.
                R0 = _orthonormal_basis_from_z(z)
                # Rotation about z (body axis) by roll_angle
                c, s = np.cos(roll_angle), np.sin(roll_angle)
                R_roll = np.array([[c, -s, 0],
                                   [s,  c, 0],
                                   [0,  0, 1]])
                # Apply roll in body frame: new R = R0 @ R_roll.T
                self.R = R0 @ R_roll.T
        else:
            raise ValueError("orientation must be a 3-vector or a 3x3 matrix")

        # --- Angular velocity ---
        if angular_velocity_body is None:
            self.angular_velocity_body = np.zeros(3)
        else:
            self.angular_velocity_body = np.asarray(
                angular_velocity_body, dtype=float).reshape(3)

    @property
    def orientation(self):
        """Unit vector pointing from COM to front end (world frame)."""
        return self.R[:, 2].copy()

    @property
    def front_offset(self):
        """Vector from COM to front end (world frame)."""
        return self.orientation * self.com_from_front

    @property
    def rotation_matrix(self):
        """ Rotation matrix to convert from de body frame to world frame"""
        return self.R.copy()

    # ----------------------------------------------------------------------
    # Transformation methods
    # ----------------------------------------------------------------------
    def inertia_tensor_world(self):
        """
        Return the inertia tensor expressed in the world frame.

        Returns
        -------
        I_world : np.ndarray, shape (3,3)
            Inertia tensor about the COM in world coordinates.
        """
        I_body = np.diag([self.I_perp, self.I_perp, self.I_parallel])
        return self.R @ I_body @ self.R.T

    def moment_about_axis(self, axis):
        """
        Compute the moment of inertia about an arbitrary axis through the COM.

        Parameters
        ----------
        axis : array_like, shape (3,)
            Unit vector defining the axis in world coordinates.

        Returns
        -------
        float
            Moment of inertia about the given axis.
        """
        axis = np.asarray(axis, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
        I_world = self.inertia_tensor_world()
        return axis @ I_world @ axis

    def angular_velocity_world(self):
        """
        Return the angular velocity vector expressed in the world frame.

        Returns
        -------
        np.ndarray, shape (3,)
            Angular velocity in world coordinates.
        """
        return self.R @ self.angular_velocity_body

    def angular_velocity_component(self, axis):
        """
        Compute the component of angular velocity along an arbitrary axis.

        Parameters
        ----------
        axis : array_like, shape (3,)
            Unit vector in world coordinates.

        Returns
        -------
        float
            Dot product of angular velocity (world) with the axis.
        """
        axis = np.asarray(axis, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
        return np.dot(self.angular_velocity_world(), axis)

    # ----------------------------------------------------------------------
    # Kinematics of the front end
    # ----------------------------------------------------------------------
    def front_position(self):
        """Position of the front tip in world coordinates."""
        return self.position + self.front_offset

    def front_velocity(self):
        """Velocity of the front tip in world coordinates."""
        omega_world = self.angular_velocity_world()
        return self.velocity + np.cross(omega_world, self.front_offset)

    # ----------------------------------------------------------------------
    # Angles of attack (relative to the wind)
    # ----------------------------------------------------------------------
    def angles_of_attack(self, wind_velocity):
        """
        Compute the total, horizontal and vertical angles of attack.

        The angles are defined with respect to the relative air velocity
        v_air = wind - v_com (i.e., the velocity of the air as seen from the
        javelin). The javelin axis is the orientation vector.

        Parameters
        ----------
        wind_velocity : array_like, shape (3,)
            Velocity of the wind in world coordinates [m/s].

        Returns
        -------
        total_angle : float
            Angle between the orientation vector and v_air [rad].
        horizontal_angle : float
            Angle between the horizontal projections of the orientation and
            v_air. In the horizontal plane (xy-plane), this is the difference
            in azimuth. If either projection is zero, the angle is set to 0.
        vertical_angle : float
            Difference in elevation (angle from the horizontal plane) between
            the orientation vector and v_air. Positive means the orientation
            is steeper upward than the air velocity.
        """
        v_air = np.asarray(wind_velocity, dtype=float).reshape(
            3) - self.velocity
        v_norm = np.linalg.norm(v_air)
        if v_norm < 1e-12:
            # No relative motion: all angles are zero
            return 0.0, 0.0, 0.0

        u = self.orientation  # unit vector
        v_dir = v_air / v_norm

        # Total angle
        cos_total = np.clip(np.dot(u, v_dir), -1.0, 1.0)
        total = np.arccos(cos_total)

        # Horizontal (azimuth) angle: between projections onto xy-plane
        k = np.array([0., 0., 1.])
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

        # Vertical (elevation) angle: difference in angle from horizontal
        # Elevation of a vector w is arcsin(w_z / |w|) (positive upward)
        elev_u = np.arcsin(np.clip(u[2], -1.0, 1.0))   # u is unit
        elev_v = np.arcsin(np.clip(v_dir[2], -1.0, 1.0))
        vert_angle = elev_u - elev_v

        return total, horiz_angle, vert_angle

    # ----------------------------------------------------------------------
    # Setting angular velocity from front‑end velocity
    # ----------------------------------------------------------------------
    def set_angular_velocity_from_front(self, front_velocity):
        """
        Compute the angular velocity such that the front‑end velocity matches
        the given value, assuming zero spin about the longitudinal axis.

        The relation is: v_front = v_com + ω × r, where r = front_offset.
        This determines the component of ω perpendicular to r uniquely.
        The component along r (spin) is set to zero.

        Parameters
        ----------
        front_velocity : array_like, shape (3,)
            Desired front‑tip velocity in world coordinates [m/s].
        """
        front_vel = np.asarray(front_velocity, dtype=float).reshape(3)
        r = self.front_offset
        delta_v = front_vel - self.velocity

        # Solve for the component of ω perpendicular to r
        r2 = np.dot(r, r)
        if r2 < 1e-12:
            raise ValueError(
                "Front offset is zero; cannot determine angular velocity.")

        # ω_perp_world = (r × delta_v) / r2
        omega_perp_world = np.cross(r, delta_v) / r2

        # Convert to body frame and store (z‑component will be zero)
        self.angular_velocity_body = self.R.T @ omega_perp_world

    @classmethod
    def from_front_velocity(cls, mass, length, com_from_front, I_parallel, I_perp,
                            position, velocity, front_velocity, orientation,
                            roll_angle=None):
        """
        Alternative constructor that computes the angular velocity from the
        front‑end velocity (spin about the longitudinal axis is set to zero).

        All parameters are the same as in __init__, except that
        `angular_velocity_body` is replaced by `front_velocity`.
        """
        obj = cls(mass, length, com_from_front, I_parallel, I_perp,
                  position, velocity, orientation, roll_angle=roll_angle)
        obj.set_angular_velocity_from_front(front_velocity)
        return obj

    # ----------------------------------------------------------------------
    # Simplest aerodynamic aproximation,
    # ----------------------------------------------------------------------
    def aerodynamic_forces(self, wind_velocity, air_density,
                           drag_coefficient, lift_coefficient,
                           reference_area):
        """
            Compute aerodynamic force and moment in the body frame, assuming the
            centre of pressure (CP) coincides with the geometric centre of the javelin.

            The force is applied at the CP, which is offset from the COM along the
            longitudinal axis. This offset generates a pitching moment about the COM.

            Parameters
            ----------
            wind_velocity : array_like, shape (3,)
                Wind velocity in world coordinates [m/s].
            air_density : float
                Air density [kg/m³].
            drag_coefficient : float
                Drag coefficient (dimensionless, positive).
            lift_coefficient : float
                Lift coefficient (dimensionless, can be positive or negative).
            reference_area : float
                Reference cross‑sectional area [m²].

            Returns
            -------
            force_body : np.ndarray, shape (3,)
                Aerodynamic force expressed in the body frame [N].
            moment_body : np.ndarray, shape (3,)
                Aerodynamic moment about the COM, expressed in the body frame [N·m].
        """
        # Relative air velocity (air minus javelin velocity)
        v_air = np.asarray(wind_velocity, dtype=float).reshape(
            3) - self.velocity
        speed = np.linalg.norm(v_air)
        if speed < 1e-12:
            return np.zeros(3), np.zeros(3)

        # Direction of relative air in body frame
        v_air_body = self.R.T @ v_air
        v_air_body_dir = v_air_body / speed

        # Dynamic pressure
        q = 0.5 * air_density * speed**2 * reference_area

        # --- Force calculation (applied at CP) ---
        # Drag component: opposes the relative velocity
        force_body = -drag_coefficient * q * v_air_body_dir

        # Lift component: perpendicular to both v_air and the body z‑axis
        z_body = np.array([0., 0., 1.])
        lift_dir = np.cross(v_air_body_dir, z_body)
        lift_norm = np.linalg.norm(lift_dir)
        if lift_norm > 1e-12:
            lift_dir /= lift_norm
            force_body += lift_coefficient * q * lift_dir

        # --- Moment due to offset between CP and COM ---
        # CP is at the geometric centre. Its offset from COM along the body z‑axis:
        #   d = (length/2) - com_from_front   (positive if CP is forward of COM)
        d = (self.length / 2.0) - self.com_from_front
        cp_offset_body = np.array([0., 0., d])

        # Moment about COM = r_cp × F (in body frame)
        moment_body = np.cross(cp_offset_body, force_body)

        return force_body, moment_body

    def aerodynamic_forces_world(self, wind_velocity, air_density,
                                 drag_coefficient, lift_coefficient,
                                 reference_area):
        """
        Compute aerodynamic force and moment in the world frame.

        Calls aerodynamic_forces() and transforms the results to world coordinates.

        Parameters
        ----------
        wind_velocity : array_like, shape (3,)
            Wind velocity in world coordinates [m/s].
        air_density : float
            Air density [kg/m³].
        drag_coefficient : float
            Drag coefficient (dimensionless, positive).
        lift_coefficient : float
            Lift coefficient (dimensionless, can be positive or negative).
        reference_area : float
            Reference cross‑sectional area [m²].

        Returns
        -------
        force_world : np.ndarray, shape (3,)
            Aerodynamic force expressed in the world frame [N].
        moment_world : np.ndarray, shape (3,)
            Aerodynamic moment about the COM, expressed in the world frame [N·m].
        """
        force_body, moment_body = self.aerodynamic_forces(
            wind_velocity, air_density,
            drag_coefficient, lift_coefficient,
            reference_area
        )
        # Transform vectors from body to world frame using the rotation matrix R
        force_world = self.R @ force_body
        moment_world = self.R @ moment_body
        return force_world, moment_world


# ============================================================================
# Example usage
# ============================================================================
if __name__ == "__main__":
    # Create a javelin with given properties
    javelin = Javelin(
        mass=0.8,               # kg
        length=2.6,             # m
        com_from_front=1.0,     # COM 1 m from front tip
        I_parallel=0.01,        # kg·m²
        I_perp=0.5,             # kg·m²
        position=[0, 0, 2],     # COM at 2 m height
        velocity=[10, 5, 0],    # m/s
        orientation=[1, 0, 0],  # pointing along x‑axis (horizontal)
        angular_velocity_body=[0, 0, 0]  # no spin
    )

    print("Orientation:", javelin.orientation)
    print("Front position:", javelin.front_position())
    print("Front velocity:", javelin.front_velocity())

    # Compute angles of attack with no wind
    total, horiz, vert = javelin.angles_of_attack([0, 0, 0])
    print(
        f"Total AoA: {np.degrees(total):.2f}°, horizontal: {np.degrees(horiz):.2f}°, vertical: {np.degrees(vert):.2f}°")

    # Alternative construction from front velocity
    front_vel_desired = javelin.front_velocity()  # just an example
    javelin2 = Javelin.from_front_velocity(
        mass=0.8, length=2.6, com_from_front=1.0,
        I_parallel=0.01, I_perp=0.5,
        position=[0, 0, 2], velocity=[10, 5, 0],
        front_velocity=front_vel_desired,
        orientation=[1, 0, 0]
    )
    print("\nReconstructed angular velocity (body):",
          javelin2.angular_velocity_body)
    print("Front velocity matches:", np.allclose(
        javelin2.front_velocity(), front_vel_desired))
