# ToDo2 — Development Plan: Implementation, Validation, and Publication

## General Objective
Execute the development plan in three sequential work streams:
1. **Implementation & Correction** — Build and refactor the core modules in `src/javelin/`.
2. **Validation with Real Data** — Process the 28 athlete files in `DataCSV/`, estimate launch characteristics, determine individual launch ranges, and build a knowledge base for maximal range prediction and training guidance.
3. **Publication** — Update `Doc/Paper1/Javelin_FlightModel_v3.tex` to align with the new project definitions and incorporate development results.

All progress must be documented in `Doc/ResearchMemory.md`.

---

## Work Stream 1: Implementation & Correction

Implement the core modules following the dependency order below. Each phase depends on the previous one being complete and tested.

### Phase 1.1: Package Infrastructure
**Goal:** Make `src/javelin/` fully importable and ready for development.

- [ ] Create `pyproject.toml` (or `setup.py`) at the repo root with:
  - Package name: `javelin`
  - Version: `0.1.0`
  - Package directory: `src/`
  - Dependencies from `requeriments.txt`
  - Development mode installable via `pip install -e .`
- [ ] Add `src/javelin/physics/transforms.py` with `_orthonormal_basis_from_z` extracted from `OldStructure/FlyModels/javelineRigid.py` (pure extraction, no logic changes).
- [ ] Verify import: `PYTHONPATH=src python -c "from javelin.physics.transforms import _orthonormal_basis_from_z"`

### Phase 1.2: Hollow Shell Inertia Model
**Goal:** Replace the physically inconsistent `I_perp = 0.428 kg·m²` with a validated hollow shell computation.

- [ ] Implement `src/javelin/geometry/hollow_shell.py`:
  - `HollowShellSegment` class: computes mass, local COM, I_parallel, I_perp_local for a truncated hollow cone segment.
  - `JavelinHollowShell` class: assembles 3 segments (nose, body, grip), applies parallel axis theorem, returns global mass, COM, I_parallel, I_perp.
- [ ] Implement `src/javelin/geometry/segments.py`:
  - Define standard segment configurations for competition javelins (men's and women's).
  - Load material properties: carbon fiber density, aluminum alloy density, typical wall thicknesses.
- [ ] Validate against World Athletics standards:
  - Mass: 800 g (men) ± 5 g
  - Length: 2.60–2.70 m (men)
  - COM: 0.90–1.06 m from tip (men)
- [ ] Compare computed I_perp against the legacy value (0.428). Document the discrepancy and the corrected value in `ResearchMemory.md`.
- [ ] **Unit tests:** Verify segment mass sum equals total mass; verify parallel axis theorem consistency; verify hollow shell I_perp is in the physically expected range (0.06–0.08 kg·m²).

### Phase 1.3: Migrate and Refactor `Javelin` Class
**Goal:** Transfer the legacy `Javelin` class to `src/javelin/physics/javelin_class.py` with improvements.

- [ ] Port class from `OldStructure/FlyModels/javelineRigid.py`:
  - Use `Rotation` from `scipy.spatial.transform` instead of custom rotation matrix logic where beneficial, but preserve the existing matrix-based methods for backward compatibility.
  - Add quaternion support as an alternative orientation representation (needed for 6-DOF integration stability).
  - Replace hardcoded inertia values with `JavelinHollowShell` integration.
  - Add docstrings in NumPy/Sphinx format.
- [ ] Add new methods:
  - `world_to_body(vector_world)` and `body_to_world(vector_body)` as explicit transform wrappers.
  - `get_angle_of_attack(wind_velocity)` — total α, and decomposition into vertical/horizontal components.
  - `get_sideslip_angle(wind_velocity)` — β for 3D crosswind scenarios.
- [ ] Ensure coordinate system consistency: X=throw, Y=up, Z=lateral right.
- [ ] **Unit tests:** Transform round-trip (world→body→world) recovers original vector; AoA calculation matches expected values for known orientations.

### Phase 1.4: Extract Aerodynamics Module
**Goal:** Centralize all aerodynamic coefficient functions, force/moment calculations.

