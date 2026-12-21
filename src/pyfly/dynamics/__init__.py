"""
Dynamics subpackage.

Equations of motion (6-DOF) and numerical integration (ODE solvers).
"""

from pyfly.dynamics.flight import simulate_release, validate_flight

__all__ = ["simulate_release", "validate_flight"]
