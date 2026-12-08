# Research Memory — Javelin Dynamics Suite

## Purpose
This document is the living memory of the project. It records design decisions, findings, corrections, and the current state of development. It must be updated at the end of every significant work session.

---

## Current Project Status
- **Phase:** COMPLETE — All 3 work streams implemented, validated, documented, and tested; v5/v6 manuscript finalised; results regenerated from corrected model; numeric traceability map added.
- **Last updated:** 2026-11-08 (correction cycle closed, results regenerated, v6 manuscript compiled)
- **Test status:** 304 unit tests — all passing (pytest).
- **Delivery branch:** `modelFly` (upstream: `origin/modelFly`, synced).
- **Correction branch:** `fix/7.11.2026` (merged into `modelFly`).

---

## Legacy Code Findings (OldStructure/)

### 1. Transverse Moment of Inertia (I_perp)
- **File:** `OldStructure/ProcessCSV/processCVSJ.py`
- **Current value:** `Ik = 0.428 kg·m²` (line 249). Comment cites Best et al. (1995).
- **Finding:** This value is **physically reasonable** for a regulation javelin. For a uniform slender rod of 0.8 kg × 2.6 m, I_perp ≈ m·L²/12 ≈ 0.45 kg·m². The hollow shell model computes I_perp = 0.483 kg·m² for the default men's configuration. The legacy value (0.428) is ~88.5% of the computed value, well within the expected range.
- **Correction:** The `ResearchMemory.md` initial version incorrectly claimed 0.428 was "physically inconsistent" with an expected range of 0.06–0.08. This has been corrected. The hollow shell model (`src/javelin/geometry/hollow_shell.py`) replaces the hardcoded value with a first-principles computation validated against World Athletics standards.
- **Impact:** The legacy I_perp = 0.428 was a reasonable approximation. The new model provides geometry-based validation and support for both men's and women's javelin configurations.
- **Updated 2026-09-27:** The hollow-shell value (0.483 kg·m²) is now the default in the Wind-Javeline simulation study. The 11 % difference is a documented geometric-model uncertainty, NOT a physical inconsistency. Earlier language calling it "erroneous" is superseded.

### 2. Y↔Z Coordinate Swap
- **File:** `OldStructure/ProcessCSV/processCVSJ.py` (lines 232–234, 238–239)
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
- **Planned solution:** In the new architecture (`src/javelin/physics/javelin_class.py`), explicitly define the canonical coordinate system (X=throw, Y=vertical up, Z=lateral right, right-hand rule). The migrated data processor (`src/javelin/data/processor.py`) will apply the swap transparently. `DataCSV/` files will remain untouched for historical compatibility, with clear documentation that they contain the swapped convention.

### 3. Non-Modularized Code
- **Files:** `OldStructure/FlyModels/javelineRigid.py`, `OldStructure/ProcessCSV/processCVSJ.py`
- **Issue:** Classes and functions exist as flat scripts with `if __name__ == "__main__"` entry points, not as importable Python packages. There is no clear separation between model, view, and control logic.
- **Impact:** Impossible to import from `src/` without refactoring. Code duplication is likely (e.g., the RK4 integrator is implemented inline in `processCVSJ.py` but should be shared).
- **Planned solution:** Migrate functionality to the package structure in `src/javelin/` according to the mapping defined below.

---

## Detailed File Analysis

### OldStructure/FlyModels/javelineRigid.py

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
- The `_orthonormal_basis_from_z` function is a useful utility → extract to `src/javelin/physics/transforms.py`.
- No external dependencies beyond `numpy`.

### OldStructure/ProcessCSV/processCVSJ.py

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

### OldStructure/DsetToCSV/pyDsetToCSV.py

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
- Created `src/javelin/physics/transforms.py` with extracted `orthonormal_basis_from_z`, plus `rotation_matrix_from_euler`, `quaternion_to_rotation_matrix`, `rotation_matrix_to_quaternion`.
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
- **Source:** `Doc/Research2.md` — systematic bibliographic search (20 articles, 2021–2026).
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
  - Mean attack angle: 36.8 ± 4.2° (range: 28.8–46.8°) — **very high**
  - Projectile range: 44.6 ± 5.1 m
  - 6-DOF aerodynamic range: 32.4 ± 2.9 m
  - Aerodynamic penalty: −27.4% average (range reduction from drag)
