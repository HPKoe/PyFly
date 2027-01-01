"""The men's shell meets World Athletics TR38 (2026), and the check finds breaches."""

import pytest

from pyfly.implements.javelin.hollow_shell import HollowShellSegment, JavelinHollowShell
from pyfly.implements.javelin.segments import (
    _mens_geometry, mens_competition_javelin, shaft_diameter, tr38_violations,
    womens_competition_javelin,
)


def _men(changes=None):
    rows = [list(r) for r in _mens_geometry]
    for index, column, value in changes or ():
        rows[index][column] = value
    return JavelinHollowShell([HollowShellSegment(*r) for r in rows])


def test_mens_shell_meets_every_rule_at_the_limits():
    shell = JavelinHollowShell(mens_competition_javelin())
    assert tr38_violations(shell) == []
    assert shell.mass == pytest.approx(0.810, abs=1e-5)
    assert shell.I_perp == pytest.approx(0.460, abs=1e-5)
    assert shell.com_from_tip == pytest.approx(1.060, abs=1e-5)       # rear limit
    assert shaft_diameter(shell, 0.98) == pytest.approx(0.030)        # D0 maximum


def test_planform_area_counts_the_shaft_under_the_grip_once():
    shell = JavelinHollowShell(mens_competition_javelin())
    by_hand = sum(s.length * (s.r_start + s.r_end) for s in shell.segments[:-1])
    assert shell.planform_area == pytest.approx(by_hand)
    assert shell.layers == [shell.segments[-1]]


@pytest.mark.parametrize("changes, breach", [
    ([(8, 1, 0.0195), (8, 2, 0.0195)], "exceeds the shaft by more than 8 mm"),
    ([(8, 0, 0.170)], "grip width"),
    ([(8, 5, 1.10)], "does not cover the centre of gravity"),
    ([(4, 2, 0.0148)], "diameter change under the grip"),
    ([(2, 2, 0.0136), (3, 1, 0.0136)], "D5 half way tip to COM"),
    ([(6, 2, 0.0058), (7, 1, 0.0058)], "D8 0.15 m from the tail"),
    ([(7, 2, 0.0015)], "D9 at the tail"),
    ([(2, 1, 0.0110)], "step behind the head"),
    ([(5, 2, 0.0149), (6, 1, 0.0140)], "abrupt change"),
])
def test_breaches_are_found(changes, breach):
    assert any(breach in text for text in tr38_violations(_men(changes)))


def test_womens_shell_still_breaks_two_rules():
    """Known and recorded in TODO.md: head 220 mm (min 250 mm), shaft too thick
    half way to the centre of mass."""
    found = tr38_violations(JavelinHollowShell(womens_competition_javelin()))
    assert len(found) == 2 and "metal head" in found[0] and "D5" in found[1]
