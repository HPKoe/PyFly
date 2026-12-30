# Wind-Javeline-Fly.md — Simulation Study Design

## Source
- **Design specification:** `Doc/Paper1/Article2-base.tex` (Köhler, Navas Conyedo, Gulín González).
- **Baseline parameters:** `Doc/Paper1/Javelin_FlightModel_v3.tex` (previous study, same authors).
- **Legacy data:** `DataCSV/` (28 athletes, 300 Hz).

## Purpose
Define the computational simulation study that investigates how wind direction influences the angular release conditions required to maximize horizontal javelin throwing distance. The baseline javelin model and optimal release parameters established in the previous study (`Javelin_FlightModel_v3.tex`) are adopted as the starting configuration. This document is the authoritative specification for the agent.

---

## 1. Research Aim

Determine how wind direction affects the angular release conditions required to maximize horizontal throwing distance in javelin.

### 1.1 Specific Research Questions

| ID | Question | Required Model Capability |
|----|----------|---------------------------|
| RQ1 | What are the optimal release angle (θ₀) and initial angle of attack (α₀) at a fixed release speed, for each wind direction? | 6-DOF simulation + optimizer over (θ₀, α₀) |
| RQ2 | What javelin attitude (γ) is required to obtain these optimal conditions? | Compute attitude from θ₀, α₀, and wind vector |
| RQ3 | What is the difference in range between wind-specific optimal release conditions and those optimized for still air? | Two optimization runs: per-wind vs. still-air baseline |
| RQ4 | How does initial angular velocity (pitch rate and axial spin) influence the optimal configuration? | ω_pitch and ω∥ varied independently |

---

## 2. Baseline Configuration (from Javelin_FlightModel_v3.tex)

These values are **fixed** unless explicitly varied in a specific research question.

### 2.1 Javelin Physical Properties (Men's Competition)

| Parameter | Symbol | Value | Source |
|-----------|--------|-------|--------|
| Total mass | $m$ | 0.801 kg | Hollow shell model, WA-compliant |
| Total length | $L$ | 2.620 m | Same |
| COM from tip | $x_{\mathrm{com}}$ | 0.936 m | Same |
| Longitudinal inertia | $I_{\parallel}$ | $8.24 \times 10^{-5}$ kg·m² | Same |
| Transverse inertia | $I_{\perp}$ | 0.483 kg·m² | Same |
| CP–COM offset | $d_{\mathrm{CP}}$ | 0.374 m | $L/2 - x_{\mathrm{com}}$ |
| Reference area | $A_{\mathrm{ref}}$ | $4.91 \times 10^{-4}$ m² | $\pi R^2$ |
| Air density | $\rho$ | 1.18 kg·m⁻³ | Standard, 25 °C |

> **Note for the agent:** The legacy value $I_{\perp} = 0.428$ kg·m² (from `processCVSJ.py`) is within 11 % of the hollow-shell computation. It is a reasonable approximation, **not** a physical inconsistency. Earlier notes in `ResearchMemory.md` flagging it as erroneous must be corrected.

### 2.2 Baseline Release Conditions (Still Air, Reference Case)

These are the optimal release conditions identified in `Javelin_FlightModel_v3.tex` (Section "Range Optimisation") for $v_0 = 22$ m/s.

| Parameter | Symbol | Value | Notes |
|-----------|--------|-------|-------|
| Release speed | $v_0$ | 22 m/s | Reference case; vary per athlete if needed |
| Release angle | $\theta_0$ | 36° | Optimal for still air |
| Initial angle of attack | $\alpha_0$ | 8° | Optimal range 8–12° |
| Initial axial spin | $\omega_{\parallel,0}$ | 0 rad/s | Baseline; RQ4 varies this |
| Initial pitch rate | $\omega_{\perp,0}$ | 0 rad/s | Baseline; RQ4 varies this |
| Initial yaw | $\phi_0$ | 0° | Baseline |
| Release height | $h_0$ | 1.97 m | Athlete mean from 28 recordings |

### 2.3 Aerodynamic Coefficients (Polynomial Fits)

