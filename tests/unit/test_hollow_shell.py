"""
Unit tests for hollow shell geometry module.
"""

import pytest
import numpy as np
from pyfly.implements.javelin.hollow_shell import HollowShellSegment, JavelinHollowShell
from pyfly.implements.javelin.segments import mens_competition_javelin, womens_competition_javelin


class TestHollowShellSegment:
    def test_segment_mass_positive(self):
        """Segment mass should be positive."""
        seg = HollowShellSegment(
            length=0.5, r_start=0.01, r_end=0.008, thickness=0.002,
            density=1550.0, position=0.0
        )
        assert seg.mass > 0
    
    def test_segment_com_within_bounds(self):
        """Center of mass should be within segment length."""
        seg = HollowShellSegment(
            length=0.5, r_start=0.01, r_end=0.008, thickness=0.002,
            density=1550.0, position=0.0
        )
        assert 0 <= seg.com_local <= seg.length
    
    def test_segment_inertia_positive(self):
        """Moments of inertia should be positive."""
        seg = HollowShellSegment(
            length=0.5, r_start=0.01, r_end=0.008, thickness=0.002,
            density=1550.0, position=0.0
        )
        assert seg.I_parallel > 0
        assert seg.I_perp_local > 0


class TestJavelinHollowShell:
    def test_mens_javelin_mass(self):
        """Men's javelin mass should be within WA specifications."""
        shell = JavelinHollowShell(mens_competition_javelin())
        # WA specification: 800g ± 5g
        assert 0.7995 <= shell.mass <= 0.8005      # rule minimum 0.800 kg
    
    def test_mens_javelin_length(self):
        """Men's javelin length should be within WA specifications."""
        shell = JavelinHollowShell(mens_competition_javelin())
        # WA specification: 2.60-2.70 m
        assert 2.60 <= shell.length <= 2.70
    
    def test_mens_javelin_com(self):
        """Men's javelin COM should be within WA specifications."""
        shell = JavelinHollowShell(mens_competition_javelin())
        # WA specification: 0.90-1.06 m from tip
        assert 0.90 <= shell.com_from_tip <= 1.06
    
    def test_mens_javelin_inertia(self):
        """Men's javelin I_perp should be in physically expected range."""
        shell = JavelinHollowShell(mens_competition_javelin())
        # A uniform rod about its middle: 0.458 kg·m².  The TR38 shell is
        # thickest at the grip and tapers to both ends, so less: about 0.387.
        assert 0.35 <= shell.I_perp <= 0.5
    
    def test_womens_javelin_mass(self):
        """Women's javelin mass should be within WA specifications."""
        shell = JavelinHollowShell(womens_competition_javelin())
        assert 0.5995 <= shell.mass <= 0.6005      # rule minimum 0.600 kg
    
    def test_womens_javelin_length(self):
        """Women's javelin length should be within WA specifications."""
        shell = JavelinHollowShell(womens_competition_javelin())
        # WA specification: 2.20-2.30 m
        assert 2.20 <= shell.length <= 2.30
    
    def test_womens_javelin_com(self):
        """Women's javelin COM should be within WA specifications."""
        shell = JavelinHollowShell(womens_competition_javelin())
        # rules: 0.80-0.92 m from the tip
        assert 0.80 <= shell.com_from_tip <= 0.92
    
    def test_grip_covers_the_centre_of_mass(self):
        for segments in (mens_competition_javelin, womens_competition_javelin):
            shell = JavelinHollowShell(segments())
            grip = shell.segments[-1]
            assert grip.position < shell.com_from_tip < grip.position + grip.length

    def test_mass_sum_consistency(self):
        """Total mass should equal sum of segment masses."""
        shell = JavelinHollowShell(mens_competition_javelin())
        total_segment_mass = sum(seg.mass for seg in shell.segments)
        assert abs(shell.mass - total_segment_mass) < 1e-10
    
    def test_parallel_axis_theorem(self):
        """I_perp should be sum of segment I_perp plus parallel axis terms."""
        shell = JavelinHollowShell(mens_competition_javelin())
        I_perp_calculated = 0.0
        for seg in shell.segments:
            d = seg.global_com_offset(shell.com_from_tip)
            I_perp_calculated += seg.I_perp_local + seg.mass * d**2
        assert abs(shell.I_perp - I_perp_calculated) < 1e-10
    
    def test_summary_dict(self):
        """Summary should contain expected keys."""
        shell = JavelinHollowShell(mens_competition_javelin())
        summary = shell.summary()
        expected_keys = ["mass", "length", "com_from_tip", "com_from_tail",
                         "I_parallel", "I_perp"]
        assert all(key in summary for key in expected_keys)
        assert summary["com_from_tip"] + summary["com_from_tail"] == pytest.approx(summary["length"])

def test_tube_and_cone_match_closed_forms():
    tube = HollowShellSegment(2.0, 0.0125, 0.0125, 0.002, 1550.0, 0.0)
    mass = 1550.0 * np.pi * (0.0125**2 - 0.0105**2) * 2.0
    assert tube.mass == pytest.approx(mass, rel=1e-12)
    assert tube.I_perp_local == pytest.approx(
        mass * ((0.0125**2 + 0.0105**2) / 4 + 4.0 / 12), rel=1e-12)
    cone = HollowShellSegment(0.3, 0.0, 0.03, 0.03, 7850.0, 0.0)   # solid
    mass = 7850.0 * np.pi * 0.03**2 * 0.3 / 3
    assert cone.mass == pytest.approx(mass, rel=1e-12)
    assert cone.com_local == pytest.approx(0.225, rel=1e-12)
