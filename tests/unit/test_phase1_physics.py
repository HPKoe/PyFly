"""Annex tests for Fix_7.11.2026 — core physics, validity and reproducibility.

These tests are written before the fixes and must fail on the pre-fix code.
They use symbolic axis names; the canonical convention is X = FWD (throw),
Y = UP, Z = LAT (right-handed).
"""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as R

from pyfly.implements.javelin import params
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell

FWD, UP, LAT = 0, 1, 2


@pytest.fixture(scope="module")
def shell():
    return JavelinHollowShell(mens_competition_javelin())


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------------------
# A1–A4: aerodynamic force geometry and drag/moment
# ---------------------------------------------------------------------------

class TestLiftGeometry:
    def _force_pair(self, tilt_deg):
        from pyfly.implements.javelin.aerodynamics import compute_aero_force
        v_hat = np.array([np.cos(np.radians(36.0)), np.sin(np.radians(36.0)), 0.0])
        attitude = np.radians(36.0 + tilt_deg)
        z_b = np.array([np.cos(attitude), np.sin(attitude), 0.0])
        cd, cl, q = 0.12, 0.55, 100.0
        f_drag, f_lift = compute_aero_force(v_hat, z_b, cd, cl, q)
        return v_hat, z_b, cd, cl, q, f_drag, f_lift

    def test_a1_lift_above_velocity_has_no_lateral_component(self):
        v_hat, z_b, cd, cl, q, f_drag, f_lift = self._force_pair(+10.0)
        assert abs(f_lift[LAT]) < 1e-12
        assert abs(f_drag[LAT]) < 1e-12
        assert abs(np.dot(f_lift, v_hat)) < 1e-10
        assert np.dot(f_lift, np.array([0.0, 1.0, 0.0])) > 0.0
        assert np.linalg.norm(f_lift) == pytest.approx(cl * q, rel=1e-12)
        assert np.allclose(f_drag, -cd * q * v_hat, atol=1e-12)

    def test_a2_lift_below_velocity_points_down(self):
        v_hat, z_b, cd, cl, q, f_drag, f_lift = self._force_pair(-10.0)
        assert abs(f_lift[LAT]) < 1e-12
        assert np.dot(f_lift, np.array([0.0, 1.0, 0.0])) < 0.0
        assert abs(np.dot(f_lift, v_hat)) < 1e-10

    def test_a3_pure_drag_analytic_decay(self):
        from pyfly.implements.javelin.flight import simulate_release
        cd = 0.30
        result = simulate_release(
            30.0, 0.0, 0.0, release_height=1000.0, gravity=0.0,
            drag_coeff_func=lambda a: cd, lift_coeff_func=lambda a: 0.0,
            dt=5e-4, t_max=1.0, ground_reference="none",
        )
        speed_final = np.linalg.norm(result["y"][-1, 3:6])
        k = params.RHO_AIR * params.REFERENCE_AREA * cd / (2.0 * params.MASS)
        expected = 30.0 / (1.0 + k * 30.0 * result["t"][-1])
        assert speed_final == pytest.approx(expected, rel=1e-6)

    def test_a4_moment_is_pure_pitch_and_restoring(self, shell):
        from pyfly.implements.javelin.aerodynamics import aero_force_moment
        from pyfly.core.equations import (
            compute_state_derivative,
            extract_state,
        )
        from pyfly.core.integrator import rk4_step
        attitude = np.radians(8.0)
        z_b = np.array([np.cos(attitude), np.sin(attitude), 0.0])

        # Static check: only pitching moment, not roll or yaw.
        v_hat = np.array([1.0, 0.0, 0.0])
        f_world, m_body, info = aero_force_moment(
            v_hat, z_b, air_density=params.RHO_AIR,
            area=params.REFERENCE_AREA,
            cd_func=params.drag_coefficient_men,
            cl_func=params.lift_coefficient_men,
            cp_offset=params.CP_OFFSET,
        )
        assert abs(m_body[FWD]) < 1e-12
        assert abs(m_body[LAT]) < 1e-12
        assert abs(m_body[UP]) > 0.0
        assert info["alpha_total_deg"] == pytest.approx(8.0, abs=1e-9)

        # Kinematic check: the moment reduces alpha over time.
        jav = Javelin.from_hollow_shell(
            shell, [0.0, 100.0, 0.0], [20.0, 0.0, 0.0], z_b.tolist(),
        )
        from pyfly.implements.javelin.aerodynamics import make_aero_forces_func
        aero_func = make_aero_forces_func(
            jav, params.RHO_AIR, params.REFERENCE_AREA,
            wind_velocity=None,
        )

        def rhs(t, y):
            return compute_state_derivative(
                t, y, jav.mass, jav.I_perp, jav.I_parallel,
                gravity=0.0,
                aero_forces_func=aero_func,
            )

        state = extract_state(jav)
        alpha0 = np.radians(8.0)
        for _ in range(200):
            state = rk4_step(rhs, 0.0, state, 1e-4)
        alpha1 = np.arccos(np.clip(
            np.dot(R.from_quat(state[6:10]).as_matrix()[:, 2], state[3:6] / np.linalg.norm(state[3:6])),
            -1.0, 1.0))
        assert alpha1 < alpha0


