"""Javelin: geometry, aerodynamics, release, landing rule and studies."""

from pyfly.implements.javelin.flight import javelin, simulate_release, validate_flight
from pyfly.implements.javelin.hollow_shell import HollowShellSegment, JavelinHollowShell
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin.segments import (
    mens_competition_javelin, womens_competition_javelin,
)

__all__ = [
    "HollowShellSegment", "JavelinHollowShell", "javelin", "maximize_range",
    "mens_competition_javelin", "simulate_release", "validate_flight",
    "womens_competition_javelin",
]
