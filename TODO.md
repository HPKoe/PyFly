# TODO — PyFly

Findings from the code review of 2026-12-21 (branch `generalization`), updated with the detailed five-part review
(physics, numerics, data pipeline, manuscript, tests) and the earlier analyses of 2026-12-20.

- Test status: 325 passed, 1 xfailed, 1 failed (`.venv`, Python 3.14). Coverage 76%.
- **[V]** = reproduced independently in a second check. Unmarked items come from a single review pass: confirm before fixing.
- **Hold manuscript v6** until Priority 1 is done and the results are regenerated.

**Status 2026-12-21 (end of the generalization work):** every box was checked against the code; ticked boxes are done or obsolete.  Still open and needing the owner:
the original Best, Bartlett & Sawyer (1995) paper is now in `literatur/` (2026-12-28): the polynomials are not from it, see L12–L14 (drag constant 0.077 in González-Martínez 2019 against 0.0077 here still open);
the World Athletics rulebook (javelin rules TR38 now in `literatur/` and used for the men's shell; still open: discus sector and circle, 2025 women's javelin change);
the origin of `REFERENCE_AREA = 0.04725`; whether release speed should fall with angle by default;
a new package name (`pyfly` is taken on PyPI); an `import javelin` compatibility layer;
tracking `.idea/`, `.mimocode/`, `opencode.json`, the pptx and the orphaned figures; rewriting the git history to drop `DataCSV/`.
Standard javelin model since 2026-12-30: `best1995_a86`, women `best1995_a91` (owner's decision; before: `bestbartlett1988` from 2026-12-26, `hubbard1987` from 2026-12-21). All results regenerated. Manuscript v6 is still written for `hubbard1987` and has not been regenerated.

**Terms**

| Term | Meaning |
|---|---|
| θ (theta) | Release angle: direction of flight above the horizontal |
| α (alpha) | Angle of attack: angle between the javelin and the airflow, positive with the nose above it |
| θ*, α* | Angles that give the longest throw |
| COM / CP | Centre of mass / centre of pressure (where the air forces act) |
| Pitch rate | How fast the nose rises or drops |
| Axial spin | Rotation around the javelin's long axis |
| 6-DOF | Simulation with full 3D position and rotation |
| dt | Time step of the simulation |

## Open questions (blocking)

- [x] **What do the `NOFI` and `AWX` columns in `DataCSV/` mean?** Assumed: `NOFI` = not filtered, `AWX` = release time ("Abwurf"). The data fits both, but nothing in the repo documents them. Ask the data supplier before regenerating athlete results. *Dropped, see G5: the athlete study will be deleted.* — *obsolete: the code was deleted with the athlete study (G5)*
- [x] **Which side does a 90° crosswind come from?** `params.py:14` says from the right; `wind_symmetry.py:27` blows toward +Z (the thrower's right), so from the left. Tests exist for both conventions, and `test_no_nan.py:72` even treats 0° as a tailwind.
- [ ] **Where does `REFERENCE_AREA = 0.04725` come from?** *Lead (2026-12-29, L17): Chiu (2009) quotes a lateral drag area S_p = 0.04738 m² of the men's javelin from Soong (1982), 0.3% from 0.04725; get Soong (1982) to confirm.* The comment (`params.py:36-49`) quotes 25 mm × 2.7/2, which is 0.03375 m²; 0.04725 needs 35 mm. The planform area of the modelled javelins is 0.0610 m² (men) and 0.0459 m² (women). *Literature check:* with this area the forces have the right order of magnitude, so it belongs with the current polynomials. Using the frontal area (about 0.00049 m²) would make them roughly 100 times too small. The origin is still unknown.
- [ ] **Not checked against the primary sources:** the C_D/C_L polynomials against the original Best et al. (1995) paper, and the World Athletics shaft-taper limits. *Checked 2026-12-28: the polynomials are González-Martínez (2019), not Best et al. (1995), see L12; the TR38 taper limits are in `segments.tr38_violations`.*

---

## Priority 1 — Affects published results

### 1.1 [V] Optimizer gets stuck on its search grid; the 45° optimum is an artefact

- [x] Fix the refinement step in `src/javelin/optimization/range_optimizer.py:116-130`

**What happens.** `maximize_range` works in two steps: it tries every θ/α combination on a grid (5° steps for the published results), then L-BFGS-B is meant to refine the best grid point. The second step often does nothing: it moves α by about 0.000005° and stops. The "optimum" is then just the best grid point. In the CSV this shows as θ = 45.000001° and α = 0.000005°.

**Why.** L-BFGS-B estimates the slope by moving each angle by about 1e-8°. Range is not smooth at that scale: it has millimetre-size ripple from the time stepping, and a kink at α = 0 (see 1.8). The estimated slope is meaningless and the search stops. It usually still returns `success=True`, so the flag does not reveal the problem.

**Evidence.** Nelder-Mead on the same model finds better throws:

| v0 [m/s] | Published θ* | Better θ* | Range gain |
|---|---|---|---|
| 24 | 40.0° | 41.9° | +0.14 m |
| 27 | 42.8° | 42.7° | +0.13 m |
| 30 | 45.0° | 43.2° | +0.18 m |
| 34 | 45.0° | 43.5° | +0.16 m |

A plain scan at 30 m/s and α = 0 shows the same without any optimizer: 91.37 m at 43.2°, 91.20 m at 45°.

**Effect on results.**
- The 40° and 45° plateaus and the jump between them are not real; θ* rises smoothly from about 42° to 43.5°.
- The still-air reference is 0.18 m too low, so all wind differences shift: headwind gain +0.18 → about +0.02 m, crosswind cost -1.73 → about -1.92 m.
- The men/women gap shrinks from 0.19 m to about 0.07 m.
- Single wind rows are not converged: φ = 180° (90.95 m) lies below both neighbours (91.04 m); the converged tailwind value is about 91.11 m.

**Fix.** Use Nelder-Mead or Powell from several starting points on a finer grid, and never return less than the grid best.
**Check.** Refined range ≥ grid range; θ*(v0) changes smoothly; different starting grids give the same optimum.

### 1.2 [V] Athlete release speed and angle come from distorted marker data

*Dropped, see G5: the athlete study will be deleted.*

- [x] Fix the release state in `src/javelin/data/processor.py:89-94, 123-131, 147-167, 183` (after the open question on `NOFI`/`AWX`) — *obsolete: the code was deleted with the athlete study (G5)*

**What happens.** The processor calculates release speed from the columns `CG_JAV*` and `JAV_F*`, which appear to be low-pass filtered. Such a filter rounds off sudden changes, and release is a sudden change: strong acceleration stops within a few frames. The filtered track is therefore too slow around release.

**Evidence.**
- The javelin is rigid, so its two markers must stay 1.30 m apart. In the `NOFI` columns they do. In the filtered columns the distance shrinks to 1.06–1.16 m by the end of 27 of 28 files, and grows to 1.57 m in `MV_03`.
- After release the filtered vertical acceleration averages about -69 m/s². Free flight should give about -9.8 m/s².
- Mean of 28 files, refitted from the `NOFI` markers:

| | Current code | `NOFI` markers |
|---|---|---|
| Release speed | 21.08 m/s | 22.88 m/s |
| Release angle | 34.4° | 32.4° |

**Second cause: the release instant.** The code takes release (T2) as the last zero of the vertical acceleration after its peak, which is where vertical speed is highest. That is not the moment the hand lets go. It differs from the `AWX` time by -14 to +21 ms.

**Effect on results.** All athlete statistics and simulated ranges. The largest single change is `AH_03`: 21.9 → 25.9 m/s. The legacy code has the same flaw.

**Fix.** Fit a ballistic curve (gravity fixed) to the `NOFI` markers after `AWX`, and take speed and angle from the fit.
**Caution.** `AH_03`, `JV_02`, `JV_03`, `TR_01` and `TR_03` have only 6–7 usable frames after release, so their values are the least certain.

### 1.3 [V] Pitch rate is passed to the simulator as spin, in the wrong unit

*The processor and athlete parts are dropped, see G5.*

- [x] Fix `processor.py:142, 189, 232, 293` and `analysis/athlete_validation.py:57, 62`

**What happens.** `omega = np.gradient(attack_angle, dt)` is how fast the javelin's nose rises or drops (pitch rate), in degrees per second. The simulator receives it as `omega_axial`, the rotation around the long axis (spin), in radians per second. Both the axis and the unit are wrong.

**Why nobody noticed.** The javelin is so thin that spin hardly affects its flight: setting the value to 0 changes range by less than 0.01 m.

**Effect on results.** The real pitch rate is dropped. Applied correctly, it changes range by about -0.49 m on average and -2.25 m for `JN_03`. Manuscript v6 line 520 says "the measured axial spin is passed to the flight model", but spin is never measured or calculated.

**Fix.** Convert to rad/s, rename it `pitch_rate`, add a pitch-rate input to `simulate_release` and correct the text.
**Side effect.** The 2 m limit in `test_athlete_validation.py` was set using the wrong input and will need about 3 m.

### 1.4 [V] `impact_attitude_deg` reports the wrong angle

- [x] Fix `src/javelin/dynamics/flight.py:249-257`

**What happens.** The code calculates `arcsin(z_b · v_horizontal)`. The dot product of the javelin axis with the horizontal direction is the *cosine* of its angle to the horizontal, so `arcsin` returns 90° minus the angle. The sign is lost as well, so a nose-down javelin looks nose-up.

**Evidence.** For a 30 m/s throw at θ = 36°, α = +5° it reports +48.97°; the javelin really points down at -41.03°. The time series in `phase4_profile_athlete.csv` ends at -41.04°.

**Effect on results.** Wrong column in `results/optimal_vs_v0.csv` and `results/phase4_diagnostic.csv`. No use of it was found in the LaTeX files. Trajectories are not affected.

**Fix.** `np.degrees(np.arcsin(z_b[UP]))`.
**Check.** The value matches the last `attitude_deg` of the time series and is negative for a nose-first landing.

### 1.5 [V] `alpha_pitch_deg` has the wrong sign

- [x] Fix `physics/javelin_class.py:413-430` and the copy in `scripts/_phase4_profile.py`

**What happens.** By the project's convention, α is positive when the nose points above the direction of flight. `pitch_sideslip_decomposition` builds its reference axis as `z_b × up` instead of `up × z_b`, which points the other way and flips the sign.

**Evidence.** A throw released at α = +5° is stored as -5.0° in the first row of `results/phase4_profile_athlete.csv`.

**Effect on results.** Wrong sign in the published time series and any plot of it. The forces use the total angle, so trajectories are not affected. This also answers a TODO(confirm) in v6.

**Fix.** Swap the cross product, and make the script call the class method instead of repeating the formula.

### 1.6 [V] Tip distance is measured with the wrong javelin

- [x] Fix `src/javelin/dynamics/flight.py:242-243`

**What happens.** `simulate_release` can simulate any javelin through `shell=`, and the flight itself uses that javelin. The position of the tip at landing is then calculated from `params.COM_FROM_TIP` and `params.LENGTH`, which always describe the standard men's javelin.

**Effect on results.** 1–4 cm error in the length and COM sweeps (`property_sensitivity.csv`), and about 9 cm too long for the women's javelin (`mens_womens_flights.csv`). `tip_first` uses the same wrong values.

**Fix.** Use `jav.com_from_front` and `jav.length`.
**Check.** With a women's javelin, the lower end must be at ground height at impact.

### 1.7 [V] The height sweep does not optimise for each height

- [x] Fix `range_optimizer.py:27` and `scripts/optimize_vs_v0.py:104-124` (audit Finding D, only half fixed)

**What happens.** `maximize_range` has no height input; it always uses the fixed value `_RELEASE_HEIGHT = 2.0`. `run_height_sweep` therefore finds the optimum for 2.0 m every time and then simulates that same throw from each height.

**Effect on results.** The distances do change with height, but the `theta_opt` and `alpha_opt` columns are the same for all heights. The table looks as if the best angles do not depend on height, although this was never calculated.

**Fix.** Add `release_height` (default `params.RELEASE_HEIGHT`) to `maximize_range` and `_compute_range_single`, and pass each height through.

### 1.8 [V] Lift jumps when the angle of attack crosses zero

- [x] Choose a continuous lift formula in `params.py` / `aerodynamics.py` and document it in the manuscript

**What happens.** A symmetric body aligned with the airflow should have no lift. The fitted formula is evaluated at α + 5°, so it gives C_L(0) = 0.0106 for men and 0.0154 for women. The lift direction depends on which side of the airflow the nose is on. When the nose crosses zero, lift switches suddenly from +0.27 N to -0.27 N (men, 30 m/s) instead of passing through zero.

**Effect on results.** A small kink in range exactly at α = 0, where the still-air optimum lies (at θ = 40°: 90.85 m at α = 0°, 90.80 m at -0.5°, 90.81 m at +0.5°). It probably contributes to the optimizer problem (1.1) and makes the time-step error irregular.

**Fix (decision needed).** For example, subtract C_L(0), or blend the formula to zero over the first few degrees. Either changes the results slightly.

### 1.9 `range_6dof` from the data processor is wrong for several reasons

*Dropped, see G5: the athlete study will be deleted.*

- [x] Fix `src/javelin/data/processor.py:271-308` — *obsolete: the code was deleted with the athlete study (G5)*

1. **The release angle is counted twice (lines 282-285).** `attack_angle` is actually the javelin's angle above the horizontal, not its angle to the flight direction. The code adds it to θ. `AH_03` therefore starts pointing 71° upward (34° + 37°) instead of 37°.
2. **[V] Different landing rule.** The flight ends when the centre of mass reaches the ground, not when the tip touches, and `validate_flight` is not called.
3. **Failures are hidden (lines 233-234, 308).** If the simulation fails, the simple parabola range (or 0.0) is returned as the 6-DOF result, without a warning.
4. **Mass.** The `mass` input is ignored in the simulation. The default of 0.814 kg differs from the modelled 0.8006 kg, and the CSV files record 0.833/0.836 kg.

**Effect on results.** The mean is 38.9 m, against 44.9 m from `athlete_validation.py` for the same throws. `athlete_validation.py` avoids error 1; the processor does not.

**Fix.** Call `simulate_release` in the same way as `athlete_validation.py`, rename `attack_angle` to `axis_elevation`, and report failures.

### 1.10 Regenerate the results

- [x] **First pin numpy and scipy.** Some optimizer rows differ in the current `.venv` although `src/` has not changed since commit 6289498 (v0 = 27 m/s: 42.8° in the CSV, 45.0° recalculated). Likely cause, not confirmed: scipy 1.18.1 / numpy 2.5.5 are installed, 1.17.1 / 2.4.2 are pinned. Record the versions in the CSV headers.
- [x] **Then regenerate everything**: `results/*.csv`, tables, figures, manuscript, `tests/fixtures/reference_results.json`, and `Doc/athlete_results.csv` (outdated for all 28 files). There is no corrected `angular_velocity_study.csv` yet.

### 1.11 The model pushes the nose down far too strongly (literature check)

*Do this before 1.10: it changes every simulated result.*

- [x] Get Best, Bartlett & Sawyer (1995), "Optimal javelin release", J. Appl. Biomech. The C_D/C_L polynomials are attributed to it and it contains measured moments for the current men's javelin. — *in `literatur/` since 2026-12-28; follow-up in L12–L14*
- [x] Replace the fixed centre of pressure (`params.py`, `CP_OFFSET`; `equations_6dof.py:174`; `aerodynamics.py`) with a pitching-moment curve that depends on α (build it with the general interface in G2)
- [x] Correct the drag near α = 0° and the lift at small α (`params.py`) — *done by making the measured `hubbard1987` the standard (owner's decision); the polynomials remain as `best1995`*
- [ ] Decide whether release speed should fall with release angle (see below)

**What happens.** The air forces act at the javelin's geometric centre, a fixed 37 cm behind the COM. Published distances are 1–26 cm, and most papers say the CP moves with α. The nose therefore drops too early, and the javelin never reaches the large α that gives lift late in the flight.

**Evidence.** Literature values were read by eye from figures, so they are approximate. Forces at 30.48 m/s:

| | Model | Literature |
|---|---|---|
| Nose-down moment at α = 10° | 0.64 N·m | 0.06 N·m (Hubbard & Alaways 1987) |
| Nose-down moment at α = 30° | 2.87 N·m | 0.90 N·m (same) |
| Drag area at α = 0° | 3.6 cm² | about 9 cm² (Blocken 2024) |
| Lift area at α = 5° | 14.9 cm² | 5–7 cm² (Hubbard 1987, Blocken 2024) |

- Three throws published by Hubbard & Alaways (69.9, 67.7 and 103.9 m) come out at 61.4, 59.2 and 89.1 m with the model's coefficients. With their own curves the same test calculation gives 70.0, 67.7 and 104.5 m.
- In the model's best throw at 30 m/s, α never exceeds 6°. Published simulations reach about 25–37°.

**Effect on results.** Best release at 30 m/s, from the same test calculation:

| Coefficients | Constant release speed | Speed falls 0.127 m/s per degree |
|---|---|---|
| Current model | 43°, 91 m | 36°, 88 m |
| Hubbard & Alaways 1987 | 36°, 100 m | 30°, 102 m |

The speed–angle relation was measured by Red & Zogaib (1977) and is used by Hubbard. The optimizer keeps the speed constant.

**What is still uncertain.**

- The sources disagree. Hubbard's moment curve is an estimate (±30%), not a measurement. Seo & Kobayashi (2020) simulate a best throw of only 92 m at 30 m/s.
- Seo (2023) measured a slight nose-*up* moment below about 12°, but on a women's javelin. Combined with Blocken's forces, that moment makes 19 of the 28 recorded throws invalid in the test calculation. It should not be used unchanged for the men's javelin.
- With Hubbard's curves all 28 recorded throws stay valid, and their mean range rises from 44.4 to 45.8 m.

**Fix.** Add the moment curve as a selectable model first, compare it with the current one, and change the default only after checking Best et al. (1995). Afterwards, reproduce the three Hubbard throws as a regression test.

## Priority 2 — Manuscript v6

- [x] Rewrite the 45° optimum, the plateaus, the "three zones" and the wind-gain claims in the abstract, results and conclusions.
- [x] *(dropped, see G5)* "28 athletes" appears to be 28 throws by 10 people (file prefixes). Correct the wording and the statistics (repeated throws are not independent); reconsider "elite" at about 19–23 m/s. — *obsolete (G5)*
- [x] *(dropped, see G5)* Compare COM range with COM range. The +0.6% figure mixes tip distance with COM distance. **[V]** Like for like, aerodynamics adds about +0.41 ± 0.46 m with the current release states. — *obsolete (G5)*
- [x] Line 448: says invalid flights are rejected during optimisation; `_compute_range_single` never checks validity. Fix the code or the text.
- [x] Lines 424, 482: the stated 2e-3 m time-step criterion is not tested and not met at dt = 0.02; the optimizer's dt is never stated.
- [x] Lines ~930-935: the length sweep also moves COM and I_perp, so d_CP is 0.386 m, not 0.414 m.
- [x] Lines 1057-1058: "relative difference does not depend on range" conflicts with r = -0.56.
- [x] Lines 609, 748: the "0.01 m flatness" evidence is a rounding difference, and the wind baseline is the dt = 0.02 optimum, not the reference stated.
- [x] Line 208: "strongly oblate" should be "prolate". Print the C_D/C_L polynomials (all four are cubic, with C_L evaluated at α+5).
- [x] Mass elasticity is 0.008, not 0.009; the COM/mass factor is about 7–7.6, not 6–7. — *elasticities recomputed for the standard model*
- [ ] Line 207: check the mass and COM limits against the World Athletics rulebook (men: likely a 0.800 kg minimum; women's COM: likely 0.80–0.92 m, not 0.80–0.95 m as in `segments.py` and `test_hollow_shell.py:79`).
- [x] Use `\input{tables/...}` as v5 does; v6 hardcodes every table. Port v5's traceability map, and resolve the 6 TODO(confirm) items and the code/data availability placeholder. — *three TODO(confirm) items remain: A_ref, Best 1995, rulebook*
- [x] Limitations: add the lift jump at α = 0, the ignored pitch rate and sideslip, the number of athletes, the size of the missing pitch damping (estimated 1–1.5 m of range), which also overstates the later α swings by about 2–3×, and the generous 0–90° validity range (C_L(90°) ≈ 0.5, where a slender body should be near 0).

- [x] The "literature release combination" of 36°/8° (line 552) cites Best et al. (1995). Maheras (2013) gives that paper's optima as 32°/−4.2° and 33°/−5.5°. Check the original and correct the text and the comparison built on it.
- [x] `SportMech.bib`, `hubbard1984javelin`: the second author is H. J. Rust, not L. W. Alaways, and the pages are 406–408, not 406–412.
- [x] Rewrite the optimum, wind and sensitivity results after 1.11.

## Priority 3 — Other code problems

### Simulation and optimizer

- [x] **Time step too large for spinning javelins** — `range_optimizer.py:44`, `wind_sweep.py:169`
  - *Problem:* both use steps of 0.02 s. At 100 rad/s the javelin turns 2 rad (115°) per step, too much for the solver to follow.
  - *Evidence:* the correct range is 91.20 m at every spin rate below, but dt = 0.02 gives 92.3 m at 50 rad/s, 97.4 m at 100 rad/s and 11.0 m at 150 rad/s.
  - *Effect:* the angular-velocity study (RQ4) is unreliable from about 30 rad/s, and the benefit of spin it shows is a numerical error. Check V5 ("spin coupling") passes because of this error: it sees -0.93 m, the real effect is +0.03 m. Published v6 results do not vary spin. Without spin the error was at most 15 mm in the cases tested.
  - *Fix:* choose dt so that spin × dt stays below about 0.25, or use the adaptive solver.

- [x] **[V] Maximum angle of attack ignores the wind** — `flight.py:201-212, 263-277`
  - *Problem:* the angle of attack is the angle between the javelin and the *air* flow. `alpha_max_deg` uses the speed over the ground instead. The forces themselves are calculated correctly.
  - *Evidence:* 5 m/s tailwind: 19.3° reported, 13.4° correct. 5 m/s crosswind (θ = 35°, α = 0°): 20.1° reported, 9.5° correct.
  - *Effect:* `validate_flight` compares the wrong angle with its 90° limit and can reject valid flights in strong wind.
  - *Fix:* subtract the wind velocity before calculating the angle.

- [x] **The optimizer accepts invalid flights** — `range_optimizer.py:48-49, 122`
  - *Problem:* it only checks that range is positive. Tail-first landings and angles above 90° can win. The manuscript says such flights are rejected.
  - *Evidence:* at 20 m/s with a 10 m/s tailwind, the best grid point is an invalid flight. The published 30 m/s results are not affected.
  - *Fix:* return -1 when `out_of_validity` is set (after fixing the wind problem above).

- [x] **The search grid can leave its limits** — `range_optimizer.py:92-95`
  - `np.arange(lo, hi + step, step)` overshoots when the step does not divide the range: a 3° step for α reaches 27° with a limit of 25°. The 1° and 5° steps in use are fine.

- [x] **Errors are swallowed** — `range_optimizer.py:50`
  - `except Exception: return -1.0` makes a programming error look like a failed throw. It also hides overflows from the check in `wind_sweep.py:343-353`. Catch only expected numerical errors.

- [x] **The adaptive solver reports a landing that never happened** — `integrator.py:268-295`
  - If the time limit is reached in mid-air, the last position is returned as impact with `success=True`. With a 1 s limit it reports a range of 24.3 m; RK4 correctly reports failure. Only a test uses this path today.
  - Additional events passed by the caller are ignored by RK4 and reported as ground impact by the adaptive solver.

- [x] **Misleading failure message** — `integrator.py:71-72, 222`
  - When the calculation breaks down (NaN), the trajectory is cut off before the bad value, so the message reads "no ground impact detected" instead of "invalid state".

- [x] **`ground_reference` is not checked** — `flight.py`
  - A misspelled value silently behaves like `"com"`. `"none"` lets the javelin fall far below ground and still counts as valid. `"com"` reports a tip distance although the tip is already underground (88.61 m instead of 87.88 m). Raise an error for unknown values.

- [x] **`validate_flight` does not do everything it documents** — `flight.py`
  - Condition 4 (`alpha_max_deg` must be defined) is not enforced, and the "nose pointing upward" check only triggers when "tail-first" already has.

- [x] **`compute_state_derivative` changes its input** — `equations_6dof.py`
  - It normalises the quaternion inside the caller's array, so calculating a derivative modifies the stored trajectory. It also does this *after* using the unnormalised quaternion for the force rotation. Normalise a copy first.

- [x] **Parameters that do nothing**
  - `omega_pitch` in `maximize_range`, `wind_velocity` in `compute_state_derivative`, `--include-spin` in `optimize_vs_v0.py`. A caller gets results without the effect they asked for, and no warning.

### Javelin class, aerodynamics, geometry

- [x] **Old sideways-lift bug is still in the class** — `javelin_class.py:482-486`
  - *Problem:* `Javelin.aerodynamic_forces` calculates the lift direction as `v × z_b`, which is perpendicular to the flight plane. Lift pushes sideways instead of up. This is audit Finding A, fixed in `aerodynamics.py` but not here.
  - *Effect:* the simulator does not use this method, but anyone calling it gets wrong forces.
  - *Fix:* delete it or call `aerodynamics.py`.

- [x] **[V] Pitch is reported as sideslip** — `javelin_class.py:315-364`
  - *Problem:* `angles_of_attack` treats Z as vertical, but Y is vertical in this project. Horizontal and vertical are swapped.
  - *Evidence:* a javelin pitched up by 5° with no sideways angle gives 5° of sideslip from `get_sideslip_angle`; it should be 0°. The total angle is correct.
  - *Effect:* not used by the simulator. A test hides the error (see Priority 4).

- [x] **Grip is in the wrong place** — `geometry/segments.py:25, 38`
  - *Problem:* the grip sits 2.24–2.40 m from the tip, close to the tail. The centre of mass is at 0.94 m, and the grip should be around it. There is also no shaft inside the modelled grip, only rubber.
  - *Effect:* small on range, larger on the published mass and inertia values. The model only reaches 0.80 kg because of this error: with a full shaft and the grip in the right place it weighs about 0.84 kg.
  - *Fix:* model the grip as a layer around a continuous shaft and adjust the wall thickness. About 1.9 mm (men) and 2.05 mm (women) gave 0.798 kg and 0.600 kg.
  - *Then:* the inertia sweep in `property_sensitivity.py` groups the grip with the tail, so it needs new grouping and search limits. Its -10% variant becomes extreme (tail density scaled by about 0.18); state this in the paper.

- [x] **[V] Mass and inertia are 0.5% too high** — `hollow_shell.py`
  - Each segment is cut into 200 slices, but the slice width is calculated for 199. One slice too many is added up (ratio 1.00503 for a plain tube). The correct mass of the modelled geometry is about 0.797 kg instead of 0.8006 kg. Use half weights for the first and last slice, or exact formulas.

- [x] **Two quaternion orders in use** — `transforms.py`, `javelin_class.py:48, 184`
  - The project stores quaternions as `[x, y, z, w]`. The `transforms.py` helpers and two docstrings use `[w, x, y, z]`. Passing the documented "no rotation" value `[1,0,0,0]` turns the javelin by 180°. `rotation_matrix_to_quaternion` also divides by zero for 180° rotations.

- [x] **`Javelin` overwrites the caller's data** — `javelin_class.py:77-78`
  - `np.asarray` does not copy arrays, so later updates of the javelin also change the caller's position and velocity arrays. Use `np.array(...)`.

- [x] **`roll_angle` turns the wrong way** — `javelin_class.py:165`
  - Positive values rotate against the right-hand rule. No effect on flight, because the javelin is round. Also: 3×3 orientations given as nested lists are rejected although the docstring allows them.

- [x] **Unfinished models return other data without saying so** — `aerodynamic_models.py`
  - Selecting `gonzalez2019` or `seo2023` silently gives the `best1995` values, so a comparison between models would show no difference. The file also limits α to 0–90° against project policy, and always uses the men's centre of pressure. Nothing imports it yet. Raise `NotImplementedError` for unfinished models.

- [x] **`moment_coefficient_men` leaves out drag** — `params.py`, `aerodynamics.py`
  - It uses lift only, while the simulator correctly includes lift and drag. The value is 3% too low at 5° and about 19% too low at 30°. The simulator does not use this function, and it exists twice.

- [x] **Dynamic pressure ignores the given air density** — `aerodynamics.py`, `compute_aerodynamic_state`
  - It always uses `DEFAULT_RHO`. The forces use the correct value; only the reported `q` is affected.

- [x] **Men's reference area is used for the women's javelin** — `params.py`, `flight.py:158`
  - The women's javelin is shorter and thinner. Scaling the area by its planform adds about 0.5 m to women's range.

- [x] **Drag becomes negative above about 121°** — `params.py`
  - Outside its valid range the formula would push the javelin forward. Such flights are flagged as invalid. Make sure none is used in a result.

- [x] `_quat_to_body_z` in `equations_6dof.py` is unused.

### Data processor

*Dropped, see G5: the athlete study will be deleted.*

- [x] **Potential energy is about 3× too high** — `processor.py:200-203` — *obsolete: the code was deleted with the athlete study (G5)*
  - *Problem:* it uses the release height above the ground (about 2 m) instead of how far the javelin rose during the throw. The docstring of `compute_energy_transfer` asks for the rise.
  - *Effect:* 15.8 J instead of 5.3 J on average; total work and mean power are about 6% too high.

- [x] **Sideways angle at release is dropped** — `processor.py:136-141`, `athlete_validation.py:52-54` — *obsolete: the code was deleted with the athlete study (G5)*
  - Only the up/down difference between javelin and flight direction is used (mean 2.45°). The full 3D angle averages 6.8°, and 19.6° for `MV_01`. The simulated throws start better aligned than the real ones.

- [x] **Throw direction is assumed** — `processor.py:222, 287` — *obsolete: the code was deleted with the athlete study (G5)*
  - All current files run toward -X, and `abs(vx)` hides this. A recording in the other direction would be accepted with left and right swapped.

- [x] **Start of acceleration (T1) depends on the recording** — `processor.py:160` — *obsolete: the code was deleted with the athlete study (G5)*
  - T1 is the first zero of the vertical acceleration in the file, so it changes with where the recording starts. This affects duration, distance, `a0` and mean power.

- [x] **Gaps would create false speeds** — `processor.py:99-130` — *obsolete: the code was deleted with the athlete study (G5)*
  - Invalid rows are removed, but the speed calculation still assumes equal time steps. No current file has a gap inside the recording.

- [x] *(dropped, see G5)* **Acceleration fit** — `acceleration.py:87` — *obsolete: the code was deleted with the athlete study (G5)*
  - The fit allows Ts later than Tp, which makes no sense physically and which the legacy code blocked. It does not happen in the current files. For `RK_03`, very different `a0`/`Ts` values fit equally well, so do not interpret them.

- [x] The `mass` docstring says "athlete + javelin"; it should be the javelin only. — *obsolete: the code was deleted with the athlete study (G5)*

- [x] **Pitch rate at release is probably distorted by javelin vibration** — `processor.py:147, 202-203` — *obsolete: the code was deleted with the athlete study (G5)*
  - *Problem:* the pitch rate is the slope of the tip-to-COM angle at a single moment. A thrown javelin vibrates at about 24 Hz, and this shows up as pitch rate.
  - *Evidence:* the 28 throws give −26 to +50°/s. Hubbard & Alaways (1989) report an error of about 6°/s even with a method that models the vibration.
  - *Fix:* fit flight and vibration together over a stretch of data after release, as in that paper. Until then, report results with zero pitch rate as well.

### Wind sweep script

- [x] **Resuming can return results for a different wind** — `wind_sweep.py:67-75, 297`
  - *Problem:* finished work is recognised by wind direction only. Running again with 10 m/s wind in the same folder does no calculation and returns the 5 m/s results.
  - Failed directions count as finished and are never repeated. An unreadable CSV counts as empty, but new rows are still added to it.
  - *Fix:* store wind speed, v0 and the model version with the results, and compare them before resuming.

- [x] **Angular-velocity output is mislabelled** — `wind_sweep.py:169, 500`
  - `tip_first` only says that the simulation finished. "Range" is the distance of the centre of mass, while the rest of the project uses tip distance, so the numbers cannot be compared.

- [x] **Weak self-checks** — `wind_sweep.py`
  - Check V2 is always true. The wind vector is written out by hand in 3 places instead of using `wind_velocity_from_direction`. The time step, time limit and grid are fixed in the script. The progress message never appears at 5° steps.

- [x] **Mirror check skips two directions** — `analysis/wind_symmetry.py`
  - 0° and 180° are their own mirror images and are skipped, although sideways drift should be zero there. The default tolerance of 1e-6 m fails for 26 pairs because of optimizer noise.

### Code structure
- [x] `wind_sweep.py` (674 lines) mixes the study, checkpointing, plotting and logging, and has its own flight setup (`simulate_flight_single`). Move it onto `simulate_release`; this changes the RQ4 numbers to tip distance.
- [x] Build the default javelin once in `params` instead of repeating `JavelinHollowShell(mens_competition_javelin())` across `src/` and `scripts/`.
- [x] Use `params.GRAVITY` instead of the hardcoded `9.81267` defaults. Same for the legacy mass default of 0.814 kg.
- [x] Drag and lift coefficients are defined in `params.py`, wrapped in `aerodynamics.py` and defined again in `aerodynamic_models.py`. Keep one definition.
- [x] Two generations of scripts overlap: `optimize_vs_v0.py` vs `_gen_optimal_vs_v0.py`, and `generate_figures.py` vs `_gen_article_figures.py`. Retire the older ones (`audit/phase0.py` still loads a script from `scripts/`).
- [x] Add a single runner (e.g. `scripts/regenerate_all.py`) for results → tables → figures, in the right order.
- [x] `visualization/` is not used by any script. **[V]** `plot_range_map` swaps the θ and α indices of its optimum marker (wrong position, or a crash on non-square grids). `plot_trajectory_3d` draws height (Y) on a horizontal axis.
- [x] Remove `physics/forces_moments.py` (only a docstring).
- [x] The `__init__.py` files export nothing, so every import needs the full module path.

## Priority 4 — Tests

### Errors the tests do not notice

25 errors were deliberately put into a copy of the code, one at a time. **10 were not detected:**

| Deliberate error | Why it goes unnoticed |
|---|---|
| Wrong centre-of-pressure sign in `aerodynamic_forces_and_moments` | Only checked to be non-zero |
| `tip_distance` returns the COM distance | No test compares it with the tip position |
| `impact_attitude_deg` always 0 | No test reads it (this is why 1.4 was missed) |
| Check for α > 90° switched off | No test of that branch |
| Optimizer ignores the wind | No optimizer test with wind |
| 6-DOF simulation in the processor always fails | The fallback hides it (see 1.9) |
| Processor time step 1/270 instead of 1/300 s | No test with known speeds |
| Adaptive solver without ground detection | Only checks `success` and range > 0 (see "landing that never happened") |
| `Javelin.aerodynamic_forces` without lift | Its only test uses zero lift |
| `omega_axial` ignored | No test of the effect of spin |

Four more were caught only by luck or by a single unrelated test: the gyroscopic term and the lift force (only the test on real athlete data, so `DataCSV/` is needed), men's lift × 1.4 (a rounding limit) and the optimizer refinement (the men/women comparison).

### Tests to repair

- [x] *(dropped, see G5)* **`test_pipeline.py::test_process_single_file` fails.** Two causes: it uses whichever CSV the file system lists first (here `CM_02`) but compares it with `AH_03`; and the stored `range_6dof` is outdated (32.9 m, now 41.3 m). Name the file explicitly, and update the reference after the Priority 1 fixes. `test_statistics_match_reference` also depends on file order. — *obsolete: the code was deleted with the athlete study (G5)*
- [x] **Failures are turned into "expected failures"** — `test_symmetry.py:307-316, 358-365`, `test_angle_identities.py:82-125`. They call `pytest.xfail()` when the check fails, so a new bug never turns the suite red. The one in `test_angle_identities.py` currently hides the pitch/sideslip error. Use normal assertions.
- [x] *(dropped, see G5)* **`test_processor.py:54-108` tests nothing.** Its artificial data always raises an error, and the test ignores it. Use data with a known speed and angle, without `try/except`. — *obsolete: the code was deleted with the athlete study (G5)*
- [x] **`test_k3` (`test_phase1_physics.py:165-196`)** should check gyroscopic motion but passes without the gyroscopic term. Compare with the exact torque-free solution.
- [x] **Checks that are never reached or missing:** `test_no_nan.py:193-218, 243-266` and `test_negative_alpha_positive_moment`.
- [x] **Checks that are too weak:**
  - *(dropped, see G5)* `test_acceleration.py:23-30`: "continuity" only compares array lengths
  - `test_pipeline.py:126-131`: skips files that fail
  - `test_angle_identities.py:127-158`: uses α = 0, so the swapped axes are not noticed
  - `test_phase1_physics.py:323-324`: compares constants with themselves
  - `test_range_smooth_variation`: allows jumps of 30 m
  - `test_range_vs_simple_projectile`: the description and the check disagree
  - *(dropped, see G5)* `test_athlete_validation.py`: compares two results based on the same biased release data
- [x] **Wrong starting value in `conftest.py`:** `sample_state` calls `[1,0,0,0]` the identity, but it is a 180° rotation. The identity is `[0,0,0,1]`. The tests using it pass only because of symmetry.
- [x] `test_p1`: the 1e-12 limit is below normal rounding error; use about 1e-9.
- [x] *(dropped, see G5)* `test_athlete_validation.py:53` only works when started from the project folder. — *obsolete: the code was deleted with the athlete study (G5)*
- [x] `conftest.py` and `test_pipeline.py` put `src` first on `sys.path`, so the suite cannot test an installed package.
- [x] Remove duplicates: `test_no_nan.py:114`, and the `CP_OFFSET` checks in two files.

### Tests to add and other test work

- [x] Add tests, in this order: — *still open: numeric reference values for drag (item 9)*
  1. `impact_attitude_deg` and `tip_distance` for both the men's and women's javelin.
  2. Wind direction, once the convention is decided.
  3. *(dropped, see G5)* Processor 6-DOF range, including that failures are reported.
  4. `pitch_sideslip_decomposition` sign and identity.
  5. RK45 against RK4, and a no-impact case.
  6. Optimizer with wind, and refined ≥ grid.
  7. `omega_axial` changes crosswind drift.
  8. Every `validate_flight` branch, including α > 90° in wind.
  9. Reference values for C_D and C_L, and agreement between the two force/moment functions.
  10. `transforms.py` round trips, including 180° rotations.
  11. Smoke tests for plotting, `process_all_csvs` and the model registry (visualization, `aerodynamic_models.py` and `flexibility.py` have 0% coverage).
- [x] The scripts have no tests. — *smoke tests in `tests/unit/test_scripts.py`*
- [ ] Low coverage: `transforms.py` 41%, `javelin_class.py` 62%, `aerodynamics.py` 77%, `integrator.py` 79%, `processor.py` 85%.
- [x] Speed: share the repeated `maximize_range(v0=20)` call through a module-scoped fixture.
- [x] Install the test dependencies: `pip install -e ".[test]"` (pytest is missing from `.venv`).

## Priority 5 — Documentation

- [x] **AGENTS.md**: says "Tests: None", uses `venv/` instead of `.venv/`, calls I_perp = 0.428 "physically inconsistent" (ResearchMemory reverses that), names a missing `scripts/pyDatasetToCSV.py`, and omits `analysis/`, `scripts/`, `results/`.
- [x] **README.md**: `requirements.txt` vs `requeriments.txt`, nonexistent `notebooks/`, and Quick Start code that calls missing APIs (`integrate_flight`, `get_all_properties`, `com_position=`).
  - The licence links point to `LICENSE`; the file is `Licence.txt`.
- [x] **Doc/ResearchMemory.md**
  - Update the test count and branch, and the legacy → new mapping table (still "To refactor").
  - Lines 249-253: "mean attack angle 36.8°" is the axis elevation, not an attack angle. Retract the finding.
  - Model Limitations 1 and 3 describe the old lift bug.
  - Correct "304 tests, all passing" and the claim that Finding D is fixed.
  - Line 335: the third author of Best et al. (1995) is R. A. Sawyer, not A. C. Morrison.
  - Line 466 credits v6 with the traceability map that is in v5.
  - Remove the 50 "Checkpoint" sections and stop `wind_sweep.py:59, 105-116` from writing there.
- [x] The documented TXT → CSV → processor workflow does not work: `pyDsetToCSV.py` writes tab-separated files with other column names, and `chardet` is not installed.

## Priority 6 — Repository hygiene

- [x] Archive or remove stale outputs from before the physics correction: the root-level `polar_*.pdf`, `rq4_contour.pdf`, `trajectory_3d_overlay.pdf`, `optimal_per_wind.csv`, `angular_velocity_study.csv` (still-air range 48.5 m), and `results_v0_30/` (70.3 m). Only `results/` comes from the corrected model.
- [x] **Do not run `scripts/generate_figures.py` with its defaults**: it reads `results_v0_30` and overwrites figures used by v6. Change the default or retire the script.
- [x] `wind_sweep.py --output-dir` defaults to `.` and picks up the stale root CSV.
- [x] Provenance: `results/wind_sweep.csv` carries commit 3765ea7, not 6289498; `results/optimal_per_wind.csv` holds the same data without a header.
- [ ] Remove orphaned figures from `Doc/Paper1/figures/` after checking v3/v4 no longer need them.
- [x] Stop tracking LaTeX build files (`*.aux`, `*.bbl`, `*.blg`, `*.brf`, `*.out`, `*.synctex.gz`).
- [x] Project notes are spread over `Doc/`, `docs/`, `ToDo/` and `audit/`. Merge `docs/` into `Doc/`.
- [x] Move superseded manuscripts (Article2-base, v3, v4, `oldversion/`) into `Doc/Paper1/archive/`.
- [ ] Decide whether to track `.idea/` and the 16 MB `Doc/archive/Javelin_Dynamics_Suite.pptx`. (`.mimocode/` and `opencode.json` moved to `Doc/archive/` on 2026-12-30.)
- [x] Replace or rename `requeriments.txt` (full Jupyter freeze).
- [x] `literatur/` holds 19 PDFs but 17 different papers: Hubbard & Alaways 1989 and Hubbard & Laporte 1997 are each there twice. Decide whether to track the folder (check copyright first).
- [x] Drop the `sys.path.insert` hacks once `pip install -e .` is the documented setup.

## PyFly — general package for throwing implements

**Goal.** Turn the javelin package into `PyFly`, a package that simulates different implements with one shared core. The discus is the first new one.

**Already possible.** The rigid-body equations (`compute_state_derivative`) and the RK4 step work for any body with a symmetry axis. A test calculation with them, using discus forces read by eye from Hubbard & Cheng (2007), gives 68.1 m, 3.73 s and 6.6 m sideways drift. The paper gives 69.4 m, 3.77 s and 6.9 m. The javelin assumptions sit in the layers around these equations.

**Order.** G1 → G5 → G2 → G3 → G4, then G6. Deleting the athlete study (G5) early leaves less code to generalise. Do G7 alongside each step. G2 and 1.11 need the same pitching-moment interface, so build it only once.

### G1 Rename the package from `javelin` to PyFly

- [x] **Names decided:** project name `PyFly`, import name `pyfly`.
- [ ] Before publishing the package, check whether the name is free on PyPI.
- [x] Move `src/javelin/` to `src/pyfly/` with `git mv`, in a commit of its own without other changes.
- [x] Update about 190 import lines in `src/`, `scripts/` and `tests/`, plus the `:mod:`/`:func:` references in docstrings.
- [x] `pyproject.toml`: name and description. Then reinstall with `pip install -e ".[test]"` and delete the old `src/javelin.egg-info`.
- [x] `analysis/provenance.py`, `model_fingerprint`: the path `src/javelin` is hard-coded. With a missing folder it would hash nothing and return the same value for every version, without an error.
- [x] Living documents: README, AGENTS.md (layout, commands), `Doc/ResearchMemory.md`, both `ProjectDefinition_*.md`, and the title of this file. Leave manuscripts, `audit/`, `ToDo/`, old plans and changelog entries as they are, because they describe the past.
- [x] **Do not change `Doc/archive/OldStructure/`.** `DataCSV/` is deleted in G5, not here.
- [ ] Decide whether `import javelin` should keep working for a while with a warning. Only useful if someone else uses the package.
- [x] **Check:** all tests pass and the regenerated numbers in `results/` are identical. Only the CSV headers may differ: the import lines are part of the fingerprint, so it changes and unfinished sweeps cannot be resumed.

### G2 Separate the general core from the javelin

- [x] **Define a common description of an implement.** The simulator should only need:
  - mass, axial and transverse moment of inertia, reference area, reference length
  - an aerodynamic model
  - the points or rim that can touch the ground
  - a rule for a valid landing, and how the distance is measured
  - default release values and search limits
- [x] **Suggested layout:** `pyfly/core/` (equations, integrator, transforms, conventions, environment), `pyfly/implements/javelin/` and `pyfly/implements/discus/` (geometry, coefficients, release, rules), and shared `optimization/`, `analysis/`, `visualization/`, `data/`.
- [x] **Aerodynamic model** — `aerodynamics.py`, `equations_6dof.py` (`make_aero_forces_func`), `aerodynamic_models.py`
  - Today the moment always comes from a fixed centre of pressure at half the javelin length. Allow a moment coefficient C_M(α) as an alternative; the discus needs it, and so does 1.11.
  - Keep reference area, reference length and coefficients together in one object. Today `flight.py` always uses the men's javelin area.
  - Use the registry in `aerodynamic_models.py` for this. The simulator does not use it yet.
- [x] **Angle of attack per implement.** For the javelin, α is the angle between the *symmetry axis* and the airflow. For the discus it is the angle between the *disc plane* and the airflow, so 90° minus the axis angle, with a sign. Affects `alpha_history_deg`, `aero_force_moment`, `compute_aero_force` and the validity limits.
- [x] **Release conditions** — `flight.py` (`_make_javelin`, `simulate_release`)
  - Build the starting state from the implement. The discus needs a roll angle, and its axis points roughly up instead of along the throw.
  - Keep `simulate_release` for the javelin as a thin layer, so the existing scripts keep working.
- [x] **Landing** — `integrator.py` (`tip_tail_ground_event`, `_ground_check_func`, `_tip_tail_y`), `flight.py`
  - Replace tip and tail with a height function supplied by the implement: lower end for the javelin, lowest point of the rim for the discus, surface for a ball.
  - "Tip first" is a javelin rule. Move it out of `validate_flight`.
  - Replace the result `tip_distance` with a general `distance`; keep the old name for the javelin.
- [x] **Environment** — gravity, air density and wind in one object. `simulate_release` has no air density argument today; it always uses `params.RHO_AIR` (1.18). The discus papers use 1.23 and 1.29.
- [x] **Split `params.py`** into general constants and javelin values. Importing it currently builds a javelin.
- [x] **Split `javelin_class.py`** into a general rigid body (position, rotation, spin) and the javelin part.
- [x] **Check:** every javelin result stays the same to the last digit until 1.11 changes it on purpose.

### G3 Add the discus

- [x] **Properties** (men / women, Hubbard & Cheng 2007):

| | Men | Women |
|---|---|---|
| Mass [kg] | 2.0 | 1.0 |
| Diameter [m] | 0.221 | 0.182 |
| Axial moment of inertia [kg·m²] | 0.0149 | 0.00549 |
| Transverse moment of inertia [kg·m²] | 0.0075 | 0.00275 |
| Typical spin [rad/s] | 42 | 60 |

  - Other sources differ, mostly for the women's discus: axial 0.0044 (Hildebrand et al.) and 0.0055–0.0060 (Seo et al.). Make the values adjustable.
  - Hubbard assumes transverse = axial / 2; Seo fits transverse = 1.92 × axial − 0.00813 for the women's discus. A geometry model (rim, plates, core) could calculate both.
- [x] **Coefficients C_D, C_L, C_M(α)** as tables with interpolation; digitise the curves properly.
  - Hubbard & Cheng, Fig. 2: averages from older wind tunnel tests, plus their own moment measurement (slope 0.41 per rad below 25°).
  - Seo et al. (2015), Fig. 1: own measurement of a women's discus, 0–90°, 20 and 30 m/s.
  - Reference area is the disc area πd²/4, reference length the diameter.
- [x] **Stall.** Lift drops suddenly at about 26° (Hubbard) or 28–32° (Seo); one source says 40°. Do not smooth this away. Seo also measured different values for rising and falling α, which can be left out at first.
- [x] **Which moment curve?** The sources disagree clearly, and the moment decides how the discus tilts in flight. Offer both sets and report the difference.
- [x] **Spin** (essential here, unlike for the javelin)
  - It is seen as clockwise from above for a right-handed thrower. Add left-handed throws as the mirror image.
  - Spin loss and the sideways moment from spin may be neglected; the papers support both.
  - Choose the transverse rotation at release so that the discus does not wobble (Hubbard & Cheng, Appendix A).
- [x] **Release variables:** speed, flight angle, pitch, roll and spin, plus optionally the sideways direction. Define the angle order and signs in `conventions.py`. The papers use Z pointing down; here Y points up. Hildebrand's α is measured from the ground, not from the airflow.
- [x] **Rules:** landing inside the 34.92° sector, distance measured from the throwing circle instead of the release point. Check both, and the mass and size limits, against the World Athletics rulebook. The papers count the distance from the origin of their coordinates. — *code done; checking sector and circle against the rulebook is still open*

**Comparison values for tests** (still air):

| Source | Release | Result |
|---|---|---|
| Hubbard & Cheng, men | 25 m/s, spin 42 rad/s, height 1.8 m, flight angle 38.4°, pitch 30.7°, roll 54.4°, density 1.23 | 69.39 m, 3.77 s, 6.88 m to the right |
| Hubbard & Cheng, women | 25 m/s, spin 60 rad/s, best release | 72.13 m |
| Hubbard & Cheng, no air | 25 m/s | 65.49 m |
| Seo et al. (2015), women | 26 m/s, best release | 76.6 m |
| Seo et al. (2014), women, optimised shape | 26 m/s | 79 m |

### G4 Optimizer and studies for several implements

- [x] **Free choice of variables** — `range_optimizer.py`
  - `maximize_range` is fixed to θ and α on a full grid. The discus needs at least three variables (flight angle, pitch, roll), where a full grid becomes slow. Use several random starting points with Nelder-Mead (as Hubbard does) or `scipy.optimize.differential_evolution`.
  - The search must allow several separate optima: Hubbard finds two equally good but very different throws in a 10.8 m/s tailwind.
- [x] **Time step.** The limit of 0.25 rad per step gives about 0.006 s at 42 rad/s. In the test calculation the discus range changed by less than 1 mm between 0.001 and 0.02 s, so check whether the limit can be relaxed for it.
- [x] **Wind study for the discus** — reuse `wind_study.py`
  - Hildebrand et al. simulate 5 m/s from all directions: for the men's discus, headwind from the right is best and tailwind worst, about 10 m apart. For the women's, wind from the right is best and from the left worst.
  - Their angle convention differs: φ(PyFly) = 180° − γ(Hildebrand).
  - The left–right mirror check of the javelin does not hold for a spinning discus. It only holds if the spin is reversed as well.
- [x] **Open question to study: is more spin better?** Hubbard & Cheng find a best spin of 25 rad/s (men) and 46 rad/s (women), with little effect on range. Hildebrand et al. and Seo et al. (2014) find that more spin is always better. Probable reason: different moment curves and moments of inertia.
- [x] **Robustness** (also useful for the javelin): repeat a throw with small random errors in the release and report the spread. In Seo et al. (2015), giving up 0.2 m of distance reduces the spread from 1.7 m to 0.70 m. — *javelin: `results/javelin/robustness.csv`*
- [x] Parameter comparison (`mens_womens.py`) and property sweeps (`property_sensitivity.py`) work only with javelin segments. Generalise them or move them to the javelin part.
- [x] Results and scripts: one folder per implement (`results/javelin/`, `results/discus/`), and an option such as `regenerate_all.py --implement discus`. Write the implement into the CSV header.
- [x] Plots: show the disc plane and the sideways drift; `trajectory_plots.py` draws javelins.

### G5 Delete the athlete study

**Decision.** The study of the 28 recorded throws is removed completely: code, tests, results and manuscript section. PyFly then works without any measured data. The simulator itself never needed the recordings.

- [x] **First add replacement tests with calculated flights.** According to Priority 4, only the athlete data caught errors in the gyroscopic term and the lift force. Without new tests these errors would go unnoticed.
- [x] **Delete the code**
  - `src/javelin/data/` (`processor.py` and its exports)
  - `src/javelin/analysis/athlete_validation.py`
  - `scripts/_gen_athlete_validation.py` and its entry in `regenerate_all.py`
  - `tab_athlete_validation` in `_gen_latex_tables.py` and `athlete_scatter` in `_gen_article_figures.py`
- [x] **Delete the results:** `results/athlete_validation.csv`, `Doc/athlete_results.csv`, `Doc/Paper1/tables/tab_athlete_validation.tex`, `Doc/Paper1/figures/athlete_scatter.png`. The older manuscripts v3–v5 also use the table or the figure and will no longer compile without them. Archive them as PDF first, or keep these two files.
- [x] **Delete or shorten the tests:** `test_athlete_validation.py`, `test_processor.py`, the parts of `test_pipeline.py`, `conftest.py` and `test_public_api.py` that use recordings, and `all_athletes` in `reference_results.json`.
- [x] **Clean up references**
  - `analysis/provenance.py:26`: remove `DataCSV` from the change check
  - `_phase4_profile.py`: the case "athlete" (36°/5°) is only a round example. Rename it to "typical", together with `results/phase4_profile_athlete.csv` and the tables and figures that read it
  - README (validation claim, `process_csv` example, folder list), AGENTS.md (workflow, coordinate note, commands), `ProjectDefinition_*.md`
  - `Doc/ResearchMemory.md`: record that and why the study was removed; keep the old entries
- [x] **Manuscript v6:** remove the sections "Data processing for athlete data" and "Consistency check with athlete data", the paragraph "Athlete data" in the discussion, and every mention in the abstract, introduction, limitations, future work and conclusions.
- [x] **Replace the validation:** check the model against published throws and wind tunnel data (1.11 for the javelin, G3 for the discus). This is the stronger check, because the recordings contain no measured distances.
- [x] **Delete the acceleration model** (decided)
  - `dynamics/acceleration.py`, `tests/unit/test_acceleration.py`, its line in `test_public_api.py`, and the appendix "Three-Regime Acceleration Phase Model" with every reference to it in manuscript v6
  - Remove the acceleration phase as a goal from `ProjectDefinition_en.md`, `ProjectDefinition_es.md` and the README
- [x] **Delete the folder `DataCSV/`** (decided) — *the files remain in the git history; rewriting it is the owner's decision*
  - Do this last, after the code and tests no longer read it. Make sure a copy exists outside the project, because the recordings cannot be recreated.
  - Remove the "never modify `DataCSV/`" rule and the folder from AGENTS.md and README. `Doc/archive/OldStructure/` stays protected and unchanged; its scripts then have no input data.
  - The files remain in the git history. If the repository is or becomes public, decide separately whether to remove them there too, because they hold movement data of real people. That rewrites the history and needs a force push.
- [x] **Check:** `grep -ri "athlete\|DataCSV"` finds nothing in `src/`, `scripts/` and `tests/`. All tests pass, and the remaining results are unchanged.

**No longer needed.** The `NOFI`/`AWX` question, 1.2, 1.9, the processor part of 1.3, the "Data processor" items in Priority 3 and the related test and manuscript items. They are marked in the list with "dropped, see G5".

### G6 Further implements

- [x] **Shot put:** the simplest next implement, a ball with drag and no lift. A good test that the core is really general.
- [x] **Hammer:** ball, wire and handle do not form one rigid body. Decide first whether a point mass with drag is enough. There is no literature on it in `literatur/`.

### G7 Tests and documentation

- [x] Shared tests that run for every implement: no-air flight matches the parabola, energy is conserved without drag, spin axis stays fixed without a moment, results converge with a smaller time step.
- [x] Discus tests against the comparison values in G3, with a stated tolerance.
- [x] README: general description, one short example per implement, and how to add a new implement.
- [x] `Doc/ResearchMemory.md`: record the design decisions and the disagreements between the discus papers.

**Sources in `literatur/discus/`**

- Hubbard & Cheng (2007), J. Biomech. 40, 3650–3659: 3D model, coefficients, best release, wind and spin. Best starting point.
- Seo et al. (2015, online 2014), Sports Eng. 18, 55–65: wind tunnel data, equations, distance against robustness.
- Seo et al. (2014), Procedia Eng. 72, 756–761: shape and release optimised together, women's discus.
- Hildebrand, Schüler & Waldmann (2009), ISBS: best release for all wind directions.
- Hildebrand (2001), ISBS: earlier 3D model, wind increasing with height.

## Literature added 2026-12-23

New papers in `literatur/javelin/` (renamed to `Author_year_title`):

- Bartlett (1987), "The aerodynamics of javelin flight: a re-evaluation", ISBS Athens, 71–87. `..._copy2.pdf` is the same scan, downloaded twice.
- Bartlett & Best (1988), "The biomechanics of javelin throwing: a review", J. Sports Sci. 6, 1–38. Scan only, no text layer; it has to be read by OCR.
- Bartlett, Müller, Lindinger, Brunner & Morriss (1996), "Three-dimensional evaluation of the kinematic release parameters for javelin throwers of different skill levels", J. Appl. Biomech. 12, 58–71.
- Chowdhury, Alam, Muscara & Mustary (2013), "An experimental study of new rule javelins", Procedia Eng. 60, 485–490.

Notation: Best & Bartlett give dimensional coefficients K = F/v² (N·s²/m²) and K_m = M/v² (N·m·s²/m²).

### L1 The standard model's moment is not a wind-tunnel measurement
- [ ] **Check `hubbard1987` against Best & Bartlett's wind-tunnel moment**
  - *Problem:* Hubbard & Alaways (1987) took the new-rules moment from Terauds (1985). According to Bartlett & Best (1988, p. 6) and Bartlett (1987, p. 78), those values were not measured in a wind tunnel: they were derived from observations of throws with a throwing machine (Javagun). Best & Bartlett measured in a wind tunnel that the lift coefficient is about 30% lower than Terauds' value. They conclude that ranges simulated with Terauds' data are 10–15% too long.
  - *Measured values (Apollo javelin, Best & Bartlett 1988a, Fig. 6 and Fig. 9 of the review):*
    - At 30° angle of attack: K_L = 6.43·10⁻³, K_D = 3.55·10⁻³, K_m = 1.87·10⁻³. At 30.48 m/s this is L ≈ 6.0 N, D ≈ 3.3 N, M ≈ −1.74 N·m. `hubbard1987` has L 8.7 N, D 5.9 N, M −0.94 N·m.
    - The centre of pressure lies a constant 25.5 cm behind the COM. Three javelins (Apollo, Sandvik Champion N, Held Mk IV) differ by at most 2 cm. In `hubbard1987` the distance M/N is only 1–9 cm.
    - At 20° the measured nose-down moment is about 0.7 N·m; `hubbard1987` has 0.04 N·m.
  - *Their optimum (Best & Bartlett 1987a, wind-tunnel data):* 90.85 m at 30.20 m/s, 36.5°, α −2.8°, pitch rate −8.3°/s, with speed falling with angle (Red & Zogaib). This is 2–3% *below* the range without air. `hubbard1987` gives 100.27 m at 30 m/s, about 7% above it.
  - *Fix:*
    - [x] Digitise Fig. 6 (K_m against α, men and women, 5–30°), Fig. 8 (K_L, men and Terauds 1985) into `implements/javelin/data/bestbartlett1988_*.csv`. The last markers are the 30° values of Fig. 9 and agree with it within 1%.
    - [x] Model `bestbartlett1988`: measured lift and moment. The drag is K_D at 30° with the shape of the Blocken et al. (2024) wind-tunnel drag (assumption: no drag curve is printed). Valid 0–30°. The centre of pressure comes out 25–33 cm behind the COM (paper: 25.5 cm).
    - [x] `model_comparison` with it (`results/javelin/model_comparison.csv`): 91.23 m at 42.4°/−5.3° at a fixed speed; 88.43 m at 35.8°/−6.9° with the speed falling with angle. Best & Bartlett (1987a), with the pitch rate optimised as well: 90.85 m at 36.5°/−2.8°. α_max is only 15.6° (`hubbard1987`: 27°).
    - [x] Run the full wind study with it (see L3).
    - [ ] Manuscript: put the "±30%" of Hubbard & Alaways in this context, and show the wind-tunnel moment in the comparison.
  - [x] *Decision for the owner:* `bestbartlett1988` is the standard since 2026-12-26.

### L2 Women's moment
- [ ] **Women's moment from Best & Bartlett (1987b)**
  - The review's Fig. 6 contains K_m(α) for the Apollo Aerodyne DR women's javelin, 5–30°. Its centre of pressure is always behind the COM but moves (Fig. 5).
  - This covers part of the open item "Women's javelin coefficients" under Future work, for the moment only and only up to 30°.
  - *Comparison values (Best & Bartlett 1987b):*
    - Optimum 78.88 m at a nominal speed of 28.5 m/s, 36.5°, α 0.8°, pitch rate −20°/s.
    - ±5° in θ or α costs less than 1.5 m.
    - A 1 m/s tailwind adds 4 cm.
    - Lift/drag is lower than for the men's javelin.

### L3 Wind: the literature says the opposite of `hubbard1987`
- [ ] **Explain the headwind/tailwind sign**
  - Best & Bartlett (1987a, b) find a tailwind helps both the new-rules men's javelin and the women's javelin: a 7.5 m/s tailwind adds 0.67 m, and the optimum stays near 36.6°/−2.8°/−7.2°/s. Bartlett (1987) adds that throwers have preferred tailwinds since the 1986 rule change; with the old-rules javelin they preferred headwinds.
  - `hubbard1987` at 5 m/s: headwind +5.21 m, tailwind −2.56 m. This is probably a consequence of the weak moment (L1).
  - First check with `bestbartlett1988` (5 m/s, optimum searched again): still air 91.23 m; headwind 90.09 m (−1.14 m); tailwind 91.89 m (+0.66 m); crosswind 90.52 m. The sign agrees with Best & Bartlett, so the difference comes from the moment.
  - [x] Full wind study with `bestbartlett1988` (`results/javelin/wind_sweep_bestbartlett1988.csv`, `angular_velocity_study_bestbartlett1988.csv`; `scripts/wind_sweep.py --model`). 5 m/s, 72 directions, all valid, mirror symmetry OK:
    - Headwind −1.14 m; tailwind +0.66 m; crosswind −0.71 m with 1.28 m drift (`hubbard1987`: 4.62 m). Worst −1.24 m at 35°/325°; mean −0.51 m (`hubbard1987`: +0.23 m).
    - The best release angle hardly moves (42.2–42.7°, `hubbard1987`: 36.4–42.4°). The best angle of attack goes from −9.6° (headwind) to +3.7° (tailwind).
    - Spin and pitch rate: 88 of 198 flights valid (`hubbard1987`: 132). All invalid flights land tip-first but exceed 30°, the end of the data. Pitch rates of ±0.5 rad/s cost 0.4–5.4 m (`hubbard1987`: 15.7–17.3 m).
  - [ ] Discuss the difference in the manuscript.

### L4 Wind that changes with height
- [ ] **Wind profile**
  - *Literature:* near the ground the wind falls to zero (surface boundary layer). Bartlett & Best (1988) note that every simulation assumes constant wind, and that an optimal wind speed means little unless the height where it was measured is given (the meteorological standard is 2 m). Hildebrand (2001, discus) also uses wind that increases with height.
  - *Fix:* `Environment.wind` as a function of height: logarithmic or power law, with a reference height and roughness length. Default: constant, so that the results stay comparable. Gusts are optional.

### L5 Yaw angle at release and Magnus force
- [ ] **Yaw (sideslip) angle at release**
  - *Literature (Bartlett et al. 1996):* 16 of 18 throwers release with a negative yaw angle; elite −3.3 ± 3.1°, novices −9.6°. With the axial spin, a negative yaw angle gives an upward Magnus force. No simulation has yet optimised the yaw angle.
  - *Code:* `release_state` has no yaw angle, and the javelin model has no Magnus term.
  - *Fix:*
    - [x] Yaw angle as a release parameter: `sideslip_deg` in `release_state`, `simulate_release` and `maximize_range`, positive with the nose to the right (+Z) of the flight direction.
    - [x] Study `studies/sideslip.py`, script `_gen_sideslip.py`, result `results/javelin/sideslip.csv`. It covers −10° to 10°, `hubbard1987` and `bestbartlett1988`, spin 0 and 50 rad/s, with the still-air optimum and with θ and α optimised again. Results at 30 m/s:
      - Yaw angle 4°: `hubbard1987` loses 0.22 m, `bestbartlett1988` 0.11 m. At 10°: 1.37 m and 0.53 m.
      - Optimising θ and α again recovers less than 0.03 m.
      - Sideways landing point: 1.8 m at 10° with `hubbard1987`, below 0.1 m with `bestbartlett1988`. The strong nose-down moment turns the javelin into the airflow at once.
      - A spin of 50 rad/s changes the distance by at most 0.01 m and shifts the landing point by about 0.03 m.
    - [x] Best yaw angle for every wind direction (`results/javelin/wind_sideslip.csv`, `_gen_wind_sideslip.py`): θ, α and the yaw angle optimised together, 5 m/s, 72 directions, both models, all valid, mirror symmetric within 0.01°. Results:
      - The best yaw angle points the javelin along the airflow at release. Against the air it stays within 0.1° for `bestbartlett1988` and within 3.2° for `hubbard1987`, whose tailwind optimum is flat.
      - Against the ground this means up to ±13°: a crosswind towards +Z calls for the nose turned about 12–13° towards −Z, into the wind.
      - The gain against a yaw angle of 0 is largest in a crosswind: 1.52 m (`hubbard1987`, at 70°/290°) and 0.70 m (`bestbartlett1988`). It is 0 in a pure head- or tailwind.
    - [ ] Magnus force. There is no measured Magnus coefficient for a javelin, so the Magnus force can only be a sensitivity study. Bartlett (1987) expects little effect, because the axial moment of inertia is less than 0.1% of the transverse one.
  - Related: "Separate pitch/sideslip coefficient sets" under Future work.

### L6 Realistic scatter for the robustness study
- [ ] **Robustness study with measured scatter**
  - *Elite throwers (Bartlett et al. 1996, n = 6):*
    - v 27.0 ± 0.9 m/s
    - θ 37.1 ± 2.6°
    - α 0.3 ± 4.3°
    - yaw −3.3 ± 3.1°
    - incidence 4.7 ± 2.4°
  - *Measurement errors:*
    - Miller & Munro: v 4–7%, θ about 1°, α 2–3°.
    - Hubbard & Alaways (1987b): θ ±0.97°, pitch rate ±6.3°/s.
  - `studies/robustness.py` uses only 1°/2°. Add a case with these standard deviations, including a yaw error once L5 is done.
  - Note for the manuscript: the measured mean θ of 37.1° is close to the optimum of 36.9°; the measured α (≈0°) is not close to −4.8°.

### L7 Sensitivities to compare in the manuscript
- [ ] **Sensitivity table against Best & Bartlett (1987a), new-rules men's javelin, wind-tunnel data**

  | Quantity | Literature | PyFly `hubbard1987` |
  |---|---|---|
  | dR/dz₀ (range per metre of release height) | 1.17; women 1.20; old rules 1.5 (Hubbard 1984) | 1.12 (`height_sensitivity.csv`) |
  | dR/dv₀ at 30 m/s | 5.64 s; women 5.34 s | 6.94 s (`optimal_vs_v0.csv`, 29–31 m/s) |
  | +10 g mass | +1 cm | — |
  | Centre of pressure 1 cm further forward | +10 cm | — |
  | Moment of inertia of the Held Mk IV | −15 cm | — |

  Hubbard & Alaways' fit R = 1.248 + 0.0397 v + 0.1088 v² gives 100.36 m at 30 m/s; PyFly gives 100.27 m (same data).

### L8 Air density
- [ ] **Air density study**
  - Hubbard (1984): 20% lower density (Mexico City) costs 2% of range and raises the best angle by 3° (old rules). Humid air is lighter than dry air.
  - `Environment` already takes the density, so only a short study and a script are needed.

### L9 Real javelins (Chowdhury et al. 2013)
- [ ] **Check the centre of mass of the reference javelin**
  - Three commercial 800 g javelins (Hart, Nordic Master 60, Nordic Airglider) have their COM 1053–1060 mm from the tip. That is near the rear limit of 1.06 m. Their length is 2602–2607 mm, the head 265–324 mm and the grip 150–158 mm.
  - The shell model has its COM at 0.9445 m, and `property_sensitivity` calls a COM at 1.06 m "invalid" (the javelin turns over). Real javelins with this COM fly normally.
  - Possible causes: the reference javelin, or scaling `cp_offset` by the COM shift.
- [x] With the standard model `bestbartlett1988`, a COM at 1.06 m is valid and flies 2.2 m further (`property_sensitivity.csv`). The conflict came from the weak moment of `hubbard1987`.
- [x] **Models of the three javelins**, implemented on the owner's request despite the data problems below: `chowdhury2013_hart`, `_master` and `_airglider`, with `models.chowdhury_shell(name)` for each javelin's COM. Study `chowdhury_javelins.csv` at 30 m/s: Hart 92.19 m, Master 91.58 m, Airglider 88.85 m; the standard model on the same javelins gives 93.4–93.7 m.
- [x] **Data problems**
  - Drag, lift and moment are given at 0–35° but averaged over 25–33 m/s.
  - The reference point of the moment is not stated, and its sign (nose up) contradicts all other sources.
  - Above 30° the javelin vibrated and the data are unreliable.
  - The 25° and 30° values of drag and lift are identical in the figures.
  - The moment is not zero at 0°.
  - How the model handles them is recorded in `Doc/ResearchMemory.md`; treat the results as a rough comparison only.
- [ ] **Find the reference point of the Chowdhury moment**
  - *Problem:* Divided by the normal force (L cos α + D sin α), the moment puts the centre of pressure 70–95 cm behind the COM at 20–30°, 1.3–1.6 m at 5–10° (Airglider) and 4.9 m at 5° (Master). The tail is only about 1.55 m behind the COM, so the larger values are physically impossible. Best & Bartlett give a constant 25.5 cm, and the digitised `bestbartlett1988` data reproduce it.
  - *Likely cause:* the moment is taken about the mount of the load cell (JR3), not about the COM. The paper does not say where the mount sits. Together with the 0.7–1.2 N·m offset at 0°, this is a strong hint.
  - *Effect:* the models `chowdhury2013_*` take the moment as acting about the COM, so they push the nose down too strongly (3–4× Best & Bartlett at 30°).
  - *Fix:* ask the authors (RMIT) for the mount position, or carry the moment to the COM: M_COM = M_mount − N·(x_mount − x_COM). Until then, use the models only as a rough comparison.
  - Figure: `Doc/figures/javelin_aero_comparison.png` (script `scripts/_gen_javelin_comparison.py`).
- [x] **The PyFly grip is thinner than on real javelins** — done 2026-12-26
  - *Problem:* Chowdhury Table 1 gives a grip diameter of 36 mm; the PyFly men's shell (`segments.py`) had a 1 mm cord layer on the 25 mm shaft, so its grip was 27 mm.
  - *Done:* the grip is 36 mm (5.5 mm cord layer, 59 g instead of 9 g). The shaft wall is 1.717 mm instead of 1.93 mm to keep 800 g. The grip stays centred on the COM.
  - *Result:* COM 0.9445 → 0.9134 m, I_perp 0.4905 → 0.4580 kg·m². The planform area does not change (the grip is not counted). At 30 m/s the optimum falls from 91.23 m to 91.05 m. All results are regenerated.
  - Real javelins have their COM at 1053–1060 mm, so PyFly's COM is now further from them.
- [x] **The PyFly shaft is thinner than on real javelins** — done 2026-12-27 with the TR38 shell
  - The men's shell follows World Athletics TR38 (2026) at the limits: COM 1060 mm, D0 = 30 mm in front of the grip, grip 36 mm (the rule allows D0 + 8 mm). `segments.tr38_violations()` checks every rule, and `tests/unit/test_tr38_rules.py` checks the shell and nine deliberate breaches.
  - The shell stays the reference javelin of the aerodynamic data (`params.DEFAULT_SHELL`), so the data are now taken about a COM at 1.06 m, like the Chowdhury javelins. Best & Bartlett do not give the COM of the Apollo javelin.
  - Results at 30 m/s: 90.71 m at 42.8°/−2.8° with 800 g and I_perp 0.387; 91.04 m at 42.5°/−5.8° with 810 g and I_perp 0.460 (36 mm grip shell: 91.05 m; original shell: 91.23 m).
- [ ] **Women's shell breaks two TR38 rules**
  - *Problem:* `tr38_violations` finds a metal head of 220 mm (rule 250–330 mm) and 22 mm at half way from the tip to the COM (rule ≤ 0.9 D0 = 19.8 mm, because the shaft is cylindrical).
  - *Fix:* build it like the men's shell (600 g class, D0 20–25 mm, tapered profile). No measured grip diameter exists for women's javelins.
- [x] **Split of the mass between head and shaft** — set by the owner on 2026-12-27: 810 g and I_perp 0.460 kg·m², reached with separate walls for head, middle and tail (head 222 g, tail 178 g).
  - Still open: a measured head mass or I_perp of a modern javelin to check the targets.

### L10 Vibration (for the flexibility item under Future work)
- First bending mode about 24 Hz, second about 59 Hz. The first-mode amplitude at release is about 10 cm (Hubbard & Alaways 1987b, cited in the review).
- Vibration raises drag and lowers lift. Bartlett (1987) and the review think the effect is larger for new-rules javelins than for old-rules ones.

### L11 Papers to get
- [ ] Best & Bartlett (1988a), "Aerodynamic characteristics of new-rules javelins", Biomechanics in Sport, IMechE, 33–40. These are the measurements behind L1.
- [ ] Best & Bartlett (1987a), "Computer flight simulation of the men's new-rules javelin", ISB Amsterdam.
- [ ] Best & Bartlett (1987b), "Ladies' javelin: aerodynamics, flight simulation and biomechanical considerations", ISBS Athens.
- [ ] Best, Bartlett & Morriss (1993a, b): 3D release parameters, and simulation within ±2.5 m of measured throws.
- [ ] Hatton (2007), "Optimising the javelin throw in the presence of prevailing winds" (available online).

## Literature added 2026-12-28

New in `literatur/` (renamed to `Author_year_title`; nothing deleted):

- Best, Bartlett & Sawyer (1995), "Optimal javelin release", J. Appl. Biomech. 11, 371–394 → `javelin/Best-et-al_1995_Optimal_javelin_release.pdf`. **The primary source that was missing (1.11, header).**
- González-Martínez, Martínez-Rodríguez & Laffita-Leyva (2019), "Determinación de propiedades aerodinámicas de la jabalina mediante dinámica de fluidos computacional", RICYDE 15(56), 137–153 → `javelin/Gonzalez-Martinez-et-al_2019_...pdf`.
- Maryniak, Ładyżyńska-Kozdraś & Golińska (2009), "Mathematical modeling and numerical simulations of javelin throw", Human Movement 10(1), 16–20 → `javelin/Maryniak-et-al_2009_...pdf`.
- World Athletics (2026), Competition and Technical Rules → `WorldAthletics_2026_Competition_and_Technical_Rules.pdf` (path updated in `Doc/ResearchMemory.md`).
- Duplicates (same text as files already there): `Seo-Kobayashi_2020_..._copy2.pdf`, `Hubbard-Rust_1984_Simulation_..._copy2.pdf`, `Hubbard-Laporte_1997_..._scan_copy2.pdf` (scan without text layer).
- These four were tracked in `Doc/NewReferences/` and are deleted there in the working tree; the deletion is not committed yet (owner to confirm).

### L12 The `best1995` polynomials are not from Best et al. (1995)
- [x] **Rename the model `best1995` to `gonzalez2019`** — *done 2026-12-29 (also `gonzalez2019_women`); still open: the drag constant and the manuscript text (v6 lines 409–447, 570, 1127)*
  - *Finding:* Best et al. (1995, Table 2) give quadratic fits of the dimensional coefficients K = F/V² (N·s²/m²) and K_M = M/V² (N·m·s²/m²), with α in degrees, for five javelins. The cubic C_D/C_L polynomials in `params.py` (drag constant 0.0077, lift with α + 5°) appear nowhere in it. They are the CFD fits of González-Martínez et al. (2019, eqs. 6–9, "Ca" and "Cs"), whose own drag constant is 0.077.
  - *Fix:* rename the model and the source strings in `models.py`, `params.py` and the tests; correct "attributed to Best et al. (1995)" in AGENTS.md, ResearchMemory and the manuscript (also the open TODO(confirm) "Best 1995" in Priority 2). Decide whether 0.0077 or the paper's 0.077 is right: read the area González uses from its Fig. 11 and eqs. 6–9 before changing it.
  - Closes the open question "Not checked against the primary sources" (polynomials part) and the first box of 1.11.

### L13 Best et al. (1995) wind-tunnel data: five javelins with lift, drag and moment
- [x] **Add models `best1995_n86`, `best1995_a86`, `best1995_a85` (men) and `best1995_a91`, `best1995_a90` (women)** — *done 2026-12-29 without A85 (owner's decision): data file `best1995_K_polynomials.csv`, `tests/unit/test_best1995_models.py`, A86/N86 in `model_comparison.csv`, all in `Doc/figures/javelin_aero_coefficients_all.png`*
  - *Data (Table 2):*

    | | N86 Nemeth (illegal since 1991) | A86 Apollo Gold new rules | A85 Apollo Gold old rules | A91 Apollo Gold women new | A90 Apollo Laser women old |
    |---|---|---|---|---|---|
    | K_L a₃·10⁻⁷ / a₂·10⁻⁶ / a₁·10⁻⁶ | 0 / 7.848 / 67.53 | 0 / 8.001 / 79.38 | 0 / 7.063 / 80.49 | −1.512 / 11.46 / 19.44 | −1.715 / 12.90 / −4.233 |
    | K_D a₂·10⁻⁶ / a₁·10⁻⁵ / a₀·10⁻⁴ | 7.636 / −6.379 / 8.346 | 8.148 / −6.910 / 8.878 | 7.701 / −7.099 / 8.086 | 5.688 / −4.590 / 5.687 | 5.221 / −2.931 / 5.781 |
    | K_M a₂·10⁻⁷ / a₁·10⁻⁶ | 13.98 / −14.74 | 21.45 / −12.63 | 10.72 / −21.21 | 4.847 / −3.604 | 5.747 / −2.984 |
    | Mass [kg] / I_y [kg·m²] (Table 1) | 0.8140 / 0.428 | 0.8096 / 0.415 | 0.8054 / 0.427 | 0.6070 / 0.227 | 0.6180 / 0.223 |

  - Valid 0–33° (men) and 0–43° (women), 5–30 m/s, no Reynolds effect, Re < 80 000. Data reduced to standard temperature and pressure (density not printed; ρ = 1.225 assumed in the check below).
  - *Sign:* K_M > 0 is nose-down (restoring). Checked: H = −K_M/K_N reproduces Fig. 7 (A86 −0.136 m at 30°, N86 −0.076 m, A85 −0.032 m). Below the zero crossing (A86 5.9°, N86 10.5°, A85 19.8°, A91 7.4°, A90 5.2°) the moment is nose-*up*, for the men's javelins the CP lies up to 16–26 cm *in front of* the COM. This agrees in kind with Seo et al. (2023) and contradicts the constant 25.5 cm behind the COM of `bestbartlett1988`.
  - *Comparison with the standard model at 30°:* A86 K_L 9.58·10⁻³ (`bestbartlett1988` 6.45·10⁻³, +49%), K_D 6.15·10⁻³ (3.55·10⁻³, +73%), K_M 1.55·10⁻³ (1.86·10⁻³).
  - *Quality statement of the authors:* the earlier data of Best & Bartlett (1988a, 1989) — the basis of `bestbartlett1988` — differ mainly because of single-sample readings and no correction for balance interaction. The 1995 data use random sampling, the central hexadecile and a 3×3 calibration matrix.
  - *Test calculation (scratch, standard 810 g shell as reference javelin, 2.0 m release height, θ and α optimised, pitch rate 0), 30 m/s:*

    | Javelin | Fixed speed | Speed −0.127 m/s per degree | Best et al. (1995), Figs. 11–12, 1.8 m, pitch rate optimised |
    |---|---|---|---|
    | A86 | 91.13 m, 40.2°/−8.6°, α_max 19.7° | 89.79 m, 33.6°/−5.2° | about 89 m, about 32° |
    | N86 | 94.41 m, 40.2°/−10.3° | 93.40 m, 32.5°/−4.8° | about 92.5 m (3.5 m more than A86), about 33° |
    | A85 | 100.03 m, 39.7°/−10.5° | 100.28 m, 29.6°/−4.7° | about 100 m (11 m more than A86), about 31° |

    With the speed–angle relation PyFly reproduces the paper's ranges and differences within about 1 m. All flights stay inside 0–33°.
  - *Fix:* data file `data/best1995_K_polynomials.csv` (coefficients as printed), builders like `_bestbartlett1988` with ρ stated, tests for the H(α) check above, `model_comparison`/`chowdhury_javelins`-style study, figure in `_gen_javelin_comparison.py`.
- [x] **Decision for the owner: standard model `best1995_a86` instead of `bestbartlett1988`?** — *yes, standard since 2026-12-30 (women `best1995_a91`); all javelin results regenerated.* A86 is the only legal javelin with a complete measured set (lift, drag *and* moment); `bestbartlett1988` has an assumed drag shape and data its own authors later called less reliable. A switch changes every result (regenerate as on 2026-12-26).
- [ ] **Legacy constants identified:** mass 0.814 kg and I_perp 0.428 kg·m² (ResearchMemory, "Best et al. 1995") are the **Nemeth N86**, a javelin with surface roughness that is banned. Record this in ResearchMemory. Measured I_y of the men's javelins: 0.415–0.428 (mean 0.423 ± 0.007); the shell target 0.460 lies 9% above the highest measured value.
- [ ] **Women's javelins:** A91/A90 give the missing women's moment (L2, Future work "Women's javelin coefficients", `moment_coefficient_women`) up to 43°. Note that A91 is an old design (1991); check against Seo et al. (2023, women's javelin).

### L14 Validation and comparison values from Best et al. (1995)
- [x] **Regression test with three measured throws** — done 2026-12-31: `studies/measured_throws.py`, `data/measured_throws.csv`, `tests/unit/test_measured_throws.py`, results `results/javelin/measured_throws*.csv`. `best1995_a86` with yaw: +0.18 / −2.02 / −0.80 m (within ±2.5 m), `meta` within ±2.5 m, `bestbartlett1988` −2.0 to −4.0 m, `hubbard1987` +6.8 to +10.4 m. The yaw angle changes the range by < 0.7 m. (Table 3, thrower M1, World Student Games 1991; javelin type known to the authors but not printed):

  | Throw | Distance | v [m/s] | θ | α | yaw β | Simulated by Best | d(0) |
  |---|---|---|---|---|---|---|---|
  | M1,1 | 87.42 m | 30.3 | 33.6° | −2.7° | −8.5° | 89.44 m | 2.33 m |
  | M1,2 | 83.22 m | 29.2 | 32.2° | −7.9° | −5.5° | 82.70 m | 1.95 m |
  | M1,3 | 81.62 m | 29.2 | 32.0° | −5.4° | −6.0° | 85.28 m | 2.33 m |

  The paper's simulation agrees within ±2.5 m. Simulate them with `best1995_a86` and `bestbartlett1988` (with and without the yaw angle, L5) and keep the result as a test.
- [ ] **Speed–angle relation:** the paper uses V(0) = V_N − 0.13 (θ − 35°), PyFly 0.127 (Red & Zogaib). It says optimal angles near 40° (Soong, Qian) come from ignoring it. PyFly's headline optimum (42.5°) is at a fixed speed: decide whether the manuscript's main result should use the relation (open question in the header, 1.11).
- [ ] **Comparison values for the manuscript** (L7):
  - dR_max/dV_N ≈ 5.5 m per m/s at 30 m/s; R_max(V_N) quadratic; 28 → 30 m/s gives about 11 m.
  - Near the optimum ∂R/∂α ≈ 0.25 m/° and ∂R/∂θ ≈ 0; away from it about 1 m/° and 0.5 m/° (N86, θ 40°).
  - Double peaks of R(θ, α) and jumps of the optimal α and pitch rate with V_N for all men's javelins (also Hubbard & Alaways 1987). Check whether `maximize_range` (Sobol + Nelder-Mead) finds the global peak there (1.1).
  - Optimal pitch rate falls with V_N, roughly +10 to −10 °/s at 30 m/s: a reason to optimise the pitch rate as a third parameter.
  - Release yaw at Sheffield negative in 8 of 9 throws; the authors expect Magnus effects and recommend a 3D model (L5).
  - A more positive H(α) means a longer throw and a flatter landing (N86 +3.5 m, A85 +11 m against A86).
- [ ] **Numerics remark:** Best et al. used RK4 with 0.05 s and 0.0005 s for the landing; nothing to change, but cite it next to PyFly's integrator check.

### L15 González-Martínez et al. (2019), CFD
- [x] **CFD moment as a further comparison** — done 2026-12-31: model `gonzalez2019_cfd` (`data/gonzalez2019_cfd_moment_Nm.csv`). Only three angles; at 16° the moment is ≈ 0 up to 25 m/s and −0.06 N·m at 30 m/s, so it does not grow with V² (CFD scatter); fitted K_M = −1.13e-4 (8°), −4.3e-5 (16°), −2.34e-4 (45°) N·m·s²/m². About a tenth of the wind-tunnel moment at 25–30°; 6–8 m too long against the measured M1 throws. Not for the meta-model. Original note (Fig. 13): |M| ≤ 0.1 N·m at 8° and ≤ 0.2 N·m up to 45° (25–30 m/s), nose-down above 15 m/s; CP close to the COM at 16° and 45° (Fig. 12). Lift equals drag at 45°. Digitise Figs. 12–13 only if a CFD comparison is wanted; the javelin geometry and the moment reference are only roughly described.
- [ ] Cited sources to get (L11): ~~Chiu (2009)~~ (in `literatur/` since 2026-12-29, see L17), optimisation with wind, 4.2–6.8% error against Best et al. (1995) and Mero et al. (1994); Jiang & Zhou (2014), wind tunnel with moment, optimum 40°/11° at 25–30 m/s.

### L16 Maryniak et al. (2009)
- Low value as a source: a women's javelin (2.2 m, 0.6 kg) with J = 0.42 kg·m², a men's value; constant normal and axial coefficients (C_n = 1.15, C_t = 0.035); the ranges in the text and the conclusions disagree (139.88 against 141.88 m at 40 m/s).
- [ ] Use only as a qualitative statement: the first bending mode "does not visibly affect the trajectory" (supports the low priority of the flexibility model, L10), and a headwind calls for a lower release angle (already cited in ResearchMemory).

### L17 Chiu (2009), optimal release for the world-record holders
`javelin/Chiu_2009_Discovering_optimal_release_conditions_for_the_javelin_world_record_holders_by_using_computer_simulation.pdf` — Int. J. Sport Exerc. Sci. 1(2), 41–50.

- *Model:* 2D, explicit constant-acceleration steps with Δt = 0.01 s (after Soong 1982); forces from a crossflow model (skin friction C_df = 0.003 on the surface S_f = 0.16016 m², pressure drag C_dp = 1.2 on the lateral area S_p = 0.04738 m², ρ = 1.23, g = 9.81); moment = normal force × CP distance d(α) from Terauds (1985), spline through points read from the review of Bartlett & Best (1988). Javelins: Apollo Olympic New Rules (AONR), Held New Rules (HNR), Apollo Ladies (AL). Men: m 0.805 kg, I 0.423 kg·m², COM 1.039 m from the tip; women 0.618 kg, 0.223 kg·m², 0.933 m (taken from Best et al. 1995 Table 1, not "IAAF rules" as the paper says).
- *Weak points:* Terauds (1985) new-rules data are estimates, not measurements (Best et al. 1995; L1). The abstract gives the men's record as 94.48 m, Table 5 and the speeds give 98.48 m. Crude integrator. Treat the results as a comparison, not as reference data.
- [ ] **Origin of `REFERENCE_AREA`:** S_p = 0.04738 m² (Soong 1982) is 0.3% from 0.04725 m². Likely the same source; get Soong (1982), "Biomechanical analyses and applications of shot put and discus and javelin throws", in Ghista (ed.), Human Body Dynamics, Clarendon, 462–497 (add to L11), then close the open question in the header and correct the comment in `params.py`.
- [ ] **Comparison values at fixed release speed, still air, pitch rate 0** (PyFly's headline case; Tables 2–4):

  | v₀ [m/s] | AONR R / θ / α | HNR R / θ / α | AL (women) R / θ / α |
  |---|---|---|---|
  | 24 | — | — | 59.41 m / 42.0° / −10.0° |
  | 26 | — | — | 68.89 m / 42.6° / −8.2° |
  | 28 | — | — | 79.23 m / 43.0° / −7.0° |
  | 29 | 85.85 m / 41.9° / −9.8° | 92.26 m / 38.3° / −7.8° | — |
  | 30 | 91.43 m / 42.2° / −8.6° | 98.75 m / 37.2° / −5.5° | — |
  | 31 | 97.23 m / 42.5° / −7.2° | 105.80 m / 37.0° / −4.0° | — |
  | 33 | 109.37 m / 43.0° / −6.2° | 120.49 m / 37.3° / −3.3° | — |

  Release height 1.88 m (men), 1.66 m (women). PyFly `bestbartlett1988` at 30 m/s, 2.0 m: 91.04 m at 42.5°/−5.8°, close to AONR. The optimum near 42–43° at a fixed speed agrees with Soong (1982, 43°) and PyFly; the measured mean of 36° (Whiting et al. 1991, n = 85) is closer to HNR. Add the AONR and AL rows to the manuscript comparison (L7) with these caveats.
- [x] **More measured throws for the regression test (L14):** done 2026-12-31 (spread check). Men K1–K3 (Mero 1994) with `best1995_a86`: −8.9 / −8.2 / −1.6 m (d(0) assumed 2.2 m); `best1995_n86` −5.4 / −5.0 / +0.7 m, so Mero's throwers probably used a rougher, Nemeth-like javelin. Women F1–F4 with `best1995_a91`: +4.2 / +4.2 / 0.0 / +0.5 m, `best1995_a90` +2.8 / +3.0 / −1.2 / −0.8 m. Open: release pitch rate is not printed (0 assumed). Table 1 lists the release values of Best et al. (1993) for M1–M3 (slightly different from Best et al. 1995 Table 3: M1 30.4 m/s, 1.86 m, 33.5°, −2.5°) and for four women's throws, and Mero et al. (1994) for three men's throws:

  | Throw | v [m/s] | z₀ [m] | θ | α | Measured |
  |---|---|---|---|---|---|
  | K1 | 29.2 | 1.83 | 30° | −3° | 88.18 m |
  | K2 | 28.9 | 1.81 | 31° | −7° | 86.60 m |
  | K3 | 29.5 | 1.88 | 33° | +10° | 83.38 m |
  | F1 | 24.2 | 1.66 | 34.5° | 1.5° | 57.22 m |
  | F2 | 24.6 | 1.68 | 39.0° | 1.0° | 59.34 m |
  | F3 | 24.6 | 1.62 | 38.0° | 6.5° | 62.32 m |
  | F4 | 24.2 | 1.72 | 33.5° | 13.5° | 58.28 m |

  Chiu's errors: AONR 4.2%, HNR 6.8%, AL 2.5%. The javelin types of the throws are not known; use them as a spread check (both men's models, women's model once L2 is done), not as an exact test. Note K3 and F4 have large positive α (outside the valid range of `bestbartlett1988` only if α later exceeds 30°).
- [ ] **Wind (manuscript, L3):** wind along the throw, −6 to +6 m/s, fixed release (Table 5 values): AONR best with 3 m/s tailwind (+0.13 m), AL with 2 m/s tailwind (+0.06 m), HNR with 4 m/s headwind (+3.16 m). The sign depends on the CP distance d: a long d (strong restoring moment, like `bestbartlett1988`) favours tailwind, a short d (like `hubbard1987`) headwind. This supports the explanation of L3 and can be cited there.
- [ ] *Optional:* crossflow force model after Soong/Chiu (C_df, C_dp, S_f, S_p) as a further model `soong1982_crossflow` with d(α) from Terauds (1985). Low priority: the inputs are not measured.

### L18 Meta-model (2026-12-30)
- [x] Meta-model `meta` with 95 % confidence intervals and polar plots of the optima (`Doc/figures/meta_model_polar.png`).
- [ ] **Step at 20°:** the mean jumps where the Chowdhury forces drop out (drag 0.059 → 0.073, lift 0.104 → 0.115 as C on the shell). Options: taper the Chowdhury weight from 15° to 20°, or leave Chowdhury out completely.
- [ ] **Moment from only three sources:** the interval of α* (still air −20° to +4°) and of the range (±7 m) is dominated by the moment and the drag. More moment data (Seo 2023 men's javelin, Chowdhury with the correct reference point, L9) would narrow it most.
- [ ] At 165–195° one variant (`meta_moment_hi`) reaches the end of the data (30°); the intervals there are less reliable.

## Future work

- [x] **Aerodynamic pitch damping** (the air slows the javelin's nose-up/nose-down rotation)
  - *Problem:* the pitching moment depends only on α, not on how fast the javelin is rotating. Nothing slows the pitching, so later α swings are about 2–3× too large. Estimated effect: 1–1.5 m of range.
  - *Literature:* a text search of the javelin papers in `literatur/` found no pitch-damping coefficient, so it has to be estimated, for example from the local airflow along the shaft, or taken from another source.
  - *Fix:* add a moment that opposes the pitch rate. Do this after 1.11 and estimate the size again, because the 1–1.5 m was found with the current, too strong nose-down moment.
- [x] α-dependent centre of pressure (González-Martínez 2019 / Seo 2023) — moved up, see 1.11
- [ ] Separate pitch/sideslip coefficient sets
- [ ] Women's javelin coefficients (Best & Bartlett 1987); `moment_coefficient_women` raises `NotImplementedError`
- [ ] **Flexibility model with vibration damping** (`physics/flexibility.py` is a stub returning no correction)
  - *Source:* Hubbard & Laporte (1997), "Damping of javelin vibrations in flight". The javelin bends at release and vibrates at about 24 Hz; the vibration fades during the flight.
  - *Two causes of damping:* the air and the material. At α = 0° both matter, the material slightly more. At α = 15.5° (30 m/s) more than 90% comes from the air.
  - *Values for one javelin (Held Custom III):* material damping constant 2.0 N/m, damping ratio about 0.0007. Air damping alone halves a 3.5 cm vibration at the tail during the flight when the crosswise airflow is 4–8 m/s.
  - *Effect on range:* small. Up-and-down vibration raises both lift and drag and adds about 1% at best; sideways vibration probably only costs distance. Lower priority than 1.11 and pitch damping.
  - *Also useful for:* separating vibration from the measured pitch rate (see "Data processor" in Priority 3).
- [ ] Migrate `Doc/archive/OldStructure/Analitic1.ipynb` to `notebooks/`
