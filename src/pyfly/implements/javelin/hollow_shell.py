"""
Hollow shell model for javelin geometry.

Computes mass distribution, centre of mass, and moments of inertia from
segmented geometry (inner/outer radii, material densities, segment lengths).
Replaces the hardcoded I_perp = 0.428 kg·m² from the legacy code.

Each segment is a thin-walled conical shell (truncated hollow cone).
Mass properties are integrated exactly along the segment axis.
"""

import numpy as np


class HollowShellSegment:
    """
    A single segment of the javelin modelled as a truncated hollow cone.

    Parameters
    ----------
    length : float
        Segment length along the javelin axis [m].
    r_start : float
        Outer radius at the start (thicker end) [m].
    r_end : float
        Outer radius at the end (thinner end) [m].
    thickness : float
        Wall thickness (assumed constant along the segment) [m].
    density : float
        Material density [kg/m³].
    position : float
        Distance from the javelin tip to the start of this segment [m].
    """

    def __init__(self, length, r_start, r_end, thickness, density, position):
        self.length = float(length)
        self.r_start = float(r_start)
        self.r_end = float(r_end)
        self.thickness = float(thickness)
        self.density = float(density)
        self.position = float(position)

        self._compute_properties()

    def _compute_properties(self, n_nodes=24):
        """Integrate mass properties along the segment axis.

        Gauss-Legendre quadrature is exact for the polynomial integrands of a
        cone shell; the segment is split where the bore closes (inner radius
        reaches zero), because the integrand has a kink there.
        """
        L, r1, r2 = self.length, self.r_start, self.r_end
        t, rho = self.thickness, self.density
        slope = (r2 - r1) / L
        cuts = [0.0, L]
        if slope != 0.0:
            closes = (t - r1) / slope            # where r_outer = thickness
            if 0.0 < closes < L:
                cuts = [0.0, closes, L]

        nodes, weights = np.polynomial.legendre.leggauss(n_nodes)
        xi, w = [], []
        for lo, hi in zip(cuts, cuts[1:]):
            xi.append(lo + (hi - lo) * (nodes + 1.0) / 2.0)
            w.append(weights * (hi - lo) / 2.0)
        xi, w = np.concatenate(xi), np.concatenate(w)

        r_outer = r1 + slope * xi
        r_inner = np.clip(r_outer - t, 0, None)
        dm = rho * np.pi * (r_outer**2 - r_inner**2) * w     # mass per node

        self.mass = float(np.sum(dm))
        self.com_local = float(np.sum(xi * dm) / self.mass)
        self.I_parallel = float(np.sum(0.5 * dm * (r_outer**2 + r_inner**2)))
        self.I_perp_local = float(np.sum(
            dm * ((r_outer**2 + r_inner**2) / 4.0 + (xi - self.com_local)**2)))

    def global_com_offset(self, global_com_pos):
        """Distance from segment's own COM to the global COM."""
        return (self.position + self.com_local) - global_com_pos


class JavelinHollowShell:
    """
    Complete javelin assembled from multiple conical segments.

    Attributes
    ----------
    mass : float
        Total mass [kg].
    com_from_tip : float
        Distance from tip to global COM [m].
    I_parallel : float
        Moment of inertia about the longitudinal axis [kg·m²].
    I_perp : float
        Moment of inertia about any transverse axis through COM [kg·m²].
    length : float
        Total javelin length [m].
    segments : list of HollowShellSegment
        The individual segments.
    """

    def __init__(self, segments):
        self.segments = list(segments)
        self._assemble()

    def _assemble(self):
        """Apply parallel axis theorem to compute global inertia."""
        total_mass = 0.0
        com_numerator = 0.0

        for seg in self.segments:
            total_mass += seg.mass
            com_numerator += seg.mass * (seg.position + seg.com_local)

        self.mass = float(total_mass)
        self.com_from_tip = float(com_numerator / total_mass)
        self.length = float(max(s.position + s.length for s in self.segments))

        I_parallel = 0.0
        I_perp = 0.0

        for seg in self.segments:
            d = seg.global_com_offset(self.com_from_tip)
            I_parallel += seg.I_parallel
            I_perp += seg.I_perp_local + seg.mass * d**2

        self.I_parallel = float(I_parallel)
        self.I_perp = float(I_perp)

    @property
    def layers(self):
        """Segments lying on top of others (the cord grip): their span
        overlaps another segment, and they are wider than it."""
        def on_top(s, o):
            overlap = (min(s.position + s.length, o.position + o.length)
                       - max(s.position, o.position))
            return (o is not s and overlap > 1e-9
                    and min(s.r_start, s.r_end) > max(o.r_start, o.r_end))
        return [s for s in self.segments if any(on_top(s, o) for o in self.segments)]

    @property
    def shaft_segments(self):
        """Head, shaft and tail, from the tip to the tail (layers excluded)."""
        layers = self.layers
        return sorted((s for s in self.segments if all(s is not g for g in layers)),
                      key=lambda s: s.position)

    @property
    def planform_area(self):
        """Area of the side view of the shaft, tip and tail [m²]; the grip
        layer (lying on the shaft) is not counted twice."""
        return float(sum(s.length * (s.r_start + s.r_end) for s in self.shaft_segments))

    def summary(self):
        """Return a dict of key physical properties."""
        return {
            "mass": self.mass,
            "length": self.length,
            "com_from_tip": self.com_from_tip,
            "com_from_tail": self.length - self.com_from_tip,
            "I_parallel": self.I_parallel,
            "I_perp": self.I_perp,
        }

    def __repr__(self):
        s = self.summary()
        return (
            f"JavelinHollowShell(mass={s['mass']:.4f} kg, "
            f"length={s['length']:.4f} m, "
            f"COM={s['com_from_tip']:.4f} m from tip, "
            f"I_par={s['I_parallel']:.6f}, I_perp={s['I_perp']:.6f} kg·m²)"
        )
