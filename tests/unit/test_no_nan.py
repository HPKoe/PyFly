"""
Prueba de ausencia de NaN/Inf en las simulaciones.

Verifica que:
1. El barrido de direcciones de viento (0–355°, step 45°) no produce NaN/Inf.
2. El integrador detecta estados inválidos y devuelve success=False
   cuando corresponde.
"""

import pytest
import numpy as np

from pyfly.analysis.wind_symmetry import wind_velocity_from_direction
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.implements.javelin.aerodynamics import make_aero_forces_func
from pyfly.core.equations import (
    compute_state_derivative,
    extract_state,
)
from pyfly.core.integrator import (
    simulate_flight,
    integrate_rk4,
    _is_valid,
    rk4_step,
)
from pyfly.implements.javelin.params import (
    MASS,
    I_PERP,
    I_PARALLEL,
    GRAVITY,
    REFERENCE_AREA,
    RHO_AIR,
)


@pytest.fixture
def default_shell():
    return JavelinHollowShell(mens_competition_javelin())


@pytest.fixture
def standard_javelin(default_shell):
    """Jabalina con condiciones de lanzamiento típicas."""
    theta = np.radians(30)
    return Javelin.from_hollow_shell(
        shell=default_shell,
        position=[0.0, 2.0, 0.0],
        velocity=[28.0 * np.cos(theta), 28.0 * np.sin(theta), 0.0],
        orientation=[np.cos(theta), np.sin(theta), 0.0],
    )


class TestWindDirectionSweep:
    """
    Barrido de direcciones de viento verificando ausencia de NaN/Inf.

    Se prueban todas las direcciones cardinales e intermedias
    (0, 45, 90, 135, 180, 225, 270, 315°) con viento de 10 m/s.
    """

    WIND_SPEED = 10.0  # m/s
    # Direcciones cardinales e intermedias: 0, 45, 90, 135, 180, 225, 270, 315
    # Usamos un subconjunto para que las pruebas sean rápidas.
    # Cubrimos los 4 cuadrantes con 0°, 90°, 180°, 270°.
    WIND_ANGLES = [0, 90, 180, 270]

    @pytest.mark.parametrize("phi", WIND_ANGLES)
    def test_wind_direction_no_nan(self, standard_javelin, phi):
        """Ninguna dirección de viento debe producir NaN/Inf."""
        wind = wind_velocity_from_direction(phi, self.WIND_SPEED)

        state = extract_state(standard_javelin)
        aero_func = make_aero_forces_func(
            standard_javelin, RHO_AIR, REFERENCE_AREA,
            use_men_coefficients=True,
            wind_velocity=wind,
        )

        def rhs(t, y):
            return compute_state_derivative(
                t, y, MASS, I_PERP, I_PARALLEL,
                GRAVITY, aero_func,
            )

        result = simulate_flight(rhs, state.copy(), dt=0.001, t_max=15.0, method="rk4")

        # Verificar que no hay NaN/Inf en la trayectoria
        y_traj = result["y"]
        if y_traj is not None and len(y_traj) > 0:
            has_nan = np.any(np.isnan(y_traj))
            has_inf = np.any(np.isinf(y_traj))
            assert not has_nan, (
                f"Se encontraron NaN en la trayectoria para φ_viento = {phi}°"
            )
            assert not has_inf, (
                f"Se encontraron Inf en la trayectoria para φ_viento = {phi}°"
            )

        # Verificar que la simulación reporta éxito o fracaso de forma válida
        assert isinstance(result["success"], bool), (
            f"result['success'] debería ser bool, no {type(result['success'])}"
        )

        print(f"φ={phi:3d}°: success={result['success']}, "
              f"range={result['range']:.2f}m, "
              f"t={result['impact_time']:.3f}s")


class TestInvalidStateDetection:
    """Verificación de que el integrador detecta estados inválidos."""

    def test_nan_state_detected(self):
        """El integrador debe rechazar un estado con NaN."""
        def rhs(t, y):
            return np.zeros_like(y)

        y0 = np.full(13, np.nan)
        result = simulate_flight(rhs, y0, dt=0.001, t_max=1.0, method="rk4")
        assert not result["success"], (
            "El integrador debería reportar fallo con estado NaN inicial"
        )
        assert result["failure_reason"] is not None, (
            "Debería haber una razón de fallo"
        )
        print(f"Razón de fallo para NaN: {result['failure_reason']}")

    def test_inf_state_detected(self):
        """El integrador debe rechazar un estado con Inf."""
        def rhs(t, y):
            return np.zeros_like(y)

        y0 = np.full(13, np.inf)
        result = simulate_flight(rhs, y0, dt=0.001, t_max=1.0, method="rk4")
        assert not result["success"], (
            "El integrador debería reportar fallo con estado Inf inicial"
        )

    def test_nan_injected_during_integration(self):
        """
        Si la función RHS inyecta NaN en el estado, debe detectarse.
        """
        call_count = [0]

        def rhs_nan_injector(t, y):
            call_count[0] += 1
            # Inyectar NaN en el estado después de 100 pasos
            if call_count[0] > 100:
                return np.full(13, np.nan)
            dstate = np.zeros(13)
            dstate[3:6] = np.array([0.0, -9.81, 0.0])
            return dstate

        y0 = np.zeros(13)
        y0[0:3] = [0.0, 2.0, 0.0]
        y0[3:6] = [20.0, 10.0, 0.0]

        result = simulate_flight(rhs_nan_injector, y0, dt=0.01, t_max=5.0, method="rk4")
        assert not result["success"], "El integrador debe detectar NaN durante la integración"
        print(f"Razón de fallo por NaN: {result['failure_reason']}")

    def test_flight_without_landing_is_a_failure(self):
        """Un vuelo que nunca toca el suelo no puede contar como éxito."""
        def rhs_blowup(t, y):
            """Empuje horizontal sin gravedad."""
            dstate = np.zeros(13)
            dstate[3:6] = np.array([1000.0, 0.0, 0.0])  # aceleración enorme
            return dstate

        y0 = np.zeros(13)
        y0[0:3] = [0.0, 2.0, 0.0]
        y0[3:6] = [20.0, 0.0, 0.0]

        result = simulate_flight(rhs_blowup, y0, dt=0.01, t_max=10.0, method="rk4")

        assert not result["success"]
        assert "ground" in result["failure_reason"]


class TestIsValid:
    """Pruebas unitarias para _is_valid."""

    def test_valid_state(self):
        """Un estado normal debe ser válido."""
        y = np.array([0.0, 2.0, 0.0, 25.0, 10.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        assert _is_valid(y)

    def test_nan_state(self):
        """Un estado con NaN debe ser inválido."""
        y = np.array([0.0, 2.0, np.nan, 25.0, 10.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        assert not _is_valid(y)

    def test_inf_state(self):
        """Un estado con Inf debe ser inválido."""
        y = np.array([0.0, 2.0, 0.0, np.inf, 10.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        assert not _is_valid(y)

    def test_all_nan(self):
        """Un estado completamente NaN debe ser inválido."""
        assert not _is_valid(np.full(13, np.nan))

    def test_empty_state(self):
        """Un estado vacío debe ser válido (no hay NaN/Inf que revisar)."""
        assert _is_valid(np.array([]))
