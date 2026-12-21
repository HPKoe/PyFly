"""
Geometry subpackage.

Provides physical geometry, mass distribution, and inertia tensor computation
for the javelin. Includes the hollow shell model that replaces the hardcoded
I_perp from the legacy codebase.
"""

from pyfly.geometry.hollow_shell import HollowShellSegment, JavelinHollowShell
from pyfly.geometry.segments import mens_competition_javelin, womens_competition_javelin

__all__ = ["HollowShellSegment", "JavelinHollowShell", "mens_competition_javelin", "womens_competition_javelin"]