From `Javelin_FlightModel_v3.tex` (α in degrees):

$$
C_D(\alpha) = -2\times10^{-6}\alpha^3 + 2.42\times10^{-4}\alpha^2 + 7.7\times10^{-3}
$$

$$
C_L(\alpha) = -2\times10^{-6}(\alpha+5)^3 + 2.35\times10^{-4}(\alpha+5)^2 + 1\times10^{-3}(\alpha+5)
$$

$$
C_M = C_L \cdot \frac{d_{\mathrm{CP}}}{L}
$$

**Critical caveat:** Seo et al. (2023) reported a **positive** (nose-up) pitching moment at $\alpha < 12°$. The present polynomial $C_M$ assumes nose-down for all positive $\alpha$. The agent must:
- Implement the current polynomial as the default.
- Add a configurable sign-flip or piecewise correction for $\alpha < 12°$ as a sensitivity option.
- Document the choice in `ResearchMemory.md`.

---

## 3. Physical Model

### 3.1 Rigid Body Representation
- 6-DOF rigid body (flexibility stub set to zero; see `physics/flexibility.py`).
- Gravity (world frame, −Y).
- Aerodynamic forces (drag, lift) and pitching moment (body frame, dependent on α, β).
- Gyroscopic coupling term $\boldsymbol{\omega} \times (\mathbf{I}\boldsymbol{\omega})$ included in rotational equations.

### 3.2 Coordinate System
- **World:** X = throw direction, Y = up, Z = lateral (right-handed).
- **Body:** $z_b$ = longitudinal (COM → tip); $x_b, y_b$ lateral symmetric.

### 3.3 Angles (must remain distinct in code and output)

| Angle | Symbol | Definition |
|-------|--------|------------|
| Release angle | θ₀ | Direction of COM velocity relative to horizontal |
| Attitude angle | γ | Orientation of longitudinal axis relative to horizontal |
| Angle of attack | α | Angle between $\hat{z}_b$ and $\mathbf{v}_{\mathrm{air}}$ |
| Sideslip angle | β | Lateral analog of α (needed for crosswind) |

**Critical:** α is computed from the instantaneous relative velocity, **never** as γ − θ₀. The relation α = γ − θ₀ holds only in still air, planar motion, and is used solely as a sanity check.

---

## 4. Wind Study Design

### 4.1 Independent Variables

| Variable | Symbol | Role | Values |
|----------|--------|------|--------|
| Wind direction | $\phi_{\mathrm{wind}}$ | Primary factor | 0° to 350°, step 5° (72 values) |
| Wind speed | $v_{\mathrm{wind}}$ | Fixed per sweep | 5 m/s (reference); optional repeats at 2, 8 m/s |
| Release angle | θ₀ | Optimized per wind | Search range [15°, 50°] |
| Initial angle of attack | α₀ | Optimized per wind | Search range [−5°, 25°] |
| Axial spin | $\omega_{\parallel,0}$ | RQ4 only | ±50 rad/s, step 10 |
| Pitch rate | $\omega_{\perp,0}$ | RQ4 only | ±2 rad/s, step 0.5 |

**Wind direction convention:**
- $\phi_{\mathrm{wind}} = 0°$ → headwind (blowing opposite to throw direction, i.e., wind vector points −X).
- $\phi_{\mathrm{wind}} = 180°$ → tailwind (wind vector points +X).
- $\phi_{\mathrm{wind}} = 90°$ or $270°$ → crosswind.

Wind vector:
$$
\mathbf{v}_{\mathrm{wind}} = v_{\mathrm{wind}} \cdot [-\cos\phi_{\mathrm{wind}},\, 0,\, \sin\phi_{\mathrm{wind}}]^T
$$

### 4.2 Controlled Variables (fixed within each optimization)
- Release speed $v_0 = 22$ m/s (reference).
- Release height $h_0 = 1.97$ m.
- Geometry and mass properties from hollow shell model (§2.1).
- Air density $\rho = 1.18$ kg/m³.
- Aerodynamic coefficients as in §2.3.