# ---------------------------------------------------------------------------
# K1–K3: rigid-body attitude kinematics
# ---------------------------------------------------------------------------

class TestQuaternionKinematics:
    def _propagate(self, state0, t_final, dt=1e-4,
                    I_perp=None, I_parallel=None):
        from pyfly.core.equations import compute_state_derivative
        from pyfly.core.integrator import rk4_step
        if I_perp is None:
            I_perp = 0.5
        if I_parallel is None:
            I_parallel = I_perp  # isotropic by default (no Euler coupling)
        state = np.array(state0, dtype=float)
        t = 0.0
        while t < t_final - 1e-15:
            h = min(dt, t_final - t)
            state = rk4_step(
                lambda tt, y: compute_state_derivative(
                    tt, y, 0.8, I_perp, I_parallel, gravity=0.0, aero_forces_func=None),
                0.0, state, h)
            t += h
        return state

    def test_k1_identity_and_body_yaw_rate(self):
        state = np.zeros(13)
        state[6:10] = [0.0, 0.0, 0.0, 1.0]  # scipy identity [x,y,z,w]
        state[11] = 1.0
        final = self._propagate(state, 1.0, I_perp=0.5, I_parallel=0.01)
        rotvec = R.from_quat(final[6:10]).as_rotvec()
        assert np.linalg.norm(rotvec) == pytest.approx(1.0, abs=1e-9)
        assert np.allclose(rotvec, [0.0, 1.0, 0.0], atol=1e-9)

    def test_k2_body_rate_composes_on_the_right(self):
        R0 = R.from_rotvec(np.radians(90.0) * np.array([0.0, 1.0, 0.0]))
        state = np.zeros(13)
        state[6:10] = R0.as_quat()
        state[10:13] = [0.3, -0.2, 0.5]
        # Use isotropic inertia so omega stays constant.
        final = self._propagate(state, 0.5, I_perp=0.5, I_parallel=0.5)
        expected = R0 * R.from_rotvec(np.array([0.3, -0.2, 0.5]) * 0.5)
        assert np.allclose(R.from_quat(final[6:10]).as_matrix(), expected.as_matrix(), atol=1e-8)

    def test_k3_torque_free_axisymmetric_body(self):
        state = np.zeros(13)
        state[6:10] = [0.0, 0.0, 0.0, 1.0]
        state[10:13] = [0.1, 0.2, 5.0]
        I_perp, I_par = 0.5, 0.01
        from pyfly.core.equations import compute_state_derivative
        from pyfly.core.integrator import rk4_step

        def rhs(t, y):
            return compute_state_derivative(t, y, 0.8, I_perp, I_par,
                                            gravity=0.0, aero_forces_func=None)

        t_final, dt = 1.0, 1e-4
        for _ in range(round(t_final / dt)):
            state = rk4_step(rhs, 0.0, state, dt)
        omega = state[10:13]
        assert omega[2] == pytest.approx(5.0, abs=1e-8)
        assert np.linalg.norm(omega[:2]) == pytest.approx(np.hypot(0.1, 0.2), abs=1e-8)
        # Exact solution: the transverse component rotates at Omega.
        Omega = (I_par - I_perp) / I_perp * 5.0
        expected = (0.1 + 0.2j) * np.exp(1j * Omega * t_final)
        assert omega[0] == pytest.approx(expected.real, abs=1e-6)
        assert omega[1] == pytest.approx(expected.imag, abs=1e-6)
        Rmat = R.from_quat(state[6:10]).as_matrix()
        L_world = Rmat @ (np.diag([I_perp, I_perp, I_par]) @ omega)
        energy = 0.5 * (I_perp * (omega[0]**2 + omega[1]**2) + I_par * omega[2]**2)
        # Angular momentum and energy are invariants.
        assert np.allclose(L_world, [I_perp * 0.1, I_perp * 0.2, I_par * 5.0], atol=1e-7)
        assert energy == pytest.approx(
            0.5 * (I_perp * (0.1**2 + 0.2**2) + I_par * 25.0), rel=1e-8)


