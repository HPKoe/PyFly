# TODO — Javelin Dynamics Suite

Findings from the code review of 2026-12-21 (branch `generalization`), updated with the detailed five-part review
(physics, numerics, data pipeline, manuscript, tests) and the earlier analyses of 2026-12-20.

- Test status: 325 passed, 1 xfailed, 1 failed (`.venv`, Python 3.14). Coverage 76%.
- **[V]** = reproduced independently in a second check. Unmarked items come from a single review pass: confirm before fixing.
- **Hold manuscript v6** until Priority 1 is done and the results are regenerated.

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

- [ ] **What do the `NOFI` and `AWX` columns in `DataCSV/` mean?** Assumed: `NOFI` = not filtered, `AWX` = release time ("Abwurf"). The data fits both, but nothing in the repo documents them. Ask the data supplier before regenerating athlete results.
- [ ] **Which side does a 90° crosswind come from?** `params.py:14` says from the right; `wind_symmetry.py:27` blows toward +Z (the thrower's right), so from the left. Tests exist for both conventions, and `test_no_nan.py:72` even treats 0° as a tailwind.
- [ ] **Where does `REFERENCE_AREA = 0.04725` come from?** The comment (`params.py:36-49`) quotes 25 mm × 2.7/2, which is 0.03375 m²; 0.04725 needs 35 mm. The planform area of the modelled javelins is 0.0610 m² (men) and 0.0459 m² (women).
- [ ] **Not checked against the primary sources:** the C_D/C_L polynomials against the original Best et al. (1995) paper, and the World Athletics shaft-taper limits.

---

## Priority 1 — Affects published results

### 1.1 [V] Optimizer gets stuck on its search grid; the 45° optimum is an artefact

- [ ] Fix the refinement step in `src/javelin/optimization/range_optimizer.py:116-130`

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

- [ ] Fix the release state in `src/javelin/data/processor.py:89-94, 123-131, 147-167, 183` (after the open question on `NOFI`/`AWX`)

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

- [ ] Fix `processor.py:142, 189, 232, 293` and `analysis/athlete_validation.py:57, 62`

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

- [ ] Fix `physics/javelin_class.py:413-430` and the copy in `scripts/_phase4_profile.py`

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

- [ ] Fix `range_optimizer.py:27` and `scripts/optimize_vs_v0.py:104-124` (audit Finding D, only half fixed)

**What happens.** `maximize_range` has no height input; it always uses the fixed value `_RELEASE_HEIGHT = 2.0`. `run_height_sweep` therefore finds the optimum for 2.0 m every time and then simulates that same throw from each height.

**Effect on results.** The distances do change with height, but the `theta_opt` and `alpha_opt` columns are the same for all heights. The table looks as if the best angles do not depend on height, although this was never calculated.

**Fix.** Add `release_height` (default `params.RELEASE_HEIGHT`) to `maximize_range` and `_compute_range_single`, and pass each height through.

### 1.8 [V] Lift jumps when the angle of attack crosses zero

- [ ] Choose a continuous lift formula in `params.py` / `aerodynamics.py` and document it in the manuscript

**What happens.** A symmetric body aligned with the airflow should have no lift. The fitted formula is evaluated at α + 5°, so it gives C_L(0) = 0.0106 for men and 0.0154 for women. The lift direction depends on which side of the airflow the nose is on. When the nose crosses zero, lift switches suddenly from +0.27 N to -0.27 N (men, 30 m/s) instead of passing through zero.

**Effect on results.** A small kink in range exactly at α = 0, where the still-air optimum lies (at θ = 40°: 90.85 m at α = 0°, 90.80 m at -0.5°, 90.81 m at +0.5°). It probably contributes to the optimizer problem (1.1) and makes the time-step error irregular.

**Fix (decision needed).** For example, subtract C_L(0), or blend the formula to zero over the first few degrees. Either changes the results slightly.

### 1.9 `range_6dof` from the data processor is wrong for several reasons

- [ ] Fix `src/javelin/data/processor.py:271-308`

1. **The release angle is counted twice (lines 282-285).** `attack_angle` is actually the javelin's angle above the horizontal, not its angle to the flight direction. The code adds it to θ. `AH_03` therefore starts pointing 71° upward (34° + 37°) instead of 37°.
2. **[V] Different landing rule.** The flight ends when the centre of mass reaches the ground, not when the tip touches, and `validate_flight` is not called.
3. **Failures are hidden (lines 233-234, 308).** If the simulation fails, the simple parabola range (or 0.0) is returned as the 6-DOF result, without a warning.
4. **Mass.** The `mass` input is ignored in the simulation. The default of 0.814 kg differs from the modelled 0.8006 kg, and the CSV files record 0.833/0.836 kg.

**Effect on results.** The mean is 38.9 m, against 44.9 m from `athlete_validation.py` for the same throws. `athlete_validation.py` avoids error 1; the processor does not.

**Fix.** Call `simulate_release` in the same way as `athlete_validation.py`, rename `attack_angle` to `axis_elevation`, and report failures.

### 1.10 Regenerate the results

- [ ] **First pin numpy and scipy.** Some optimizer rows differ in the current `.venv` although `src/` has not changed since commit 6289498 (v0 = 27 m/s: 42.8° in the CSV, 45.0° recalculated). Likely cause, not confirmed: scipy 1.18.1 / numpy 2.5.5 are installed, 1.17.1 / 2.4.2 are pinned. Record the versions in the CSV headers.
- [ ] **Then regenerate everything**: `results/*.csv`, tables, figures, manuscript, `tests/fixtures/reference_results.json`, and `Doc/athlete_results.csv` (outdated for all 28 files). There is no corrected `angular_velocity_study.csv` yet.

## Priority 2 — Manuscript v6

- [ ] Rewrite the 45° optimum, the plateaus, the "three zones" and the wind-gain claims in the abstract, results and conclusions.
- [ ] "28 athletes" appears to be 28 throws by 10 people (file prefixes). Correct the wording and the statistics (repeated throws are not independent); reconsider "elite" at about 19–23 m/s.
- [ ] Compare COM range with COM range. The +0.6% figure mixes tip distance with COM distance. **[V]** Like for like, aerodynamics adds about +0.41 ± 0.46 m with the current release states.
- [ ] Line 448: says invalid flights are rejected during optimisation; `_compute_range_single` never checks validity. Fix the code or the text.
- [ ] Lines 424, 482: the stated 2e-3 m time-step criterion is not tested and not met at dt = 0.02; the optimizer's dt is never stated.
- [ ] Lines ~930-935: the length sweep also moves COM and I_perp, so d_CP is 0.386 m, not 0.414 m.
- [ ] Lines 1057-1058: "relative difference does not depend on range" conflicts with r = -0.56.
- [ ] Lines 609, 748: the "0.01 m flatness" evidence is a rounding difference, and the wind baseline is the dt = 0.02 optimum, not the reference stated.
- [ ] Line 208: "strongly oblate" should be "prolate". Print the C_D/C_L polynomials (all four are cubic, with C_L evaluated at α+5).
- [ ] Mass elasticity is 0.008, not 0.009; the COM/mass factor is about 7–7.6, not 6–7.
- [ ] Line 207: check the mass and COM limits against the World Athletics rulebook (men: likely a 0.800 kg minimum; women's COM: likely 0.80–0.92 m, not 0.80–0.95 m as in `segments.py` and `test_hollow_shell.py:79`).
- [ ] Use `\input{tables/...}` as v5 does; v6 hardcodes every table. Port v5's traceability map, and resolve the 6 TODO(confirm) items and the code/data availability placeholder.
- [ ] Limitations: add the lift jump at α = 0, the ignored pitch rate and sideslip, the number of athletes, the size of the missing pitch damping (estimated 1–1.5 m of range), which also overstates the later α swings by about 2–3×, and the generous 0–90° validity range (C_L(90°) ≈ 0.5, where a slender body should be near 0).

## Priority 3 — Other code problems

### Simulation and optimizer

- [ ] **Time step too large for spinning javelins** — `range_optimizer.py:44`, `wind_sweep.py:169`
  - *Problem:* both use steps of 0.02 s. At 100 rad/s the javelin turns 2 rad (115°) per step, too much for the solver to follow.
  - *Evidence:* the correct range is 91.20 m at every spin rate below, but dt = 0.02 gives 92.3 m at 50 rad/s, 97.4 m at 100 rad/s and 11.0 m at 150 rad/s.
  - *Effect:* the angular-velocity study (RQ4) is unreliable from about 30 rad/s, and the benefit of spin it shows is a numerical error. Check V5 ("spin coupling") passes because of this error: it sees -0.93 m, the real effect is +0.03 m. Published v6 results do not vary spin. Without spin the error was at most 15 mm in the cases tested.
  - *Fix:* choose dt so that spin × dt stays below about 0.25, or use the adaptive solver.

- [ ] **[V] Maximum angle of attack ignores the wind** — `flight.py:201-212, 263-277`
  - *Problem:* the angle of attack is the angle between the javelin and the *air* flow. `alpha_max_deg` uses the speed over the ground instead. The forces themselves are calculated correctly.
  - *Evidence:* 5 m/s tailwind: 19.3° reported, 13.4° correct. 5 m/s crosswind (θ = 35°, α = 0°): 20.1° reported, 9.5° correct.
  - *Effect:* `validate_flight` compares the wrong angle with its 90° limit and can reject valid flights in strong wind.
  - *Fix:* subtract the wind velocity before calculating the angle.

- [ ] **The optimizer accepts invalid flights** — `range_optimizer.py:48-49, 122`
  - *Problem:* it only checks that range is positive. Tail-first landings and angles above 90° can win. The manuscript says such flights are rejected.
  - *Evidence:* at 20 m/s with a 10 m/s tailwind, the best grid point is an invalid flight. The published 30 m/s results are not affected.
  - *Fix:* return -1 when `out_of_validity` is set (after fixing the wind problem above).

- [ ] **The search grid can leave its limits** — `range_optimizer.py:92-95`
  - `np.arange(lo, hi + step, step)` overshoots when the step does not divide the range: a 3° step for α reaches 27° with a limit of 25°. The 1° and 5° steps in use are fine.

- [ ] **Errors are swallowed** — `range_optimizer.py:50`
  - `except Exception: return -1.0` makes a programming error look like a failed throw. It also hides overflows from the check in `wind_sweep.py:343-353`. Catch only expected numerical errors.

- [ ] **The adaptive solver reports a landing that never happened** — `integrator.py:268-295`
  - If the time limit is reached in mid-air, the last position is returned as impact with `success=True`. With a 1 s limit it reports a range of 24.3 m; RK4 correctly reports failure. Only a test uses this path today.
  - Additional events passed by the caller are ignored by RK4 and reported as ground impact by the adaptive solver.

- [ ] **Misleading failure message** — `integrator.py:71-72, 222`
  - When the calculation breaks down (NaN), the trajectory is cut off before the bad value, so the message reads "no ground impact detected" instead of "invalid state".

- [ ] **`ground_reference` is not checked** — `flight.py`
  - A misspelled value silently behaves like `"com"`. `"none"` lets the javelin fall far below ground and still counts as valid. `"com"` reports a tip distance although the tip is already underground (88.61 m instead of 87.88 m). Raise an error for unknown values.

- [ ] **`validate_flight` does not do everything it documents** — `flight.py`
  - Condition 4 (`alpha_max_deg` must be defined) is not enforced, and the "nose pointing upward" check only triggers when "tail-first" already has.

- [ ] **`compute_state_derivative` changes its input** — `equations_6dof.py`
  - It normalises the quaternion inside the caller's array, so calculating a derivative modifies the stored trajectory. It also does this *after* using the unnormalised quaternion for the force rotation. Normalise a copy first.

- [ ] **Parameters that do nothing**
  - `omega_pitch` in `maximize_range`, `wind_velocity` in `compute_state_derivative`, `--include-spin` in `optimize_vs_v0.py`. A caller gets results without the effect they asked for, and no warning.

### Javelin class, aerodynamics, geometry

- [ ] **Old sideways-lift bug is still in the class** — `javelin_class.py:482-486`
  - *Problem:* `Javelin.aerodynamic_forces` calculates the lift direction as `v × z_b`, which is perpendicular to the flight plane. Lift pushes sideways instead of up. This is audit Finding A, fixed in `aerodynamics.py` but not here.
  - *Effect:* the simulator does not use this method, but anyone calling it gets wrong forces.
  - *Fix:* delete it or call `aerodynamics.py`.

- [ ] **[V] Pitch is reported as sideslip** — `javelin_class.py:315-364`
  - *Problem:* `angles_of_attack` treats Z as vertical, but Y is vertical in this project. Horizontal and vertical are swapped.
  - *Evidence:* a javelin pitched up by 5° with no sideways angle gives 5° of sideslip from `get_sideslip_angle`; it should be 0°. The total angle is correct.
  - *Effect:* not used by the simulator. A test hides the error (see Priority 4).

- [ ] **Grip is in the wrong place** — `geometry/segments.py:25, 38`
  - *Problem:* the grip sits 2.24–2.40 m from the tip, close to the tail. The centre of mass is at 0.94 m, and the grip should be around it. There is also no shaft inside the modelled grip, only rubber.
  - *Effect:* small on range, larger on the published mass and inertia values. The model only reaches 0.80 kg because of this error: with a full shaft and the grip in the right place it weighs about 0.84 kg.
  - *Fix:* model the grip as a layer around a continuous shaft and adjust the wall thickness. About 1.9 mm (men) and 2.05 mm (women) gave 0.798 kg and 0.600 kg.
  - *Then:* the inertia sweep in `property_sensitivity.py` groups the grip with the tail, so it needs new grouping and search limits. Its -10% variant becomes extreme (tail density scaled by about 0.18); state this in the paper.

- [ ] **[V] Mass and inertia are 0.5% too high** — `hollow_shell.py`
  - Each segment is cut into 200 slices, but the slice width is calculated for 199. One slice too many is added up (ratio 1.00503 for a plain tube). The correct mass of the modelled geometry is about 0.797 kg instead of 0.8006 kg. Use half weights for the first and last slice, or exact formulas.

- [ ] **Two quaternion orders in use** — `transforms.py`, `javelin_class.py:48, 184`
  - The project stores quaternions as `[x, y, z, w]`. The `transforms.py` helpers and two docstrings use `[w, x, y, z]`. Passing the documented "no rotation" value `[1,0,0,0]` turns the javelin by 180°. `rotation_matrix_to_quaternion` also divides by zero for 180° rotations.

- [ ] **`Javelin` overwrites the caller's data** — `javelin_class.py:77-78`
  - `np.asarray` does not copy arrays, so later updates of the javelin also change the caller's position and velocity arrays. Use `np.array(...)`.

- [ ] **`roll_angle` turns the wrong way** — `javelin_class.py:165`
  - Positive values rotate against the right-hand rule. No effect on flight, because the javelin is round. Also: 3×3 orientations given as nested lists are rejected although the docstring allows them.

- [ ] **Unfinished models return other data without saying so** — `aerodynamic_models.py`
  - Selecting `gonzalez2019` or `seo2023` silently gives the `best1995` values, so a comparison between models would show no difference. The file also limits α to 0–90° against project policy, and always uses the men's centre of pressure. Nothing imports it yet. Raise `NotImplementedError` for unfinished models.

- [ ] **`moment_coefficient_men` leaves out drag** — `params.py`, `aerodynamics.py`
  - It uses lift only, while the simulator correctly includes lift and drag. The value is 3% too low at 5° and about 19% too low at 30°. The simulator does not use this function, and it exists twice.

- [ ] **Dynamic pressure ignores the given air density** — `aerodynamics.py`, `compute_aerodynamic_state`
  - It always uses `DEFAULT_RHO`. The forces use the correct value; only the reported `q` is affected.

- [ ] **Men's reference area is used for the women's javelin** — `params.py`, `flight.py:158`
  - The women's javelin is shorter and thinner. Scaling the area by its planform adds about 0.5 m to women's range.

- [ ] **Drag becomes negative above about 121°** — `params.py`
  - Outside its valid range the formula would push the javelin forward. Such flights are flagged as invalid. Make sure none is used in a result.

- [ ] `_quat_to_body_z` in `equations_6dof.py` is unused.

### Data processor

- [ ] **Potential energy is about 3× too high** — `processor.py:200-203`
  - *Problem:* it uses the release height above the ground (about 2 m) instead of how far the javelin rose during the throw. The docstring of `compute_energy_transfer` asks for the rise.
  - *Effect:* 15.8 J instead of 5.3 J on average; total work and mean power are about 6% too high.

- [ ] **Sideways angle at release is dropped** — `processor.py:136-141`, `athlete_validation.py:52-54`
  - Only the up/down difference between javelin and flight direction is used (mean 2.45°). The full 3D angle averages 6.8°, and 19.6° for `MV_01`. The simulated throws start better aligned than the real ones.

- [ ] **Throw direction is assumed** — `processor.py:222, 287`
  - All current files run toward -X, and `abs(vx)` hides this. A recording in the other direction would be accepted with left and right swapped.

- [ ] **Start of acceleration (T1) depends on the recording** — `processor.py:160`
  - T1 is the first zero of the vertical acceleration in the file, so it changes with where the recording starts. This affects duration, distance, `a0` and mean power.

- [ ] **Gaps would create false speeds** — `processor.py:99-130`
  - Invalid rows are removed, but the speed calculation still assumes equal time steps. No current file has a gap inside the recording.

- [ ] **Acceleration fit** — `acceleration.py:87`
  - The fit allows Ts later than Tp, which makes no sense physically and which the legacy code blocked. It does not happen in the current files. For `RK_03`, very different `a0`/`Ts` values fit equally well, so do not interpret them.

- [ ] The `mass` docstring says "athlete + javelin"; it should be the javelin only.

### Wind sweep script

- [ ] **Resuming can return results for a different wind** — `wind_sweep.py:67-75, 297`
  - *Problem:* finished work is recognised by wind direction only. Running again with 10 m/s wind in the same folder does no calculation and returns the 5 m/s results.
  - Failed directions count as finished and are never repeated. An unreadable CSV counts as empty, but new rows are still added to it.
  - *Fix:* store wind speed, v0 and the model version with the results, and compare them before resuming.

- [ ] **Angular-velocity output is mislabelled** — `wind_sweep.py:169, 500`
  - `tip_first` only says that the simulation finished. "Range" is the distance of the centre of mass, while the rest of the project uses tip distance, so the numbers cannot be compared.

- [ ] **Weak self-checks** — `wind_sweep.py`
  - Check V2 is always true. The wind vector is written out by hand in 3 places instead of using `wind_velocity_from_direction`. The time step, time limit and grid are fixed in the script. The progress message never appears at 5° steps.

- [ ] **Mirror check skips two directions** — `analysis/wind_symmetry.py`
  - 0° and 180° are their own mirror images and are skipped, although sideways drift should be zero there. The default tolerance of 1e-6 m fails for 26 pairs because of optimizer noise.

### Code structure
- [ ] `wind_sweep.py` (674 lines) mixes the study, checkpointing, plotting and logging, and has its own flight setup (`simulate_flight_single`). Move it onto `simulate_release`; this changes the RQ4 numbers to tip distance.
- [ ] Build the default javelin once in `params` instead of repeating `JavelinHollowShell(mens_competition_javelin())` across `src/` and `scripts/`.
- [ ] Use `params.GRAVITY` instead of the hardcoded `9.81267` defaults. Same for the legacy mass default of 0.814 kg.
- [ ] Drag and lift coefficients are defined in `params.py`, wrapped in `aerodynamics.py` and defined again in `aerodynamic_models.py`. Keep one definition.
- [ ] Two generations of scripts overlap: `optimize_vs_v0.py` vs `_gen_optimal_vs_v0.py`, and `generate_figures.py` vs `_gen_article_figures.py`. Retire the older ones (`audit/phase0.py` still loads a script from `scripts/`).
- [ ] Add a single runner (e.g. `scripts/regenerate_all.py`) for results → tables → figures, in the right order.
- [ ] `visualization/` is not used by any script. **[V]** `plot_range_map` swaps the θ and α indices of its optimum marker (wrong position, or a crash on non-square grids). `plot_trajectory_3d` draws height (Y) on a horizontal axis.
- [ ] Remove `physics/forces_moments.py` (only a docstring).
- [ ] The `__init__.py` files export nothing, so every import needs the full module path.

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

- [ ] **`test_pipeline.py::test_process_single_file` fails.** Two causes: it uses whichever CSV the file system lists first (here `CM_02`) but compares it with `AH_03`; and the stored `range_6dof` is outdated (32.9 m, now 41.3 m). Name the file explicitly, and update the reference after the Priority 1 fixes. `test_statistics_match_reference` also depends on file order.
- [ ] **Failures are turned into "expected failures"** — `test_symmetry.py:307-316, 358-365`, `test_angle_identities.py:82-125`. They call `pytest.xfail()` when the check fails, so a new bug never turns the suite red. The one in `test_angle_identities.py` currently hides the pitch/sideslip error. Use normal assertions.
- [ ] **`test_processor.py:54-108` tests nothing.** Its artificial data always raises an error, and the test ignores it. Use data with a known speed and angle, without `try/except`.
- [ ] **`test_k3` (`test_phase1_physics.py:165-196`)** should check gyroscopic motion but passes without the gyroscopic term. Compare with the exact torque-free solution.
- [ ] **Checks that are never reached or missing:** `test_no_nan.py:193-218, 243-266` and `test_negative_alpha_positive_moment`.
- [ ] **Checks that are too weak:**
  - `test_acceleration.py:23-30`: "continuity" only compares array lengths
  - `test_pipeline.py:126-131`: skips files that fail
  - `test_angle_identities.py:127-158`: uses α = 0, so the swapped axes are not noticed
  - `test_phase1_physics.py:323-324`: compares constants with themselves
  - `test_range_smooth_variation`: allows jumps of 30 m
  - `test_range_vs_simple_projectile`: the description and the check disagree
  - `test_athlete_validation.py`: compares two results based on the same biased release data
- [ ] **Wrong starting value in `conftest.py`:** `sample_state` calls `[1,0,0,0]` the identity, but it is a 180° rotation. The identity is `[0,0,0,1]`. The tests using it pass only because of symmetry.
- [ ] `test_p1`: the 1e-12 limit is below normal rounding error; use about 1e-9.
- [ ] `test_athlete_validation.py:53` only works when started from the project folder.
- [ ] `conftest.py` and `test_pipeline.py` put `src` first on `sys.path`, so the suite cannot test an installed package.
- [ ] Remove duplicates: `test_no_nan.py:114`, and the `CP_OFFSET` checks in two files.

### Tests to add and other test work

- [ ] Add tests, in this order:
  1. `impact_attitude_deg` and `tip_distance` for both the men's and women's javelin.
  2. Wind direction, once the convention is decided.
  3. Processor 6-DOF range, including that failures are reported.
  4. `pitch_sideslip_decomposition` sign and identity.
  5. RK45 against RK4, and a no-impact case.
  6. Optimizer with wind, and refined ≥ grid.
  7. `omega_axial` changes crosswind drift.
  8. Every `validate_flight` branch, including α > 90° in wind.
  9. Reference values for C_D and C_L, and agreement between the two force/moment functions.
  10. `transforms.py` round trips, including 180° rotations.
  11. Smoke tests for plotting, `process_all_csvs` and the model registry (visualization, `aerodynamic_models.py` and `flexibility.py` have 0% coverage).
- [ ] The scripts have no tests.
- [ ] Low coverage: `transforms.py` 41%, `javelin_class.py` 62%, `aerodynamics.py` 77%, `integrator.py` 79%, `processor.py` 85%.
- [ ] Speed: share the repeated `maximize_range(v0=20)` call through a module-scoped fixture.
- [ ] Install the test dependencies: `pip install -e ".[test]"` (pytest is missing from `.venv`).

## Priority 5 — Documentation

- [ ] **AGENTS.md**: says "Tests: None", uses `venv/` instead of `.venv/`, calls I_perp = 0.428 "physically inconsistent" (ResearchMemory reverses that), names a missing `scripts/pyDatasetToCSV.py`, and omits `analysis/`, `scripts/`, `results/`.
- [ ] **README.md**: `requirements.txt` vs `requeriments.txt`, nonexistent `notebooks/`, and Quick Start code that calls missing APIs (`integrate_flight`, `get_all_properties`, `com_position=`).
  - The licence links point to `LICENSE`; the file is `Licence.txt`.
- [ ] **Doc/ResearchMemory.md**
  - Update the test count and branch, and the legacy → new mapping table (still "To refactor").
  - Lines 249-253: "mean attack angle 36.8°" is the axis elevation, not an attack angle. Retract the finding.
  - Model Limitations 1 and 3 describe the old lift bug.
  - Correct "304 tests, all passing" and the claim that Finding D is fixed.
  - Line 466 credits v6 with the traceability map that is in v5.
  - Remove the 50 "Checkpoint" sections and stop `wind_sweep.py:59, 105-116` from writing there.
- [ ] The documented TXT → CSV → processor workflow does not work: `pyDsetToCSV.py` writes tab-separated files with other column names, and `chardet` is not installed.

## Priority 6 — Repository hygiene

- [ ] Archive or remove stale outputs from before the physics correction: the root-level `polar_*.pdf`, `rq4_contour.pdf`, `trajectory_3d_overlay.pdf`, `optimal_per_wind.csv`, `angular_velocity_study.csv` (still-air range 48.5 m), and `results_v0_30/` (70.3 m). Only `results/` comes from the corrected model.
- [ ] **Do not run `scripts/generate_figures.py` with its defaults**: it reads `results_v0_30` and overwrites figures used by v6. Change the default or retire the script.
- [ ] `wind_sweep.py --output-dir` defaults to `.` and picks up the stale root CSV.
- [ ] Provenance: `results/wind_sweep.csv` carries commit 3765ea7, not 6289498; `results/optimal_per_wind.csv` holds the same data without a header.
- [ ] Remove orphaned figures from `Doc/Paper1/figures/` after checking v3/v4 no longer need them.
- [ ] Stop tracking LaTeX build files (`*.aux`, `*.bbl`, `*.blg`, `*.brf`, `*.out`, `*.synctex.gz`).
- [ ] Project notes are spread over `Doc/`, `docs/`, `ToDo/` and `audit/`. Merge `docs/` into `Doc/`.
- [ ] Move superseded manuscripts (Article2-base, v3, v4, `oldversion/`) into `Doc/Paper1/archive/`.
- [ ] Decide whether to track `.idea/`, `.mimocode/`, `opencode.json` and the 16 MB `Doc/Javelin_Dynamics_Suite.pptx`.
- [ ] Replace or rename `requeriments.txt` (full Jupyter freeze).
- [ ] Drop the `sys.path.insert` hacks once `pip install -e .` is the documented setup.

## Future work

- [ ] Aerodynamic pitch damping
- [ ] α-dependent centre of pressure (González-Martínez 2019 / Seo 2023)
- [ ] Separate pitch/sideslip coefficient sets
- [ ] Women's javelin coefficients (Best & Bartlett 1987); `moment_coefficient_women` raises `NotImplementedError`
- [ ] Flexibility model (`physics/flexibility.py` is a stub returning no correction)
- [ ] Migrate `OldStructure/Analitic1.ipynb` to `notebooks/`
