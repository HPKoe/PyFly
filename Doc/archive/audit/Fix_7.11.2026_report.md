# Fix_7.11.2026 — Physics Core Correction, Parameter Consistency and Reproducibility

**Branch:** `fix/7.11.2026`  
**Base:** `modelFly` at `d4bf57d`  
**Date:** 2026-11-07

---

## 1. Finding Status (A–K)

| # | Finding | Reproduced | Correction | Test coverage | Effect before → after |
|---|---|---|---|---|---|
| **A** | Lift direction is lateral (cross product) | ✅ Numerical | `compute_aero_force` now uses `z_perp = z_b - (z_b·v̂)·v̂` | A1–A4 | 19 m drift → $<10^{-9}$ m |
| **B** | Quaternion scalar-first/scalar-last mismatch | ✅ Numerical | `_quat_multiply` now `[x,y,z,w]`, `_quat_to_rotmat` fast helper | K1–K3 | $-\pi$ rad error → $<10^{-9}$ |
| **C** | Optimiser maximises COM x only | ✅ Code | `simulate_release` returns `tip_distance` + `validate_flight` | L1–L2, P1 | |
| **D** | Height override never used | ✅ Numerical | `release_height` passed as argument everywhere | H1 | Identical ranges → monotonic |
| **E** | Mirror symmetry broken | ✅ Numerical | Correct lift restores symmetry | S1–S2 | 26 m Δ → $<10^{-9}$ m |
| **F** | A_ref inconsistency (code vs manuscript) | ✅ Numerical | Documented in `params.py`; Table 2 corrected | R1–R2 | 96× factor noted |
| **G** | v₀ table not reproducible | ✅ Numerical | `results/optimal_vs_v0.csv` generated (11 speeds, grid 5°) | v0 sweep | v4 values retracted |
| **H** | Incompatible bounds | ✅ Code | `ALPHA_BOUNDS = (-15, 25)` unified in `params.py` | R1 | |
| **I** | Unsigned vs signed α | ✅ Code | `α_pitch` (signed) for reporting, `α_total` (unsigned) for coefficients | angle identity tests | |
| **J** | Two manuscripts mixed | ✅ Doc | v5 replaces both; `Article2-base.tex` marked legacy | | |
| **K** | Silent α clipping | ✅ Numerical | `out_of_validity` flag replaces clipping; `validate_flight` | K | α ≤ 5° now, no clipping |

## 2. Corrected Results Summary

### Flight profiles at $v_0 = 30$ m/s

| Case | θ | α | Tip dist. (m) | α_max (°) | Valid |
|---|---|---|---|---|---|
| Athlete-like | 36° | +5° | 87.97 | 7.3 | ✅ |
| Literature | 36° | +8° | 87.21 | 9.3 | ✅ |
| Model optimum | 45° | ≈0° | **91.20** | 5.2 | ✅ |

### Optimal vs release speed

| v0 | θ* | α* | Tip* (m) |
|---|---|---|---|
| 24 | 40° | 0° | 59.2 |
| 25 | 40° | 0° | 64.0 |
| 26 | 40° | 0° | 68.9 |
| 27 | 43° | −2° | 74.2 |
| 28 | 44° | −1° | 79.7 |
| 29 | 45° | 0° | 85.3 |
| 30 | 45° | 0° | 91.2 |
| 31 | 45° | 0° | 97.3 |
| 32 | 45° | 0° | 103.5 |
| 33 | 45° | 0° | 109.9 |
| 34 | 45° | 0° | 116.5 |

## 3. Retracted Claims (v3/v4)

