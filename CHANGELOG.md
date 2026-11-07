# Changelog

## fix/7.11.2026 — Physics core correction

### Changed
- **`src/javelin/physics/aerodynamics.py`**: Corrected lift direction from cross product `v̂_body × ẑ_b` (lateral) to in-plane `ẑ_⊥ = ẑ_b − (ẑ_b·v̂)v̂`. New functions `compute_aero_force` and `aero_force_moment` as the single shared aerodynamic geometry.
- **`src/javelin/dynamics/equations_6dof.py`**: Quaternion convention unified to scalar-last `[x, y, z, w]` in `_quat_multiply`, `_quat_conjugate`, `_normalise_q`, `compute_state_derivative`, and `make_aero_forces_func`. Added fast `_quat_to_rotmat` and `_quat_to_body_z` helpers avoiding scipy objects in the hot loop.
- **`src/javelin/dynamics/integrator.py`**: Added geometry-aware ground impact detection (tip/tail) in `simulate_flight`. New `tip_tail_ground_event` and per-step ground check in `integrate_rk4`.
- **`src/javelin/dynamics/flight.py`**: New module with `simulate_release` (single-throw entry point) and `validate_flight` (validity checks).
- **`src/javelin/physics/params.py`**: Removed silent α-clipping. Renamed `ALPHA_CLIP_MIN/MAX` → `ALPHA_VALIDITY_MIN/MAX`, `_clamp_alpha` → `alpha_within_validity`. Added `PLANAR_DRIFT_TOL`, `LIFT_DIRECTION_EPS`, `GRID_THETA_STEP`, `GRID_ALPHA_STEP`. Extended `ALPHA_BOUNDS` to `(-15, 25)`.
- **`src/javelin/physics/conventions.py`**: New module: canonical axis indices `FWD, UP, LAT` and quaternion ordering.
- **`src/javelin/optimization/range_optimizer.py`**: Uses `simulate_release` with tip-distance objective. Defaults from `params.py`.
- **`scripts/wind_sweep.py`**: Removed local redefinitions of bounds; imports from `params`.
- **`scripts/optimize_vs_v0.py`**: Rewritten: uses `maximize_range` + `simulate_release` diagnostics. Removed broken height-override.
- **`Doc/Paper1/Javelin_FlightModel_v4.tex`**: Superseded by v5. Do not use for new results.

### Added
- `tests/unit/test_phase1_physics.py`: 27 annex tests (A1–A4, K1–K3, V1–V2, P1×5, S1×5, S2×2, H1, L1–L2, C1, R1–R2).
- `audit/phase0.py`, `audit/phase0_report.md`, `audit/phase0_results.json`: Reproducible audit of findings A–K.
- `audit/Fix_7.11.2026_report.md`: Complete correction report.
- `results/optimal_vs_v0.csv`, `results/phase4_diagnostic.csv`, `results/phase4_profile_*.csv`: Regenerated outputs.
- `Doc/Paper1/Javelin_FlightModel_v5.tex`: Corrected manuscript.

### Fixed
- Lift force now acts in the plane of `v̂` and `ẑ_b` (was perpendicular).
- Quaternion product now uses consistent scalar-last ordering.
- Ground impact detected at first tip/tail contact, not COM y=0.
- Flight validation: α > 90° now invalidates, not silently clipped.
- `run_height_sweep` passes height explicitly (no broken override).
- Sweep bounds unified across scripts.
- `_quat_to_rotmat` matrix formula corrected (diagonal terms were wrong).
- `test_equations_6dof.py` quaternion values updated for scalar-last.
- `test_sign_conventions.py` uses `simulate_release` instead of `simulate_flight` directly.
- `test_symmetry.py`: `test_lateral_antisymmetry_broken_with_pitch` renamed to `test_lateral_antisymmetry_holds_with_pitch` (symmetry now preserved).
- `test_range_optimizer.py`: coarse grid (5° instead of 1°) for test performance.
- `test_params_consistency.py`: uses new `alpha_within_validity` API.

### Performance
- Hot loop `make_aero_forces_func` avoids scipy `Rotation.from_quat` (6× speedup).
- Geometry-aware ground detection stops RK4 loop earlier.