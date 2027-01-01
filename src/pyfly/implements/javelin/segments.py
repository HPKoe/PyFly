"""
Standard javelin segment configurations for competition javelins.

Defines material properties and segment geometries for men's and women's
javelins based on World Athletics equipment rules and published data.

Material densities:
- Steel (tip): 7850 kg/m³
- Carbon fibre composite (body, tail): 1550 kg/m³
- Rubber/cork grip: 700 kg/m³
"""

import numpy as np

from pyfly.implements.javelin.hollow_shell import HollowShellSegment


# The shaft is continuous from the tip to the tail.  The grip is a cord layer
# on top of it, centred on the centre of mass, as the rules require.  The wall
# thickness of the shaft gives the mass: 0.810 kg for men (rule minimum
# 0.800 kg), 0.600 kg for women (rule minimum).
#
# Men's javelin: World Athletics Technical Rules 2026, TR38 (800 g), with the
# centre of mass at the rear limit L1 = 1060 mm and the shaft at its maximum
# diameter D0 = 30 mm immediately in front of the grip.  The outer profile is
# piecewise linear and tapers from the grip to the tip and to the tail with a
# slightly convex profile; the diameter limits of TR38 sit at the knots:
#   0.15 m from the tip      D = 23 mm   <= 0.8 D0 = 24 mm
#   half way tip to COM      D = 26.8 mm <= 0.9 D0 = 27 mm   (x = 0.53 m)
#   under the grip           D = 30 mm, no reduction (<= 0.25 mm allowed)
#   half way COM to tail     D = 27.2 mm >= 0.9 D0 = 27 mm   (x = 1.84 m)
#   0.15 m from the tail     D = 12.4 mm >= 0.4 D0 = 12 mm
#   tail end                 D = 4 mm    >= 3.5 mm
# Metal head 280 mm (250-330 mm), point angle 8.8 deg (<= 40 deg), no step
# behind the head; grip 160 mm wide (150-160 mm), 36 mm diameter as on the
# javelins of Chowdhury et al. (2013), Table 1 (<= D0 + 8 mm = 38 mm).
# Overall length 2620 mm (2600-2700 mm), tail to COM 1560 mm (1540-1800 mm).
# Three unknowns, three conditions (owner's targets): the walls of the steel
# head, of the middle shaft (0.28-1.84 m) and of the tail (1.84-2.62 m) give
# 810 g, the COM at 1060 mm and I_perp = 0.460 kg m^2.  Head 222 g, middle
# 375 g, tail 178 g, grip 35 g.
_MENS_HEAD_WALL = 0.00210671
_MENS_MIDDLE_WALL = 0.00186955
_MENS_TAIL_WALL = 0.00328612
_mens_geometry = [
    # (length, r_start, r_end, thickness, density, position)
    # Steel head: point, then a slight taper to the rear of the head
    (0.150, 0.0000, 0.0115, _MENS_HEAD_WALL, 7850.0, 0.000),
    (0.130, 0.0115, 0.0125, _MENS_HEAD_WALL, 7850.0, 0.150),
    # Front shaft, carbon fibre, widening to D0 in front of the grip
    (0.250, 0.0125, 0.0134, _MENS_MIDDLE_WALL, 1550.0, 0.280),
    (0.450, 0.0134, 0.0150, _MENS_MIDDLE_WALL, 1550.0, 0.530),
    # Shaft under the grip, cylindrical
    (0.160, 0.0150, 0.0150, _MENS_MIDDLE_WALL, 1550.0, 0.980),
    # Rear shaft and tail
    (0.700, 0.0150, 0.0136, _MENS_MIDDLE_WALL, 1550.0, 1.140),
    (0.630, 0.0136, 0.0062, _MENS_TAIL_WALL, 1550.0, 1.840),
    (0.150, 0.0062, 0.0020, _MENS_TAIL_WALL, 1550.0, 2.470),
    # Grip: 3 mm cord layer, 36 mm outside, centred on the COM (0.98-1.14 m)
    (0.160, 0.0180, 0.0180, 0.0030, 700.0, 0.980),
]

