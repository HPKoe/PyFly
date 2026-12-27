"""
Tests for the consistency of physical parameters.

Verifies:
1. CP_OFFSET = COM_FROM_TIP - LENGTH/2 (geometric consistency)
2. alpha_within_validity correctly reports the supported domain
3. Aerodynamic coefficients yield physically sensible values
"""

import pytest
import numpy as np

from pyfly.implements.javelin.params import (
    CP_OFFSET,
    COM_FROM_TIP,
    LENGTH,
    ALPHA_VALIDITY_MIN,
    ALPHA_VALIDITY_MAX,
    alpha_within_validity,
    drag_coefficient_men,
    lift_coefficient_men,
    drag_coefficient_women,
    lift_coefficient_women,
    moment_coefficient_men,
)


class TestCPOffsetConsistency:
    """Check CP_OFFSET = COM_FROM_TIP - LENGTH/2."""

    def test_cp_offset_formula(self):
        """CP_OFFSET must be exactly COM_FROM_TIP - LENGTH/2."""
        expected = COM_FROM_TIP - LENGTH / 2.0
        assert CP_OFFSET == pytest.approx(expected, abs=1e-15), (
            f"CP_OFFSET = {CP_OFFSET}, "
            f"COM_FROM_TIP - LENGTH/2 = {expected}"
        )

    def test_cp_offset_sign_and_magnitude(self):
        """CP_OFFSET (L/2 behind the COM) must be negative, 0.2-0.5 m in
        magnitude; 0.25 m with the COM at the rear limit."""
        assert CP_OFFSET < 0, f"CP_OFFSET = {CP_OFFSET} should be < 0"
        assert 0.2 < abs(CP_OFFSET) < 0.5, (
            f"|CP_OFFSET| = {abs(CP_OFFSET)} outside expected range (0.2, 0.5)"
        )

    def test_com_from_tip_reasonable(self):
        """COM_FROM_TIP must be between 0.9 and 1.06 m for men's javelin."""
        assert 0.9 <= COM_FROM_TIP <= 1.06, (
            f"COM_FROM_TIP = {COM_FROM_TIP} outside WA expected range"
        )

    def test_length_reasonable(self):
        """LENGTH must be between 2.60 and 2.70 m for men's javelin."""
        assert 2.6 <= LENGTH <= 2.7, (
            f"LENGTH = {LENGTH} outside WA expected range"
        )


class TestValidityDomain:
    """Tests for the alpha validity domain (no silent clipping)."""

    def test_alpha_inside_validity(self):
        """Angles inside [0, 90] must be reported as valid."""
        for alpha in [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0]:
            assert alpha_within_validity(alpha), f"alpha={alpha} should be valid"

    def test_alpha_below_min(self):
        """Angles < ALPHA_VALIDITY_MIN are outside the supported domain."""
        for alpha in [-10.0, -5.0, -1.0, -0.5, -0.1]:
            assert not alpha_within_validity(alpha), f"alpha={alpha} should be invalid"

    def test_alpha_above_max(self):
        """Angles > ALPHA_VALIDITY_MAX are outside the supported domain."""
        for alpha in [95.0, 100.0, 180.0, 360.0]:
            assert not alpha_within_validity(alpha), f"alpha={alpha} should be invalid"

    def test_boundary_values(self):
        """Exactly at the boundaries are valid."""
        assert alpha_within_validity(ALPHA_VALIDITY_MIN)
        assert alpha_within_validity(ALPHA_VALIDITY_MAX)

    def test_constants_reasonable(self):
        """The validity bounds must be 0 and 90 degrees."""
        assert ALPHA_VALIDITY_MIN == 0.0
        assert ALPHA_VALIDITY_MAX == 90.0