# ---------------------------------------------------------------------------
# V1–V2: vacuum ballistic invariants
# ---------------------------------------------------------------------------

class TestVacuum:
    @pytest.mark.parametrize("theta_deg", [20.0, 36.0, 45.0])
    def test_v1_com_range_matches_closed_form(self, theta_deg):
        from pyfly.implements.javelin.flight import simulate_release
        v0, h, g = 30.0, 2.0, params.GRAVITY
        result = simulate_release(
            v0, theta_deg, 0.0, release_height=h,
            drag_coeff_func=lambda a: 0.0, lift_coeff_func=lambda a: 0.0,
            ground_reference="com", dt=1e-3, t_max=10.0,
        )
        th = np.radians(theta_deg)
        expected = v0 * np.cos(th) * (
            v0 * np.sin(th) + np.sqrt(v0**2 * np.sin(th)**2 + 2 * g * h)) / g
        assert result["range_com_x"] == pytest.approx(expected, abs=1e-5)

    def test_v2_energy_conserved(self, shell):
        from pyfly.implements.javelin.flight import simulate_release
        result = simulate_release(
            30.0, 36.0, 5.0, release_height=2.0,
            drag_coeff_func=lambda a: 0.0, lift_coeff_func=lambda a: 0.0,
            dt=1e-3, t_max=10.0,
        )
        y = result["y"][:, UP]
        v = np.linalg.norm(result["y"][:, 3:6], axis=1)
        energy = 0.5 * params.MASS * v**2 + params.MASS * params.GRAVITY * y
        assert np.ptp(energy) / abs(energy[0]) < 1e-9


# ---------------------------------------------------------------------------
# P1, S1–S2: planar exactness and mirror symmetry
# ---------------------------------------------------------------------------

class TestPlanarAndSymmetry:
    @pytest.mark.parametrize("theta,alpha", [(36.0, 8.0), (36.0, 0.0), (36.0, -8.0),
                                             (44.5, -7.1), (39.0, -5.0)])
    def test_p1_planar_flight_has_zero_lateral_drift(self, theta, alpha):
        from pyfly.implements.javelin.flight import simulate_release
        result = simulate_release(30.0, theta, alpha, release_height=2.0,
                                  dt=0.001, t_max=10.0)
        assert result["success"]
        assert np.max(np.abs(result["y"][:, LAT])) < 1e-9
        assert abs(result["impact_state"][LAT]) < 1e-9
        assert abs(result["impact_state"][12]) < 1e-12  # roll rate

    def _wind(self, phi_deg, speed=5.0):
        phi = np.radians(phi_deg)
        return speed * np.array([-np.cos(phi), 0.0, np.sin(phi)])

    @pytest.mark.parametrize("phi", [15.0, 45.0, 90.0, 135.0, 165.0])
    def test_s1_mirror_symmetry_without_spin(self, phi):
        from pyfly.implements.javelin.flight import simulate_release
        a = simulate_release(30.0, 36.0, 5.0, release_height=2.0,
                             wind_velocity=self._wind(phi), dt=0.001, t_max=10.0)
        b = simulate_release(30.0, 36.0, 5.0, release_height=2.0,
                             wind_velocity=self._wind(-phi), dt=0.001, t_max=10.0)
        assert abs(a["range_com_x"] - b["range_com_x"]) < 1e-6
        assert abs(a["impact_state"][LAT] + b["impact_state"][LAT]) < 1e-6

    @pytest.mark.parametrize("phi", [45.0, 90.0])
    def test_s2_spin_inversion(self, phi):
        from pyfly.implements.javelin.flight import simulate_release
        a = simulate_release(30.0, 36.0, 5.0, release_height=2.0,
                             wind_velocity=self._wind(phi), omega_axial=50.0,
                             dt=0.001, t_max=10.0)
        b = simulate_release(30.0, 36.0, 5.0, release_height=2.0,
                             wind_velocity=self._wind(-phi), omega_axial=-50.0,
                             dt=0.001, t_max=10.0)
        assert abs(a["range_com_x"] - b["range_com_x"]) < 1e-6
        assert abs(a["impact_state"][LAT] + b["impact_state"][LAT]) < 1e-6