- [ ] Implement `src/javelin/physics/aerodynamics.py`:
  - Extract `dragCm(alpha)`, `sustCm(alpha)`, `dragCf(alpha)`, `sustCf(alpha)` from `OldStructure/ProcessCSV/processCVSJ.py`.
  - Add `moment_coefficient(alpha)` — C_M as function of α (currently hardcoded as CP offset in legacy code).
  - Add `aerodynamic_forces_and_moments(javelin, wind_velocity, air_density)` — computes body-frame forces (drag, lift, side force) and moments (pitch, yaw, roll) from dynamic pressure, AoA, sideslip.
- [ ] Research and integrate:
  - Experimental wind tunnel data for C_L(α), C_D(α), C_M(α) from literature.
  - Center of pressure position as function of α (currently assumed at geometric center).
  - Document data sources in `ResearchMemory.md`.
- [ ] **Unit tests:** C_D > 0 for all α; C_L(0) ≈ 0; C_M curves qualitatively match published data.

### Phase 1.5: 6-DOF Equations of Motion
**Goal:** Implement the full rigid body equations of motion in body frame.

- [ ] Implement `src/javelin/dynamics/equations_6dof.py`:
  - State vector: `[x, y, z, vx, vy, vz, qw, qx, qy, qz, ωx, ωy, ωz]` (13 components).
  - Translational dynamics: `m * dv/dt = F_total` (gravity + aerodynamics) in world frame.
  - Rotational dynamics: `I_body * dω/dt + ω × (I_body * ω) = M_total` (Euler's equations in body frame).
  - Quaternion kinematics: `dq/dt = 0.5 * Ω(ω) * q`.
  - Document equations with LaTeX-style comments referencing standard flight dynamics notation.
- [ ] Implement gravity in world frame, aerodynamics transformed via rotation matrix/quaternion.
- [ ] **Unit tests:** Zero torque + zero initial ω → angular momentum conserved; constant force in zero-g → linear acceleration matches F/m.

### Phase 1.6: ODE Integrator
**Goal:** Generalized, reusable numerical integrator for both flight simulation and acceleration phase.

- [ ] Implement `src/javelin/dynamics/integrator.py`:
  - Extract and generalize the RK4 integrator from `OldStructure/ProcessCSV/processCVSJ.py`.
  - Add wrapper for `scipy.integrate.solve_ivp` (RK45, DOP853) as higher-accuracy alternatives.
  - Support event detection: ground impact, release conditions.
  - Allow switching between fixed-step (for real-time or constant dt data) and adaptive-step methods.
- [ ] **Unit tests:** Compare RK4 vs solve_ivp on known analytical trajectory (constant gravity, no drag); verify convergence as dt → 0.

### Phase 1.7: Acceleration Phase Model
**Goal:** Extract the three-regime acceleration model into a standalone module.

- [ ] Implement `src/javelin/dynamics/acceleration.py`:
  - Extract `modelo_aceleracion(t, a0, Ts, n)` from legacy code.
  - Add helper functions: `fit_acceleration_model(t_data, a_data)` → fitted parameters; `compute_energy_transfer(params)` → kinetic/potential energy.
  - Add `compute_launch_parameters(trajectory)` → v0, θ0, α0, ω0 from the acceleration phase endpoint.
- [ ] Validate against legacy output: process one `DataCSV/` file with the new module and compare v0, θ0, α0 against `processCVSJ.py` output for the same file. Document any discrepancies.
- [ ] **Integration test:** Full pipeline — raw CSV → acceleration fit → launch parameters — matches legacy output within numerical tolerance.

### Phase 1.8: Data Processor Migration
**Goal:** Migrate the CSV processing pipeline to `src/javelin/data/processor.py`.

- [ ] Implement `src/javelin/data/processor.py`:
  - Read CSV with correct column mapping (applying Y↔Z swap transparently).
  - Clean data (remove NaN, zero rows).
  - Compute velocities and accelerations via `np.gradient`.
  - Detect T1 (start) and T2 (release) using cubic spline root-finding.
  - Fit acceleration model.
  - Compute all launch metrics.
  - Output structured dict or DataFrame.
- [ ] Maintain backward compatibility: ability to read and process all 28 `DataCSV/` files.
- [ ] **Integration test:** Process all 28 files; verify no errors; compare summary statistics (mean v0, mean θ0) against legacy output.

### Phase 1.9: Flexibility Corrections
**Goal:** Add theoretical corrections for javelin elastic flexibility.

- [ ] Implement `src/javelin/physics/flexibility.py`:
  - Model high-frequency bending oscillations during flight.
  - Compute `C_D_flex` increment as function of bending amplitude and frequency.
  - Research and document the theoretical basis (literature on javelin aeroelasticity).
- [ ] This module is lower priority — can be stubbed with `C_D_flex = 0` if time is constrained.

### Phase 1.10: Visualization Module
**Goal:** Basic trajectory and range visualization tools.

- [ ] Implement `src/javelin/visualization/trajectory_plots.py`:
  - `plot_trajectory_2d(state_history)` — XZ (top view), XY (side view).
  - `plot_trajectory_3d(state_history)` — 3D view with orientation arrows.
  - `animate_flight(state_history)` — time-animated trajectory (optional, matplotlib animation).
- [ ] Implement `src/javelin/visualization/range_maps.py`:
  - `plot_range_map(theta_range, alpha_range, range_matrix)` — heatmap of range vs θ0, α0.
  - `plot_sensitivity_curves()` — range vs individual parameter with others fixed.

### Phase 1.11: Range Optimizer
**Goal:** Find optimal release parameters for maximum range.

- [ ] Implement `src/javelin/optimization/range_optimizer.py`:
  - `maximize_range(javelin, initial_guess)` — uses `scipy.optimize.minimize` (negative range as objective).
  - Constraints: release speed ≤ athlete maximum (from data), θ0 bounds, α0 bounds.
  - Output: optimal θ0, α0, φ0, ω0 and predicted max range.
- [ ] Compare optimized range against simple projectile formula (`calcular_alcance_maximo` in legacy).
- [ ] **Integration test:** For each of the 28 athletes, compute max possible range given their max v0; produce a "potential range" column.

---

## Work Stream 2: Validation with Real Data

### Phase 2.1: Batch Processing of Athlete Data
- [ ] Process all 28 files in `DataCSV/` using the new `src/javelin/data/processor.py`.
- [ ] Store results in a structured format (CSV or DataFrame) with columns:
  - Athlete ID, v0, θ0, α0, ω0, release height, estimated range (simple), estimated range (6-DOF), acceleration path length, run-up speed, max power, energy transfer efficiency.

### Phase 2.2: Launch Characteristic Estimation
- [ ] Compute descriptive statistics: mean, std, min, max for all launch parameters across the 28 athletes.
- [ ] Identify correlations: v0 vs range, θ0 vs range, α0 vs range, ω0 vs range.
- [ ] Compare with literature values for elite javelin throwers.

### Phase 2.3: Individual Launch Range Determination
- [ ] For each athlete, run the full 6-DOF flight simulation using their estimated launch parameters.
- [ ] Compare simulated range against:
  - Simple projectile range (no aerodynamics).
  - Any known competition results (if available in metadata).
- [ ] Quantify the aerodynamic contribution to range (range_6DOF - range_projectile).

### Phase 2.4: Knowledge Base for Maximal Range
- [ ] Using the range optimizer from Phase 1.11, compute the maximal achievable range for each athlete given their max v0.
- [ ] Identify the limiting factors: is v0 the dominant constraint, or can optimization of θ0, α0, ω0 significantly increase range?
- [ ] Generate a "gap analysis": actual estimated range vs optimized potential range.
- [ ] Document findings in `ResearchMemory.md`.

### Phase 2.5: Training Guidance Derivation
- [ ] Translate the optimization results into actionable training recommendations:
  - If θ0 is suboptimal → cue for release angle adjustment.
  - If α0 is suboptimal → cue for attack angle at release.
  - If v0 is limiting factor → focus on run-up speed and kinetic chain power.
- [ ] Produce per-athlete summary or a template recommendation system.
- [ ] Document methodology and sample recommendations in `ResearchMemory.md`.

---

## Work Stream 3: Publication — Update LaTeX Paper

### Phase 3.1: Content Alignment
- [ ] Read `Doc/Paper1/Javelin_FlightModel_v3.tex` thoroughly.
- [ ] Identify all sections that reference old model assumptions:
  - Any mention of `I_perp = 0.428` → replace with hollow shell model results and corrected value.
  - Any mention of the old coordinate swap → clarify the canonical coordinate system.
  - Any mention of simplified aerodynamics → reference the new modular structure.
- [ ] Update project name/title if needed to match `ProjectDefinition_en.md`.

### Phase 3.2: New Content Integration
- [ ] Add section on **hollow shell inertia model**: methodology, validation against WA standards, comparison with legacy value.
- [ ] Add or update section on **6-DOF flight model**: equations, state vector, integration method.
- [ ] Add section on **validation with athlete data**: description of the 28-athlete dataset, processing pipeline, launch parameter statistics.
- [ ] Add section on **range optimization**: methodology, results, gap analysis.
- [ ] Add section on **training implications**: how model outputs translate to coaching cues.

### Phase 3.3: Figures and Tables
- [ ] Generate figures using the visualization module:
  - Range map heatmap (θ0 vs α0).
  - 3D trajectory example with orientation.
  - Sensitivity curves.
  - Athlete data scatter plots (v0 vs range, θ0 vs range).
- [ ] Generate tables:
  - Launch parameter summary statistics.
  - Comparison: projectile vs 6-DOF range.
  - Gap analysis: actual vs optimized range.

### Phase 3.4: Bibliography Update
- [ ] Review and update `.bib` file:
  - Add references for hollow shell modeling methodology.
  - Add references for aerodynamic coefficient data sources.
  - Add references for javelin aeroelasticity (if flexibility module is implemented).
  - Ensure World Athletics equipment rules are cited.

### Phase 3.5: Final Compilation
- [ ] Compile the LaTeX document and resolve all warnings/errors.
- [ ] Verify all cross-references, figure numbers, and citations.
- [ ] Produce final PDF.

---

## Dependency Order

```
Phase 1.1 (Infrastructure)
  └─> Phase 1.2 (Hollow Shell)
        └─> Phase 1.3 (Javelin Class)
              ├─> Phase 1.4 (Aerodynamics)
              │     └─> Phase 1.5 (6-DOF Equations)
              │           └─> Phase 1.6 (Integrator)
              │                 ├─> Phase 1.10 (Visualization)
              │                 ├─> Phase 1.11 (Optimizer)
              │                 └─> Work Stream 2 (Validation)
              │                       └─> Work Stream 3 (Publication)
              └─> Phase 1.7 (Acceleration Model)
                    └─> Phase 1.8 (Data Processor)
                          └─> Work Stream 2 (Validation)

Phase 1.9 (Flexibility) — independent, can be done anytime after Phase 1.4
```

---

## Documentation Requirements

After completing each phase, update `Doc/ResearchMemory.md` with:
- **Date completed**
- **Summary of what was implemented**
- **Key decisions made** (add to Decision Log)
- **Validation results** (numerical comparisons, test outcomes)
- **Any deviations from the plan and rationale**
- **Updated Next Steps**

---

## Precautions and Guidelines

### What NOT to do:
- **Do not modify `OldStructure/` or `DataCSV/`.** Read-only reference.
- **Do not skip the validation phase (Work Stream 2).** The 28-athlete dataset is critical for establishing model credibility.
- **Do not implement Phase 1.9 (Flexibility) if it blocks progress.** It can be stubbed.
- **Do not generate LaTeX content that cannot be backed by implemented code results.**

### What MUST be done:
- Follow the dependency order strictly.
- Write unit tests for each module as specified.
- Run integration tests (comparison against legacy output) before declaring a phase complete.
- Keep `ResearchMemory.md` updated after each phase.

### Acceptance Criteria for ToDo2 Completion:
- [ ] All Phase 1 modules implemented and passing tests.
- [ ] All 28 athlete files processed successfully with new pipeline.
- [ ] Launch parameter statistics computed and documented.
- [ ] Maximal range analysis and training guidance generated.
- [ ] `Javelin_FlightModel_v3.tex` updated, compiled, and producing a clean PDF.
- [ ] `ResearchMemory.md` reflects the complete development journey.