class TestAeroCoefficientsValidRange:
    """Aerodynamic coefficient values must be physically sensible."""

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_drag_coefficient_men_non_negative(self, alpha):
        """C_D for men must be >= 0 for alpha in [0, 90]."""
        cd = drag_coefficient_men(alpha)
        assert cd >= 0, f"C_D_men({alpha:.1f}°) = {cd:.6f} < 0"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_lift_coefficient_men_valid(self, alpha):
        """C_L for men must be in [-1, 1] for alpha in [0, 90]."""
        cl = lift_coefficient_men(alpha)
        assert cl >= -1.0, f"C_L_men({alpha:.1f}°) = {cl:.6f} < -1"
        assert cl <= 1.0, f"C_L_men({alpha:.1f}°) = {cl:.6f} > 1"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_drag_coefficient_women_non_negative(self, alpha):
        """C_D for women must be >= 0 for alpha in [0, 90]."""
        cd = drag_coefficient_women(alpha)
        assert cd >= 0, f"C_D_women({alpha:.1f}°) = {cd:.6f} < 0"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_lift_coefficient_women_valid(self, alpha):
        """C_L for women must be in [-1, 1] for alpha in [0, 90]."""
        cl = lift_coefficient_women(alpha)
        assert cl >= -1.0, f"C_L_women({alpha:.1f}°) = {cl:.6f} < -1"
        assert cl <= 1.0, f"C_L_women({alpha:.1f}°) = {cl:.6f} > 1"

    def test_moment_coefficient_men_negative(self):
        """C_M for men must be negative for alpha > 0 (CP aft of COM)."""
        for alpha in np.linspace(1, 89, 20):
            cm = moment_coefficient_men(alpha)
            assert cm < 0, f"C_M_men({alpha:.1f}°) = {cm:.6f} >= 0"

    def test_coefficients_monotonic_up_to_70(self):
        """
        C_D and C_L must be monotonic increasing in alpha in [0, 70].

        The cubic polynomials have a local maximum beyond 70°, but within the
        typical operating range (alpha <= 70°) both must be strictly increasing.
        """
        alphas = np.linspace(0, 70, 71)
        cd_vals = [drag_coefficient_men(a) for a in alphas]
        cl_vals = [lift_coefficient_men(a) for a in alphas]

        TOL = 1e-10
        for i in range(1, len(alphas)):
            assert cd_vals[i] >= cd_vals[i-1] - TOL, (
                f"C_D decreases at alpha in [{alphas[i-1]:.0f}°, {alphas[i]:.0f}°]: "
                f"{cd_vals[i-1]:.6f} → {cd_vals[i]:.6f}"
            )
            assert cl_vals[i] >= cl_vals[i-1] - TOL, (
                f"C_L decreases at alpha in [{alphas[i-1]:.0f}°, {alphas[i]:.0f}°]: "
                f"{cl_vals[i-1]:.6f} → {cl_vals[i]:.6f}"
            )

    def test_drag_small_at_zero(self):
        """C_D must be small (but positive) at alpha = 0."""
        cd_men = drag_coefficient_men(0)
        cd_women = drag_coefficient_women(0)
        assert 0.005 < cd_men < 0.02, f"C_D_men(0°) = {cd_men:.6f}"
        assert 0.005 < cd_women < 0.02, f"C_D_women(0°) = {cd_women:.6f}"

    @pytest.mark.parametrize("lift,raw_at_2", [
        (lift_coefficient_men, -2e-6 * 7**3 + 0.000235 * 7**2 + 0.001 * 7),
        (lift_coefficient_women, -1e-6 * 7**3 + 0.00012 * 7**2 + 0.0025 * 7),
    ])
    def test_lift_vanishes_continuously_at_zero(self, lift, raw_at_2):
        """No jump at alpha = 0, and the published fit from 2 deg upwards."""
        assert lift(0.0) == 0.0
        assert abs(lift(1e-6)) < 1e-7
        assert lift(2.0) == pytest.approx(raw_at_2, rel=1e-12)
        assert lift(2.0 - 1e-9) == pytest.approx(lift(2.0), abs=1e-9)


class TestParamsCrossChecks:
    """Cross-checks between parameters."""

    def test_mass_reasonable(self):
        """Mass must be near 800 g for a men's javelin."""
        from pyfly.implements.javelin.params import MASS
        assert 0.75 < MASS < 0.85, f"MASS = {MASS} outside expected range"

    def test_inertia_reasonable(self):
        """I_perp must be about 0.46 kg·m² (TR38 shell), I_parallel must be small."""
        from pyfly.implements.javelin.params import I_PERP, I_PARALLEL
        assert 0.35 < I_PERP < 0.6, f"I_perp = {I_PERP} outside expected range"
        assert I_PARALLEL < 1e-3, (
            f"I_parallel = {I_PARALLEL} should be < 1e-3 (longitudinal axis)"
        )

    def test_density_reasonable(self):
        """RHO_AIR must be ~1.18 kg/m³ at 25°C."""
        from pyfly.implements.javelin.params import RHO_AIR
        assert 1.15 < RHO_AIR < 1.25, f"RHO_AIR = {RHO_AIR} outside range"

    def test_gravity_reasonable(self):
        """GRAVITY must be ~9.81 m/s²."""
        from pyfly.implements.javelin.params import GRAVITY
        assert 9.78 < GRAVITY < 9.83, f"GRAVITY = {GRAVITY} outside range"