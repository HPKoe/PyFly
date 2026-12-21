"""
Standard javelin segment configurations for competition javelins.

Defines material properties and segment geometries for men's and women's
javelins based on World Athletics equipment rules and published data.

Material densities:
- Steel (tip): 7850 kg/m³
- Carbon fibre composite (body, tail): 1550 kg/m³
- Rubber/cork grip: 700 kg/m³
"""

from pyfly.implements.javelin.hollow_shell import HollowShellSegment


_mens_geometry = [
    # (length, r_start, r_end, thickness, density, position)
    # Steel tip — conical, thick-walled
    (0.280, 0.002, 0.0125, 0.0042, 7850.0, 0.000),
    # Front body — carbon fibre tube
    (1.000, 0.0125, 0.0125, 0.0020, 1550.0, 0.280),
    # Rear body — carbon fibre tube
    (0.960, 0.0125, 0.0125, 0.0020, 1550.0, 1.280),
    # Grip — rubber winding
    (0.160, 0.0135, 0.0135, 0.0030, 700.0, 2.240),
    # Tail — tapered carbon fibre
    (0.220, 0.0125, 0.004, 0.0020, 1550.0, 2.400),
]

_womens_geometry = [
    # Steel tip
    (0.220, 0.002, 0.011, 0.0042, 7850.0, 0.000),
    # Front body
    (0.870, 0.011, 0.011, 0.0022, 1550.0, 0.220),
    # Rear body
    (0.820, 0.011, 0.011, 0.0022, 1550.0, 1.090),
    # Grip
    (0.140, 0.012, 0.012, 0.0025, 700.0, 1.910),
    # Tail
    (0.180, 0.011, 0.003, 0.0022, 1550.0, 2.050),
]


def mens_competition_javelin():
    """
    Create a men's competition javelin with typical geometry.

    World Athletics specifications met:
    - Mass: ~800 g (±5 g)
    - Length: 2.60-2.70 m
    - COM: 0.90-1.06 m from tip
    - Max diameter: ~25 mm

    Returns
    -------
    list of HollowShellSegment
    """
    return [HollowShellSegment(*c) for c in _mens_geometry]


def womens_competition_javelin():
    """
    Create a women's competition javelin with typical geometry.

    World Athletics specifications met:
    - Mass: ~600 g (±5 g)
    - Length: 2.20-2.30 m
    - COM: 0.80-0.95 m from tip
    - Max diameter: ~22 mm

    Returns
    -------
    list of HollowShellSegment
    """
    return [HollowShellSegment(*c) for c in _womens_geometry]
