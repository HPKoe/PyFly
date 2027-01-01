"""How much the distance spreads when the release is not hit exactly."""

import numpy as np


def release_spread(distance, release, errors, n=200, seed=0):
    """Repeat a throw with normally distributed errors in the release.

    Parameters
    ----------
    distance : callable — ``f(release) -> float``; NaN for an invalid throw.
    release : array_like — intended release values.
    errors : array_like — standard deviation of each value.
    n : int — number of repetitions.

    Returns
    -------
    dict — ``nominal``, ``mean``, ``std``, ``p05`` and ``invalid`` (share of
    invalid throws).
    """
    rng = np.random.default_rng(seed)
    release = np.asarray(release, dtype=float)
    samples = release + rng.normal(size=(n, len(release))) * np.asarray(errors)
    values = np.array([distance(x) for x in samples], dtype=float)
    valid = values[np.isfinite(values)]
    return {"nominal": float(distance(release)), "mean": float(np.mean(valid)),
            "std": float(np.std(valid, ddof=1)), "p05": float(np.percentile(valid, 5)),
            "invalid": float(1.0 - len(valid) / n)}
