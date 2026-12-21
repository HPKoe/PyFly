"""
Optimization subpackage.

Tools for range optimisation, parameter sweeps, and sensitivity analysis
of javelin release conditions and aerodynamic parameters.
"""

from javelin.optimization.range_optimizer import maximize_range, simple_projectile_range

__all__ = ["maximize_range", "simple_projectile_range"]
