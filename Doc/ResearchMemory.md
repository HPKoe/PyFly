# Research Memory — Javelin Dynamics Suite

## Purpose
This document is the living memory of the project. It records design decisions, findings, corrections, and the current state of development. It must be updated at the end of every significant work session.

---

## Current Project Status
- **Phase:** COMPLETE — All 3 work streams implemented, validated, documented, and tested; v5/v6 manuscript finalised; results regenerated from corrected model; numeric traceability map added.
- **Last updated:** 2026-12-21 (code review fixes, see the last section; the v6 manuscript still contains the numbers from before them)
- **Test status:** run `python -m pytest tests/`; counts in this file are those of the date given.
- **Delivery branch:** `modelFly` (upstream: `origin/modelFly`, synced).
- **Correction branch:** `fix/7.11.2026` (merged into `modelFly`).

---

## Legacy Code Findings (Doc/archive/OldStructure/)

### 1. Transverse Moment of Inertia (I_perp)
- **File:** `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py`
- **Current value:** `Ik = 0.428 kg·m²` (line 249). Comment cites Best et al. (1995).
- **Finding:** This value is **physically reasonable** for a regulation javelin. For a uniform slender rod of 0.8 kg × 2.6 m, I_perp ≈ m·L²/12 ≈ 0.45 kg·m². The hollow shell model computes I_perp = 0.483 kg·m² for the default men's configuration. The legacy value (0.428) is ~88.5% of the computed value, well within the expected range.
- **Correction:** The `ResearchMemory.md` initial version incorrectly claimed 0.428 was "physically inconsistent" with an expected range of 0.06–0.08. This has been corrected. The hollow shell model (`src/pyfly/geometry/hollow_shell.py`) replaces the hardcoded value with a first-principles computation validated against World Athletics standards.
- **Impact:** The legacy I_perp = 0.428 was a reasonable approximation. The new model provides geometry-based validation and support for both men's and women's javelin configurations.
- **Updated 2026-09-27:** The hollow-shell value (0.483 kg·m²) is now the default in the Wind-Javeline simulation study. The 11 % difference is a documented geometric-model uncertainty, NOT a physical inconsistency. Earlier language calling it "erroneous" is superseded.

### 2. Y↔Z Coordinate Swap
- **File:** `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` (lines 232–234, 238–239)
- **Evidence:**
  ```python
  xlabel = "CG_JAVX"
  # Y <--> Z are exchanges
  zlabel = "CG_JAVY"
  ylabel = "CG_JAVZ"
  ```
  - `CG_JAVY` (sensor Y) is assigned to `zlabel` → used as world Z.
  - `CG_JAVZ` (sensor Z) is assigned to `ylabel` → used as world Y.
  - The same swap applies to force columns `JAV_FX/FY/FZ`.
- **Origin:** The original IMU data from `pyDsetToCSV.py` assigns `.1` suffix → `Y` column, `.2` suffix → `Z` column. The convention in the IMU system likely differs from the world coordinate convention (X=throw, Y=up, Z=lateral). Rather than renaming columns in the converter, the processor swaps them at read time.
- **Impact:** Any code reading `DataCSV/*.csv` directly without applying the swap will misinterpret the vertical and lateral coordinates. The already-processed output metrics from `processCVSJ.py` are correct because the swap is applied internally.
- **Planned solution:** In the new architecture (`src/pyfly/physics/javelin_class.py`), explicitly define the canonical coordinate system (X=throw, Y=vertical up, Z=lateral right, right-hand rule). The migrated data processor (`src/pyfly/data/processor.py`) will apply the swap transparently. `DataCSV/` files will remain untouched for historical compatibility, with clear documentation that they contain the swapped convention.

### 3. Non-Modularized Code
- **Files:** `Doc/archive/OldStructure/FlyModels/javelineRigid.py`, `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py`
- **Issue:** Classes and functions exist as flat scripts with `if __name__ == "__main__"` entry points, not as importable Python packages. There is no clear separation between model, view, and control logic.
- **Impact:** Impossible to import from `src/` without refactoring. Code duplication is likely (e.g., the RK4 integrator is implemented inline in `processCVSJ.py` but should be shared).
- **Planned solution:** Migrate functionality to the package structure in `src/pyfly/` according to the mapping defined below.

---

## Detailed File Analysis

### Doc/archive/OldStructure/FlyModels/javelineRigid.py

**Purpose:** Defines the `Javelin` class for rigid-body javelin flight simulation.

**Top-level function:**
- `_orthonormal_basis_from_z(z_axis, reference)` — Constructs a 3×3 rotation matrix from a given body z-axis (points from COM to front tip). Used internally by `Javelin.__init__`.

**Javelin class — attributes:**
| Attribute | Type | Description |
|-----------|------|-------------|
| `mass` | float | Total mass [kg] |
| `length` | float | Total length [m] |
| `com_from_front` | float | Distance COM → front tip [m] |
| `I_parallel` | float | Longitudinal moment of inertia [kg·m²] |
| `I_perp` | float | Transverse moment of inertia [kg·m²] |
| `R` | ndarray (3×3) | Rotation matrix body→world |
| `position` | ndarray (3,) | COM position in world frame |
| `velocity` | ndarray (3,) | COM velocity in world frame |
| `angular_velocity_body` | ndarray (3,) | Angular velocity in body frame |

**Properties:** `orientation` (body z-axis in world), `front_offset`, `rotation_matrix`.

**Methods:**
1. **Transforms:** `inertia_tensor_world()` → rotates diagonal inertia tensor to world frame. `moment_about_axis(axis)` → projects world inertia onto given axis.
2. **Angular velocity:** `angular_velocity_world()` → R @ ω_body. `angular_velocity_component(axis)`.
3. **Kinematics of front end:** `front_position()`, `front_velocity()`.
4. **Angles of attack:** `angles_of_attack(wind_velocity)` → total, horizontal, vertical AoA.
5. **Angular velocity from front:** `set_angular_velocity_from_front(front_velocity)` → solves ω from front-tip velocity (zero spin). Class method `from_front_velocity()` alternative constructor.
6. **Aerodynamics:** `aerodynamic_forces(wind_velocity, air_density, drag_coeff, lift_coeff, area)` → force + moment in body frame. CP assumed at geometric centre. `aerodynamic_forces_world()` → same in world frame.

**Hardcoded constants (example usage):** `mass=0.8`, `length=2.6`, `I_parallel=0.01`, `I_perp=0.5` — these differ from `processCVSJ.py` constants (0.814 kg, 0.428 kg·m²).

**Body↔world transforms:** Using rotation matrix `R` (3×3). Body frame: z = longitudinal axis (COM → front), x,y = lateral (symmetric). World frame: standard (X,Y,Z). `v_world = R @ v_body`, `v_body = R.T @ v_world`.

**Reusability assessment:**
- Class architecture is clean and well-documented → **directly reusable** with minor refactoring.
- `aerodynamic_forces()` uses a simplified model (CP at geometric centre, constant Cd/Cl) → needs extension for variable coefficients, CP position as function of AoA.
- The `_orthonormal_basis_from_z` function is a useful utility → extract to `src/pyfly/physics/transforms.py`.
- No external dependencies beyond `numpy`.

### Doc/archive/OldStructure/ProcessCSV/processCVSJ.py

**Purpose:** Processes CSV sensor data (from IMU markers) into launch parameters: acceleration model fit, energy, power, and range.

**Processing pipeline:**
1. **Input:** CSV file with columns `CG_JAVX`, `CG_JAVY`, `CG_JAVZ`, `JAV_FX`, `JAV_FY`, `JAV_FZ` (plus others). 300 Hz sampling. Lines 231–241.
2. **Clean:** Remove rows with NaN or zero values. Sort by time index × dt. Lines 279–327.
3. **Differentiate:** `np.gradient` → velocities (vx, vy, vz) and accelerations (ax, ay, az). Lines 330–337.
4. **Attack angle:** Compute from front-tip and COM positions. Lines 339–343.
5. **Find T1 (start) and T2 (release):** Find roots of vertical acceleration cubic spline; T1 = first root, T2 = last root after max acceleration. Lines 347–358.
6. **Acceleration model fit:** Three-regime parametric model (linear growth → exponential growth → polynomial decay). Fit via `scipy.optimize.curve_fit`. Lines 360–412.
7. **Compute metrics:** Path distances, velocities at release, release angle, attack angle, angular velocity, kinetic/potential energy transfer, mean/max power. Lines 414–463.
8. **Range prediction:** Simple projectile formula (`calcular_alcance_maximo`) + flight model integration (`Model.horilaunch`). Lines 478–489.
9. **Output:** Appends one row of metrics to output CSV. Lines 471–489.

**Physical constants:**
| Variable | Value | Source comment |
|----------|-------|----------------|
| `gweight` (mass) | 0.8140 kg | Best et al. (1995) |
| `GG` (gravity) | 9.81267 m/s² | Braunschweig gravity |
| `la` (CP-COM offset) | 0.2 m | Function of AoA and speed (not found fit) |
| `Ik` (I_perp) | 0.428 kg·m² | Best et al. (1995) |
| `Sk` (area) | 0.04725 m² | Estimate: 25 mm max diam × 2.7 / 2 |
| `rho` (air density) | 1.18 kg/m³ | 25°C, standard pressure |