- **Critical finding:** The mean attack angle of 36.8° is far above the optimal range (5–15°). This suggests all athletes release with the javelin pitched up significantly relative to the flight path, incurring substantial drag penalty. The high attack angles cost ~12–15 m of range compared to optimal technique.
- Results saved to `Doc/athlete_results.csv`.

### Phase 1.3 — Migrate Javelin Class (2026-07-08)
- Ported `Javelin` class from `OldStructure/FlyModels/javelineRigid.py` to `src/javelin/physics/javelin_class.py`.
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
| 2026-07-08 | Preserve `DataCSV/` and `OldStructure/` unmodified | Historical reference; new architecture handles the Y↔Z swap transparently |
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
- [x] Phase 1.3: Migrate Javelin class to `src/javelin/physics/javelin_class.py`
- [x] Phase 1.4: Extract aerodynamics module (`src/javelin/physics/aerodynamics.py`)
- [x] Phase 1.5: Implement 6-DOF equations of motion (`src/javelin/dynamics/equations_6dof.py`)
- [x] Phase 1.6: Implement shared ODE integrator (`src/javelin/dynamics/integrator.py`)
- [x] Phase 1.7: Extract acceleration model (`src/javelin/dynamics/acceleration.py`)
- [x] Phase 1.8: Migrate CSV processing pipeline (`src/javelin/data/processor.py`)
- [x] Phase 1.9: Flexibility corrections (stub — `src/javelin/physics/flexibility.py`)
- [x] Phase 1.10: Visualization tools (`src/javelin/visualization/`)
- [x] Phase 1.11: Range optimizer (`src/javelin/optimization/range_optimizer.py`)
- [x] Work Stream 2: Validation with 28 athlete files — **DONE**
- [x] Work Stream 3: Publication — LaTeX paper updated and compiled to PDF
- [x] Unit tests (73 tests) and integration tests (6 tests) — **ALL PASSING**
- [x] Phase 0: Audit findings A–K reproduced (`audit/phase0_report.md`)
- [x] Phase 1: Core physics fixes (lift direction, quaternion convention, ground detection, validity flag)
- [x] Phase 2: Parameter consistency (single `A_ref`, unified bounds, `params.py` as source of truth)
- [x] Phase 3: Optimisation and sweeps (11-speed `optimal_vs_v0.csv`, mirror symmetry, height sweep)
- [x] Phase 4: Flight profiles at v₀ = 30 m/s (3 cases, diagnostic CSV, profile time series)
- [x] Phase 5: Manuscript v5/v6 (corrected v5, new v6 with numeric traceability map)
- [x] Phase 6: Analysis package (`src/javelin/analysis/`) + generation scripts
- [x] Phase 7: Tests (test_phase1_physics.py 27 annex tests; 304 total — all passing)
- [x] Phase 8: Documentation and reporting (audit report, collaborator response, CHANGELOG, ResearchMemory)
- [ ] Future: α-dependent CP position (COP(α) curves from González-Martínez 2019 / Seo 2023)
- [ ] Future: separate pitch/sideslip coefficient sets
- [ ] Future: women's javelin coefficients (Best & Bartlett 1987)

---

## Legacy → New Structure Mapping

