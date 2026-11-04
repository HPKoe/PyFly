"""
Pruebas de coherencia de parámetros físicos.

Verifica que:
1. CP_OFFSET = COM_FROM_TIP - LENGTH/2 (consistencia geométrica)
2. ALPHA_CLIP limita α a [0, 90] grados
3. Los coeficientes aerodinámicos nunca devuelven C_D < 0 o C_L < -1
   para α en [0, 90]
"""

import pytest
import numpy as np

from javelin.physics.params import (
    CP_OFFSET,
    COM_FROM_TIP,
    LENGTH,
    ALPHA_CLIP_MIN,
    ALPHA_CLIP_MAX,
    _clamp_alpha,
    drag_coefficient_men,
    lift_coefficient_men,
    drag_coefficient_women,
    lift_coefficient_women,
    moment_coefficient_men,
)


class TestCPOffsetConsistency:
    """Verificación de la relación CP_OFFSET = COM_FROM_TIP - LENGTH/2."""

    def test_cp_offset_formula(self):
        """CP_OFFSET debe ser exactamente COM_FROM_TIP - LENGTH/2."""
        expected = COM_FROM_TIP - LENGTH / 2.0
        assert CP_OFFSET == pytest.approx(expected, abs=1e-15), (
            f"CP_OFFSET = {CP_OFFSET}, "
            f"COM_FROM_TIP - LENGTH/2 = {expected}"
        )

    def test_cp_offset_sign_and_magnitude(self):
        """CP_OFFSET debe ser negativo y con magnitud entre 0.3 y 0.5 m."""
        assert CP_OFFSET < 0, f"CP_OFFSET = {CP_OFFSET} debería ser < 0"
        assert 0.3 < abs(CP_OFFSET) < 0.5, (
            f"|CP_OFFSET| = {abs(CP_OFFSET)} fuera del rango esperado (0.3, 0.5)"
        )

    def test_com_from_tip_reasonable(self):
        """COM_FROM_TIP debe estar entre 0.9 y 1.06 m para jabalina masculina."""
        assert 0.9 < COM_FROM_TIP < 1.06, (
            f"COM_FROM_TIP = {COM_FROM_TIP} fuera del rango WA esperado"
        )

    def test_length_reasonable(self):
        """LENGTH debe estar entre 2.60 y 2.70 m para jabalina masculina."""
        assert 2.6 <= LENGTH <= 2.7, (
            f"LENGTH = {LENGTH} fuera del rango WA esperado"
        )


class TestAlphaClipping:
    """Verificación del recorte del ángulo de ataque."""

    def test_clamp_alpha_in_range(self):
        """Ángulos dentro de [0, 90] deben devolverse sin cambios."""
        for alpha in [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0]:
            clamped = _clamp_alpha(alpha)
            assert clamped == pytest.approx(alpha, abs=1e-12), (
                f"_clamp_alpha({alpha}) = {clamped}, debería ser {alpha}"
            )

    def test_clamp_alpha_below_min(self):
        """Ángulos < ALPHA_CLIP_MIN deben recortarse a ALPHA_CLIP_MIN."""
        for alpha in [-10.0, -5.0, -1.0, -0.5, -0.1]:
            clamped = _clamp_alpha(alpha)
            assert clamped == pytest.approx(ALPHA_CLIP_MIN, abs=1e-12), (
                f"_clamp_alpha({alpha}) = {clamped}, "
                f"debería ser {ALPHA_CLIP_MIN}"
            )

    def test_clamp_alpha_above_max(self):
        """Ángulos > ALPHA_CLIP_MAX deben recortarse a ALPHA_CLIP_MAX."""
        for alpha in [95.0, 100.0, 180.0, 360.0, 1000.0]:
            clamped = _clamp_alpha(alpha)
            assert clamped == pytest.approx(ALPHA_CLIP_MAX, abs=1e-12), (
                f"_clamp_alpha({alpha}) = {clamped}, "
                f"debería ser {ALPHA_CLIP_MAX}"
            )

    def test_clamp_alpha_boundary(self):
        """Los valores exactamente en los límites no deben cambiar."""
        assert _clamp_alpha(ALPHA_CLIP_MIN) == ALPHA_CLIP_MIN
        assert _clamp_alpha(ALPHA_CLIP_MAX) == ALPHA_CLIP_MAX

    def test_clip_constants_reasonable(self):
        """Los límites de clip deben ser 0 y 90 grados."""
        assert ALPHA_CLIP_MIN == 0.0
        assert ALPHA_CLIP_MAX == 90.0