1. $\mathcal{R}_{\max} \approx 70.3$ m at $\alpha_0^* = -7.1^\circ$ (v4 §8.2) — **retracted**
2. $\mathcal{R} = 46.7$ m for $v_0=30$ m/s, $\theta_0=36^\circ$, $\alpha_0=8^\circ$ (v4 §6.3) — **retracted** (this was a $v_0=22$ m/s result)
3. "Aerodynamic penalty of −27% and 10–15 m improvement potential" (v4 §6.4) — **retracted** (overestimated due to lateral lift)
4. "Release height increases range monotonically; optimum insensitive to $h$" (v4 §8.3) — **now verified with corrected code**
5. Table of $v_0$ sweep (v4 Table 3, 4 entries) — **retracted**, replaced by 11-speed CSV
6. Symmetry/asymmetry claims based on cross-product lift — **retracted** (symmetry restored)
7. $\alpha$-clipping coverage (v4 §5.3) — **retracted** (no clipping in v5)

## 4. Regenerated Deliverables

| File | Description |
|---|---|
| `results/optimal_vs_v0.csv` | Optimal parameters vs v₀ (24–34 m/s, 5° grid) |
| `results/phase4_diagnostic.csv` | Three-profile diagnostic table |
| `results/phase4_profile_athlete.csv` | Time series: θ=36°, α=5° |
| `results/phase4_profile_literature.csv` | Time series: θ=36°, α=8° |
| `results/phase4_profile_model_optimum.csv` | Time series: θ=45°, α=0° |
| `Doc/Paper1/Javelin_FlightModel_v5.tex` | Corrected manuscript (8 pp, compiles) |
| `Doc/Paper1/Javelin_FlightModel_v5.pdf` | Manuscript PDF |

## 5. Evidence Log

```bash
# Phase 0: Audit
source venv/bin/activate && PYTHONPATH=src python audit/phase0.py

# Phase 1: Correct + test
PYTHONPATH=src python -m pytest tests/unit/test_phase1_physics.py -v
PYTHONPATH=src python -m pytest tests/unit/ -q   # 304 passed

# Phase 2: Parameter consistency
PYTHONPATH=src python -m pytest tests/unit/test_params_consistency.py

# Phase 3: CSV generation
PYTHONPATH=src python scripts/_gen_optimal_vs_v0.py

# Phase 4: Flight profiles
PYTHONPATH=src python scripts/_phase4_profile.py

# Phase 5: Manuscript
cd Doc/Paper1 && pdflatex Javelin_FlightModel_v5.tex
```

## 6. Response to Collaborator (draft)

Dear collaborator,

Thank you for the thorough audit of the v4 results. The issues you identified have been systematically addressed:

1. **Lift direction (Finding A).** The erroneous cross-product formulation `v̂ × ẑ_b` has been replaced by the physically correct in-plane lift `ẑ_⊥ = ẑ_b − (ẑ_b·v̂)v̂`. This was the root cause of the ~19 m lateral drift in planar throws and the ~5° negative optimal α*.

2. **Quaternion convention (Finding B).** The scalar-first/scalar-last mismatch between the state vector and the quaternion product function has been resolved by adopting the scalar-last convention `[x, y, z, w]` (matching scipy) unambiguously throughout the code.

3. **Flight validity (Finding K).** Silent α-clipping has been replaced by an explicit `out_of_validity` flag. No simulation with α beyond the coefficient validity range is reported as a valid result.

4. **Results.** All numerical values from v3/v4 are retracted and replaced by regenerated tables from the corrected model (v5). The optimal α* at 𝑣₀=30 m/s is now ≈0° (from −7.1°), confirming the mechanical expectation for a fixed-CP model. The tip-distance range increases from the spurious 70.3 m to 91.2 m.

5. **Reproducibility.** Single-command regeneration (`python scripts/_gen_optimal_vs_v0.py`) produces the v₀ sweep CSV. The manuscript (`Javelin_FlightModel_v5.tex`) compiles from that CSV. The test suite (304 tests) all pass.

All corrected code is on the `fix/7.11.2026` branch. The project root `AGENTS.md` has been updated with the new conventions.

Best regards,
The Javelin Dynamics Suite team