# ---------------------------------------------------------------------------
# H1, L1–L2, C1, R1
# ---------------------------------------------------------------------------

class TestHeightLandingConvergence:
    def test_h1_height_is_an_argument(self):
        from pyfly.implements.javelin.flight import simulate_release
        ranges = []
        for h in (1.8, 2.0, 2.2):
            r = simulate_release(30.0, 36.0, 0.0, release_height=h,
                                 drag_coeff_func=lambda a: 0.0,
                                 lift_coeff_func=lambda a: 0.0,
                                 ground_reference="com", dt=1e-3, t_max=10.0)
            ranges.append(r["range_com_x"])
        assert ranges[0] < ranges[1] < ranges[2]
        assert ranges[2] - ranges[0] > 0.1

    def test_l1_tip_first_landing_uses_tip_contact(self):
        from pyfly.implements.javelin.flight import simulate_release
        result = simulate_release(
            30.0, 36.0, 5.0, release_height=2.0, dt=0.001, t_max=10.0)
        impact = result["impact_state"]
        z_b = R.from_quat(impact[6:10]).as_matrix()[:, 2]
        r_tip = impact[0:3] + params.COM_FROM_TIP * z_b
        r_tail = impact[0:3] - (params.LENGTH - params.COM_FROM_TIP) * z_b
        assert abs(r_tip[UP]) < 1e-6 or abs(r_tail[UP]) < 1e-6
        assert result["tip_first"] is True
        assert result["tip_distance"] > 0.0

    def test_l2_tail_first_is_invalid(self):
        from pyfly.implements.javelin.flight import simulate_release, validate_flight
        result = simulate_release(
            0.0, 0.0, 0.0, release_height=5.0,
            orientation=[0.0, 1.0, 0.0], dt=1e-4, t_max=10.0,
            drag_coeff_func=lambda a: 0.0, lift_coeff_func=lambda a: 0.0,
        )
        ok, reasons = validate_flight(result)
        assert not ok
        assert any("not tip-first" in reason for reason in reasons)

    def test_c1_time_convergence(self):
        from pyfly.implements.javelin.flight import simulate_release
        a = simulate_release(30.0, 36.0, 5.0, release_height=2.0, dt=0.02)
        b = simulate_release(30.0, 36.0, 5.0, release_height=2.0, dt=0.01)
        assert abs(a["tip_distance"] - b["tip_distance"]) < 5e-3

    def test_r1_parameters_are_used_by_the_default_model(self):
        from pyfly.implements.javelin.models import build_model
        model = build_model("gonzalez2019", params.DEFAULT_SHELL)
        assert model.area == params.REFERENCE_AREA
        assert model.drag(7.0) == params.drag_coefficient_men(7.0)
        assert params.THETA_BOUNDS[0] < params.THETA_BOUNDS[1]
        assert params.ALPHA_BOUNDS[0] < params.ALPHA_BOUNDS[1]
        # Also check grid step constants exist and are positive
        assert params.GRID_THETA_STEP > 0
        assert params.GRID_ALPHA_STEP > 0

    def test_r2_reference_area_sanity(self):
        """Drag force at 30 m/s, α=0° should be physically reasonable."""
        v = 30.0
        rho = params.RHO_AIR
        A = params.REFERENCE_AREA
        cd = params.drag_coefficient_men(0.0)
        drag = 0.5 * rho * v**2 * A * cd
        # A fraction of a Newton is reasonable for a slender body at this speed
        assert 0.01 < drag < 10.0, f"Drag {drag:.6f} N outside plausible range"
        # Deceleration should be of order 0.1-1 m/s²
        decel = drag / params.MASS
        assert 0.001 < decel < 10.0, f"Deceleration {decel:.4f} m/s² outside plausible range"
