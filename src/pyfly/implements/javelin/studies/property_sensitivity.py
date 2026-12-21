"""Javelin property sensitivity sweeps: mass, length, COM and I_perp.

All variants are built by transforming the nominal men's competition
geometry (rules: m >= 0.800 kg, L = 2.60-2.70 m,
x_com = 0.90-1.06 m from the tip).

Transformations
---------------
``mass_scale``
    All segment densities scaled by the factor.  Mass moves inside the WA
    range allowed by the rules; length, COM and I_perp follow passively.

``length_scale``
    Axial positions and segment lengths scaled uniformly, then a global
    density compensation keeps the total mass at the nominal value, so
    *only* the length varies (mass would otherwise co-vary by -0.8/+3.1 %).

``com_shift``
    Target COM from the tip [m].  The tail density is bisected to hit the
    target exactly, then a global density factor restores the nominal mass
    (a global density scale leaves the COM unchanged).

``inertia_scale``
    I_perp multiplier.  Mass is redistributed between three axial groups
    (tip / shaft and grip / tail): the group factors are solved from the two
    exact constraints (total mass and COM) with one degree of freedom, which
    is bisected until I_perp hits ``value * I_perp_base``.  This moves I_perp
    at constant mass and COM — a redistribution coupling remains (densities
    of the bodies and ends change by tens of percent), which the article
    states explicitly.

There is **no reference-area sweep**: the aerodynamic coefficients absorb
the area (design decision 4).
"""

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from pyfly.implements.javelin.hollow_shell import HollowShellSegment, JavelinHollowShell
from pyfly.implements.javelin import params
from pyfly.implements.javelin.flight import simulate_release, validate_flight

# Segment order in the geometry tuples: [tip, front body, rear body, tail, grip]
_TIP, _FRONT, _REAR, _TAIL, _GRIP = range(5)

DEFAULT_V0 = 30.0          # [m/s] article reference speed
DEFAULT_THETA = 43.2       # [deg] about the still-air optimum; the script
DEFAULT_ALPHA = 0.4        # [deg] reads the exact one from optimal_vs_v0.csv
DEFAULT_DT = 0.002         # [s]
DEFAULT_T_MAX = 10.0       # [s]


def _to_tuples(shell):
    """Snapshot a shell's segments as geometry tuples."""
    return [
        (s.length, s.r_start, s.r_end, s.thickness, s.density, s.position)
        for s in shell.segments
    ]


def _build(tuples):
    return JavelinHollowShell([HollowShellSegment(*t) for t in tuples])


def _nominal_shell():
    return params.DEFAULT_SHELL


def _scale_densities(tuples, factors):
    return [
        (L, r1, r2, t, rho * f, pos)
        for (L, r1, r2, t, rho, pos), f in zip(tuples, factors)
    ]


def _com_shift_shell(base, target):
    """Tail-density bisection for the target COM, then mass restoration."""
    tuples = _to_tuples(base)
    tail = _TAIL

    def shell_with_tail_factor(ft):
        factors = [ft if i == tail else 1.0 for i in range(len(tuples))]
        return _build(_scale_densities(tuples, factors))

    def residual(ft):
        return shell_with_tail_factor(ft).com_from_tip - target

    lo, hi = 1e-3, 1e3
    if residual(lo) * residual(hi) > 0:
        raise ValueError(
            f"cannot reach com_from_tip={target} m by scaling the tail "
            f"density (bracket [{lo}, {hi}] does not bracket the root)"
        )
    ft = brentq(residual, lo, hi, xtol=1e-12, rtol=1e-12)

    factors = [ft if i == tail else 1.0 for i in range(len(tuples))]
    scaled = _scale_densities(tuples, factors)
    # Global density scale restores the mass; it leaves the COM unchanged.
    k = base.mass / _build(scaled).mass
    return _build(_scale_densities(scaled, [k] * len(scaled)))