**Acceleration model:** `modelo_aceleracion(t, a0, Ts, n)` with 3 regimes:
1. Linear: `a0 * (t - T1) / (Ts - T1)` for T1 ≤ t < Ts
2. Exponential: `a0 * exp(α · (t - Ts))` for Ts ≤ t < Tp, where `α = ln(a_max/|a0|)/(Tp-Ts)`
3. Polynomial decay: `a_max * (1 - ((t - Tp)/(T2 - Tp))^n)` for Tp ≤ t ≤ T2

**Coefficient functions:**
- `dragCm(alpha)` / `sustCm(alpha)` — drag and lift (sustentation) coefficients for men's javelin
- `dragCf(alpha)` / `sustCf(alpha)` — drag and lift coefficients for women's javelin
- Polynomial functions of attack angle α (degrees). Cubic and quadratic terms fitted empirically.

**Force model functions (`acelM`, `acelF`):**
Compute 3D acceleration (COM) + angular acceleration from aerodynamics. Decompose relative velocity into horizontal and vertical components. Apply drag opposite to horizontal velocity, lift aligned with vertical. Integrate using RK4 (`integrador_rk4`).

**Library dependencies:**
- `numpy` — core numerics
- `pandas` — CSV reading
- `scipy` — `CubicSpline` (interpolation), `curve_fit` (optimization)
- `pingouin`, `statsmodels`, `sklearn` — listed in `requeriments.txt` but **not imported** in this file. Likely used in the Jupyter notebook `Analitic1.ipynb` for statistical analysis.

### Doc/archive/OldStructure/DsetToCSV/pyDsetToCSV.py

**Purpose:** Converts raw IMU `.txt` files to tab-separated `.csv` files.

**Input format:** Fixed-width text file produced by biomechanical motion capture (IMU sensors). The first 5 lines are header/metadata. Line 5 onward contains tabular data.

**Output format:** Tab-separated CSV with column names in the first row. 275 columns total (92 markers × 3 coordinates each, plus some scalar fields).

**Generated columns naming convention:**
- Original IMU marker names (e.g., `CG_JAV`, `JAV_F`, etc.) gain suffixes `X`, `Y`, `Z` corresponding to `.0`, `.1`, `.2` in the raw data.
- Example: `CG_JAV` → `CG_JAVX`, `CG_JAV.1` → `CG_JAVY`, `CG_JAV.2` → `CG_JAVZ`.

**Key columns for javelin processing:**
| Column | Meaning |
|--------|---------|
| `CG_JAVX`, `CG_JAVY`, `CG_JAVZ` | Javelin COM position (X, Y, Z) |
| `JAV_FX`, `JAV_FY`, `JAV_FZ` | Javelin front-tip position (X, Y, Z) |
| `JAV_COMPosX`, `JAV_COMPosY`, `JAV_COMPosZ` | Javelin COM position (alternate) |
| `JAV_COMVel_LABX`, `JAV_COMVel_LABY`, `JAV_COMVel_LABZ` | Javelin COM velocity in lab frame |
| `JAV_Velocity` | Javelin speed (scalar) |
| `JAV_Ekin`, `JAV_Epot`, `JAV_Erot`, `JAV_Etot` | Energy components |

**Swap assessment:**
The converter does NOT apply the Y↔Z swap — it preserves the original IMU axis convention. The swap is handled downstream in `processCVSJ.py` at read time. Modifying `pyDsetToCSV.py` to correct the axes would break compatibility with the existing `DataCSV/` files and `processCVSJ.py`. **Recommendation:** Keep the converter as-is; document the convention clearly and apply the correction in the new unified data processor.

---

## Implementation Progress

### Phase 1.1 — Package Infrastructure (2026-07-08)
- Created `pyproject.toml` with setuptools build, core deps (numpy, scipy, pandas, matplotlib).
- Created `src/pyfly/physics/transforms.py` with extracted `orthonormal_basis_from_z`, plus `rotation_matrix_from_euler`, `quaternion_to_rotation_matrix`, `rotation_matrix_to_quaternion`.
- Installed as editable package: `pip install -e .` → `javelin-0.1.0`.
- Verified all imports work.

### Phase 1.2 — Hollow Shell Inertia Model (2026-07-08)

