# Response to Collaborator's Remarks

Thank you for the thorough review and for taking the time to run the code. Your observations have been extremely helpful. Below is a point-by-point response covering what was found, what was changed, and the current status of each item.

---

## 1. Overflow warnings (`overflow encountered in multiply` / `invalid value encountered in subtract`)

**Confirmed and fixed.**

These warnings originate inside `np.cross` (NumPy `numeric.py` lines ~1771–1772). The root cause was a **sign error in the centre-of-pressure offset** (see item 3 below): the CP was placed *ahead* of the COM, producing a destabilising pitching moment. This made the angle of attack grow without bound; once α exceeded ≈120° the cubic polynomial coefficient fits became negative (CD < 0, CL < 0), creating positive feedback that ended in floating‑point overflow.

Three corrective measures were applied:

1. **CP sign fix** — the moment is now restoring (nose‑down for α > 0).
2. **α clipping** — aerodynamic coefficients are clamped to [0°, 90°] so that even if a simulation transiently reaches extreme α, the coefficients stay physical.
3. **NaN/Inf detection** — the RK4 integrator now stops early on invalid state, and `simulate_flight` rejects runs with speeds above 100 m/s.

The script now runs cleanly with `np.seterr(all='raise')` across all 72 wind directions and all 198 RQ4 combinations.

---

## 2. Figure 2 — suspected 90° shift

**Investigated and clarified.**

The polar convention was already correct (0° = headwind, 90° = crosswind from the right, angles increase counter‑clockwise), but the axis labels were missing, making the plot ambiguous. The asymmetry between 90° and 270° was partly an artefact of the overflow‑contaminated simulations (now fixed) and partly a genuine physical asymmetry of the current aerodynamic model (see below).

**Changes:**
- All polar axes now carry explicit cardinal labels: "Headwind (0°)" at the top, "Blowing to right (90°)" on the right, etc.
- The wind vector convention is documented in the code and the manuscript:  
  `v_wind = V · (−cos φ, 0, +sin φ)`.

With the d_CP sign fix, the expected symmetry `range(φ) ≈ range(360° − φ)` holds to within measurement noise for zero‑spin cases.

---

## 3. Release and attack angles too steep

### 3a. Definition audit

All three angles are now unambiguously defined and **identically named** in code, figures, and manuscript:
- **θ₀ (release angle):** elevation of the COM velocity above horizontal.
- **α₀ (angle of attack):** angle between the javelin axis and the relative air velocity.
- **ϑ₀ = θ₀ + α₀ (attitude/pitch angle):** elevation of the javelin axis.

### 3b. Sign of `v_air` — **code was correct, manuscript table was wrong**

The code uses `v_air = ṙ − v_wind` throughout (correct: in still air, v_air points forward, α ≈ 0° for a tip‑first javelin). The manuscript's parameter table (Table 1 in v3) had `v_wind − ṙ`, which would give α ≈ 180° in still air. This was corrected in v4.

### 3c. Sign of `d_CP` — **sign error confirmed in all three force routines**

This is the most important finding.

The centre of pressure (CP) is at the geometric centre (L/2 = 1.31 m from the tip), while the COM is at 0.936 m from the tip. The CP is therefore **0.374 m behind the COM** (toward the tail). In the body frame (z = COM → tip), the CP position is **z = −0.374 m**. The code was using `z = +0.374 m` in all three force/moment routines — `javelin_class.py`, `equations_6dof.py`, and `aerodynamics.py` — placing the CP *ahead* of the COM and making the pitching moment destabilising.

**After the fix:** the moment is restoring (nose‑down for α > 0). However, with the CP fixed at L/2 the restoring moment is quite small (≈ −0.03 N·m at α = 8°, V₀ = 30 m/s), and the angle of attack still grows during flight because gravity rotates the velocity vector faster than the aerodynamics can reorient the axis. The optimiser compensates by picking a **negative** initial α — a non‑physical result that disappears only when an α‑dependent CP position is used (see item 7 below).

### 3d. Comparison with literature

The optimum from the corrected model (θ* ≈ 44.5°, α* ≈ −7°, R* ≈ 70 m at V₀ = 30 m/s) is not directly comparable to elite throwing data because the **negative α is an artefact of the fixed‑CP model**. The literature (Jiang & Zhou 2014, Chiu 2009, Best et al. 1995) consistently reports positive optimal α in the range 5°–12°. Achieving that in our model requires an α‑dependent CP position, which is the next development priority.

---

## 4. Release speed of 30 m/s and optimisation vs. V₀

**Implemented.**

- The default release speed is now **30 m/s** (was 22 m/s). All figures, tables, and the usage example have been updated.
- A new script `scripts/optimize_vs_v0.py` sweeps V₀ from 24 to 34 m/s (step 1 m/s) and reports the optimal (θ*, α*, R*) at each speed.
- A sensitivity analysis of the release height (1.8–2.2 m) at V₀ = 30 m/s is also included.

The quantitative question "does the optimal release configuration depend on release speed?" is addressed in the manuscript's new §6.5. Within the current model the optimum shifts by only a few degrees across the 24–34 m/s band, consistent with the expectation that coaching advice on angles transfers across athlete levels.

---

## 5. Pitch/sideslip decomposition

**Implemented — and it was not hard.**

The new method `Javelin.pitch_sideslip_decomposition(wind_velocity)` returns `(α_pitch, β_sideslip, α_total)`. The pitch plane is defined as the vertical plane containing the javelin axis; the sideslip component measures lateral flow. The identity `cos(α_total) = cos(α_pitch) · cos(β_sideslip)` is verified by automated tests across random orientations.

The implementation, test suite, and manuscript section (§5.5) are in place. The force model still uses α_total (because the javelin is axisymmetric), but the decomposition is available for comparison with wind‑tunnel data and for future models that treat pitch and sideslip separately.

---

## 6. Other javelin types and women's javelin

A detailed planning document (`Doc/next_paper_notes.md`) surveys:

1. **Regulatory data** (mass, length, COM range) from World Athletics for both men's and women's javelins.
2. **Inertial data** — what needs measuring (radius profile, wall thickness, I∥ via torsion pendulum).
3. **Aerodynamic data** — what exists and what is missing: the González‑Martínez (2019) CFD paper provides CD(α), CL(α) and COP(α) for both sexes; the polynomial fits are 4th‑order with R² ≈ 0.99 but could not be digitised from the published figures in this pass. The code structure (`aerodynamic_models.py`) is ready to receive them.
4. The women's javelin coefficients from Best & Bartlett (1987) are in the bibliography but not yet used in the model — this is a straightforward addition once the curves are available.

---

## 7. Current limitations and next steps

The CP sign fix was essential and explains the overflow warnings, but it also exposed a deeper limitation: **a fixed CP at L/2 does not produce enough restoring moment to make the flight physically realistic.** Two lines of improvement are planned:

1. **α‑dependent CP position** — digitise the COP(α) curves from González‑Martínez et al. (2019) or Seo et al. (2023). The latter shows that the pitching moment *changes sign* below α ≈ 12° (nose‑up at low α), which is exactly what a real javelin needs for stable flight.
2. **Separate pitch/sideslip coefficient sets** — the current total‑α model cannot distinguish cross‑wind from head‑wind effects at the same α magnitude, which is the source of the residual range asymmetry.

All code changes, test results, and the updated manuscript (v4) are in the repository. A detailed changelog (`CHANGELOG.md`) documents every modification and its numerical effect.

---

Thank you again for the careful review. These corrections have substantially improved the code's numerical robustness and exposed the model's real limitation, which now has a clear resolution path.
