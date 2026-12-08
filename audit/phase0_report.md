# Phase 0 audit — Fix_7.11.2026

**Project:** Python implementation for the modelling and flight simulation of a javelin
**Branch:** `fix/7.11.2026` (created from `modelFly` at commit `d4bf57d`)
**Date:** 2026-11-07
**Scope:** reproduce findings A–K without modifying production code.

## Commands executed

```bash
source venv/bin/activate
PYTHONPATH=src python audit/phase0.py > audit/phase0_stdout.log 2>&1
```

Raw output: `audit/phase0_stdout.log`
Machine-readable output: `audit/phase0_results.json`

## Status summary

| # | Reported finding | Status | Evidence |
|---|---|---|---|
| A | Lift is applied as `v̂ × ẑ_b` (a lateral force), producing lateral drift in a planar throw | **Reproduced** | P0-A / P0-A2 below |
| B | `orientation_quat` uses scipy order `[x,y,z,w]` but `_quat_multiply` treats it as `[w,x,y,z]` | **Reproduced** | P0-B: 1 s at +1 rad/s about body-Y yields a 180° rotation about X, not +1 rad about Y |
| C | Optimiser maximises COM x-coordinate only; no true distance or lateral penalty | **Reproduced (code inspection)** | `src/javelin/dynamics/integrator.py:243` (`range_val = y_impact[0]`); `src/javelin/optimization/range_optimizer.py:72` |
| D | `run_height_sweep` sets `_RELEASE_HEIGHT_OVERRIDE` but never passes it to the optimiser | **Reproduced** | P0-D: h = 1.8 m and h = 2.2 m give identical range 67.1620050005 m |
| E | Mirror symmetry is broken; test is `xfail`; V4 check only verifies `z90 > 0` and `z270 > 0` | **Reproduced** | P0-E: 90° → 61.83 m vs 270° → 73.65 m in `results_v0_30/optimal_per_wind.csv`; Δ = 11.82 m. Maximum |Δ| = 26.06 m at φ = 5°/355° |
| F | Reference area inconsistent: Table 2 declares `4.91e-4 m²`, code uses `0.04725 m²` | **Reproduced** | P0-F: ratio = 96.23; drag at 30 m/s, α = 0° is 0.1932 N with the code area |
| G | v₀ table is not reproducible; no `optimal_vs_v0.csv`; default grid step is 1°, not 3°; only 4 of 11 speeds | **Reproduced** | Table 3 caption says 3° and lists 4 speeds; no CSV exists; recomputed values differ (see below) |
| H | Incompatible search bounds across sections | **Reproduced (document inspection)** | `params.py:62` α ∈ [−5°, 25°]; v4 line 518 same; v4 line 528 reports α* = −7.1° (outside); `wind_sweep.py:47` α ∈ [−15°, 25°]; Table 3 uses α = −5° |
| I | Aerodynamics uses unsigned `α_total`; optimiser uses signed planar α | **Reproduced (code inspection)** | `aerodynamics.py:136-137` (`arccos`, range 0–180°); `range_optimizer.py:43-46` (axis built at θ + α) |
| J | Wind-polar figure is not in v4; it lives in `Article2-base.tex`, still at v₀ = 22 m/s | **Reproduced (document inspection)** | v4 `includegraphics` only lists 4 figures, none polar; `Article2-base.tex:350` fixes v₀ = 22 m/s and line 408 retains 46.7 m |
| K | Spin/tumbling regime exceeds α = 90° for 15–43 % of flight and coefficients are silently clipped | **Reproduced** | P0-A: fraction with α > 90° = 12.5 % to 43.6 %; α_max up to 177.1°; `params.py:87-89` clamps α |

## P0-A — Planar flight (v₀ = 30 m/s, h = 2.0 m, still air, zero spin)

Simulation: RK4, `dt = 0.001 s`, `t_max = 10 s`.

| θ (°) | α signed (°) | x_COM at impact (m) | tip distance (m) | lateral drift z_COM (m) | lateral drift z_tip (m) | flight time (s) | α_final (°) | α_max (°) | fraction α > 90° |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 36 | +8.0 | 54.038 | 56.764 | **+18.858** | **+19.392** | 3.461 | 82.13 | 177.13 | 43.60 % |
| 36 | 0.0 | 58.648 | 60.567 | **+18.239** | +18.334 | 3.620 | 101.10 | 158.74 | 40.53 % |
| 36 | −8.0 | 68.090 | 69.278 | **−8.178** | −7.641 | 3.329 | 68.98 | 110.61 | 12.46 % |
| 44.5 | −7.1 | **70.274** | 70.731 | **−7.345** | −6.491 | 3.980 | 110.32 | 114.81 | 15.57 % |
| 39.0 | −5.0 | 67.154 | 67.673 | **+10.792** | +11.530 | 3.788 | 104.27 | 133.34 | 28.03 % |

All cases drift laterally despite a perfectly planar release. The 36°/+8° case reaches 19.39 m of tip drift, matching the ≈19 m reported by the collaborator. The 70.27 m “optimum” has 7.34 m of lateral drift, impact α = 110.3°, and 15.6 % of flight above 90°: it is not a valid javelin flight.

## P0-A2 — Force geometry in the vertical plane

Configuration: `v̂` at θ = 36° in the X–Y plane, `ẑ_b` 10° above `v̂`.

