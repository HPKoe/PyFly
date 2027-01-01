"""
Test de simetría especular para el barrido de viento en la dinámica de la jabalina.

Convención de viento del proyecto (params.py)
---------------------------------------------
- ``φ = 0°``   → viento de cara (sopla hacia el lanzador; velocidad del aire en −X)
- ``φ = 90°``  → viento cruzado desde la izquierda (velocidad del aire en +Z)
- ``φ = 180°`` → viento de cola (sopla en la dirección del lanzamiento; +X)
- ``φ = 270°`` → viento cruzado desde la derecha (velocidad del aire en −Z)

La única implementación es
:func:`pyfly.analysis.wind_symmetry.wind_velocity_from_direction`.

Simetría especular
------------------
Un lanzamiento en el plano X-Y es simétrico respecto a ese plano: al reflejar
el viento (φ → −φ) e invertir el spin, el alcance no cambia y la deriva lateral
cambia de signo.  El modelo lo cumple exactamente.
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
from pyfly.core.integrator import simulate_flight
from pyfly.implements.javelin.params import (
    MASS, I_PERP, I_PARALLEL, GRAVITY, REFERENCE_AREA, RHO_AIR,
)
from pyfly.core.transforms import orthonormal_basis_from_z

# Tolerancias pedidas por la especificación
RANGE_TOL = 0.1      # m
DRIFT_TOL = 0.1      # m


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

@pytest.fixture
def default_shell():
    return JavelinHollowShell(mens_competition_javelin())


def _build_javelin(shell, velocity, orientation, angular_velocity=None,
                   roll_angle=None):
    """Construye una jabalina con geometría estándar y altura de 2 m."""
    return Javelin.from_hollow_shell(
        shell=shell,
        position=[0.0, 2.0, 0.0],
        velocity=velocity,
        orientation=orientation,
        angular_velocity_body=angular_velocity,
        roll_angle=roll_angle,
    )


def _simulate_with_wind(javelin, wind_vector):
    """Ejecuta la simulación completa con un viento dado y devuelve el resultado."""
    state = extract_state(javelin)
    aero_func = make_aero_forces_func(
        javelin, RHO_AIR, REFERENCE_AREA,
        use_men_coefficients=True,
        wind_velocity=wind_vector,
    )

    def rhs(t, y):
        return compute_state_derivative(
            t, y, MASS, I_PERP, I_PARALLEL,
            gravity=GRAVITY, aero_forces_func=aero_func,
        )

    return simulate_flight(rhs, state.copy(), dt=0.001, t_max=15.0, method="rk4")


def _initial_world_acceleration(javelin, wind_vector):
    """
    Aceleración inicial debida solo a aerodinámica, en el marco del mundo.

    Returns
    -------
    ndarray (3,)
    """
    state = extract_state(javelin)
    aero_func = make_aero_forces_func(
        javelin, RHO_AIR, REFERENCE_AREA,
        use_men_coefficients=True,
        wind_velocity=wind_vector,
    )
    f_body, _ = aero_func(state)
    R_mat = javelin.rotation.as_matrix()
    f_world = R_mat @ f_body
    return f_world / MASS


def _planar_javelin(shell, speed=28.0, theta_deg=25.0):
    """Jabalina en lanzamiento puramente planar (plano X-Y, sin guiñada)."""
    theta = np.radians(theta_deg)
    return _build_javelin(
        shell,
        velocity=[speed * np.cos(theta), speed * np.sin(theta), 0.0],
        orientation=[np.cos(theta), np.sin(theta), 0.0],
    )


def _horizontal_javelin(shell, speed=30.0):
    """
    Jabalina horizontal (sin cabeceo, sin guiñada).
    Solo útil para verificar simetrías puras bajo reflexión Z.
    """
    return _build_javelin(
        shell,
        velocity=[speed, 0.0, 0.0],
        orientation=[1.0, 0.0, 0.0],
    )


# ---------------------------------------------------------------------------
# Simetría del viento cruzado
# ---------------------------------------------------------------------------

class TestCrosswindSymmetry:
    """Pruebas de simetría especular para el viento cruzado."""

    def test_lateral_acceleration_antisymmetry(self, default_shell):
        """
        La aceleración lateral inicial Sí es antisimétrica bajo reflexión
        Z → −Z para una jabalina puramente horizontal.

        Para una jabalina SIN cabeceo (z_body = [1,0,0]) con ``orthonormal_basis_from_z``::

            x_body = [0, 1, 0]   (mundo Y = vertical)
            y_body = [0, 0, 1]   (mundo Z = lateral)

        La fuerza de lift ``cross(v_body_dir, z_body)`` actúa en el plano X_body-Y_body.
        Al reflejar la componente Z del viento, la componente Y de la fuerza
        (lift en y_body = mundo Z) cambia de signo, dando ``a_z(φ) = −a_z(−φ)``.

        Con cabeceo (θ > 0), el marco del cuerpo rota y la antisimetría Z se
        mezcla con la vertical, por lo que esta prueba usa una jabalina
        estrictamente horizontal.
        """
        shell = default_shell
        jav = _horizontal_javelin(shell)

        base_wind = np.array([-5.0, 0.0, 0.0])   # viento de cara 5 m/s
        cross_speeds = [2.0, 5.0, 8.0]

        for v_cross in cross_speeds:
            wind_plus_z = base_wind + np.array([0.0, 0.0, -v_cross])
            wind_minus_z = base_wind + np.array([0.0, 0.0, v_cross])

            a_plus = _initial_world_acceleration(jav, wind_plus_z)
            a_minus = _initial_world_acceleration(jav, wind_minus_z)

            az_sum = abs(a_plus[2] + a_minus[2])
            print(f"v_cross=±{v_cross:4.1f}: az(+Z)={a_plus[2]:+.6f}, "
                  f"az(−Z)={a_minus[2]:+.6f}, suma={az_sum:.2e} m/s²")

            assert az_sum < DRIFT_TOL, (
                f"La aceleración lateral inicial no es antisimétrica "
                f"con viento cruzado ±{v_cross} m/s: "
                f"{a_plus[2]:.6f} + {a_minus[2]:.6f} = {a_plus[2] + a_minus[2]:.6f}"
            )

    def test_lateral_antisymmetry_holds_with_pitch(self, default_shell):
        """
        Con cabeceo, la antisimetría lateral se preserva (aerodinámica corregida).

        Con la dirección de sustentación en el plano de v̂ y ẑ_b, la
        aceleración lateral es antisimétrica: a_z(+Z) = −a_z(−Z).
        """
        shell = default_shell
        jav = _planar_javelin(shell, theta_deg=25.0)

        base_wind = np.array([-5.0, 0.0, 0.0])
        wind_plus_z = base_wind + np.array([0.0, 0.0, -5.0])
        wind_minus_z = base_wind + np.array([0.0, 0.0, 5.0])

        a_plus = _initial_world_acceleration(jav, wind_plus_z)
        a_minus = _initial_world_acceleration(jav, wind_minus_z)

        az_sum = abs(a_plus[2] + a_minus[2])
        print(f"\nCon cabeceo 25°: az(+Z)={a_plus[2]:+.6f}, "
              f"az(−Z)={a_minus[2]:+.6f}")
        print(f"az(+Z) + az(−Z) = {az_sum:.6e} (debería ser ≈0)")

        # La suma DEBE ser cero (antisimetría exacta con el modelo corregido)
        assert az_sum < DRIFT_TOL, (
            f"Se esperaba antisimetría con cabeceo, pero "
            f"az(+Z) + az(−Z) = {az_sum:.6e} > {DRIFT_TOL}"
        )

    def test_crosswind_changes_range_qualitatively(self, default_shell):
        """
        El viento cruzado altera el alcance respecto a aire en calma.

        No se exige simetría ±φ (ver documentación del módulo), pero sí
        que el viento cruzado tenga un efecto medible.
        """
        shell = default_shell
        jav = _planar_javelin(shell)

        r_calm = _simulate_with_wind(jav, np.zeros(3))
        r_right = _simulate_with_wind(jav, wind_velocity_from_direction(270.0, 8.0))
        r_left = _simulate_with_wind(jav, wind_velocity_from_direction(90.0, 8.0))

        print(f"\nAire en calma: {r_calm['range']:.3f} m")
        print(f"Viento dcha.:  {r_right['range']:.3f} m")
        print(f"Viento izq.:   {r_left['range']:.3f} m")

        # Al menos uno de los dos vientos cruzados debe cambiar el alcance
        # de forma apreciable respecto a aire en calma.
        delta_right = abs(r_right["range"] - r_calm["range"])
        delta_left = abs(r_left["range"] - r_calm["range"])
        assert max(delta_right, delta_left) > 0.5, (
            "El viento cruzado debería alterar el alcance de forma medible: "
            f"Δdcha={delta_right:.3f} m, Δizq={delta_left:.3f} m"
        )

    @pytest.mark.parametrize("spin", [0.0, 50.0])
    def test_mirrored_wind_and_spin_mirror_the_flight(self, default_shell, spin):
        """range(φ, ω) = range(−φ, −ω) y la deriva lateral cambia de signo."""
        theta = np.radians(30.0)
        results = []
        for phi, omega in ((90.0, spin), (270.0, -spin)):
            jav = _build_javelin(
                default_shell,
                velocity=[25.0 * np.cos(theta), 25.0 * np.sin(theta), 0.0],
                orientation=[np.cos(theta), np.sin(theta), 0.0],
                angular_velocity=np.array([0.0, 0.0, omega]),
            )
            results.append(_simulate_with_wind(
                jav, wind_velocity_from_direction(phi, 8.0)))
        plus, minus = results
        assert plus["range"] == pytest.approx(minus["range"], abs=1e-6)
        assert plus["impact_state"][2] == pytest.approx(
            -minus["impact_state"][2], abs=1e-6)
        assert plus["impact_state"][2] > 0.1    # 90° sopla hacia +Z


# ---------------------------------------------------------------------------
# Viento de cara / cola
# ---------------------------------------------------------------------------

class TestHeadwindTailwind:
    """Pruebas cualitativas de viento frontal y trasero."""

    def test_headwind_reduces_range(self, default_shell):
        """
        Viento de cara (φ = 0°) debe reducir el alcance respecto a aire calma.

        Convención del proyecto: a φ = 0° el aire se mueve en −X, aumentando
        la velocidad relativa del aire y, por tanto, el arrastre.
        """
        shell = default_shell
        jav = _planar_javelin(shell, speed=28.0, theta_deg=20.0)

        wind_calm = np.zeros(3)
        wind_head = wind_velocity_from_direction(0.0, 10.0)  # → [−10, 0, 0]

        r_calm = _simulate_with_wind(jav, wind_calm)
        r_head = _simulate_with_wind(jav, wind_head)

        print(f"\nsin viento: {r_calm['range']:.3f} m")
        print(f"de cara:    {r_head['range']:.3f} m "
              f"(viento={wind_head})")

        assert r_head["range"] < r_calm["range"], (
            f"El viento de cara debería reducir el alcance: "
            f"calma={r_calm['range']:.2f} m, "
            f"de cara={r_head['range']:.2f} m"
        )

    def test_tailwind_increases_range(self, default_shell):
        """
        Viento de cola (φ = 180°) debe aumentar el alcance respecto a calma.

        Convención del proyecto: a φ = 180° el aire se mueve en +X,
        reduciendo la velocidad relativa y, por tanto, el arrastre.

        A 30°: en un lanzamiento plano (20°) la jabalina vive de la
        sustentación, y el viento de cola la reduce (−0.13 m con el
        cuerpo TR38 de 810 g); desde 25° gana la menor resistencia.
        """
        shell = default_shell
        jav = _planar_javelin(shell, speed=28.0, theta_deg=30.0)

        wind_calm = np.zeros(3)
        wind_tail = wind_velocity_from_direction(180.0, 10.0)  # → [+10, 0, 0]

        r_calm = _simulate_with_wind(jav, wind_calm)
        r_tail = _simulate_with_wind(jav, wind_tail)

        print(f"\nsin viento: {r_calm['range']:.3f} m")
        print(f"de cola:    {r_tail['range']:.3f} m "
              f"(viento={wind_tail})")

        assert r_tail["range"] > r_calm["range"], (
            f"El viento de cola debería aumentar el alcance: "
            f"calma={r_calm['range']:.2f} m, "
            f"de cola={r_tail['range']:.2f} m"
        )

    def test_wind_amplifies_with_speed(self, default_shell):
        """Un viento frontal más fuerte debe reducir más el alcance."""
        shell = default_shell
        jav = _planar_javelin(shell, speed=28.0, theta_deg=20.0)

        r_calm = _simulate_with_wind(jav, np.zeros(3))
        r_w5 = _simulate_with_wind(jav, wind_velocity_from_direction(0.0, 5.0))
        r_w10 = _simulate_with_wind(jav, wind_velocity_from_direction(0.0, 10.0))

        print(f"\ncalma: {r_calm['range']:.3f} m")
        print(f"cara 5 m/s:  {r_w5['range']:.3f} m")
        print(f"cara 10 m/s: {r_w10['range']:.3f} m")

        assert r_w10["range"] < r_w5["range"] < r_calm["range"], (
            "A mayor viento de cara, menor alcance: "
            f"calma={r_calm['range']:.2f}, "
            f"5m/s={r_w5['range']:.2f}, "
            f"10m/s={r_w10['range']:.2f}"
        )


# ---------------------------------------------------------------------------
# Barrido de direcciones
# ---------------------------------------------------------------------------

class TestWindDirectionSweep:
    """El alcance debe variar de forma físicamente consistente con φ."""

    def test_range_smooth_variation(self, default_shell):
        """
        El alcance no debe presentar saltos bruscos al variar φ.

        Con pasos de 45° se espera una variación suave, sin discontinuidades.
        """
        shell = default_shell
        jav = _planar_javelin(shell, speed=28.0, theta_deg=20.0)

        ranges = []
        for phi in range(0, 360, 45):
            wind = wind_velocity_from_direction(phi, 5.0)
            r = _simulate_with_wind(jav, wind)
            ranges.append(r["range"])

        print("\nAlcance vs dirección del viento:")
        for phi, rng in zip(range(0, 360, 45), ranges):
            print(f"  φ={phi:3d}°: {rng:8.3f} m")

        # 5 m/s de viento cambian el alcance unos pocos metros, no decenas.
        diffs = np.abs(np.diff(ranges + [ranges[0]]))
        assert diffs.max() < 5.0
        # Simetría especular: φ y 360° − φ dan el mismo alcance.
        for i in range(1, 4):
            assert ranges[i] == pytest.approx(ranges[8 - i], abs=1e-6)
