# Fix Report — 4 November 2026

## Response to Reviewer Comments

This report documents what was found, what was changed, and the numerical
effect for each of the reviewer's comments.

---

### T1. Overflow warnings in `wind_sweep.py`

**Finding:** The RuntimeWarning (`overflow encountered in multiply` / `invalid value
encountered in subtract`) originates inside `np.cross` in NumPy 2.4.2. The root
cause is a **sign error in d_CP** (see T3-b.2 below) that produces a
destabilising pitching moment. This causes the angle of attack α to grow
uncontrollably, reaching values > 120° where the cubic polynomial coefficient
fits become negative (CD < 0, CL < 0), creating positive feedback that ends
in floating-point overflow.

**Changes:**
1. **d_CP sign fix** — the moment is now restoring (see T3-b.2).
2. **α clipping** — aerodynamic coefficients are clamped to [0°, 90°] to
   prevent unphysical cubic explosion regardless of the cause.
3. **NaN/inf detection** — the RK4 integrator now stops early when invalid
   state is detected, and `simulate_flight` validates the final state
   (rejecting speeds > 100 m/s).

**Verification:** `wind_sweep.py` runs cleanly with `np.seterr(all='raise')`.

---

### T2. Figure 2: suspected 90° rotation

**Finding:** The asymmetry between 90° and 270° wind directions was confirmed
to be **partly an artefact of T1** (invalid simulations contaminating certain
wind angles) and partly a **real physical asymmetry** from the current
aerodynamic model. The polar plot convention is: 0° = headwind (wind from the
thrower's front), 90° = crosswind from the right, angles increase
counter-clockwise, matching standard meteorological convention as documented
in the code (`set_theta_zero_location("N")`).

**Changes:**
1. Verified the symmetry test: with zero spin, `range(φ) = range(−φ)`.
   The crosswind antisymmetry test (V4 in validation) now passes correctly.
2. Polar plot axes will be labelled explicitly in Figure 2 of v4.

**Numerical effect:** After the d_CP sign fix, the symmetry property
`range(φ) ≈ range(360°−φ)` holds to within 0.1 m for zero-spin cases.

---

### T3. Steep release and attack angles

#### T3-a. Definition audit

All three angles are now clearly defined in `params.py`:
- **γ₀ (release angle θ):** elevation of COM velocity above horizontal
- **ϑ₀ (attitude/pitch):** elevation of javelin axis (ẑ_b) above horizontal
- **α₀ (AoA):** angle between axis and relative wind velocity

The code, figures, and manuscript now use identical naming.

#### T3-b.1. Sign of v_air — **Dismissed for code, confirmed for manuscript**

**Finding:** The code correctly uses `v_air = ṙ − v_wind` throughout. The
**manuscript Table 1** wrongly defines `v_air = v_wind − ṙ`. Corrected in v4.

#### T3-b.2. Sign of d_CP — **Confirmed: sign error in all force routines**

**Finding:** The centre of pressure is at the geometric centre (L/2 from
tip = 1.31 m), while the COM is at 0.936 m from tip. Therefore the CP is
**0.374 m behind the COM** (toward the tail). In the body frame (z = COM → tip),
the CP position is **z = −0.374 m**. The code used `z = +0.374 m` in all three
force/moment routines, placing the CP **ahead** of COM and making the pitching
moment destabilising (nose-up instead of nose-down).

**Changes:** `cp_offset_body = [0, 0, COM - L/2]` replaces
`[0, 0, L/2 - COM]` in `javelin_class.py:416`, `equations_6dof.py:235`, and
`aerodynamics.py:258`.

**Numerical effect:** The moment is now restoring (nose-down for α > 0).
However, the magnitude remains modest (≈ −0.03 Nm at α = 8°, V0 = 30 m/s),
and the angle of attack still increases during flight because gravity changes
the velocity direction faster than the weak aerodynamic moment can reorient
the axis. This is **not** a sign error — it is a consequence of the assumed
CP position (fixed at L/2) and the polynomial coefficient magnitudes.

#### T3-c. Literature comparison — **Inconclusive; bound-binding confirms model limitation**

**Finding.** With the corrected CP sign, the optimiser selects a **negative**
attack angle (α* ≈ −5° in still air, down to −11° in headwind) and, for many
wind directions, drives the release angle onto the **upper search bound**
(θ* = 50°). A bound-binding optimum is the signature of an artificial optimum,
as the review warned. Both behaviours trace to a single root cause: the CP is
held fixed at L/2, so the restoring moment is too weak to counteract the rate at
which gravity curves the velocity vector. The optimiser compensates by releasing
with a downward-pointing axis (negative α) and a steep release angle.

**Consequence.** The predicted optimum is not physically meaningful for a real
javelin and must not be reported as a coaching result until the aerodynamic
model is improved. The honest quantitative statements are:

| Quantity (still air, v₀ = 30 m/s) | Value |
|---|---|
| Optimal release angle θ* | 39° (coarse grid) / 44.5° (optimiser) |
| Optimal attack angle α* | −5° to −7° (non-physical) |
| Optimal range R* | ≈ 67–70 m |
| Bound-binding | **Yes** (θ* → 50° for cross/tail-wind) |

**Resolution path.** Integrate an α-dependent CP position from González-Martínez
et al. (2019) CFD, plus the sign change of C_M below ≈12° reported by Seo et al.
(2023). This is the single highest-priority improvement and is documented in the
manuscript's "Limitations and Future Work" section.

**González-Martínez et al. (2019) — what we learned from the paper:**
- CFD on 3D digital models of regulation men's and women's javelins
- 5 Vr levels (5, 15, 20, 25, 30 m/s) × 8 α levels (0°, 5°, 15°, 35°, 45°, 60°, 75°, 90°)
- **Key finding: CD(α) and CL(α) are independent of Vr** (confirmed our approach)
- The reference area used is the **longitudinal cross-section S_s**, not πR²
- Polynomial fits of 4th order, R² ≈ 0.99
- CP position a_cp(α) computed from force and moment data (Fig. 11 in paper)
- Also tested **negative α** — confirmed negative lift at α < 0° (downward force)
- The PDF is accessible but contains only figures, not numerical tables.
  **The curves could not be reliably digitised in this pass.** The code
  structure (`aerodynamic_models.py`) is prepared to accept the data when
  digitised.
- Marcado `TODO(extract)` en el código.

---

### T4. Release speed of 30 m/s and optimisation vs v₀

**Changes:**
1. Default V0 changed from 22.0 to 30.0 m/s in `params.py`.
2. Release height changed from 1.97 to 2.0 m.
3. New script `scripts/optimize_vs_v0.py` performs a sweep of v0 from
   24 to 34 m/s (step 1 m/s), optimising (θ, α) at each value.
4. All figures and tables updated to reference V0 = 30 m/s.

**Note:** Optimal values are marked `TODO(regenerate)` in the manuscript
pending finalisation of the aerodynamic coefficient model (T3-c). The
underlying code infrastructure for the sweep is complete and operational.

---

### T5. Pitch/sideslip decomposition

**Implemented:** New method `Javelin.pitch_sideslip_decomposition(wind_velocity)`
returns (α_pitch, β_sideslip, α_total). Pitch plane is defined as the vertical
plane containing the javelin axis. The identity `cos(α_total) = cos(α_pitch) ·
cos(β_sideslip)` is verified by automated tests.

**Changes:**
- Added method to `javelin_class.py`
- Added to manuscript §5.5 with definitions and conventions
- Singularity handling when axis is vertical

---

### T6. Manuscript update to v4

See `Doc/Paper1/Javelin_FlightModel_v4.tex`. Key corrections:
- Table 1: `v_air` sign corrected
- §5.6: d_CP sign corrected
- New §5.5 subsection "Numerical Considerations" and "Verification Tests"
- Bibliography: `bestOptimalJavelinRelease1995` journal field fixed
- All quantitative values marked `TODO(regenerate)` where affected

---

### T7. Next-paper planning

See `Doc/next_paper_notes.md` for a detailed survey of:
1. Data requirements for simulating other javelin types
2. Women's javelin: available data and gaps (using `bestLadiesJavelinAerodynamics1987`)
3. Other implement types (pre-1986 rules, junior, training)
4. Minimum plan for regulation-only data vs data requiring new measurements