```
force_body  = [ 0.1303,  1.5336, -0.7388] N
force_world = [-0.6069, -0.4409,  1.5336] N
lateral world component = +1.5336 N
lift · UP (world Y)     = -0.4409 N
```

The supposed lift is entirely lateral (+Z) and points slightly downward. This is the direct cause of finding A.

## P0-B — Quaternion kinematics

Initial state: identity orientation, `ω_body = [0, 1, 0] rad/s`, no gravity, no aerodynamics, 1 s.

```
final rotation vector = [π, 0, 0] rad
angle = 180.0°, axis = [1, 0, 0]
expected: +1 rad (+57.30°) about +Y
```

Finding B is reproduced and is more severe than the simple sign inversion described in the prompt: the mixed quaternion ordering corrupts the propagation completely for this test.

## P0-D — Release-height sweep

`run_height_sweep(30.0, heights=[1.8, 2.2])` with the current script:

| h (m) | θ* (°) | α* (°) | R* (m) |
|---:|---:|---:|---:|
| 1.8 | 38.336 | −5.0 | 67.1620050005 |
| 2.2 | 38.336 | −5.0 | 67.1620050005 |

Identical to 13 decimal places. Source inspection: `_RELEASE_HEIGHT_OVERRIDE` appears twice (the `global` statement and the assignment) and is never read; `range_optimizer._RELEASE_HEIGHT = 2.0` is a module constant. Finding D is reproduced.

## P0-E — Mirror symmetry

`results_v0_30/optimal_per_wind.csv` (the v₀ = 30 m/s study):

| φ | R(φ) (m) | R(360°−φ) (m) | Δ (m) |
|---:|---:|---:|---:|
| 90° | 61.829 | 73.645 | **−11.817** |
| 95° | 62.742 | 74.542 | −11.801 |
| 5° | 59.545 | 85.607 | **−26.062** (maximum |Δ|) |

The root `optimal_per_wind.csv` is the older v₀ = 22 m/s study and gives Δ = 5.14 m at 90°/270°; it does not correspond to the v₀ = 30 m/s results cited in v4. Finding E is reproduced with the correct v₀ = 30 m/s dataset.

## P0-F — Reference area

```
params.REFERENCE_AREA              = 0.04725 m²
aerodynamics.DEFAULT_AREA          = 0.04725 m²
area used by the caller            = 0.04725 m²
drag force at 30 m/s, α = 0°       = 0.193191 N
closed-form C_D q A                = 0.193191 N
Table 2 of v4 declares            = 4.91e-4 m²
ratio code / Table 2               = 96.23
```

The code is internally consistent with the legacy `Sk` value, but that value is ≈96× the area declared in the manuscript. Finding F is reproduced.

## P0-G — Optimisation-vs-v₀ table

No `optimal_vs_v0.csv` exists in the repository (`find` returned nothing). Table 3 of v4 lists only v₀ = 24, 27, 30, 33 m/s, while its caption claims a 3° coarse grid; the script default is 1°. Recomputing the table points with the current code at the listed (θ, α):

| v₀ (m/s) | Table R* (m) | Recomputed R* (m), dt = 0.02 | Recomputed R* (m), dt = 0.001 |
|---:|---:|---:|---:|
| 24 | 45.9 | 48.699 | 48.700 |
| 27 | 55.7 | 57.959 | 57.959 |
| 30 | 67.2 | 67.153 | 67.154 |
| 33 | 80.2 | 79.639 | 79.639 |

Finding G is reproduced: three of four values differ by 0.6–2.8 m, the file is absent, the mesh differs, and 7 of 11 speeds are missing.

## P0-H / P0-I — Bounds and signed α

- `src/javelin/physics/params.py:62`: `ALPHA_BOUNDS = (-5, 25)`.
- v4 line 518: grid α ∈ [−5°, 25°]; v4 line 528: optimum α* = −7.1° (outside its own grid).
- `scripts/wind_sweep.py:47`: `ALPHA_BOUNDS = (-15, 25)`.
- Table 3: α* = −5° (active bound).
- `src/javelin/physics/aerodynamics.py:136-137`: `α_total = arccos(ẑ_b · v̂) ∈ [0°, 180°]`.
- `src/javelin/optimization/range_optimizer.py:43-46`: initial axis angle is θ + α, a signed planar construction.

## P0-J — Two manuscripts

- v4 `includegraphics`: `range_map.png`, `trajectory_example.png`, `athlete_scatter.png`, `aero_coefficients.png`. No wind-polar figure.
- `Doc/Paper1/Article2-base.tex:350`: optimisation fixed at v₀ = 22 m/s.
- `Doc/Paper1/Article2-base.tex:408`: still reports the old 46.7 m validation value.

## P0-K — Validity domain

`src/javelin/physics/params.py:87-89` applies `np.clip(alpha_deg, 0, 90)` before evaluating the polynomials. P0-A shows 12.5–43.6 % of the flight above 90° and α_max up to 177.1°, so the coefficients are frozen over a large part of the trajectory while the simulation reports a range.

## Gate 0 decision

All findings A–K are **reproduced** (A, B, D, E, F, G, K numerically; C, H, I, J by direct code/document inspection). Gate 0 is complete.

The next phase (Phase 1) must start with failing tests for A, B, K, V, P, L and must not proceed until they are green without `xfail`, as required by the plan.