| Legacy Component | Current Location | New Location | Status |
|---|---|---|---|
| `Javelin` class (rigid shell, aerodynamics) | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/javelin_class.py` | To refactor |
| `_orthonormal_basis_from_z` utility | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/transforms.py` | To extract |
| Hardcoded inertial properties (I_perp) | `OldStructure/ProcessCSV/processCVSJ.py` (line 249) | `src/javelin/geometry/hollow_shell.py` | To replace with hollow shell model |
| Body↔world transformations | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/javelin_class.py` | To refactor |
| Aerodynamic force/moment calculations | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/aerodynamics.py` | To extract |
| Coefficient functions (dragCm, sustCm, etc.) | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/physics/aerodynamics.py` | To extract |
| CSV processing to launch parameters | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/data/processor.py` | To refactor |
| TXT → CSV conversion | `OldStructure/DsetToCSV/pyDsetToCSV.py` | `scripts/pyDatasetToCSV.py` | Migrate with adjustments |
| Acceleration model (3-regime) | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/dynamics/acceleration.py` | To extract |
| RK4 integrator | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/dynamics/integrator.py` | To extract and generalize |
| `Model` class (flight integrator) | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/dynamics/equations_6dof.py` | To extract |
| `calcular_alcance_maximo` (simple range) | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/optimization/range_optimizer.py` | To refactor |
| 6-DOF equations of motion | Not yet implemented | `src/javelin/dynamics/equations_6dof.py` | New |
| ODE integrator (generalized) | Not yet implemented | `src/javelin/dynamics/integrator.py` | New |
| Range optimization | Not yet implemented | `src/javelin/optimization/range_optimizer.py` | New |
| Flexibility corrections | Not yet implemented | `src/javelin/physics/flexibility.py` | New |
| Visualization | Not yet implemented | `src/javelin/visualization/` | New |
| Analysis notebook | `OldStructure/Analitic1.ipynb` | `notebooks/` | To migrate |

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
1. **Total AoA only:** The aerodynamic model uses total α (angle between body z and relative wind), not decomposed into pitch AoA and sideslip β. This means crosswind sign reversal (φ=90° vs 270°) does not produce antisymmetric lateral displacement — lift always projects in +body-Y (= +world-Z) direction.
2. **Polynomial coefficients:** C_D(α), C_L(α) are from Best et al. (1995) fits. Seo et al. (2023) reported positive (nose-up) pitching moment at α < 12°, contrary to the current polynomial which gives nose-down for all positive α. A configurable sign-flip stub exists for future sensitivity analysis.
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
- `src/javelin/physics/aerodynamics.py`: Lift direction corrected from `v̂_body × ẑ_b` (lateral) to in-plane `ẑ_⊥ = ẑ_b − (ẑ_b·v̂)v̂`. Single shared `compute_aero_force` / `aero_force_moment` geometry.
- `src/javelin/dynamics/equations_6dof.py`: Quaternion convention unified to scalar-last `[x, y, z, w]`; fast `_quat_to_rotmat` / `_quat_to_body_z` helpers added (6× speedup in hot loop).
- `src/javelin/dynamics/integrator.py`: Geometry-aware tip/tail ground impact detection; per-step ground check in `integrate_rk4`.
- `src/javelin/dynamics/flight.py`: New module with `simulate_release` and `validate_flight`.
- `src/javelin/physics/params.py`: Silent α-clipping removed; `ALPHA_CLIP_MIN/MAX` → `ALPHA_VALIDITY_MIN/MAX`, `_clamp_alpha` → `alpha_within_validity`; added `PLANAR_DRIFT_TOL`, `LIFT_DIRECTION_EPS`, `GRID_THETA_STEP`, `GRID_ALPHA_STEP`; `ALPHA_BOUNDS` extended to `(-15, 25)`.
- `src/javelin/physics/conventions.py`: New module — canonical axis indices `FWD, UP, LAT` and quaternion ordering.
- `src/javelin/optimization/range_optimizer.py`: Uses `simulate_release` with tip-distance objective; defaults from `params.py`.
- `scripts/wind_sweep.py`, `scripts/optimize_vs_v0.py`: Rewritten to import bounds from `params`; broken height-override removed.

**Phase 2 — Parameter consistency:** Single `A_ref` documented in `params.py`; table generated from `params.py`; bounds unified across all scripts.

**Phase 3 — Optimisation and sweeps:** `results/optimal_vs_v0.csv` regenerated (11 speeds, 24–34 m/s, 5° grid); mirror symmetry verified (Δ < 1e-9 m); height sweep passes height explicitly.

**Phase 4 — Flight profiles at v₀ = 30 m/s:** Three cases (athlete θ=36° α=5°, literature θ=36° α=8°, model optimum θ=45° α≈0°) regenerated; `results/phase4_diagnostic.csv` and `results/phase4_profile_*.csv` produced.