_womens_geometry = [
    # Steel tip
    (0.220, 0.002, 0.011, 0.0042, 7850.0, 0.000),
    # Front body
    (0.870, 0.011, 0.011, 0.002076, 1550.0, 0.220),
    # Rear body
    (0.960, 0.011, 0.011, 0.002076, 1550.0, 1.090),
    # Tail
    (0.180, 0.011, 0.003, 0.002076, 1550.0, 2.050),
    # Grip
    (0.140, 0.012, 0.012, 0.0010, 700.0, 0.763),
]


def mens_competition_javelin():
    """
    Create a men's competition javelin with typical geometry.

    Every rule of World Athletics TR38 (2026) for the 800 g javelin is met
    (see the comment at ``_mens_geometry``): 810 g, length 2.62 m, COM
    1.06 m from the tip (rear limit), shaft diameter 30 mm in front of the
    grip (maximum), grip 36 mm, I_perp 0.460 kg m^2.

    Returns
    -------
    list of HollowShellSegment
    """
    return [HollowShellSegment(*c) for c in _mens_geometry]


def womens_competition_javelin():
    """
    Create a women's competition javelin with typical geometry.

    World Athletics specifications met:
    - Mass: 600 g (rule minimum)
    - Length: 2.20-2.30 m
    - COM: 0.80-0.92 m from tip
    - Max diameter: ~22 mm

    Returns
    -------
    list of HollowShellSegment
    """
    return [HollowShellSegment(*c) for c in _womens_geometry]


# ---------------------------------------------------------------------------
# World Athletics Technical Rules 2026, TR38 (javelin)
# ---------------------------------------------------------------------------
#: Limits per javelin class [m, kg]: (min, max); ``None`` = no limit.
TR38_LIMITS = {
    0.800: {"length": (2.600, 2.700), "tip_to_com": (0.900, 1.060),
            "tail_to_com": (1.540, 1.800), "head": (0.250, 0.330),
            "grip_width": (0.150, 0.160), "d0": (0.025, 0.030)},
    0.600: {"length": (2.200, 2.300), "tip_to_com": (0.800, 0.920),
            "tail_to_com": (1.280, 1.500), "head": (0.250, 0.330),
            "grip_width": (0.140, 0.150), "d0": (0.020, 0.025)},
}
_TOL = 1e-6        # [m] rounding of the stored geometry
_D_TOL = 0.1e-3    # [m] measuring uncertainty of the diameters (TR38 figure note)


def _split(shell):
    return shell.shaft_segments, shell.layers


def shaft_diameter(shell, x):
    """Outside diameter of the shaft (head included, grip excluded) at ``x``
    metres from the tip."""
    shaft = shell.shaft_segments
    for s in shaft:
        if s.position - _TOL <= x <= s.position + s.length + _TOL:
            u = min(max((x - s.position) / s.length, 0.0), 1.0)
            return 2.0 * (s.r_start + u * (s.r_end - s.r_start))
    raise ValueError(f"x = {x} m lies outside the javelin")


