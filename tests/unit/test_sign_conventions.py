"""
Pruebas de convenciones de signo en la dinámica de la jabalina.

Verifica que:
1. CP_OFFSET < 0 (CP detrás del COM en el marco del cuerpo)
2. El arrastre frena la jabalina (rapidez decreciente)
3. El momento de cabeceo es restaurador (tiende a reducir α)
4. La fuerza de arrastre en el marco del cuerpo tiene componente z negativa
   (oponiéndose al avance, que es +z en el marco del cuerpo)
"""

import pytest
import numpy as np
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.aerodynamics import aerodynamic_forces_and_moments
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.implements.javelin.aerodynamics import make_aero_forces_func
from pyfly.core.equations import (
    compute_state_derivative,
    extract_state,
)
from pyfly.core.integrator import simulate_flight
from pyfly.implements.javelin.params import (
    CP_OFFSET,
    COM_FROM_TIP,
    LENGTH,
    MASS,
    I_PERP,
    I_PARALLEL,
    GRAVITY,
    REFERENCE_AREA,
    RHO_AIR,
    lift_coefficient_men,
    moment_coefficient_men,
    drag_coefficient_men,
)


class TestCPOffsetSign:
    """Verificación del signo del offset del centro de presiones."""

    def test_cp_offset_negative(self):
        """CP_OFFSET debe ser negativo (CP detrás del COM, marco del cuerpo)."""
        assert CP_OFFSET < 0, f"CP_OFFSET = {CP_OFFSET} debería ser < 0"

    def test_cp_offset_consistency(self):
        """
        CP_OFFSET debe cumplir: CP_OFFSET = COM_FROM_TIP - LENGTH/2.

        En el marco del cuerpo, z positivo apunta del COM hacia la punta.
        El CP está en el centro geométrico a LENGTH/2 de la punta.
        Su coordenada z en el marco del cuerpo es: COM_FROM_TIP - LENGTH/2.
        """
        expected = COM_FROM_TIP - LENGTH / 2.0
        assert abs(CP_OFFSET - expected) < 1e-12, (
            f"CP_OFFSET ({CP_OFFSET}) != COM_FROM_TIP - LENGTH/2 ({expected})"
        )

    def test_cp_offset_is_reasonable(self):
        """
        CP_OFFSET debe estar en un rango físico razonable.
        Para una jabalina de 2.6–2.7 m, el CP suele estar 0.3–0.5 m detrás del COM.
        """
        assert -0.6 < CP_OFFSET < -0.2, (
            f"CP_OFFSET = {CP_OFFSET} fuera del rango físico esperado (-0.6, -0.2)"
        )


class TestDragSlowsJavelin:
    """Verificación de que el arrastre frena la jabalina."""

    def test_horizontal_speed_decreases_in_calm_air(self):
        """
        En aire en calma, la componente horizontal de la velocidad (vx)
        debe disminuir durante el vuelo debido al arrastre aerodinámico.

        La rapidez total puede aumentar por la gravedad al caer, pero
        el arrastre frena el avance horizontal.
        """
        shell = JavelinHollowShell(mens_competition_javelin())
        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0.0, 2.0, 0.0],
            velocity=[30.0, 0.0, 0.0],  # puramente horizontal para aislar arrastre
            orientation=[1.0, 0.0, 0.0],  # apuntando en la dirección del movimiento
        )

        state = extract_state(jav)
        wind = np.zeros(3)
        aero_func = make_aero_forces_func(
            jav, RHO_AIR, REFERENCE_AREA,
            use_men_coefficients=True,
            wind_velocity=wind,
        )

        from pyfly.implements.javelin.flight import simulate_release

        result = simulate_release(30.0, 0.0, 0.0, release_height=2.0,
                                  wind_velocity=np.zeros(3), dt=0.001, t_max=15.0,
                                  ground_reference="tip")
        assert result["success"], "La simulación debería completarse con éxito"

        # Calculamos componente horizontal al inicio y al final
        y_traj = result["y"]
        vx_initial = y_traj[0, 3]
        vx_final = y_traj[-1, 3]

        print(f"vx inicial: {vx_initial:.4f} m/s")
        print(f"vx final:   {vx_final:.4f} m/s")
        print(f"Reducción:  {vx_initial - vx_final:.4f} m/s")

        assert vx_final < vx_initial, (
            f"La velocidad horizontal debería disminuir por arrastre: "
            f"vx inicial={vx_initial:.4f}, vx final={vx_final:.4f}"
        )

    def test_drag_force_body_z_negative(self):
        """
        La fuerza de arrastre en el marco del cuerpo debe tener
        componente z negativa (oponiéndose al avance, que es +z en el cuerpo).
        """
        shell = JavelinHollowShell(mens_competition_javelin())
        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0.0, 2.0, 0.0],
            velocity=[30.0, 0.0, 0.0],
            orientation=[1.0, 0.0, 0.0],
        )

        state = extract_state(jav)
        wind = np.zeros(3)
        aero_func = make_aero_forces_func(
            jav, RHO_AIR, REFERENCE_AREA,
            use_men_coefficients=True,
            wind_velocity=wind,
        )

        f_body, m_body = aero_func(state)

        # En el marco del cuerpo, z positivo apunta hacia la punta (dirección de avance)
        # El arrastre se opone al avance → componente z negativa
        print(f"F_body = {f_body}")
        print(f"F_body_z = {f_body[2]:.6f} (debe ser < 0)")

        assert f_body[2] < 0, (
            f"La componente z del arrastre debería ser negativa: Fz = {f_body[2]:.6f}"
        )