**Phase 5 — Manuscript v5/v6:**
- `Doc/Paper1/Javelin_FlightModel_v5.tex`: Corrected manuscript (equation 10 lift direction, Table 2 from `params.py`, validity domain, limitations); compiles cleanly.
- `Doc/Paper1/Javelin_FlightModel_v6.tex` + `.pdf`: New v6 manuscript with numeric traceability map mapping every numeric literal in abstract/Sections 4–6 to CSV sources (P4/OPT/WIND/PROP/MW/MWF/ATH/K).
- All 7 LaTeX tables regenerated from CSVs (`scripts/_gen_latex_tables.py`); provenance header → commit `6289498`.

**Phase 6 — Analysis package:** New `src/javelin/analysis/` package (`athlete_validation.py`, `mens_womens.py`, `property_sensitivity.py`, `wind_symmetry.py`); generation scripts (`_gen_article_figures.py`, `_gen_latex_tables.py`, `_gen_optimal_vs_v0.py`, `_phase4_profile.py`, etc.); `results/optimal_per_wind.csv` and `results/wind_sweep.csv` added.

**Phase 7 — Tests:** `tests/unit/test_phase1_physics.py` (27 annex tests A1–A4, K1–K3, V1–V2, P1×5, S1×5, S2×2, H1, L1–L2, C1, R1–R2); existing tests updated for scalar-last quaternions and new APIs; 304 tests pass.

**Phase 8 — Documentation and reporting:** `audit/Fix_7.11.2026_report.md` (complete correction report, finding table A–K, evidence log, retracted claims); `Doc/Response_to_Collaborator.md` (point-by-point response); `ToDo/Fix_7.11.2026.md` (working rules); `ToDo/Fix_4.11.2026.md`, `ToDo/Comunicado.md`; `CHANGELOG.md` updated; `Doc/ResearchMemory.md` updated (this section).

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

## Checkpoint: sweep salva 0
- Parameters: φ∈[0°, 20°]
- Rows appended: 5, cumulative: 5
- Timestamp: 2026-11-04T08:40:05.120187

## Checkpoint: sweep salva 1
- Parameters: φ∈[25°, 45°]
- Rows appended: 5, cumulative: 10
- Timestamp: 2026-11-04T08:48:08.785156

## Checkpoint: sweep salva 2
- Parameters: φ∈[50°, 70°]
- Rows appended: 5, cumulative: 15
- Timestamp: 2026-11-04T08:54:01.799848

## Checkpoint: sweep salva 3
- Parameters: φ∈[75°, 95°]
- Rows appended: 5, cumulative: 20
- Timestamp: 2026-11-04T08:59:24.982132

## Checkpoint: sweep salva 4
- Parameters: φ∈[100°, 120°]
- Rows appended: 5, cumulative: 25
- Timestamp: 2026-11-04T09:05:03.720086

## Checkpoint: sweep salva 5
- Parameters: φ∈[125°, 145°]
- Rows appended: 5, cumulative: 30
- Timestamp: 2026-11-04T09:10:41.570278

## Checkpoint: sweep salva 6
- Parameters: φ∈[150°, 170°]
- Rows appended: 5, cumulative: 35
- Timestamp: 2026-11-04T09:16:10.116474

## Checkpoint: sweep salva 7
- Parameters: φ∈[175°, 195°]
- Rows appended: 5, cumulative: 40
- Timestamp: 2026-11-04T09:24:48.054645

## Checkpoint: sweep salva 8
- Parameters: φ∈[200°, 220°]
- Rows appended: 5, cumulative: 45
- Timestamp: 2026-11-04T09:31:59.087593

## Checkpoint: sweep salva 9
- Parameters: φ∈[225°, 245°]
- Rows appended: 5, cumulative: 50
- Timestamp: 2026-11-04T09:41:52.581288

## Checkpoint: sweep salva 10
- Parameters: φ∈[250°, 270°]
- Rows appended: 5, cumulative: 55
- Timestamp: 2026-11-04T09:50:21.656458