def tr38_violations(shell, javelin_class=None):
    """Rules of World Athletics TR38 (2026) the shell breaks; empty if none.

    ``javelin_class`` is the minimum mass [kg] (0.800 or 0.600); by default
    the class whose length range contains the shell.  Checked: mass, the
    lengths L0-L4, the shaft diameter D0 and its place in front of the grip,
    the reduction under the grip, the diameter limits D2, D5, D7, D8, D9, the
    grip diameter and position, the point angle, the step behind the head, and
    a profile that tapers regularly (and is straight or slightly convex) from
    the grip to both ends.
    """
    if javelin_class is None:
        javelin_class = next(m for m, r in TR38_LIMITS.items()
                             if r["length"][0] - _TOL <= shell.length <= r["length"][1] + _TOL)
    lim = TR38_LIMITS[javelin_class]
    shaft, grips = _split(shell)
    bad = []

    def within(name, value, key):
        lo, hi = lim[key]
        if not lo - _TOL <= value <= hi + _TOL:
            bad.append(f"{name} {value * 1000:.1f} mm outside {lo * 1000:.0f}-{hi * 1000:.0f} mm")

    if shell.mass < javelin_class - 1e-6:
        bad.append(f"mass {shell.mass * 1000:.1f} g below {javelin_class * 1000:.0f} g")
    L0, L1 = shell.length, shell.com_from_tip
    within("overall length L0", L0, "length")
    within("tip to COM L1", L1, "tip_to_com")
    within("tail to COM L2", L0 - L1, "tail_to_com")
    head = 0.0
    for s in shaft:
        if s.density < 5000.0:          # metal head = steel segments from the tip
            break
        head += s.length
    within("metal head L3", head, "head")

    if len(grips) != 1:
        return bad + [f"expected one cord grip, found {len(grips)}"]
    grip = grips[0]
    g0, g1 = grip.position, grip.position + grip.length
    within("grip width L4", grip.length, "grip_width")
    if not g0 - _TOL <= L1 <= g1 + _TOL:
        bad.append("the grip does not cover the centre of gravity")
    if abs(grip.r_start - grip.r_end) > _TOL:
        bad.append("the grip is not of uniform thickness")

    xs = sorted({s.position for s in shaft} | {s.position + s.length for s in shaft})
    d = {x: shaft_diameter(shell, x) for x in xs}
    D0 = shaft_diameter(shell, g0)
    within("shaft diameter D0", D0, "d0")
    if max(d.values()) > D0 + _D_TOL:
        bad.append("the thickest point of the shaft is not immediately in front of the grip")
    reduction = D0 - shaft_diameter(shell, g1)
    if not -_D_TOL <= reduction <= 0.25e-3 + _D_TOL:
        bad.append(f"diameter change under the grip {reduction * 1000:.2f} mm (0 to 0.25 mm)")
    under = np.mean([shaft_diameter(shell, x) for x in np.linspace(g0, g1, 9)])
    if 2.0 * grip.r_start > under + 8e-3 + _D_TOL:
        bad.append(f"grip {2000 * grip.r_start:.1f} mm exceeds the shaft by more than 8 mm")

    checks = [("D2 0.15 m from the tip", 0.15, "<=", 0.8 * D0),
              ("D5 half way tip to COM", L1 / 2.0, "<=", 0.9 * D0),
              ("D7 half way COM to tail", L1 + (L0 - L1) / 2.0, ">=", 0.9 * D0),
              ("D8 0.15 m from the tail", L0 - 0.15, ">=", 0.4 * D0),
              ("D9 at the tail", L0, ">=", 3.5e-3)]
    for name, x, op, limit in checks:
        value = shaft_diameter(shell, x)
        if (op == "<=" and value > limit + _D_TOL) or (op == ">=" and value < limit - _D_TOL):
            bad.append(f"{name}: {value * 1000:.2f} mm, limit {op} {limit * 1000:.2f} mm")

    first = shaft[0]
    angle = 2.0 * np.degrees(np.arctan((first.r_end - first.r_start) / first.length))
    if angle > 40.0:
        bad.append(f"point angle {angle:.1f} deg above 40 deg")
    # Continuity: an abrupt change is allowed only behind the head (<= 2.5 mm).
    for a, b in zip(shaft, shaft[1:]):
        step = 2.0 * (a.r_end - b.r_start)
        behind_head = a.density >= 5000.0 > b.density
        if behind_head and not -_D_TOL <= step <= 2.5e-3 + _D_TOL:
            bad.append(f"step behind the head {step * 1000:.2f} mm (0 to 2.5 mm)")
        if not behind_head and abs(step) > _D_TOL:
            bad.append(f"abrupt change of diameter at {b.position:.3f} m")
    # Regular taper from the grip, straight or slightly convex: slopes do not
    # change sign and grow steeper towards the ends.
    front = [s for s in shaft if s.position + s.length <= g0 + _TOL]
    rear = [s for s in shaft if s.position >= g1 - _TOL]
    slope = lambda s: (s.r_end - s.r_start) / s.length
    fs = [slope(s) for s in front]
    rs = [slope(s) for s in rear]
    if any(v < -_TOL for v in fs) or any(a < b - _TOL for a, b in zip(fs, fs[1:])):
        bad.append("the front of the javelin does not taper regularly (convex) to the tip")
    if any(v > _TOL for v in rs) or any(a < b - _TOL for a, b in zip(rs, rs[1:])):
        bad.append("the rear of the javelin does not taper regularly (convex) to the tail")
    return bad