### 4.3 Outputs (per simulated throw)

| Output | Symbol | Description |
|--------|--------|-------------|
| Horizontal range | $\mathcal{R}$ | Release to first ground impact |
| Flight time | $t_f$ | Duration |
| Lateral displacement | $z_{\mathrm{impact}}$ | Off-plane deviation |
| Attitude history | γ(t) | Continuous |
| AoA history | α(t) | Continuous |
| Sideslip history | β(t) | Continuous |

### 4.4 Simulation Procedure

For each $\phi_{\mathrm{wind}} \in \{0°, 5°, \dots, 350°\}$:

1. Set wind vector $\mathbf{v}_{\mathrm{wind}}$ per §4.1.
2. Initialize javelin with §2.2 baseline, except for (θ₀, α₀) which are optimization variables.
3. Optimize (θ₀, α₀) to maximize $\mathcal{R}$:
   - **Grid search:** θ₀ ∈ [15°, 50°] step 1°, α₀ ∈ [−5°, 25°] step 1°.
   - **Local refinement:** `scipy.optimize.minimize` (L-BFGS-B) from the grid best.
4. Record optimal (θ₀\*, α₀\*), implied attitude γ\*, and range $\mathcal{R}^*$.
5. Repeat with $\mathbf{v}_{\mathrm{wind}} = \mathbf{0}$ to obtain the still-air baseline (θ₀\_ref, α₀\_ref, $\mathcal{R}$\_ref).
6. Compute:
   - $\Delta\mathcal{R} = \mathcal{R}^* - \mathcal{R}$\_ref
   - $\Delta\theta = \theta_0^* - \theta_{0,\mathrm{ref}}$
   - $\Delta\alpha = \alpha_0^* - \alpha_{0,\mathrm{ref}}$

### 4.5 RQ4 Sub-Study (Angular Velocity)

Held at the still-air optimum (θ₀ = 36°, α₀ = 8°), vary:
- $\omega_{\parallel,0} \in \{-50, -40, \dots, 0, \dots, 50\}$ rad/s
- $\omega_{\perp,0} \in \{-2, -1.5, \dots, 0, \dots, 2\}$ rad/s

For each combination, run the 6-DOF simulation under:
- Still air.
- Crosswind ($\phi_{\mathrm{wind}} = 90°$, $v_{\mathrm{wind}} = 5$ m/s).

Record: $\mathcal{R}$, $z_{\mathrm{impact}}$, and whether the javelin lands tip-first.

---

## 5. Dependencies on Prior Implementation

The study requires these modules to be functional (see `AGENTS.md` and `ResearchMemory.md`):

| Module | Required capability |
|--------|---------------------|
| `geometry/hollow_shell.py` | Returns (m, L, x_com, I∥, I⊥) matching §2.1 |
| `physics/javelin_class.py` | State, quaternion orientation, AoA/sideslip computation |
| `physics/aerodynamics.py` | $C_D(\alpha)$, $C_L(\alpha)$, $C_M(\alpha)$ per §2.3 with optional nose-up correction |
| `dynamics/equations_6dof.py` | Full rigid body RHS with gyroscopic term |
| `dynamics/integrator.py` | RK4 or `solve_ivp` with ground-impact event |
| `optimization/range_optimizer.py` | Grid + local refinement over (θ₀, α₀) |

If any module is missing, the agent must implement it first per the dependency order in `ToDo2.md`.

---

## 6. Validation Before Full Sweep

Before running the 72-direction sweep, the agent must verify:

1. **Still-air reproduction:** With §2.2 baseline and $\mathbf{v}_{\mathrm{wind}} = \mathbf{0}$, the simulation reproduces $\mathcal{R} \approx 48$ m (from `Javelin_FlightModel_v3.tex`).
2. **Angle consistency:** At $v_{\mathrm{wind}} = 0$, planar motion, verify numerically that $\alpha = \gamma - \theta_0$ to within 0.1°.
3. **Wind symmetry:** $\phi_{\mathrm{wind}} = 0°$ (headwind) and $\phi_{\mathrm{wind}} = 180°$ (tailwind) produce different ranges (tailwind should give greater range at fixed (θ₀, α₀)).
4. **Crosswind antisymmetry:** $\phi_{\mathrm{wind}} = 90°$ and $\phi_{\mathrm{wind}} = 270°$ produce lateral displacements of equal magnitude and opposite sign.
5. **Spin coupling:** With $\omega_{\parallel,0} \neq 0$ and crosswind, the trajectory deviates from the no-spin case.

