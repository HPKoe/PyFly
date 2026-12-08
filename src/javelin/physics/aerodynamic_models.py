"""
Aerodynamic coefficient models for javelin flight simulation.

Each model provides CD(α), CL(α) and optionally COP(α) for a specific
javelin type. Models can be selected at runtime via the `model_name`
parameter in force/moment routines.

References
----------
Model 'best1995': polynomial fits from Best et al. (1995).
    C_D = −2e−6·α³ + 2.42e−4·α² + 7.7e−3
    C_L = −2e−6·(α+5)³ + 2.35e−4·(α+5)² + 1e−3·(α+5)
    CP position: fixed at L/2 (geometric centre).
    Valid range: 0° ≤ α ≤ 90° (clamped outside).

Model 'gonzalez2019': CFD-based curves from González-Martínez et al. (2019).
    Polynomial fits of 4th order with R² ≈ 0.99.
    Independent of relative air velocity Vr.
    References S_s (longitudinal cross-section area) instead of πR².
    CP position: α-dependent (see Fig. 11 in the paper).
    TODO(extract): coefficients need digitising from published figures.

Model 'seo2023': MSBS measurements from Seo et al. (2023).
    Full-size women's javelin, magnetic suspension (no support interference).
    Shows C_M sign change below α ≈ 12° (nose-up moment at low α).
    TODO(extract): coefficients need digitising from the published paper.
"""

import numpy as np
from javelin.physics.params import COM_FROM_TIP, LENGTH

# Registry of available models
_MODELS = {}


def register_model(name, cd_func, cl_func, cp_func=None, description=""):
    """Register an aerodynamic model for runtime selection."""
    _MODELS[name] = {
        "cd": cd_func,
        "cl": cl_func,
        "cp": cp_func,
        "description": description,
    }


def get_model(name):
    """Retrieve an aerodynamic model by name. Raises KeyError if not found."""
    if name not in _MODELS:
        available = ", ".join(_MODELS.keys())
        raise KeyError(f"Unknown aerodynamic model '{name}'. Available: {available}")
    return _MODELS[name]


def list_models():
    """Return a dict of registered model names and descriptions."""
    return {k: v["description"] for k, v in _MODELS.items()}


# ---------------------------------------------------------------------------
# Model: Best et al. (1995) — polynomial fits
# ---------------------------------------------------------------------------

def _clamp_alpha(alpha_deg, min_val=0.0, max_val=90.0):
    """Clamp α to valid range for polynomial coefficients."""
    return float(np.clip(alpha_deg, min_val, max_val))


def _cd_best1995(alpha_deg):
    a = _clamp_alpha(alpha_deg)
    return -2e-6 * a**3 + 0.000242 * a**2 + 0.0077


def _cl_best1995(alpha_deg):
    a = _clamp_alpha(alpha_deg) + 5.0
    return -2e-6 * a**3 + 0.000235 * a**2 + 0.001 * a


def _cp_best1995(_alpha_deg=None):
    """Fixed CP at geometric centre. Returns offset in body frame (negative z)."""
    return COM_FROM_TIP - LENGTH / 2.0


register_model(
    "best1995",
    _cd_best1995,
    _cl_best1995,
    cp_func=_cp_best1995,
    description="Polynomial fits from Best et al. (1995), fixed CP at L/2",
)


# ---------------------------------------------------------------------------
# Model: González-Martínez et al. (2019) — CFD curves (placeholder)
# ---------------------------------------------------------------------------
# The original paper reports 4th-order polynomial fits with R² ≈ 0.99.
# The reference area is S_s (longitudinal section), different from the
# πR² used in best1995. Raw data needs digitising from Figs. 9 and 11.
#
# TODO(extract): digitise CD(α), CL(α) and COP(α) from the published figures.
#   α values tested: 0°, 5°, 15°, 35°, 45°, 60°, 75°, 90°
#   Vr values tested: 5, 15, 20, 25, 30 m/s (coefficients independent of Vr)
#
# Until then this model wraps best1995 as a fallback.

register_model(
    "gonzalez2019",
    _cd_best1995,
    _cl_best1995,
    cp_func=_cp_best1995,
    description="TODO(extract): CFD curves from González-Martínez et al. (2019). "
                "Currently falls back to best1995 coefficients.",
)


# ---------------------------------------------------------------------------
# Model: Seo et al. (2023) — MSBS measurements (placeholder)
# ---------------------------------------------------------------------------
# Key finding: C_M changes sign below α ≈ 12°, producing a nose-up moment
# at low angles of attack. This is the opposite of the fixed-CP assumption.
# TODO(extract): digitise CD(α), CL(α), C_M(α) from the published paper.

register_model(
    "seo2023",
    _cd_best1995,
    _cl_best1995,
    cp_func=_cp_best1995,
    description="TODO(extract): MSBS data from Seo et al. (2023). "
                "Currently falls back to best1995 coefficients.",
)