class TestPitchingMomentSign:
    """Verificación del signo del momento de cabeceo."""

    def test_moment_coefficient_sign_restorative(self):
        """
        Para α > 0 y eje apuntando hacia arriba, el momento My debe ser
        negativo (nose-down, restaurador).

        Con CP detrás del COM (CP_OFFSET < 0) y C_L > 0 (lift positivo),
        el coeficiente de momento C_M = C_L * CP_OFFSET / L es negativo.
        Esto produce un momento que reduce el ángulo de ataque.
        """
        for alpha in [1.0, 5.0, 10.0, 20.0]:
            c_l = lift_coefficient_men(alpha)
            c_m = moment_coefficient_men(alpha)

            # C_M debería tener signo opuesto a C_L (porque CP_OFFSET < 0)
            assert c_m < 0, f"C_M = {c_m:.6f} debería ser < 0 para α = {alpha}°"
            assert c_l > 0, f"C_L = {c_l:.6f} debería ser > 0 para α = {alpha}°"

            print(f"α={alpha:4.1f}°: C_L={c_l:.6f}, C_M={c_m:.6f} (restaurador)")

    def test_negative_alpha_positive_moment(self):
        """
        Para α < 0 el momento se invierte (restaurador hacia arriba).

        La simulación evalúa los coeficientes con el ángulo total (≥ 0) y el
        signo lo aporta la geometría: se comprueba el momento de la fuerza.
        """
        shell = JavelinHollowShell(mens_competition_javelin())
        moments = {}
        for alpha in (-5.0, 5.0):
            axis = np.radians(alpha)
            jav = Javelin.from_hollow_shell(
                shell=shell, position=[0.0, 2.0, 0.0], velocity=[30.0, 0.0, 0.0],
                orientation=[np.cos(axis), np.sin(axis), 0.0])
            _, moment = aerodynamic_forces_and_moments(jav, np.zeros(3))
            # En ejes del mundo, +Z levanta la punta.
            moments[alpha] = jav.body_to_world(moment)[2]
        assert moments[5.0] < 0 < moments[-5.0]
        assert moments[5.0] == pytest.approx(-moments[-5.0], rel=1e-9)

    def test_moment_at_initial_condition(self):
        """
        El momento aerodinámico en t=0 debe tener el signo correcto.

        Para una jabalina con cabeceo positivo (apuntando hacia arriba)
        y velocidad en la dirección de avance, el momento debe ser
        negativo (nose-down, tendiendo a reducir el cabeceo).
        """
        shell = JavelinHollowShell(mens_competition_javelin())
        theta = np.radians(30)

        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0.0, 2.0, 0.0],
            velocity=[25.0, 12.0, 0.0],
            orientation=[np.cos(theta), np.sin(theta), 0.0],
        )

        state = extract_state(jav)
        wind = np.zeros(3)
        aero_func = make_aero_forces_func(
            jav, RHO_AIR, REFERENCE_AREA,
            use_men_coefficients=True,
            wind_velocity=wind,
        )

        f_body, m_body = aero_func(state)

        # My es el momento de cabeceo (alrededor del eje y del cuerpo)
        # Para una jabalina apuntando hacia arriba con arrastre,
        # el momento debe ser negativo (nose-down, restaurador)
        print(f"M_body = {m_body} N·m")
        print(f"My (cabeceo) = {m_body[1]:.6f} N·m (debe ser < 0 para α>0)")

        # El ángulo de ataque inicial debe ser > 0 (cabeceo)
        alpha_deg = np.degrees(jav.get_angle_of_attack(wind))
        print(f"Ángulo de ataque inicial α = {alpha_deg:.4f}°")

        if alpha_deg > 0.5:  # Solo verificamos si hay AoA significativo
            assert m_body[1] < 0, (
                f"My = {m_body[1]:.6f} debería ser < 0 para α = {alpha_deg:.2f}° "
                f"(momento restaurador nose-down)"
            )


class TestAeroCoefficientSign:
    """Verificación de signos de coeficientes aerodinámicos."""

    def test_drag_coefficient_positive(self):
        """C_D debe ser positivo para todos los α válidos."""
        for alpha in np.linspace(0, 90, 19):
            cd = drag_coefficient_men(alpha)
            assert cd > 0, f"C_D = {cd:.6f} negativo para α = {alpha}°"

    def test_lift_coefficient_positive_for_positive_alpha(self):
        """C_L debe ser positivo para α > 0 (convención estándar)."""
        for alpha in np.linspace(5, 90, 18):
            cl = lift_coefficient_men(alpha)
            assert cl > 0, f"C_L = {cl:.6f} ≤ 0 para α = {alpha}°"