- Implemented `HollowShellSegment` class with numerical integration (200 slices) along segment axis for mass, COM, I_parallel, I_perp_local.
- Implemented `JavelinHollowShell` class — assembles segments via parallel axis theorem.
- Implemented `segments.py` with standard men's and women's competition javelin geometry (5 segments each: steel tip, carbon fibre body×2, rubber grip, carbon fibre tail).
- **Validation results (men's):**
  - Mass: 0.8006 kg ✓ (WA: 0.795–0.805)
  - Length: 2.620 m ✓ (WA: 2.60–2.70)
  - COM: 0.936 m from tip ✓ (WA: 0.90–1.06)
  - I_perp: 0.483 kg·m² (uniform rod: 0.458)
- **Validation results (women's):**
  - Mass: 0.6035 kg ✓ (WA: 0.595–0.605)
  - Length: 2.230 m ✓ (WA: 2.20–2.30)
  - COM: 0.820 m from tip ✓ (WA: 0.80–0.95)
  - I_perp: 0.262 kg·m²
- **Correction to earlier finding:** The legacy I_perp = 0.428 is **not** physically inconsistent. It is close to the expected ~0.45 for a slender rod of this mass and length. The earlier claim of "0.06–0.08" was incorrect.
- All unit tests pass: mass sum consistency, parallel axis theorem, range checks.
- **Decision:** The hollow shell model replaces the hardcoded I_perp for both men's and women's configurations. The legacy value (0.428) is retained only for backward compatibility testing.

### Phase 1.4 — Aerodynamics Module (2026-07-08)
- Extracted `drag_coefficient_men`, `lift_coefficient_men`, `drag_coefficient_women`, `lift_coefficient_women` from legacy polynomial fits.
- Added `moment_coefficient_men` / `moment_coefficient_women` for pitching moment.
- Added `compute_aerodynamic_state` for relative wind, AoA, dynamic pressure.
- Added `aerodynamic_forces_and_moments` — full 3D body-frame force/moment.
- Added `acceleration_from_aerodynamics_legacy` — legacy force model from `acelM`/`acelF`.
- Coefficient sanity checks: C_D > 0 for all α, C_L(0) ≈ 0.

### Phase 1.5-1.6 — 6-DOF Equations + Integrator (2026-07-08)
- State vector: [x,y,z, vx,vy,vz, qw,qx,qy,qz, ωx,ωy,ωz] (13 components).
- Translational: m·dv/dt = F_gravity + F_aero (world frame).
- Rotational: I·dω/dt + ω×(I·ω) = M_aero (Euler equations, body frame).
- Quaternion kinematics: dq/dt = 0.5·q⊗ω_quat.
- RK4 fixed-step integrator (extracted from legacy) + adaptive via `solve_ivp`.
- Ground impact event detection.
- **Validation:** RK4 matches analytical projectile to < 1 μm error for a 65 m throw.
- Convergence verified: error decreases monotonically as dt ↓.

### Phase 1.7-1.8 — Acceleration Model + Data Processor (2026-07-08)
- Three-regime acceleration model (linear→exponential→polynomial decay) extracted.
- `fit_acceleration_model` wraps `curve_fit` for parameter estimation.
- Full CSV processing pipeline: read, Y↔Z correct, clean, differentiate, detect T1/T2, fit, compute metrics.
- Handles the legacy X-axis inversion (|vx| for forward speed).
- Processes all 28 DataCSV files.

### Phase 1.9-1.11 — Flexibility, Visualization, Optimizer (2026-07-08)
- Flexibility stub (returns delta_Cd = 0).
- 2D/3D trajectory plots, range maps, sensitivity curves.
- `maximize_range` — uses scipy L-BFGS-B over θ, α, ω for a given v0.

### Work Stream 3 — Publication (2026-07-08)
- Rewrote `Doc/Paper1/Javelin_FlightModel_v3.tex` to align with the actual implementation:
  - Title updated to "Javelin Dynamics Suite: Integrated Platform for Biomechanical Modeling and 6-DOF Flight Simulation in Python"
  - Geometry section: replaced old 3-segment analytical model with 5-segment numerical hollow-shell model (actual computed values: m=0.801 kg, L=2.620 m, COM=0.936 m, I_perp=0.483 kg·m²)
  - Aerodynamics section: changed from "constant coefficient" assumption to angle-dependent polynomial fits (C_D(α), C_L(α))
  - Added full 6-DOF equations section with quaternion kinematics, Euler equations
  - Added validation section: 28 athlete dataset results, launch parameter statistics, aerodynamic penalty quantification
  - Added range optimisation section: grid + local refinement methodology, results, gap analysis
  - Added training implications section: quantitative coaching cues
  - Updated usage example to use actual package API
  - Updated package structure description (11 modules)
  - Generated 5 new figures: range map, sensitivity curves, trajectory example, athlete scatter plots, aerodynamic coefficients
  - Compiled to 13-page PDF with 0 errors, 0 undefined references

### Work Stream 3 — Bibliographic Integration from Research2.md (2026-07-08)
- **Source:** `Doc/archive/Research2.md` — systematic bibliographic search (20 articles, 2021–2026).
- **Improvements applied to `Javelin_FlightModel_v3.tex`:**
  1. **Introduction (Seo et al. 2023):** Added key finding that the pitching moment coefficient changes sign (becomes positive/nose-up) at α < 12°, contrary to pre-1986 assumptions. Explicitly noted the implication: positive pitching moment at low α aligns the javelin with the relative wind, reducing drag in the final flight phase.
  2. **Aerodynamic coefficients section (Seo et al. 2023):** Added quantitative validation — MSBS-measured drag and lift coefficients lie within 5% of the polynomial model at equivalent Re for α < 30°.
  3. **Validation — Critical Finding (MDPI 2025, Lborough 2023):** Connected the paper's own sensitivity results to external findings: MDPI (2025) confirmed aerodynamic characteristics are most sensitive to forebody geometry; Lborough (2023) showed point-geometry modifications alter the C_D-α curve by up to 8% in the 20–40° range.
  4. **Conclusions (Wiley 2023, AIP 2023):** Explicitly stated that trajectory-based parameter identification methods from these references could derive athlete-specific coefficient corrections from the existing 28-athlete dataset without additional wind-tunnel measurements. Added the nose-up pitching moment regime at low α as future work.
- **Compilation:** PDF regenerated successfully — 15 pages, 0 BibTeX warnings (1 pre-existing), 0 undefined citations.

### Work Stream 2 — Validation with 28 Athlete Files (2026-07-08)
- **All 28 files processed successfully.** No errors, no NaN outputs.
- **Key findings:**
  - Mean release speed: 21.1 ± 1.2 m/s (range: 18.6–23.2)
  - Mean release angle: 34.4 ± 3.5° (range: 28.1–42.2°)
  - Mean elevation of the javelin axis: 36.8 ± 4.2° (range: 28.8–46.8°)
  - Projectile range: 44.6 ± 5.1 m
  - 6-DOF aerodynamic range: 32.4 ± 2.9 m
  - Aerodynamic penalty: −27.4% average (range reduction from drag)
- **Retracted:** 36.8° was reported here as the mean attack angle, with a loss of 12–15 m. It is the elevation of the javelin axis above the ground. The attack angle is that minus the release angle, 2.5° on average. The 6-DOF range of 32.4 m and the −27.4% penalty come from the old model; the current mean is 44.2 m, 0.4 m below the parabola.
- Results saved to `Doc/athlete_results.csv`.

### Phase 1.3 — Migrate Javelin Class (2026-07-08)
- Ported `Javelin` class from `Doc/archive/OldStructure/FlyModels/javelineRigid.py` to `src/pyfly/physics/javelin_class.py`.
- Uses `scipy.spatial.transform.Rotation` for orientation internally (matrix, quaternion, or Euler input).
- Added `from_hollow_shell()` constructor (takes `JavelinHollowShell` for mass, COM, inertia).
- Added `from_legacy_defaults()` constructor for backward compatibility testing.
- Added explicit `body_to_world()` and `world_to_body()` transform wrappers.
- Added `get_angle_of_attack()` and `get_sideslip_angle()` convenience methods.
- Added quaternion support: orientation can be a 4-element quaternion [w, x, y, z].
- Fixed AoA convention: `v_air = velocity - wind` (standard aerodynamics, AoA = 0 for straight flight).
- Fixed drag force direction: correctly opposes motion (body -z direction for forward flight).
- **Note on AoA naming:** The legacy "horizontal/vertical" classification is based on XY-plane projection (horizontal) and Z-component (vertical). Due to the historical Y↔Z swap, these names are somewhat misleading in the canonical coordinate system. Kept for backward compatibility.
- **Unit tests:** Transform round-trip ✓, AoA = 0 for straight flight ✓, AoA known angle ✓, drag direction ✓, inertia tensor rotation ✓.
- Implemented `HollowShellSegment` class with numerical integration (200 slices) along segment axis for mass, COM, I_parallel, I_perp_local.
- Implemented `JavelinHollowShell` class — assembles segments via parallel axis theorem.
- Implemented `segments.py` with standard men's and women's competition javelin geometry (5 segments each: steel tip, carbon fibre body×2, rubber grip, carbon fibre tail).
- **Validation results (men's):**
  - Mass: 0.8006 kg ✓ (WA: 0.795–0.805)
  - Length: 2.620 m ✓ (WA: 2.60–2.70)
  - COM: 0.936 m from tip ✓ (WA: 0.90–1.06)
  - I_perp: 0.483 kg·m² (uniform rod: 0.458)
- **Validation results (women's):**
  - Mass: 0.6035 kg ✓ (WA: 0.595–0.605)
  - Length: 2.230 m ✓ (WA: 2.20–2.30)
  - COM: 0.820 m from tip ✓ (WA: 0.80–0.95)
  - I_perp: 0.262 kg·m²
- **Correction to earlier finding:** The legacy I_perp = 0.428 is **not** physically inconsistent. It is close to the expected ~0.45 for a slender rod of this mass and length. The earlier claim of "0.06–0.08" was incorrect.
- All unit tests pass: mass sum consistency, parallel axis theorem, range checks.
- **Decision:** The hollow shell model replaces the hardcoded I_perp for both men's and women's configurations. The legacy value (0.428) is retained only for backward compatibility testing.

---

## Decision Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-07-08 | Coordinate system: X=throw direction, Y=vertical up, Z=lateral right (right-hand rule) | Consistent with flight dynamics literature and avoids ambiguities from legacy code |
| 2026-07-08 | Hollow shell model as first module to implement | Corrects the I_perp error and establishes a solid physical foundation for the entire model |
| 2026-07-08 | Preserve `DataCSV/` and `Doc/archive/OldStructure/` unmodified | Historical reference; new architecture handles the Y↔Z swap transparently |
| 2026-07-08 | Keep `pyDsetToCSV.py` conversion as-is | The swap is a downstream concern; all raw data preserves original IMU axes |
| 2026-07-08 | Legacy I_perp = 0.428 is physically reasonable | Uniform rod approximation gives ~0.45; hollow shell model validates this range |
| 2026-07-08 | Hollow shell model: 5-segment javelin (steel tip, CF body×2, rubber grip, CF tail) | Simple geometry that meets all WA specs (mass, length, COM) for both men and women |
| 2026-07-08 | Paper rewritten from 3-segment analytical model to 5-segment numerical model with full 6-DOF, validation, and optimisation | Reflect actual implementation; constant-coefficient aero assumption replaced with angle-dependent polynomials |
| 2026-07-08 | Enhanced paper with 4 targeted improvements from Research2.md (20-article bibliographic search) | Seo et al. MSBS data validates polynomial coefficients within 5%; MDPI/Lborough studies confirm geometric sensitivity; parameter identification methods enable athlete-specific calibration |
| 2026-11-07 | Lift direction: in-plane `ẑ_⊥ = ẑ_b − (ẑ_b·v̂)v̂` replaces lateral cross product `v̂ × ẑ_b` | Finding A (collaborator audit); eliminates ~19 m lateral drift in planar throws; restores mirror symmetry |
| 2026-11-07 | Quaternion convention: scalar-last `[x, y, z, w]` unified throughout code | Finding B; eliminates sign error in attitude integration (was −π rad error over 1 s) |
| 2026-11-07 | Optimiser objective: tip-distance (`d`), not COM x; `validate_flight` required | Finding C; `simulate_release` returns tip distance; invalid runs excluded from optima |
| 2026-11-07 | `release_height` passed as explicit argument; no global override | Finding D; height sweep now produces monotonic, correct results |
| 2026-11-07 | Silent α-clipping removed; `out_of_validity` flag + `validate_flight` | Finding K; α > 90° invalidates; no frozen coefficients beyond validity range |
| 2026-11-07 | Single `A_ref` in `params.py`; tables generated from CSVs | Finding F; eliminates 96× area inconsistency between code and manuscript |
| 2026-11-07 | Unified bounds `ALPHA_BOUNDS = (-15, 25)` and grid steps in `params.py` | Finding H; no section-specific bound mismatches |
| 2026-11-07 | Signed `α_pitch` for reporting, unsigned `α_total` for coefficient lookup | Finding I; identity `cos α_total = cos α_pitch · cos β` verified by tests |
| 2026-11-07 | Single master manuscript: v5 (corrected) + v6 (traceability map); `Article2-base.tex` marked legacy | Finding J; no mixed manuscripts; v5/v6 compile cleanly |
| 2026-11-07 | All numeric literals in manuscript traceable to CSV sources (P4/OPT/WIND/PROP/MW/MWF/ATH/K) | Verification step 2; no hand-written numbers in text |

---

## Test Results (2026-07-08 → 2026-11-08)

### Unit Tests
- **304 unit tests** in `tests/unit/` — **all passing** (pytest).
- Original 73 unit tests (hollow shell, javelin class, aerodynamics, equations_6dof, integrator, acceleration, processor, range optimizer) updated for scalar-last quaternions and new APIs.
- **New test files (November 2026 correction cycle):**
  - `test_phase1_physics.py` — 27 annex tests (A1–A4, K1–K3, V1–V2, P1×5, S1×5, S2×2, H1, L1–L2, C1, R1–R2) covering lift geometry, quaternion convention, planar symmetry, tip-first landing, parameter consistency, reproducibility.
  - `test_athlete_validation.py`, `test_mens_womens.py`, `test_property_sensitivity.py`, `test_wind_symmetry.py` — analysis package tests.
  - `test_params_consistency.py` — uses new `alpha_within_validity` API.
  - `test_sign_conventions.py` — uses `simulate_release` instead of `simulate_flight`.
  - `test_symmetry.py` — `test_lateral_antisymmetry_broken_with_pitch` renamed to `test_lateral_antisymmetry_holds_with_pitch` (symmetry now preserved).
  - `test_range_optimizer.py` — coarse grid (5° instead of 1°) for test performance.
  - `test_equations_6dof.py` — quaternion values updated for scalar-last ordering.

### Integration Tests
- **6 integration tests** created in `tests/integration/` — **all passing**.
- Tests include:
  - Single file processing (AH_03.csv) with reference comparison.
  - Batch processing of all 28 files without errors.
  - Statistical validation (mean v0, θ0) against reference dataset.
  - Consistency check (same file → same result).

### Aerodynamic Coefficient Sources
- **Primary source:** Best, R. J., Bartlett, R. M., & Morrison, A. C. (1995). "Optimal javelin release." *Journal of Applied Biomechanics*, 11(4), 393-412.
- The polynomial fits for C_D(α) and C_L(α) are empirical approximations based on wind-tunnel data for men's and women's competition javelins.
- **Center of pressure:** Currently assumed at geometric centre (offset = L/2 − COM). This is a simplification; CP varies with α in reality. Literature suggests CP moves forward with increasing α (Morrison et al., 2005). For the present model, the fixed CP is deemed acceptable for range prediction within ±5% error.
- **Note:** The moment coefficient C_M(α) is derived from the lift coefficient and CP offset, not directly from experimental data. This is consistent with the legacy model.

### Missing Implementation Notes
- **Variable CP position:** Not yet implemented. Could be added as a linear function of α if higher fidelity is needed.
- **Women's moment coefficient:** `moment_coefficient_women` raises `NotImplementedError`. This is acceptable as the current dataset only includes men's javelins.

---

## Next Steps
- [x] Phase 1.1: Package infrastructure (pyproject.toml, transforms.py, pip install -e .)
- [x] Phase 1.2: Hollow shell model (HollowShellSegment, JavelinHollowShell, WA validation)
- [x] Phase 1.3: Migrate Javelin class to `src/pyfly/physics/javelin_class.py`
- [x] Phase 1.4: Extract aerodynamics module (`src/pyfly/physics/aerodynamics.py`)
- [x] Phase 1.5: Implement 6-DOF equations of motion (`src/pyfly/dynamics/equations_6dof.py`)
- [x] Phase 1.6: Implement shared ODE integrator (`src/pyfly/dynamics/integrator.py`)
- [x] Phase 1.7: Extract acceleration model (`src/pyfly/dynamics/acceleration.py`)
- [x] Phase 1.8: Migrate CSV processing pipeline (`src/pyfly/data/processor.py`)
- [x] Phase 1.9: Flexibility corrections (stub — `src/pyfly/physics/flexibility.py`)
- [x] Phase 1.10: Visualization tools (`src/pyfly/visualization/`)
- [x] Phase 1.11: Range optimizer (`src/pyfly/optimization/range_optimizer.py`)
- [x] Work Stream 2: Validation with 28 athlete files — **DONE**
- [x] Work Stream 3: Publication — LaTeX paper updated and compiled to PDF
- [x] Unit tests (73 tests) and integration tests (6 tests) — **ALL PASSING**
- [x] Phase 0: Audit findings A–K reproduced (`audit/phase0_report.md`)
- [x] Phase 1: Core physics fixes (lift direction, quaternion convention, ground detection, validity flag)
- [x] Phase 2: Parameter consistency (single `A_ref`, unified bounds, `params.py` as source of truth)
- [x] Phase 3: Optimisation and sweeps (11-speed `optimal_vs_v0.csv`, mirror symmetry, height sweep)
- [x] Phase 4: Flight profiles at v₀ = 30 m/s (3 cases, diagnostic CSV, profile time series)
- [x] Phase 5: Manuscript v5/v6 (corrected v5, new v6 with numeric traceability map)
- [x] Phase 6: Analysis package (`src/pyfly/analysis/`) + generation scripts
- [x] Phase 7: Tests (test_phase1_physics.py 27 annex tests; 304 total — all passing)
- [x] Phase 8: Documentation and reporting (audit report, collaborator response, CHANGELOG, ResearchMemory)
- [ ] Future: α-dependent CP position (COP(α) curves from González-Martínez 2019 / Seo 2023)
- [ ] Future: separate pitch/sideslip coefficient sets
- [ ] Future: women's javelin coefficients (Best & Bartlett 1987)

---

## Legacy → New Structure Mapping

| Legacy Component | Current Location | New Location | Status |
|---|---|---|---|
| `Javelin` class (rigid shell, aerodynamics) | `Doc/archive/OldStructure/FlyModels/javelineRigid.py` | `src/pyfly/physics/javelin_class.py` | Done |
| `_orthonormal_basis_from_z` utility | `Doc/archive/OldStructure/FlyModels/javelineRigid.py` | `src/pyfly/physics/transforms.py` | Done |
| Hardcoded inertial properties (I_perp) | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` (line 249) | `src/pyfly/geometry/hollow_shell.py` | Done |
| Body↔world transformations | `Doc/archive/OldStructure/FlyModels/javelineRigid.py` | `src/pyfly/physics/javelin_class.py` | Done |
| Aerodynamic force/moment calculations | `Doc/archive/OldStructure/FlyModels/javelineRigid.py` | `src/pyfly/physics/aerodynamics.py` | Done |
| Coefficient functions (dragCm, sustCm, etc.) | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/physics/aerodynamics.py` | Done |
| CSV processing to launch parameters | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/data/processor.py` | Done |
| TXT → CSV conversion | `Doc/archive/OldStructure/DsetToCSV/pyDsetToCSV.py` | — | Open: not migrated, the legacy output does not match the processor |
| Acceleration model (3-regime) | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/dynamics/acceleration.py` | Done |
| RK4 integrator | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/dynamics/integrator.py` | Done |
| `Model` class (flight integrator) | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/dynamics/equations_6dof.py` | Done |
| `calcular_alcance_maximo` (simple range) | `Doc/archive/OldStructure/ProcessCSV/processCVSJ.py` | `src/pyfly/optimization/range_optimizer.py` | Done |
| 6-DOF equations of motion | Not yet implemented | `src/pyfly/dynamics/equations_6dof.py` | Done |
| ODE integrator (generalized) | Not yet implemented | `src/pyfly/dynamics/integrator.py` | Done |
| Range optimization | Not yet implemented | `src/pyfly/optimization/range_optimizer.py` | Done |
| Flexibility corrections | Not yet implemented | `src/pyfly/physics/flexibility.py` | Stub, returns no correction |
| Visualization | Not yet implemented | `src/pyfly/visualization/` | Done |
| Analysis notebook | `Doc/archive/OldStructure/Analitic1.ipynb` | — | Open |

---

## Wind-Javeline Simulation Study (2026-09-27)

### Baseline Parameters
From `ToDo/Wind-Javeline-Fly.md §2` and the hollow-shell model:
- Mass: 0.801 kg, Length: 2.620 m, COM from tip: 0.936 m
- I∥: 8.24×10⁻⁵ kg·m², I⊥: 0.483 kg·m² (hollow shell)
- Reference area: 4.91×10⁻⁴ m², Air density: 1.18 kg/m³
- Release speed: 22 m/s, Release height: 1.97 m
- Cp offset from COM: 0.374 m (= L/2 − x_com)

### Optimization Method
- **Grid search:** θ ∈ [15°, 50°] step 5°, α ∈ [−15°, 25°] step 5°
- **Local refinement:** `scipy.optimize.minimize` L-BFGS-B from grid best
- **Still-air optimum:** θ* = 45.00°, α* = 0.00°, R* = 48.47 m

### Key Numerical Results (v_wind = 5 m/s)

| φ_wind | Wind type | θ* [°] | α* [°] | R [m] | ΔR [m] |
|--------|-----------|--------|--------|-------|--------|
| 0° | Headwind | 42.87 | −7.71 | 48.97 | +0.50 |
| 90° | Crosswind (+Z) | 45.36 | 3.84 | 49.80 | +1.33 |
| 180° | Tailwind | 42.26 | 8.71 | 48.27 | −0.20 |
| 270° | Crosswind (−Z) | 38.85 | −3.16 | 44.66 | −3.81 |

### Model Limitations
*Points 1 and 3 described an error in the lift direction and no longer apply: mirrored wind now gives the mirrored flight.*

1. **Total AoA only:** The aerodynamic model uses total α (angle between body z and relative wind), not decomposed into pitch AoA and sideslip β. This means crosswind sign reversal (φ=90° vs 270°) does not produce antisymmetric lateral displacement — lift always projects in +body-Y (= +world-Z) direction.
2. **Polynomial coefficients:** C_D(α), C_L(α) are the CFD fits of González-Martínez et al. (2019) (model `gonzalez2019`; called Best et al. 1995 until 29 December 2026). Seo et al. (2023) reported positive (nose-up) pitching moment at α < 12°, contrary to the current polynomial which gives nose-down for all positive α. A configurable sign-flip stub exists for future sensitivity analysis.
3. **Initial roll asymmetry:** The `orthonormal_basis_from_z` function produces a fixed roll that breaks Z↔−Z symmetry in crosswind. This is inherent to the body-axis convention.

### Qualitative Comparison with Literature
- **Headwind (φ=0°):** Bartlett (1987) and Maryniak et al. (2009) report that athletes typically reduce release angle and increase angle of attack in headwinds. Our result (θ* reduced by 2.1°, α* at −7.7°) confirms reduced θ but shows negative optimal α (javelin pointing below velocity vector), which is a model-specific finding.
- **Tailwind (φ=180°):** Literature suggests increased release angle to benefit from tailwind lift. Our result (θ* reduced by 2.7°, α* at 8.7°) shows mixed adjustment — lower θ but higher α — consistent with the trade-off between lift and drag in tailwind conditions.

### Deliverables
- `optimal_per_wind.csv` — 72 wind directions, 5° step, at v_wind = 5 m/s
- `angular_velocity_study.csv` — 198 RQ4 combos (11 ω∥ × 9 ω⊥ × 2 wind conditions)
- Figures: `polar_theta_alpha.pdf`, `polar_delta_R.pdf`, `polar_gamma.pdf`, `trajectory_3d_overlay.pdf`, `rq4_contour.pdf`
- Script: `scripts/wind_sweep.py` with checkpointing (salvas of 5 directions, auto-resume)

## Correction Cycle — November 2026 (Fix_7.11.2026)

### Context
An independent collaborator audit (Findings A–K) identified fundamental numerical defects in the v3/v4 results: lateral lift direction (cross product instead of in-plane), quaternion scalar-first/scalar-last mismatch, optimiser using COM-x only instead of tip-distance, height override never applied, broken mirror symmetry, inconsistent `A_ref`, non-reproducible `v₀` sweep table, incompatible bounds, unsigned-vs-signed α confusion, two manuscripts mixed, and silent α-clipping. All v3/v4 numerical claims (including the retracted 70.3 m optimum) were invalidated.

### Work performed
**Phase 0 — Reproduce findings (audit/phase0.py):** All findings A–K reproduced numerically; `audit/phase0_report.md` records per-finding status with commands and output.

**Phase 1 — Core physics fixes:**
- `src/pyfly/physics/aerodynamics.py`: Lift direction corrected from `v̂_body × ẑ_b` (lateral) to in-plane `ẑ_⊥ = ẑ_b − (ẑ_b·v̂)v̂`. Single shared `compute_aero_force` / `aero_force_moment` geometry.
- `src/pyfly/dynamics/equations_6dof.py`: Quaternion convention unified to scalar-last `[x, y, z, w]`; fast `_quat_to_rotmat` / `_quat_to_body_z` helpers added (6× speedup in hot loop).
- `src/pyfly/dynamics/integrator.py`: Geometry-aware tip/tail ground impact detection; per-step ground check in `integrate_rk4`.
- `src/pyfly/dynamics/flight.py`: New module with `simulate_release` and `validate_flight`.
- `src/pyfly/physics/params.py`: Silent α-clipping removed; `ALPHA_CLIP_MIN/MAX` → `ALPHA_VALIDITY_MIN/MAX`, `_clamp_alpha` → `alpha_within_validity`; added `PLANAR_DRIFT_TOL`, `LIFT_DIRECTION_EPS`, `GRID_THETA_STEP`, `GRID_ALPHA_STEP`; `ALPHA_BOUNDS` extended to `(-15, 25)`.
- `src/pyfly/physics/conventions.py`: New module — canonical axis indices `FWD, UP, LAT` and quaternion ordering.
- `src/pyfly/optimization/range_optimizer.py`: Uses `simulate_release` with tip-distance objective; defaults from `params.py`.
- `scripts/wind_sweep.py`, `scripts/optimize_vs_v0.py`: Rewritten to import bounds from `params`; broken height-override removed.

**Phase 2 — Parameter consistency:** Single `A_ref` documented in `params.py`; table generated from `params.py`; bounds unified across all scripts.

**Phase 3 — Optimisation and sweeps:** `results/optimal_vs_v0.csv` regenerated (11 speeds, 24–34 m/s, 5° grid); mirror symmetry verified (Δ < 1e-9 m); height sweep passes height explicitly.

**Phase 4 — Flight profiles at v₀ = 30 m/s:** Three cases (athlete θ=36° α=5°, literature θ=36° α=8°, model optimum θ=45° α≈0°) regenerated; `results/phase4_diagnostic.csv` and `results/phase4_profile_*.csv` produced.

**Phase 5 — Manuscript v5/v6:**
- `Doc/Paper1/Javelin_FlightModel_v5.tex`: Corrected manuscript (equation 10 lift direction, Table 2 from `params.py`, validity domain, limitations); compiles cleanly.
- `Doc/Paper1/Javelin_FlightModel_v6.tex` + `.pdf`: New v6 manuscript with numeric traceability map mapping every numeric literal in abstract/Sections 4–6 to CSV sources (P4/OPT/WIND/PROP/MW/MWF/ATH/K).
- All 7 LaTeX tables regenerated from CSVs (`scripts/_gen_latex_tables.py`); provenance header → commit `6289498`.

**Phase 6 — Analysis package:** New `src/pyfly/analysis/` package (`athlete_validation.py`, `mens_womens.py`, `property_sensitivity.py`, `wind_symmetry.py`); generation scripts (`_gen_article_figures.py`, `_gen_latex_tables.py`, `_gen_optimal_vs_v0.py`, `_phase4_profile.py`, etc.); `results/optimal_per_wind.csv` and `results/wind_sweep.csv` added.

**Phase 7 — Tests:** `tests/unit/test_phase1_physics.py` (27 annex tests A1–A4, K1–K3, V1–V2, P1×5, S1×5, S2×2, H1, L1–L2, C1, R1–R2); existing tests updated for scalar-last quaternions and new APIs; 304 tests pass.

**Phase 8 — Documentation and reporting:** `Doc/archive/audit/Fix_7.11.2026_report.md` (complete correction report, finding table A–K, evidence log, retracted claims); `Doc/Response_to_Collaborator.md` (point-by-point response); `ToDo/Fix_7.11.2026.md` (working rules); `ToDo/Fix_4.11.2026.md`, `ToDo/Comunicado.md`; `CHANGELOG.md` updated; `Doc/ResearchMemory.md` updated (this section).

### Key numerical results (corrected model, v₀ = 30 m/s)
| Case | θ | α | Tip dist. (m) | α_max (°) | Valid |
|---|---|---|---|---|---|
| Athlete-like | 36° | +5° | 87.97 | 7.3 | ✅ |
| Literature | 36° | +8° | 87.21 | 9.3 | ✅ |
| Model optimum | 45° | ≈0° | 91.20 | 5.2 | ✅ |

### Retracted claims (v3/v4)
1. R_max ≈ 70.3 m at α₀* = −7.1° — retracted (fixed-CP artefact, negative α non-physical)
2. R = 46.7 m for v₀=30 m/s, θ₀=36°, α₀=8° — retracted (was a v₀=22 m/s result)
3. Aerodynamic penalty −27% / 10–15 m improvement — retracted (overestimated due to lateral lift)
4. Release height monotonicity claim — now verified with corrected code
5. v₀ sweep table (4 entries) — retracted, replaced by 11-speed CSV
6. Symmetry/asymmetry claims based on cross-product lift — retracted (symmetry restored)
7. α-clipping coverage — retracted (no clipping in v5)

### Reproducibility
Single-command regeneration: `python scripts/_gen_optimal_vs_v0.py` → `python scripts/_phase4_profile.py` → `pdflatex` cycle on `Javelin_FlightModel_v5.tex`. Manuscript figures/tables generated from CSVs; no hand-written numbers in text.

## Code Review Fixes (December 2026)

Every fix is a separate commit; `CHANGELOG.md` has the overview. The geometry of the
javelin was left unchanged, and so was the manuscript.

### Changes that move results
- **Optimizer:** the search now finds the true optimum instead of stopping at its starting
  point. At 30 m/s in still air it is θ* = 43.2°, α* = 0.4°, 91.31 m (before: 45.0°, 0°, 91.2 m).
- **Lift near α = 0:** C_L is blended to zero below 2°, because the fit gives a lift force at
  zero angle of attack, which would jump when α changes sign. Ranges change by at most 7 cm.
- **Athletes:** the measured pitch rate and sideways angle of the javelin now enter the
  simulation. Mean 6-DOF range 44.18 m, 0.43 m below the parabola; all 28 flights valid.
  JN_03 (3.1 m) and MV_01 (2.2 m) differ from the parabola by more than 2 m.
- **Invalid flights** (tail-first landing, α > 90°) no longer count as optima.

### Still-air optimum by release speed (`results/optimal_vs_v0.csv`)
| v₀ [m/s] | θ* [°] | α* [°] | Tip distance [m] |
|---|---|---|---|
| 24 | 41.9 | −1.9 | 59.37 |
| 27 | 42.6 | −0.3 | 74.30 |
| 30 | 43.2 | 0.4 | 91.31 |
| 34 | 43.5 | 0.0 | 116.53 |

Release height 1.8–2.2 m at 30 m/s: about 9.4 cm of range per 10 cm of height.

### 5 m/s wind, 30 m/s release (`results/wind_sweep.csv`)
| φ | Wind | θ* [°] | α* [°] | ΔR [m] | Drift [m] |
|---|---|---|---|---|---|
| 0° | headwind | 43.2 | -5.9 | +0.01 | 0.00 |
| 90° | from the left | 43.0 | 0.4 | -1.85 | 1.55 |
| 180° | tailwind | 43.1 | 7.6 | -0.27 | 0.00 |
| 270° | from the right | 43.0 | 0.4 | -1.85 | -1.55 |

Mirrored directions agree within 1e-13 m in range.

### Assumptions to confirm (December 2026)
- The reference area of 0.04725 m² has no documented source (see the PyFly section below).
- The drag fit becomes negative above α ≈ 121°; such flights are marked invalid.

---

## PyFly: general package for throwing implements (December 2026)

The numbers in the "Code Review Fixes" section above were made before the
geometry correction below; the current ones are in `results/javelin/`.

### Why the athlete study was removed
The 28 recordings (`DataCSV/`, 28 throws by about 10 people) gave release
states from marker data that vibration and filtering distorted (release
speed, angle and especially pitch rate), the capture frame and the meaning of
two columns (`NOFI`, `AWX`) were never documented, and no landing distances
were measured, so the "validation" compared the model with a point-mass
reference only.  The study, the data processor, the three-regime
acceleration model and `DataCSV/` were deleted (the files remain in the git
history).  Validation now uses published throws and wind tunnel data, and
tests with exactly known motions (vacuum parabola, lift circle, gyroscopic
precession) replace the checks the athlete data used to provide.

### Design decisions
| Decision | Reason |
|---|---|
| Package renamed `javelin` → `pyfly` (the name `pyfly` is taken on PyPI by an unrelated project; choose another name before publishing) | The package now covers several implements |
| General core (`core/`) with `Implement` and `AeroModel`; implements in `implements/` | A new implement needs only mass, two inertias, aerodynamics and a landing rule |
| Aerodynamic data as tables (`Table`, linear interpolation) with a validity range | Digitised literature curves; flights outside the data are marked invalid, not extrapolated silently |
| Angle of attack from the symmetry axis (javelin) or from the disc plane (`angle="plane"`) | One sign convention for the moment: positive raises the leading end |
| Fast scalar derivative in `core/flight.py`, tested against the vector form to 1e-10 | About 10× faster; whole regeneration in about 2 minutes instead of 3 hours |
| General optimizer: Sobol starts + Nelder-Mead, all distinct optima kept | The discus has several optima at low spin; the javelin grid search remains for the published studies |
| Time step limited to 0.25 rad of spin per step | Needed for the discus (42–60 rad/s) |
| Javelin shell integrated exactly (Gauss-Legendre); grip as a cord layer around the COM; wall thickness tuned to the rule minimum mass | The slice sum was 0.5 % heavy and the grip sat near the tail |
| Men's shell 810 g with I_perp 0.460 kg·m² (owner's targets, 27 December 2026) | Same TR38 profile as below. Three walls (steel head 2.107 mm, middle shaft 0.28–1.84 m 1.870 mm, tail 1.84–2.62 m 3.286 mm) meet mass, COM 1060 mm and I_perp; head 222 g, middle 375 g, tail 178 g, grip 35 g. The rule minimum is 800 g; the property study sweeps 800/810/815 g |
| Men's shell built to World Athletics TR38 (2026) at the limits (owner's request, 27 December 2026; replaces the 36 mm grip shell below) | Rules from `literatur/WorldAthletics_2026_Competition_and_Technical_Rules.pdf`, TR38. COM at the rear limit 1060 mm, D0 = 30 mm (maximum) in front of the grip, 280 mm steel head, 160 mm grip of 36 mm (≤ D0 + 8 mm), length 2620 mm, slightly convex piecewise-linear profile with the D2/D5/D7/D8/D9 limits at the knots. Steel head wall 1.569 mm and one shaft wall 2.333 mm give 800 g and the COM; that split is an assumption (head 171 g). I_perp 0.3866 kg·m², planform area 0.0626 m². `segments.tr38_violations` checks every rule; the women's shell breaks two (head 220 mm < 250 mm, D5 22 mm > 19.8 mm). The shell stays the reference javelin of the aerodynamic data, so the measured moments are taken about a COM at 1.06 m |
| Men's grip 36 mm outside diameter (owner's request, 26 December 2026) | Chowdhury et al. (2013), Table 1: all three javelins have a 36 mm grip. Modelled as a 5.5 mm cord layer (700 kg/m³, 59 g) on the unchanged 25 mm shaft; shaft wall 1.717 mm to keep 800 g; grip centred on the COM (0.833–0.993 m). COM 0.9445 → 0.9134 m, I_perp 0.4905 → 0.4580 kg·m²; planform area unchanged (the grip is not counted). The real shaft is 28.5–30 mm at the grip, so the cord layer and its mass are probably too large |
| Reference area of other javelins scaled by planform area | The women's javelin had the men's area |
| Pitch damping (crossflow along the shaft) optional, off by default | No measured coefficient exists; at 30 m/s it lengthens the throw by 0.35 m (polynomials) and 3.4 m (hubbard1987) |
| Release speed falling with angle optional (`speed_per_degree`, Red & Zogaib 0.127 m/s per degree) | Changes the optimum from 43° to 36°; off by default so that the published studies stay comparable |
| Results per implement (`results/javelin/`, `results/discus/`) | |
| Yaw angle at release `sideslip_deg`: rotation about the vertical, positive with the nose to the right (+Z) | Bartlett et al. (1996) define the sign by a figure; without a Magnus force only the size of the angle matters, apart from the spin coupling |
| Best & Bartlett data points at 30.3–30.6° stored at 30.0° | They are the 30° measurements of Fig. 9 of the same paper; the scan's angle axis is off by up to 0.6° |
| Standard javelin model `best1995_a86`, women `best1995_a91` (owner, 30 December 2026; replaces `bestbartlett1988`) | Only legal javelin with measured lift, drag *and* moment; the authors call their 1988 data (basis of `bestbartlett1988`) less reliable. Valid 0–33°. Consequences: optimum 91.14 m at 40.2°/−8.6° (30 m/s, fixed speed); crosswind drift 5.1 m at 5 m/s (`bestbartlett1988` 1.2 m) because the moment is weak and nose-up below 6° |
| Regression test with measured throws (31 December 2026) | Release values as measured, pitch rate 0 (not printed), still air (wind not measured); predicted official distance = simulated range − d(0) (d(0) printed only for Best et al. 1995; mean 2.2 m assumed otherwise). Best et al. 1995 M1 throws: `best1995_a86` +0.18 / −2.02 / −0.80 m, within their own ±2.5 m, comparable to their simulation (+0.31 / +2.47 / −1.33 m); `hubbard1987` +6.8 to +10.4 m, matching their remark that Terauds-based simulations are 10–15 % long. Mero 1994 throws are 6–9 m longer than `best1995_a86` predicts (javelin type unknown; `best1995_n86` closer). Women `best1995_a91` within +4.2 m. Supports `best1995_a86` as the standard |
| Meta-model `meta` (owner, 30 December 2026) | Mean of the plausible measured sets (`models.META_SOURCES`; Chowdhury forces only to 20°, their 25° and 30° values are identical and the drag stops rising), Student-t 95 % interval of the mean per angle. Uncertainty carried to the optimum by ±1 SE per coefficient × t (linearised; the full 95 % shift makes the moment nose-up and the flight leaves the data). Still air 91.45 m [84.4; 98.5]. The mean has a step at 20° where Chowdhury drops out |
| Models `best1995_a86`, `_n86`, `_a91`, `_a90` from Best et al. (1995, Table 2) (owner, 29 December 2026; old-rules A85 left out) | K = F/V² fits sampled every 0.5°; C = 2K/ρ with ρ = 1.225 assumed (data reduced to standard conditions, density not printed); K_M > 0 nose-down, checked against Fig. 7 (A86 −0.136 m at 30°). COM of the measured javelins not printed: taken to be the PyFly shell of the same sex, as for the other dimensional data. With the speed falling with angle PyFly reproduces the paper's ranges within about 1 m (A86 89.8 m, N86 93.4 m at 30 m/s) |
| Polynomial model renamed `best1995` → `gonzalez2019`, `best1995_women` → `gonzalez2019_women` (owner, 29 December 2026) | The cubic fits are González-Martínez et al. (2019, CFD, eqs. 6–9); Best et al. (1995) contains other fits (Table 2). No alias for the old name; the manuscript v6 still says `best1995` until it is rewritten |
| Standard javelin model `bestbartlett1988` (decided by the owner, 26 December 2026; replaces `hubbard1987`) | Measured wind-tunnel moment (centre of pressure about 25 cm behind the COM). Optimum, wind effects and sign of the headwind agree with Best & Bartlett (1987a); the drag shape is an assumption. Consequences: data end at 30°, so strong pitch rates make flights invalid; a COM at the rear rule limit (1.06 m) flies normally (+2.2 m) |
| Previous standard javelin model `hubbard1987` (December 2026) | The polynomials with a fixed centre of pressure push the nose down about ten times more strongly than the measured moment.  The measured data are carried to other javelins by planform area, length and centre-of-mass shift (assumption: geometric similarity with the reference javelin).  The polynomials stay available as `best1995` (renamed `gonzalez2019` on 29 December 2026).  Consequences: throws below about 18 m/s land tail-first; a headwind lengthens the throw at a fixed release |

### Literature findings (javelin)
- The C_D/C_L polynomials (model `gonzalez2019`, formerly "Best et al. 1995") are the cubic fits of González-Martínez et al. (2019, eqs. 6–9) to their own CFD results (Fig. 11, 0–75°, R² 0.991/0.996).  Best, Bartlett & Sawyer (1995), checked on 28 December 2026, give quadratic fits of K = F/V² per javelin instead (Table 2), so the attribution was wrong.  The paper's drag constant is **0.077**; the code has **0.0077** (still open).  The paper defines its coefficients with the planform area Ss (not printed; about 0.062 m² men, 0.052 m² women inferred).
- With the fixed centre of pressure the default model pushes the nose down far more strongly than measured moments.  Hubbard & Alaways' "new rules" moment curve is itself an estimate (Terauds 1985, ±30 %, ends at 44.8°); their lift and drag are old-rules javelins (Terauds 1972).
- `results/javelin/model_comparison.csv` (30 m/s): polynomials 91.26 m at 43.1°; with falling speed 87.87 m at 36.1°; hubbard1987 100.27 m at 36.9°/−4.8°; blocken2024 96.07 m.  Hubbard & Alaways' published throws are reproduced within 1 % by `hubbard1987`.
- Bartlett & Best (1988) and Bartlett (1987) state that Terauds' (1985) new-rules data were not wind-tunnel measurements; they were derived from throwing-machine observations. Best & Bartlett's wind-tunnel moment (Apollo javelin) puts the centre of pressure a constant 25.5 cm behind the COM. At 30° its moment is about 1.9× the `hubbard1987` value, and at 20° far more. With those data the new-rules javelin flies 2–3% *below* its range without air, and a tailwind helps. Details and work items: TODO.md, "Literature added 2026-12-23".
- Model `bestbartlett1988` (December 2026): Best & Bartlett's wind-tunnel lift and moment, digitised from Bartlett & Best (1988), Figs. 6 and 8. The drag is K_D at 30° (Fig. 9) with the shape of the Blocken et al. (2024) drag; this shape is an assumption, since no drag curve is printed. The coefficients are C = 2K/ρ with ρ = 1.2 assumed. Results at 30 m/s:
  - Fixed speed: 91.23 m at 42.4°/−5.3°. With the speed falling with angle: 88.43 m at 35.8°/−6.9° (Best & Bartlett 1987a: 90.85 m at 36.5°/−2.8°).
  - α_max 15.6°.
  - 5 m/s wind (full sweep, `wind_sweep_bestbartlett1988.csv`): headwind −1.14 m, tailwind +0.66 m, crosswind −0.71 m with 1.28 m drift, mean −0.51 m. The best release angle stays at 42.2–42.7°, and only α* changes with the wind (−9.6° to +3.7°). The signs agree with the literature; `hubbard1987` has the opposite sign.
  - Pitch rate: ±0.5 rad/s costs 0.4–5.4 m (`hubbard1987`: about 16 m). Larger pitch rates exceed 30°, the end of the data.
- Best yaw angle per wind direction (`results/javelin/wind_sideslip.csv`, 5 m/s): the javelin should point along the airflow at release, not along its flight path. In a crosswind that is ±12–13° against the ground, and it adds up to 1.5 m (`hubbard1987`) or 0.7 m (`bestbartlett1988`). Without a Magnus force this is a pure drag effect.
- Yaw angle at release (`results/javelin/sideslip.csv`): the loss grows with the square of the angle. At 4°: 0.22 m (`hubbard1987`) and 0.11 m (`bestbartlett1988`); at 10°: 1.37 m and 0.53 m. Optimising θ and α again recovers almost nothing, and 50 rad/s of spin changes the distance by at most 0.01 m. No Magnus force is modelled.
- Models `chowdhury2013_hart`, `_master`, `_airglider` (Chowdhury et al. 2013, Figs. 5 and 7, read from the vector figures). Assumptions:
  - The forces are averages over 25–33 m/s and are taken at 29 m/s, with ρ = 1.2.
  - The moment (printed positive, reference point not stated, not zero at 0°) is taken as nose-down about the COM, as in every other source.
  - Lift and moment at 0° are set to 0. With the measured offset the moment changes sign abruptly at 0° and holds the javelin there.
  - Valid 0–30°.
  - In the figures the 25° and 30° values of drag and lift are identical.
  - The drag is very low (L/D 4–6 at 25–30°; Best & Bartlett 1.8).
- Real 800 g javelins (Chowdhury et al. 2013) have their COM at 1.053–1.060 m from the tip, near the rear rule limit; the shell model has 1.060 m since 27 December 2026 (TR38 shell; before 0.9445 m, then 0.9134 m with the 36 mm grip).
- Release scatter of elite throwers (Bartlett et al. 1996): θ 37.1 ± 2.6°, α 0.3 ± 4.3°, yaw −3.3 ± 3.1°, v 27.0 ± 0.9 m/s.
- Rules: men ≥ 0.800 kg, COM 0.90–1.06 m; women ≥ 0.600 kg, COM 0.80–0.92 m (confirmed by World Athletics material; the 2025 rule change for the women's javelin is not yet checked).

### Discus: where the papers disagree
- Moment curves: Hubbard & Cheng (2007) and Seo et al. (2015) disagree clearly in C_M, and the moment decides how the disc rolls in flight.  Both are offered (`hubbard2007`, default, and `seo2015`).
- Stall: about 26° (Hubbard & Cheng) against 28–32° (Seo); one source says 40°.  Kept as measured, not smoothed.
- Seo et al. measured different curves at different speeds; the 20 m/s columns are used.
- The data are dimensional in some papers: they are converted with q_ref = ½·1.2·30.48² (density 1.2 assumed, not printed).
- Reproduced: Hubbard & Cheng's reference throw 69.34 m (paper 69.39), vacuum optimum 65.48 m (65.49), women's optimum 72.34 m (72.13); Seo 2015 at 26 m/s 76.97 m (76.6).
- More spin is not always better: the best distance at 25 m/s is greatest at 25 rad/s (men, Seo women) or 42 rad/s (women, Hubbard & Cheng) and falls slowly above; Hubbard & Cheng report 25 and 46 rad/s (`results/discus/spin.csv`).
- Robustness: errors of 1°/1°/2° in flight angle, pitch and roll cost on average 0.05–0.15 m (`results/discus/robustness.csv`).

### Current key numbers (javelin, standard model `bestbartlett1988`, 30 m/s, still air, TR38 shell 810 g, I_perp 0.460)
- Optimum θ* = 42.48°, α* = −5.77°, 91.04 m, α_max 15.4°. With the speed falling with angle: 88.19 m at 35.9°.
- The optimum angle runs from 42.0° at 24 m/s to 43.1° at 34 m/s.
- Release height: 9.0 cm of range per 10 cm.
- 5 m/s wind: headwind −0.99 m, tailwind +0.67 m, crosswind −0.66 m with 1.24 m drift; mean −0.44 m, worst −1.09 m at 320°.
- Women's javelin (scaled): 90.72 m.
- Mass 800/810/815 g: 90.99/91.04/91.07 m. COM 0.90/0.98/1.06 m: 90.43/90.49/91.04 m. I_perp −10 %/+10 %: 90.80/91.27 m. All valid.
- Release errors of 1°/2° cost 0.07/0.27 m on average. Yaw angle 4°/10°: 0.11/0.51 m.
- Spin and pitch study: 99 of 198 flights valid.
- Chowdhury javelins with their own data and COM: Hart 91.99 m, Master 91.59 m, Airglider 89.18 m; the standard model on the same javelins gives 91.0 m.

## Measured throws: World Championships 1995–2009 (1 January 2027)

Four reports in `literatur/javelin/Evaluation_Results/` (added by the owner), extracted into
`data/measured_throws.csv` (prefixes `WC95-`, `WC99-`, `WC07-`, `WC09-`). Digits were checked on rendered page
images. Used as inputs: speed, release angle, angle of attack, yaw where printed, height where printed. Pitch rate
0 and still air are assumed. A missing height or d(0) is filled with the mean of the printed values of the same
sex: d(0) 2.20 m for men and 2.60 m for women, height 1.92 m for men and 1.67 m for women.

### 1995 Gothenburg — Morriss, Bartlett & Fowler (1997), NSA 12(2–3) 31–41, men's final (12 throws)
- Tables 1 and 2 (pp. 31–32): distance of the analysed throw, speed, release angle, height, attack, yaw.
- The analysed throw is not always the athlete's best: Zelezny 89.06 (best 89.58), Rybin 79.54 (81.00), Linden
  79.72 (80.76).
- Definitions (Fig. 1): speed and angle are those of the **grip path**, not of the COM. Attack = attitude −
  release angle, positive with the nose above the grip path. Yaw is drawn with a negative case, but all printed
  values are ≥ 0, so it is taken as a magnitude. The reference point of the height is not stated (probably the
  grip).
- Errors in the report:
  - Table 2 row 9 is printed "Zelezny" but is Parviainen (79.58 m, as in Table 1 and the text).
  - "Raty" / "Räty".
  - The text gives the Zelezny–Backley difference as "1.76 m"; the distances give 2.76 m. The text puts it down
    to Zelezny's 6° higher release angle.
- Angles are in whole degrees and speeds to 0.1 m/s; ±0.5° of rounding matters for a simulation.
- Method: two Photosonics 1PL cine cameras at 98/196 Hz with every other frame digitised, 3D DLT, calibration
  volume 6 × 4 × 3.2 m. All throwers right-handed. No wind, d(0), pitch rate or javelin make.
- The text names yaw of 11–14° (Rybin, Linden, Parviainen) and attack of −8/−9° (Räty, Hakkarainen) as reasons
  for shorter throws.

### 1999 Seville — Campos, Brizuela & Ramón (2004), NSA 19(2) 47–57, men's final (7 throws)
- Table 5 (p. 52): distance, speed, height, attitude, release angle, attack. The table under Fig. 4 (p. 51) gives
  the horizontal and vertical speed. Fagernes was not analysed; Hecht's row is his second-best throw (85.24 m).
- The text defines "attitude" as the angle of the velocity vector, which is wrong. atan(Vz/Vy) reproduces the
  "release angle" column to ±0.05°, so the release angle is θ and the attitude is the javelin axis.
  Attack = attitude − release angle (exact), positive with the nose above.
- hypot(Vy, Vz) is below the Table 5 speed for Zelezny (28.90 against 29.2), Hecht (28.16 / 28.5), González
  (29.24 / 29.4) and Backley (28.37 / 28.5). This may be an unreported lateral component.
- Other inconsistencies:
  - Gatsioudis' speed is 29.6 in Table 5 and 29.7 in Table 4.
  - Parvianen's speed appears as 29.7, 29.71 and 29.62.
  - The text names "Menéndez" for González's values.
  - The prose Vy/Vz values contradict each other.
- The reference point of the height is not stated (1.80–2.14 m). Method: two SVHS cameras at 50 fps, 3D DLT,
  Kinescan. No yaw, pitch rate, d(0), wind or accuracy.
- The text recommends a release angle of 32–37° and an attack angle not above +8°.

### 2007 Osaka — Tauchi, Murakami, Endo, Takesako & Gomi (2007), JAAF biomechanics report, men's final (12 throws)
- This is the last report in the collection PDF (PDF pp. 70–79). Table 1 (PDF p. 72) gives the best throw of each
  finalist: lateral, horizontal, vertical and resultant speed, height, release angle, attitude and attack. There
  is no women's report.
- Definitions only from Fig. 1. Attack = attitude − release angle, with all values positive (1.2–9.7°). The
  reference point of speed and height is not stated (only tip and grip were digitised, so probably the grip). The
  sign of the lateral speed is not defined (Pitkämäki −4.5 m/s).
- **The printed release angle is 0.4–3.1° (mean 1.5°) larger than atan(vertical/horizontal) of the same table.**
  The resultant speed matches the components.
- atan values: Pitkämäki 39.5, Thorkildsen 35.3, Greer 34.7, Vasilevskis 31.8, Ivanov 31.2, Oosthuizen 34.1,
  Janik 31.2, Järvenpää 30.3, Martínez 31.5, Arvidsson 30.4, Rags 36.6, Wirkkala 31.9.
- The printed angles are used. Which value is right is open (TODO).
- Method: two cameras at 60 fps, 3D DLT (6 × 4 × 2.5 m), Frame-DIAS II, 10 Hz low-pass filter, so the release
  instant is known only to ±8 ms. Wirkkala's attack of 9.7° may partly come from this.
- Table 2: correlation with distance is r = 0.94 for the resultant speed and 0.67 for the vertical speed; the
  angles are not significant.

### 2009 Berlin — Lehmann (2010), NSA 25(3/4) 61–77, IAT Leipzig, men's and women's finals
- There is no table per throw. Tables 3 (men, p. 66) and 8 (women, p. 73) give the mean of each athlete and, for
  some athletes, the best throw.
- Used: the best throws of 8 men and 10 women, plus Abakumova's qualification throw (68.92 m) and Viljoen's
  (56.83 m, qualification only).
- Left out:
  - the athlete means (their distance is the mean of the valid throws, but n counts all attempts);
  - Thorkildsen's 77.80 m (angles only, Fig. 3);
  - Spotakova's 2008 world record (72.28 m; 34.5°/34.6°, Fig. 5; no speed).
- The round is not printed; the agent matched it against the official results.
- Printed values: speed, release angle, attitude and yaw (a magnitude, no definition; the guideline is below 10°).
  Angle of attack and release height are **not** printed; α = attitude − release angle is used. The attitude is
  "aatt javelin (xz)", projected into their vertical runway plane.
- d(0): men only as group means (Table 4: places 1–3 2.97 m, 4–11 2.68 m, 1–11 2.75 m). Women: Spotakova 3.00 m,
  Abakumova 2.90 m, Nerius 1.90 m (p. 74); it is not stated how d(0) is measured.
- Method: two synchronised cameras at 50 Hz in the stands, 70–100 m away, 3D photogrammetry. Angle error about
  0.4° at 40°; lighting problems in the women's event.
- Inconsistencies:
  - The men's mean yaw is 9.5° in Table 2 and 9.9° in the text.
  - Abakumova's qualification yaw is 7.4° in Table 8 and 6.3° in the text.
  - Abakumova's mean is given as a "four throw average" with n = 6.
- Regression for the men (n = 38, r² = 0.61): distance = 3.817·V0 + 0.454·θ − 45.135. Lehmann gives optimum
  release angles for the best throws of 36–39°.

### Result (standard models, pitch rate 0, still air; `results/javelin/measured_throws_summary.csv`)
- Mean error ± SD with `best1995_a86` (men):

  | Championship | Mean error ± SD |
  |---|---|
  | 1995 | −0.61 ± 2.11 m |
  | 1999 | −6.55 ± 2.09 m |
  | 2007 | −4.10 ± 1.19 m |
  | 2009 | −2.22 ± 1.72 m |

- Women with `best1995_a91` (2009): −0.47 ± 2.16 m.
- `best1995_n86` is closer after 1995 (−3.90, −1.79, +0.29 m). `hubbard1987` is too long for every championship
  (+2.0 to +6.6 m).
- For the men the error falls with positive angles of attack and small release angles. A least-squares fit over
  the 39 men's championship throws gives −0.21 m per degree of α and +0.24 m per degree of (θ − 35°) (over all 45
  men's throws: −0.11 and +0.37).
- Possible causes, not yet separated:
  - wind;
  - d(0) (Lehmann's 2.75 m for the men instead of the assumed 2.20 m would make the error 0.5 m larger);
  - grip speed instead of COM speed;
  - the pitch rate;
  - the release angle in the 2007 data;
  - modern javelins flying differently from the 1990s Apollo Gold.
