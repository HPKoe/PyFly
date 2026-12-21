"""
Dynamics subpackage.

Equations of motion (6-DOF), numerical integration (ODE solvers), and
acceleration profile models for the javelin during the throw and flight phases.
"""

from javelin.dynamics.flight import simulate_release, validate_flight

__all__ = ["simulate_release", "validate_flight"]