Document each check with numerical output in `ResearchMemory.md`.

---

## 7. Deliverables

### 7.1 Data Products
- `wind_sweep_results.csv` — every (φ_wind, θ₀, α₀) evaluated: $\mathcal{R}$, $t_f$, $z_{\mathrm{impact}}$.
- `optimal_per_wind.csv` — one row per φ_wind: θ₀\*, α₀\*, γ\*, $\mathcal{R}$\*, plus still-air reference for comparison.
- `angular_velocity_study.csv` — RQ4 results.

### 7.2 Figures
- Polar plot: θ₀\*(φ_wind) and α₀\*(φ_wind).
- Polar plot: Δ$\mathcal{R}$(φ_wind) = $\mathcal{R}$\* − $\mathcal{R}$\_ref.
- Attitude γ\*(φ_wind).
- 3D trajectory overlays for φ_wind ∈ {0°, 90°, 180°, 270°}.
- RQ4 contour: $\mathcal{R}$ vs ($\omega_{\parallel,0}$, $\omega_{\perp,0}$) for still air and crosswind.

### 7.3 Documentation
Update `Doc/ResearchMemory.md` with:
- Baseline parameters used (with reference to §2 of this document).
- Optimization method and convergence statistics.
- Key numerical results (θ₀\*, α₀\*, Δ$\mathcal{R}$ at cardinal directions 0°, 90°, 180°, 270°).
- Qualitative comparison with Bartlett (1987) and Maryniak et al. (2009) on headwind/tailwind adjustments.
- **Correction note:** the legacy $I_{\perp} = 0.428$ kg·m² is validated by the hollow-shell computation (0.483 kg·m², 11 % difference). Earlier flags of "physical inconsistency" in `ResearchMemory.md` must be revised.

### 7.4 Manuscript Contribution
Results feed into Sections 3 (Results) and 4 (Discussion) of `Article2-base.tex`. The Introduction and Methods already written must **not** be modified.

---

## 8. Critical Correctness Requirements

1. **AoA from instantaneous relative velocity** — never γ − θ₀ (except as sanity check).
2. **Wind enters the relative velocity vector** — never added as a post-hoc correction.
3. **Gyroscopic term** $\boldsymbol{\omega} \times (\mathbf{I}\boldsymbol{\omega})$ must be present.
4. **Axial spin and pitch rate are independent** parameters.
5. **Initial yaw and sideslip allowed** (unlike Hatton 2005).
6. **Nose-up pitching moment regime** for $\alpha < 12°$ must be available as a configuration option (default: off, per the current polynomial model).

---

## 9. What NOT to Do

- Do not claim wind-dependent optimization as novel (Hatton 2005 precedent).
- Do not re-derive aerodynamic coefficients; use the polynomials in §2.3.
- Do not modify `OldStructure/` or `DataCSV/`.
- Do not edit the Introduction or Methods sections of `Article2-base.tex`.
- Do not modify the baseline parameters in §2 without documenting the change and justification in `ResearchMemory.md`.

---

## 10. Acceptance Criteria

- [ ] 72 wind directions each optimized for (θ₀, α₀).
- [ ] Still-air baseline computed with §2.2 parameters.
- [ ] Validation checks in §6 all pass and are documented.
- [ ] RQ1–RQ4 each answered with numerical output and at least one figure.
- [ ] `wind_sweep_results.csv`, `optimal_per_wind.csv`, `angular_velocity_study.csv` produced.
- [ ] `ResearchMemory.md` updated, including correction of the I⊥ legacy-value note.
- [ ] Results ready for integration into Sections 3–4 of `Article2-base.tex`.