class TestAeroCoefficientsValidRange:
    """Verificación de que los coeficientes aerodinámicos están en rango válido."""

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_drag_coefficient_men_non_negative(self, alpha):
        """C_D masculino debe ser ≥ 0 para α ∈ [0, 90]."""
        cd = drag_coefficient_men(alpha)
        assert cd >= 0, f"C_D_men({alpha:.1f}°) = {cd:.6f} < 0"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_lift_coefficient_men_valid(self, alpha):
        """C_L masculino debe estar en [-1, 1] para α ∈ [0, 90]."""
        cl = lift_coefficient_men(alpha)
        assert cl >= -1.0, f"C_L_men({alpha:.1f}°) = {cl:.6f} < -1"
        assert cl <= 1.0, f"C_L_men({alpha:.1f}°) = {cl:.6f} > 1"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_drag_coefficient_women_non_negative(self, alpha):
        """C_D femenino debe ser ≥ 0 para α ∈ [0, 90]."""
        cd = drag_coefficient_women(alpha)
        assert cd >= 0, f"C_D_women({alpha:.1f}°) = {cd:.6f} < 0"

    @pytest.mark.parametrize("alpha", np.linspace(0, 90, 37))
    def test_lift_coefficient_women_valid(self, alpha):
        """C_L femenino debe estar en [-1, 1] para α ∈ [0, 90]."""
        cl = lift_coefficient_women(alpha)
        assert cl >= -1.0, f"C_L_women({alpha:.1f}°) = {cl:.6f} < -1"
        assert cl <= 1.0, f"C_L_women({alpha:.1f}°) = {cl:.6f} > 1"

    def test_moment_coefficient_men_negative(self):
        """C_M masculino debe ser negativo para α > 0 (CP detrás del COM)."""
        for alpha in np.linspace(1, 89, 20):
            cm = moment_coefficient_men(alpha)
            assert cm < 0, f"C_M_men({alpha:.1f}°) = {cm:.6f} ≥ 0"

    def test_coefficients_monotonic_up_to_70(self):
        """
        C_D y C_L deben ser monótonos crecientes en α ∈ [0, 70].

        Los polinomios cúbicos tienen un máximo local más allá de 70°,
        pero dentro del rango de operación típico (α ≤ 70°) ambos
        coeficientes deben ser estrictamente crecientes.
        """
        alphas = np.linspace(0, 70, 71)
        cd_vals = [drag_coefficient_men(a) for a in alphas]
        cl_vals = [lift_coefficient_men(a) for a in alphas]

        TOL = 1e-10
        for i in range(1, len(alphas)):
            assert cd_vals[i] >= cd_vals[i-1] - TOL, (
                f"C_D decrece en α ∈ [{alphas[i-1]:.0f}°, {alphas[i]:.0f}°]: "
                f"{cd_vals[i-1]:.6f} → {cd_vals[i]:.6f}"
            )
            assert cl_vals[i] >= cl_vals[i-1] - TOL, (
                f"C_L decrece en α ∈ [{alphas[i-1]:.0f}°, {alphas[i]:.0f}°]: "
                f"{cl_vals[i-1]:.6f} → {cl_vals[i]:.6f}"
            )

    def test_drag_small_at_zero(self):
        """C_D debe ser pequeño (pero positivo) en α = 0."""
        cd_men = drag_coefficient_men(0)
        cd_women = drag_coefficient_women(0)
        assert 0.005 < cd_men < 0.02, f"C_D_men(0°) = {cd_men:.6f}"
        assert 0.005 < cd_women < 0.02, f"C_D_women(0°) = {cd_women:.6f}"

    def test_lift_small_at_zero(self):
        """C_L debe ser pequeño en α = 0 (pero > 0 por el +5 en el polinomio)."""
        cl_men = lift_coefficient_men(0)
        cl_women = lift_coefficient_women(0)
        assert 0.005 < cl_men < 0.05, f"C_L_men(0°) = {cl_men:.6f}"
        assert 0.01 < cl_women < 0.05, f"C_L_women(0°) = {cl_women:.6f}"


class TestParamsCrossChecks:
    """Verificaciones cruzadas entre parámetros."""

    def test_mass_reasonable(self):
        """La masa debe estar cerca de 800 g para jabalina masculina."""
        from javelin.physics.params import MASS
        assert 0.75 < MASS < 0.85, f"MASA = {MASS} fuera del rango esperado"

    def test_inertia_reasonable(self):
        """I_perp debe ser ~0.48 kg·m², I_parallel debe ser pequeño."""
        from javelin.physics.params import I_PERP, I_PARALLEL
        assert 0.4 < I_PERP < 0.6, f"I_perp = {I_PERP} fuera del rango esperado"
        assert I_PARALLEL < 1e-3, (
            f"I_parallel = {I_PARALLEL} debería ser < 1e-3 (eje longitudinal)"
        )

    def test_density_reasonable(self):
        """RHO_AIR debe ser ~1.18 kg/m³ a 25°C."""
        from javelin.physics.params import RHO_AIR
        assert 1.15 < RHO_AIR < 1.25, f"RHO_AIR = {RHO_AIR} fuera del rango"

    def test_gravity_reasonable(self):
        """GRAVITY debe ser ~9.81 m/s²."""
        from javelin.physics.params import GRAVITY
        assert 9.78 < GRAVITY < 9.83, f"GRAVITY = {GRAVITY} fuera del rango"