## Checkpoint: sweep salva 11
- Parameters: φ∈[275°, 295°]
- Rows appended: 5, cumulative: 60
- Timestamp: 2026-11-04T09:59:30.880693

## Checkpoint: sweep salva 12
- Parameters: φ∈[300°, 320°]
- Rows appended: 5, cumulative: 65
- Timestamp: 2026-11-04T10:08:48.773001

## Checkpoint: sweep salva 13
- Parameters: φ∈[325°, 345°]
- Rows appended: 5, cumulative: 70
- Timestamp: 2026-11-04T10:18:03.122008

## Checkpoint: sweep salva 14
- Parameters: φ∈[350°, 355°]
- Rows appended: 2, cumulative: 72
- Timestamp: 2026-11-04T10:22:51.913658

## Checkpoint: rq4 salva 15
- Parameters: 10 combos (axial=-50, pitch=-2.0, ...)
- Rows appended: 10, cumulative: 10
- Timestamp: 2026-11-04T10:23:32.123026

## Checkpoint: rq4 salva 16
- Parameters: 10 combos (axial=-40, pitch=-1.5, ...)
- Rows appended: 10, cumulative: 20
- Timestamp: 2026-11-04T10:23:37.048354

## Checkpoint: rq4 salva 17
- Parameters: 10 combos (axial=-30, pitch=-1.0, ...)
- Rows appended: 10, cumulative: 30
- Timestamp: 2026-11-04T10:23:43.449303

## Checkpoint: rq4 salva 18
- Parameters: 10 combos (axial=-20, pitch=-0.5, ...)
- Rows appended: 10, cumulative: 40
- Timestamp: 2026-11-04T10:23:49.231997

## Checkpoint: rq4 salva 19
- Parameters: 10 combos (axial=-10, pitch=0.0, ...)
- Rows appended: 10, cumulative: 50
- Timestamp: 2026-11-04T10:23:54.440401

## Checkpoint: rq4 salva 20
- Parameters: 10 combos (axial=0, pitch=0.5, ...)
- Rows appended: 10, cumulative: 60
- Timestamp: 2026-11-04T10:23:58.783615

## Checkpoint: rq4 salva 21
- Parameters: 10 combos (axial=10, pitch=1.0, ...)
- Rows appended: 10, cumulative: 70
- Timestamp: 2026-11-04T10:24:03.216398

## Checkpoint: rq4 salva 22
- Parameters: 10 combos (axial=20, pitch=1.5, ...)
- Rows appended: 10, cumulative: 80
- Timestamp: 2026-11-04T10:24:07.991080

## Checkpoint: rq4 salva 23
- Parameters: 10 combos (axial=30, pitch=2.0, ...)
- Rows appended: 10, cumulative: 90
- Timestamp: 2026-11-04T10:24:12.788695

## Checkpoint: rq4 salva 24
- Parameters: 10 combos (axial=50, pitch=-2.0, ...)
- Rows appended: 10, cumulative: 100
- Timestamp: 2026-11-04T10:24:17.624349

## Checkpoint: rq4 salva 25
- Parameters: 10 combos (axial=-50, pitch=-1.5, ...)
- Rows appended: 10, cumulative: 110
- Timestamp: 2026-11-04T10:24:22.647125

## Checkpoint: rq4 salva 26
- Parameters: 10 combos (axial=-40, pitch=-1.0, ...)
- Rows appended: 10, cumulative: 120
- Timestamp: 2026-11-04T10:24:27.381648

## Checkpoint: rq4 salva 27
- Parameters: 10 combos (axial=-30, pitch=-0.5, ...)
- Rows appended: 10, cumulative: 130
- Timestamp: 2026-11-04T10:24:31.924876

## Checkpoint: rq4 salva 28
- Parameters: 10 combos (axial=-20, pitch=0.0, ...)
- Rows appended: 10, cumulative: 140
- Timestamp: 2026-11-04T10:24:36.651483

## Checkpoint: rq4 salva 29
- Parameters: 10 combos (axial=-10, pitch=0.5, ...)
- Rows appended: 10, cumulative: 150
- Timestamp: 2026-11-04T10:24:41.283705