def _inertia_shell(base, multiplier):
    """Move I_perp by mass redistribution at constant mass and COM.

    Three axial groups (tip / shaft and grip / tail): for a given tail
    factor ``c`` the tip and body factors ``(a, b)`` follow from the exact
    mass and COM constraints (2x2 linear system); ``c`` is then bisected
    until I_perp equals ``multiplier * I_perp_base``.
    """
    tuples = _to_tuples(base)

    def group(i):
        if i == _TIP:
            return 0
        if i == _TAIL:
            return 2
        return 1                  # shaft and the grip around the COM

    # Group masses and first moments (mass * distance from tip)
    m = [0.0, 0.0, 0.0]
    s = [0.0, 0.0, 0.0]
    for i, (L, r1, r2, t, rho, pos) in enumerate(tuples):
        seg = HollowShellSegment(L, r1, r2, t, rho, pos)
        g = group(i)
        m[g] += seg.mass
        s[g] += seg.mass * (pos + seg.com_local)

    m_base = base.mass
    s_base = base.mass * base.com_from_tip
    target = multiplier * base.I_perp

    def shell_at(c):
        # a*m0 + b*m1 = m_base - c*m2 ; a*s0 + b*s1 = s_base - c*s2
        a = np.linalg.solve(
            np.array([[m[0], m[1]], [s[0], s[1]]]),
            np.array([m_base - c * m[2], s_base - c * s[2]]),
        )
        if a[0] <= 0 or a[1] <= 0:
            raise ValueError(
                f"inertia redistribution infeasible at c={c:.4f} "
                f"(negative density factor {a[0]:.4f}/{a[1]:.4f})"
            )
        factors = [a[group(i)] if group(i) < 2 else c for i in range(len(tuples))]
        return _build(_scale_densities(tuples, factors))

    def residual(c):
        return shell_at(c).I_perp - target

    # I_perp rises monotonically with the tail factor: about -11 % at 0.05
    # and +80 % at 8 for the nominal geometry.  -10 % needs a tail at about
    # a tenth of its density, an extreme javelin.
    c = brentq(residual, 0.05, 8.0, xtol=1e-12, rtol=1e-12)
    return shell_at(c)


def build_variant_shell(parameter, value, base_shell=None):
    """Build a ``JavelinHollowShell`` variant for a property sweep.

    Parameters
    ----------
    parameter : str — one of ``mass_scale``, ``length_scale``,
        ``com_shift``, ``inertia_scale``.
    value : float — scale factor, except for ``com_shift`` where it is the
        target COM distance from the tip [m].
    base_shell : JavelinHollowShell, optional — geometry the variant is
        derived from (default: nominal men's competition javelin).

    Returns
    -------
    JavelinHollowShell
    """
    base = base_shell if base_shell is not None else _nominal_shell()
    tuples = _to_tuples(base)

    if parameter == "mass_scale":
        return _build(_scale_densities(tuples, [value] * len(tuples)))

    if parameter == "length_scale":
        scaled = [
            (L * value, r1, r2, t, rho, pos * value)
            for (L, r1, r2, t, rho, pos) in tuples
        ]
        k = base.mass / _build(scaled).mass
        return _build(_scale_densities(scaled, [k] * len(scaled)))

    if parameter == "com_shift":
        return _com_shift_shell(base, float(value))

    if parameter == "inertia_scale":
        return _inertia_shell(base, float(value))

    raise ValueError(
        f"unknown parameter {parameter!r}; expected one of "
        "'mass_scale', 'length_scale', 'com_shift', 'inertia_scale'"
    )


def sweep_parameter(name, values, base_shell=None,
                    v0=DEFAULT_V0, theta_deg=DEFAULT_THETA,
                    alpha_deg=DEFAULT_ALPHA):
    """Simulate the nominal release with one property variant per value.

    Returns
    -------
    pd.DataFrame with columns ``parameter``, ``value``, ``tip_range_m``,
    ``alpha_max_deg``, ``valid`` plus the achieved physical properties
    (``mass_kg``, ``length_m``, ``com_from_tip_m``, ``I_perp_kg_m2``).
    """
    rows = []
    for value in values:
        variant = build_variant_shell(name, value, base_shell=base_shell)
        res = simulate_release(
            v0, theta_deg, alpha_deg,
            shell=variant, dt=DEFAULT_DT, t_max=DEFAULT_T_MAX,
            ground_reference="tip",
        )
        valid, _reasons = validate_flight(res)

        tip = res.get("tip_distance")
        amax = res.get("alpha_max_deg")
        rows.append({
            "parameter": name,
            "value": float(value),
            "tip_range_m": float(tip) if tip is not None else np.nan,
            "alpha_max_deg": float(amax) if amax is not None else np.nan,
            "valid": bool(valid),
            "mass_kg": variant.mass,
            "length_m": variant.length,
            "com_from_tip_m": variant.com_from_tip,
            "I_perp_kg_m2": variant.I_perp,
        })
    return pd.DataFrame(rows)
