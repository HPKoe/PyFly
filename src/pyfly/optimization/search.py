"""Search for the best release with any number of variables.

``maximize`` starts Nelder-Mead from several random points and keeps every
distinct optimum, because a throw can have several equally good releases
(Hubbard & Cheng 2007 find two in a strong tailwind).  It needs no slope,
which the millimetre ripple of a fixed time step would spoil.
"""

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.stats import qmc


@dataclass
class SearchResult:
    """Best point first; ``optima`` holds every distinct local optimum."""

    x: np.ndarray
    value: float
    optima: list = field(default_factory=list)
    n_evaluations: int = 0
    success: bool = False


def maximize(func, bounds, n_starts=8, seed=0, xatol=0.01, fatol=1e-4,
             maxiter=400, distinct=0.5, starts=None):
    """
    Largest value of ``func(x)`` inside ``bounds``.

    Parameters
    ----------
    func : callable — ``f(x) -> float``; return NaN or -inf for an invalid
        throw.
    bounds : list of (low, high)
    n_starts : int — number of starting points (a Sobol sequence, so the
        result does not depend on chance apart from ``seed``).
    seed : int
    xatol, fatol : float — tolerances of Nelder-Mead.
    distinct : float — optima closer than this in every variable count as one.
    starts : array_like, optional — explicit starting points instead.

    Returns
    -------
    SearchResult
    """
    bounds = np.asarray(bounds, dtype=float)
    low, high = bounds[:, 0], bounds[:, 1]
    count = [0]

    def objective(x):
        count[0] += 1
        if np.any(x < low) or np.any(x > high):
            return np.inf
        value = func(x)
        return -value if np.isfinite(value) else np.inf

    if starts is None:
        sobol = qmc.Sobol(len(bounds), scramble=True, seed=seed)
        points = sobol.random_base2(int(np.ceil(np.log2(max(n_starts, 1)))))
        starts = qmc.scale(points[:n_starts], low, high)
    optima = []
    for x0 in np.atleast_2d(starts):
        step = 0.1 * (high - low)
        simplex = [x0] + [np.clip(x0 + np.eye(len(x0))[i] * step[i], low, high)
                          if x0[i] + step[i] <= high[i]
                          else x0 - np.eye(len(x0))[i] * step[i]
                          for i in range(len(x0))]
        res = minimize(objective, x0, method="Nelder-Mead",
                       options={"initial_simplex": simplex, "xatol": xatol,
                                "fatol": fatol, "maxiter": maxiter})
        if not np.isfinite(res.fun):
            continue
        for other in optima:
            if np.all(np.abs(other[0] - res.x) < distinct):
                if -res.fun > other[1]:
                    other[0], other[1] = res.x, -res.fun
                break
        else:
            optima.append([res.x, -res.fun])
    optima.sort(key=lambda o: -o[1])
    if not optima:
        return SearchResult(np.full(len(bounds), np.nan), np.nan, [], count[0], False)
    return SearchResult(optima[0][0], optima[0][1],
                        [(x, v) for x, v in optima], count[0], True)