## Checkpoint: rq4 salva 30
- Parameters: 10 combos (axial=0, pitch=1.0, ...)
- Rows appended: 10, cumulative: 160
- Timestamp: 2026-11-04T10:24:45.938914

## Checkpoint: rq4 salva 31
- Parameters: 10 combos (axial=10, pitch=1.5, ...)
- Rows appended: 10, cumulative: 170
- Timestamp: 2026-11-04T10:24:50.738999

## Checkpoint: rq4 salva 32
- Parameters: 10 combos (axial=20, pitch=2.0, ...)
- Rows appended: 10, cumulative: 180
- Timestamp: 2026-11-04T10:24:55.334881

## Checkpoint: rq4 salva 33
- Parameters: 10 combos (axial=40, pitch=-2.0, ...)
- Rows appended: 10, cumulative: 190
- Timestamp: 2026-11-04T10:24:59.916799

## Checkpoint: rq4 salva 34
- Parameters: 8 combos (axial=50, pitch=-1.5, ...)
- Rows appended: 8, cumulative: 198
- Timestamp: 2026-11-04T10:25:03.640890

## Checkpoint: sweep salva 0
- Parameters: φ∈[0°, 20°]
- Rows appended: 5, cumulative: 5
- Timestamp: 2026-11-07T18:27:41.440694

## Checkpoint: sweep salva 1
- Parameters: φ∈[25°, 45°]
- Rows appended: 5, cumulative: 10
- Timestamp: 2026-11-07T18:30:10.171632

## Checkpoint: sweep salva 2
- Parameters: φ∈[50°, 70°]
- Rows appended: 5, cumulative: 15
- Timestamp: 2026-11-07T18:32:07.215865

## Checkpoint: sweep salva 3
- Parameters: φ∈[75°, 95°]
- Rows appended: 5, cumulative: 20
- Timestamp: 2026-11-07T18:34:45.782531

## Checkpoint: sweep salva 4
- Parameters: φ∈[100°, 120°]
- Rows appended: 5, cumulative: 25
- Timestamp: 2026-11-07T18:37:21.965112

## Checkpoint: sweep salva 5
- Parameters: φ∈[125°, 145°]
- Rows appended: 5, cumulative: 30
- Timestamp: 2026-11-07T18:39:41.636207

## Checkpoint: sweep salva 6
- Parameters: φ∈[150°, 170°]
- Rows appended: 5, cumulative: 35
- Timestamp: 2026-11-07T18:42:45.682063

## Checkpoint: sweep salva 7
- Parameters: φ∈[175°, 195°]
- Rows appended: 5, cumulative: 40
- Timestamp: 2026-11-07T18:46:43.737384

## Checkpoint: sweep salva 8
- Parameters: φ∈[200°, 220°]
- Rows appended: 5, cumulative: 45
- Timestamp: 2026-11-07T18:48:46.329035

## Checkpoint: sweep salva 9
- Parameters: φ∈[225°, 245°]
- Rows appended: 5, cumulative: 50
- Timestamp: 2026-11-07T18:51:58.119387

## Checkpoint: sweep salva 10
- Parameters: φ∈[250°, 270°]
- Rows appended: 5, cumulative: 55
- Timestamp: 2026-11-07T18:53:38.557709

## Checkpoint: sweep salva 11
- Parameters: φ∈[275°, 295°]
- Rows appended: 5, cumulative: 60
- Timestamp: 2026-11-07T18:56:22.824877

## Checkpoint: sweep salva 12
- Parameters: φ∈[300°, 320°]
- Rows appended: 5, cumulative: 65
- Timestamp: 2026-11-07T18:58:32.086583

## Checkpoint: sweep salva 13
- Parameters: φ∈[325°, 345°]
- Rows appended: 5, cumulative: 70
- Timestamp: 2026-11-07T19:00:36.293276

## Checkpoint: sweep salva 14
- Parameters: φ∈[350°, 355°]
- Rows appended: 2, cumulative: 72
- Timestamp: 2026-11-07T19:01:29.748274
