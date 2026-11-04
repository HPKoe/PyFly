# Changelog — Javelin Simulation

All significant changes, numerical effects, and bug fixes are recorded here.

## 2026-11-04 — Fix_4.11.2026 corrections

### Critical: Correction of d_CP sign (T3-b.2)

**Error:** The centre of pressure (CP) offset was incorrectly set to `+d` in the
body frame (toward the tip), when physically the CP is behind the COM (toward
the tail), giving a **destabilising** pitching moment instead of a restoring one.

- **Files affected:** `src/javelin/physics/javelin_class.py:416`,
  `src/javelin/dynamics/equations_6dof.py:235`,
  `src/javelin/physics/aerodynamics.py:258`
- **Change:** `[0, 0, L/2 - COM]` → `[0, 0, COM - L/2]` in all three locations.

**Numerical effect (still air, V0=30, θ=36°, α=8°):**
- Before: range ≈ 46.7 m (with V0=22) — but α grew uncontrollably
- After: range ≈ 54.0 m (with V0=30) — α still grows (weak moment, see below)
- Max |ω|: ≈ 4.4 rad/s (stable, no divergence)

**Numerical effect on the optimum (still air, V0=30):**
- Optimised release angle θ* = 44.5° (optimiser) / 39° (coarse grid)
- Optimised attack angle α* = −7.1° (optimiser) — **negative, non-physical**
- Optimised range R* = 70.3 m (optimiser) / 67.2 m (coarse grid)
- Wind sweep: θ* binds the 50° upper bound for cross/tail-wind directions
- Range across wind directions: 55.3 m (45° crosswind) to 82.0 m (155°)

**Impact on all previous results:** All range values and optimal angles from
earlier runs are invalidated by this sign error. The code now produces a
physically correct (restoring) moment direction, although the magnitude
remains smaller than expected from literature, suggesting the CP position
assumption (fixed at L/2) and/or the polynomial coefficients need revision.

### Added: `src/javelin/physics/params.py` — Central parameters module

Single source of truth for all physical constants, replacing hardcoded values
scattered across scripts. All scripts should import from here.

- CP_OFFSET = COM - L/2 ≈ -0.374 m (negative = aft of COM)
- V0 = 30.0 m/s, RELEASE_HEIGHT = 2.0 m
- α clip range: [0°, 90°] for aerodynamic coefficient evaluation

### Added: α clipping in aerodynamic coefficients (T1 prevention)

The polynomial coefficient fits explode cubically for α > ~120°.
Added `_clamp_alpha()` that clips α to [0°, 90°] before evaluating CD/CL.

### Added: NaN/inf detection in integrator (T1 hardening)

The RK4 integrator now checks for NaN/inf after each step and stops early
if detected. `simulate_flight` validates final state and rejects simulations
with unphysical speeds (> 100 m/s).

### Added: Pitch/sideslip decomposition (T5)

New method `Javelin.pitch_sideslip_decomposition(wind_velocity)` returns
(α_pitch, β_sideslip, α_total) using a body-aligned pitch plane definition.
Handles the singularity when the javelin axis is vertical.

### Added: Wind sweep and scripts updated for V0=30 (T4)

- `scripts/wind_sweep.py`: V0 changed from 22.0 to 30.0, height from 1.97 to 2.0
- `scripts/optimize_vs_v0.py`: New script for T4 optimisation-vs-speed study
- `src/javelin/optimization/range_optimizer.py`: RELEASE_HEIGHT set to 2.0 m

### Manuscript corrections (T6)

- `Doc/Paper1/Javelin_FlightModel_v4.tex`: Created with corrections to v_air
  definition (Table 1), d_CP sign, new numerical considerations subsection,
  and TODO markers for values needing regeneration.
- `SportMech.bib`: Fixed empty `journal` field in `bestOptimalJavelinRelease1995`.

## Known remaining issues

1. **Weak restoring moment:** Even with correct d_CP sign, the AoA grows
   during flight for all tested configurations. This is because the pitching
   moment magnitude (~ -0.03 Nm at α=8°) is small compared to the rate at
   which gravity changes the velocity direction. Possible solutions:
   - CP moves with α (more aft at low α, per Seo et al. 2023)
   - Polynomial coefficients may underestimate CL
   - Reference area may be inappropriate for moment calculation
2. **T3-c integration of González-Martínez (2019) CFD curves:** Not yet implemented.
3. **All optimal values need regeneration** after the coefficient model is finalised.
