# Changelog

## 1 January 2027 — Chowdhury data smoothed

### Changed results
- **Chowdhury et al. (2013) data smoothed** (owner's request): the models `chowdhury2013_*` use robust least-squares fits (`models.chowdhury2013_fit`, soft-L1 loss) to the markers at 0–25° instead of the raw points, in forms a slender body must follow (`models.CHOWDHURY_FORMS`): drag d0 + d2·α², lift l1·α + l2·α² (zero at 0°), moment m0 + m1·α + m2·α² with the offset m0 dropped as a tare error; extrapolated from 25° to 30°. At 30 m/s (fixed speed): Hart 91.68 m (was 91.99 m), Master 91.22 m (91.59 m), Airglider 86.91 m (89.18 m). Meta-model in still air: 92.33 m [85.1; 99.6], θ* 40.9° [38.1; 43.7], α* −9.0° [−11.6; −6.4] (was 91.45 m, α* −7.9° [−20.2; 4.4]). `chowdhury_javelins.csv` and `meta_model_*.csv` regenerated.

### Added
- **Manuscript v7** (`Doc/Papers/Paper_Documentation/Javelin_FlightModel_v7.tex`, first in `Doc/Paper1/`, 32 pages), title *Six-Degree-of-Freedom Simulation of Javelin Flight with Wind-Tunnel Aerodynamics: Optimal Release, Wind and Model Uncertainty*; v6 moved to `Doc/Paper1/archive/`. Written for the standard model `best1995_a86`: TR38 shell table (0.810 kg, COM 1.060 m; World Athletics limits men ≥ 0.800 kg, COM 0.90–1.06 m, women ≥ 0.600 kg, COM 0.80–0.92 m), the Table 2 fits of Best et al. (1995), a table of all models, the meta-model with 95 % CI and wind polars, the regression test with the measured throws, the polynomials credited to González-Martínez et al. (2019) as `gonzalez2019` (L12). L1: the Terauds (1985) data are not wind-tunnel measurements, and `hubbard1987` overestimates the M1 throws by 6.75–10.44 m. L3: the tailwind gain of `best1995_a86` (+0.84 m at 5 m/s) agrees with Best & Bartlett and is the opposite of `hubbard1987`, with the reason (drag falls more than lift). L16: Maryniak et al. (2009) cited only as a numerical simulation. Paper figures and tables regenerated in English; new figures `meta_model_coefficients`, `meta_model_polar`, `wind_models_polar`.
- `SportMech.bib`: Chowdhury et al. (2013) corrected (authors, pages, DOI); World Athletics rules 2026, Bartlett et al. 1996, Chiu 2009 (checked against the PDF), Mero et al. 1994 (checked against Chiu's reference list) and Best et al. 1993 added.

### Fixed
- `_gen_latex_tables.py`: the caption of the men's/women's table had a bare underscore and named the wrong women's model (now `best1995_a86` / `best1995_a91`).

### Added (Best et al. 1995 reproduction)
- **Study `studies/best1995_reproduction.py`**: the release optimisation of Best et al. (1995) under their conditions (release height 1.8 m, still air, V = V_N − 0.13·(θ − 35°), their Eq. 2; θ, α and pitch rate optimised) for A86, N86, A91 and A90 at V_N = 23–32 m/s; script `_gen_best1995_reproduction.py`, results `best1995_reproduction.csv`, their values read from Figs. 9–12 in `data/best1995_optima.csv`, figure `Doc/figures/best1995_reproduction.png` (`_gen_best1995_figure.py`, also in the paper step), test `test_best1995_reproduction.py`. At V_N = 30 m/s: A86 89.78 m at 33.95°/+2.5°/−8.3 °/s (Best about 89.5 m, 34.1°, +2.9°, −7.3 °/s); A91 96.68 m (95.5 m); A90 93.19 m (93.5 m); N86 93.20 m (93.0 m, but on the other of two nearly equal peaks). dR/dV_N 5.49 m per m/s (Best about 5.5), N86 − A86 3.42 m (about 3.5 m). The jump of the men's optima to a nose-up angle of attack with a nose-down pitch rate comes 1.5–2 m/s later than in Best (A86 28–29 m/s against 26.9). With pitch rate 0 the range is 0.0–0.74 m shorter. Added to manuscript v7 (section "Comparison with the optimisation of Best et al. (1995)", Fig. `fig:best1995`, Table `tab:best1995`).

### Added (measured throws)
- **World Championship throws** in `data/measured_throws.csv` (50 throws, 60 in all): 1995 Gothenburg (Morriss, Bartlett & Fowler 1997, 12 men), 1999 Seville (Campos et al. 2004, 7 men), 2007 Osaka (Tauchi et al. 2007, 12 men), 2009 Berlin (Lehmann 2010, best throws of 8 men and 11 women). A missing release height or d(0) is now filled with the mean of the printed values of the same sex (men d(0) 2.20 m, women 2.60 m; height men 1.92 m, women 1.67 m) and marked; the summary has the SD of the error. Standard models, mean error ± SD: 1995 `best1995_a86` −0.61 ± 2.11 m, 1999 −6.55 ± 2.09 m, 2007 −4.10 ± 1.19 m, 2009 men −2.22 ± 1.72 m, women `best1995_a91` −0.47 ± 2.16 m; `best1995_n86` comes closer for 1999–2009 (−3.90, −1.79, +0.29 m), `hubbard1987` is too long for every championship (+2.0 to +6.6 m). New test `test_world_championship_throws_stay_in_a_spread`. Added to manuscript v7 (paragraph "World Championship throws", Table `tab:wc`, abstract, limitations, conclusions; bib entries `morriss1997`, `campos2004`, `tauchi2007`, `lehmann2010`) and to `Doc/ResearchMemory.md` with the extraction notes.

### Changed
- `TODO.md` reconciled with this changelog: finished items removed, open items regrouped by topic.

## 30 December 2026 — Standard model `best1995_a86`; meta-model

### Changed results
- **Standard javelin model `best1995_a86`** (owner's decision), women `best1995_a91` (`models.DEFAULT_MODEL_WOMEN`, measured, not scaled). All javelin results regenerated. At 30 m/s: 91.14 m at 40.2°/−8.6° (fixed speed; `bestbartlett1988` 91.04 m at 42.5°/−5.8°), 89.80 m at 33.6°/−5.2° with the speed falling with angle. Wind 5 m/s: headwind −0.91 m, tailwind +0.84 m, crosswind −0.34 m with 5.1 m drift; mean −0.10 m. `bestbartlett1988` keeps its own wind files (`wind_sweep_bestbartlett1988.csv`) and stays in the sideslip, wind-sideslip and robustness studies.

### Added (31 December 2026)
- **Model `gonzalez2019_cfd`**: forces of `gonzalez2019` with the CFD moment of González-Martínez et al. (2019, Fig. 13), digitised (`data/gonzalez2019_cfd_moment_Nm.csv`: 8°, 16°, 45° at 5–30 m/s), K_M = M/V² fitted per angle, ρ = 1.225 assumed. The moment is weak (about a tenth of `best1995_a86` at 25–30°): 100.53 m at 39.9°/−10.0° in still air at 30 m/s; against the three measured M1 throws +5.8 to +8.2 m. `gonzalez2019` keeps the centre of pressure at L/2 because custom coefficient functions need it. Added to `model_comparison`, `measured_throws` and `javelin_aero_coefficients_all.png`.
- **Polar plot of the standard model**: best release per wind direction for `best1995_a86`, `Doc/figures/standard_model_polar.png` (`_gen_meta_model_figures.py`).
- **Polar plot of all men's models**: study `studies/wind_models.py` (θ, α and β optimised per wind direction for the ten men's models on the PyFly javelin), script `scripts/javelin/results/_gen_wind_models.py`, results `wind_models_polar.csv`, `wind_models_still_air.csv`, figure `Doc/figures/wind_models_polar.png` (without the Chowdhury models: scattered data, moment reference point unknown; their rows stay in the CSV).
- **Regression test with measured throws**: `studies/measured_throws.py`, data `data/measured_throws.csv` (Best et al. 1995 Table 3, thrower M1, with yaw angle and d(0); Mero et al. 1994 K1–K3 and Best et al. 1993 women F1–F4, quoted by Chiu 2009), script `scripts/javelin/results/_gen_measured_throws.py`, results `measured_throws.csv`, `measured_throws_summary.csv`, tests `test_measured_throws.py`. `best1995_a86` meets the ±2.5 m of Best et al. for all three M1 throws (mean −0.88 m, largest 2.02 m; the yaw angle changes the range by < 0.7 m); `bestbartlett1988` −2.0 to −4.0 m; `hubbard1987` is 6.8–10.4 m too long. Spread check: Mero K1–K3 come out 1.6–8.9 m short with `best1995_a86` (`best1995_n86` −5.4 to +0.7 m, so probably a rougher javelin); women F1–F4 with `best1995_a91` 0.0 to +4.2 m. Pitch rate 0 assumed (not printed).

### Changed
- Moved to `Doc/archive/`: the old task lists `ToDo/`, the November 2026 audit `audit/`, from `Doc/` the old reports and notes (`Fix_4.11.2026_report.md`, `Research2.md`, `Response_to_Collaborator.md`, `next_paper_notes.md`), the presentation `Javelin_Dynamics_Suite.pdf`/`.pptx`, `Manuscript-1.pdf` and `superpowers/`, the tool configurations `opencode.json` and `.mimocode/`, and the legacy code `OldStructure/` (still not to be modified). The empty `docs/` folder removed.
- `scripts/` sorted by implement and output: `scripts/<implement>/results/` writes `results/<implement>/`, `scripts/<implement>/figures/` writes figures and LaTeX tables from those files; `regenerate_all.py` stays at the top.

### Added
- **Meta-model `meta`**: mean of the plausible measured data sets per coefficient (`models.META_SOURCES`; Chowdhury forces only up to 20°), 95 % Student-t confidence interval of the mean per angle, 0–30°. Variants `meta_<drag|lift|moment>_<hi|lo>` (±1 standard error). Study `studies/meta_model.py`, script `_gen_meta_model.py` (results `meta_model_*.csv`), figures `_gen_meta_model_figures.py` (`Doc/figures/meta_model_coefficients.png`, `meta_model_polar.png`). Still air at 30 m/s: 91.45 m [84.4; 98.5], θ* 40.9° [38.6; 43.1], α* −7.9° [−20.2; 4.4]; the moment and the drag dominate the uncertainty.

## 29 December 2026 — Polynomial model renamed; coefficient comparison; Best et al. (1995) models

### Added
- Models `best1995_a86`, `best1995_n86` (men) and `best1995_a91`, `best1995_a90` (women): lift, drag and moment about the COM from the wind-tunnel fits of Best, Bartlett & Sawyer (1995, Table 2), data file `best1995_K_polynomials.csv`, ρ = 1.225 assumed, valid 0–33° (men) and 0–43° (women). The old-rules men's javelin A85 is left out (owner's decision). `model_comparison.csv` has the two men's models: at 30 m/s A86 91.14 m at 40.2°/−8.6° (fixed speed), 89.80 m at 33.6°/−5.2° (speed falling with angle); N86 94.41 m and 93.41 m.
- `Doc/figures/javelin_aero_coefficients_all.png` (`scripts/_gen_aero_coefficients_all.py`): C_D, C_L and C_M about the COM of every javelin data set against α, men and women, on the planform area and length of the PyFly shells. Includes the Best et al. (1995) fits (Table 2, not yet models) and the crossflow model of Chiu (2009)/Soong (1982), drag and lift only.

### Changed
- The literature PDFs in `Doc/NewReferences/` are removed from git (copyright); they are kept untracked in `literatur/`.
- **`best1995` is now `gonzalez2019`, `best1995_women` is now `gonzalez2019_women`.** The cubic C_D/C_L polynomials are the CFD fits of González-Martínez et al. (2019, eqs. 6–9); Best, Bartlett & Sawyer (1995) give other, quadratic fits per javelin (Table 2). Code that passes `model="best1995"` must use the new name. Results are unchanged apart from the model name in `model_comparison.csv` and `robustness.csv`.

## 27 December 2026 — Men's javelin built to the World Athletics rules

### Changed results
- **810 g and I_perp 0.460 kg·m²** (owner's targets): separate walls for the steel head, the middle and the tail; COM and every TR38 rule unchanged. All results regenerated; at 30 m/s the optimum is now 91.04 m at 42.5°/−5.8° (800 g TR38 shell: 90.71 m at 42.8°/−2.8°). The mass sweep of the property study is 800/810/815 g.
- The men's shell follows World Athletics TR38 (2026) at the limits: COM 1060 mm from the tip (rear limit), shaft 30 mm in front of the grip (maximum), tapered profile, 36 mm grip, 800 g. I_perp 0.3866 kg·m² (was 0.4580), planform area 0.0626 m² (was 0.0607). All results are regenerated; at 30 m/s the optimum is now 90.71 m at 42.8°/−2.8° (was 91.05 m).

### Added
- `segments.tr38_violations(shell)` and `segments.shaft_diameter(shell, x)`; `JavelinHollowShell.layers` and `shaft_segments`.

### Fixed
- A shaft segment exactly under the grip was taken for the grip and dropped from the planform area.
- The property study grouped segments by a fixed 5-segment index order; it now groups them by position.

## 26 December 2026 — New standard model; Chowdhury javelins

### Changed results (36 mm grip)
- The men's shell has a 36 mm grip (Chowdhury et al. 2013, Table 1) instead of 27 mm. To keep 800 g the shaft wall is thinner. COM 0.9134 m (was 0.9445 m), I_perp 0.4580 kg·m² (was 0.4905). All javelin results are regenerated; at 30 m/s the optimum is now 91.05 m at 42.5°/−5.8° (was 91.23 m at 42.4°/−5.3°).
- New figures `Doc/figures/javelin_aero_comparison.png` and `javelin_geometry_comparison.png` (script `_gen_javelin_comparison.py`).

### Changed results
- **The standard javelin model is now `bestbartlett1988`** (owner's decision); `hubbard1987` stays available. All javelin results change. At 30 m/s the optimum is now 91.23 m at 42.4°/−5.3° (before: 100.27 m at 36.9°/−4.8°). A headwind now shortens the throw and a tailwind lengthens it.
- Wind study: `wind_sweep.csv` and `angular_velocity_study.csv` are now the standard model; the `hubbard1987` versions carry its name. The files `*_bestbartlett1988.csv` are removed.
- The manuscript (Doc/Paper1) is not regenerated and still describes `hubbard1987`.

### Added
- Javelin models `chowdhury2013_hart`, `chowdhury2013_master`, `chowdhury2013_airglider` (Chowdhury et al. 2013) and `models.chowdhury_shell`.
- Study `studies/chowdhury_javelins.py`, script `_gen_chowdhury_javelins.py`, result `results/javelin/chowdhury_javelins.csv`.

## 24 December 2026 — Wind-tunnel javelin model and yaw angle at release

### Added
- Javelin model `bestbartlett1988`: wind-tunnel lift and moment of a new-rules men's javelin (Best & Bartlett 1988a, digitised from Bartlett & Best 1988). Drag is K_D at 30° with an assumed shape (Blocken et al. 2024). Valid 0–30°. New data files `bestbartlett1988_moment_Km.csv` (also the women's moment) and `bestbartlett1988_lift_KL.csv`.
- Yaw (sideslip) angle at release: `sideslip_deg` in `release_state`, `simulate_release` and `maximize_range` (default 0, results unchanged).
- Study `pyfly.implements.javelin.studies.sideslip`, script `scripts/_gen_sideslip.py`, result `results/javelin/sideslip.csv`; part of `regenerate_all.py`.
- `model_comparison` includes `bestbartlett1988`.
- Best yaw angle for every wind direction: `studies.sideslip.wind_direction_optimum` and `run_wind_directions`, script `_gen_wind_sideslip.py`, result `results/javelin/wind_sideslip.csv`.
- `scripts/wind_sweep.py --model NAME`: wind study with another aerodynamic model. Its files get the model name (`wind_sweep_bestbartlett1988.csv`, `angular_velocity_study_bestbartlett1988.csv`, figures), and the header records `aero_model`. The wind study functions take `model`. `regenerate_all.py` also runs the wind study with `bestbartlett1988`.

## December 2026 — PyFly: a general package for throwing implements

### Changed results
- **The standard javelin model is now `hubbard1987`** (measured forces and moment); the polynomials remain as `best1995`.  All javelin results change; see `results/javelin/`.
- Javelin geometry: the hollow shell is integrated exactly (the slice sum was 0.5 % heavy), the grip is a cord layer centred on the centre of mass, and the wall thickness gives the rule minimum mass.  Men: 0.800 kg, COM 0.9445 m, I_perp 0.4905 kg·m²; women: 0.600 kg, COM 0.833 m, I_perp 0.269 kg·m².
- The women's javelin gets a reference area scaled by its planform area.
- A flight whose angle of attack goes beyond the end of the aerodynamic data is invalid (no silent extrapolation).
- All results, tables and figures regenerated; results now live in `results/javelin/` and `results/discus/`.
- Manuscript v6 rewritten for `hubbard1987`: optimum, plateaus, wind gains and sensitivities, limitations (lift blend, pitch damping, sideslip, validity range), tables by `\input{tables/...}`, the 36°/8° case called a nose-up comparison (not a Best et al. 1995 optimum), the `hubbard1984javelin` entry corrected (H. J. Rust, pp. 406–408); three TODO(confirm) items remain (A_ref, Best 1995, rulebook).

### Changed interfaces
- Package renamed from `javelin` to `pyfly`; the javelin code is in `pyfly.implements.javelin`, the general simulation in `pyfly.core`.
- `maximize_range`: new `model` and `speed_per_degree` (release speed falling with angle; default 0, unchanged).
- `simulate_release` and `javelin()`: new `pitch_damping` (default off); `simulate_release` takes `model`, `air_density` and `method`.
- `regenerate_all.py --implement javelin|discus`.
- `requeriments.txt` replaced by `requirements.txt` with exact versions.

### Added
- General core: `Implement`, `AeroModel`, `Table`, `Environment`, `fly`, `make_state`; a fast derivative tested against the vector form.
- Discus (Hubbard & Cheng 2007, Seo et al. 2015), shot put and hammer.
- Javelin aerodynamic models from the literature: `hubbard1987`, `blocken2024`, `seo2023_women`, besides the default polynomials (`best1995`, `best1995_women`).
- General search with several starting points (`pyfly.optimization.search.maximize`).
- Studies: javelin model comparison and robustness (`results/javelin/robustness.csv`, release errors of 1°/2°); discus optimum, wind directions, spin and robustness.
- Paper figures for the standard model; smoke tests for the scripts (`tests/unit/test_scripts.py`).
- Tests with known motions (lift circle, gyroscopic precession), physical checks for every implement, and checks against published throws.

### Removed
- The athlete study, the data processor, the acceleration-phase model and the recorded throws in `DataCSV/` (they remain in the git history).
- Stale outputs from before the physics correction moved to `Doc/archive/`; old manuscripts to `Doc/Paper1/archive/`; LaTeX build files are no longer tracked; `docs/` merged into `Doc/`; the `sys.path.insert` hacks dropped (`pip install -e .` is the setup).

### Documentation
- AGENTS.md, README and `Doc/ResearchMemory.md` corrected: test command and `.venv/`, the I_perp 0.428 note, the folder layout, the Quick Start code, the licence link, the retracted "attack angle 36.8°" finding, the old lift bug in the limitations, the third author of Best et al. (1995) (R. A. Sawyer), and no more "Checkpoint" sections written by the wind sweep.

## December 2026 — Code review fixes

One commit per fix; see `git log` for details. The javelin geometry is unchanged.

### Changed results
- The optimizer finds the true optimum (30 m/s: 43.2°/0.4°, 91.31 m instead of 45°/0°, 91.2 m), never returns less than its best grid point and ignores invalid flights.
- C_L goes smoothly to zero below α = 2° (`LIFT_BLEND_DEG`); ranges change by at most 7 cm.
- Athlete simulations use the measured pitch rate and sideways angle. Failed simulations give NaN and a warning instead of the parabolic range.
- `tip_distance` (uses the simulated javelin), `impact_attitude_deg` (arcsin of the vertical axis component), the sign of `alpha_pitch_deg`, α in wind and flight validation are computed correctly; the height sweep optimises for each height.
- Time step limited to 0.25 rad of spin per step (dt = 0.02 s gave 97.4 m at 100 rad/s instead of 91.2 m).
- numpy and scipy pinned; their versions are written into the CSV headers.
- All files in `results/` regenerated.

### Fixed
- Optimizer: search grid no longer overshoots its limits; only expected numerical errors are caught.
- Integrator: the adaptive solver no longer reports a landing when the time limit is reached in mid-air; a NaN state gives "invalid state".
- `ground_reference` is checked; `validate_flight` enforces every documented condition; `compute_state_derivative` no longer changes its input.
- Javelin class: lift direction in `aerodynamic_forces`, pitch and sideslip no longer swapped, `roll_angle` sign, inputs copied; `transforms.py` uses scalar-last quaternions and handles 180° rotations.
- `moment_coefficient_men` includes drag; the reported dynamic pressure uses the given density; unfinished models raise `NotImplementedError`; parameters that did nothing are removed.
- Wind sweep: correct labels (tip distance), mirror check includes 0° and 180°, the wind vector comes from `wind_velocity_from_direction`.
- Visualization: `plot_range_map` marks the optimum at the right index; `plot_trajectory_3d` draws height upwards.
- Tests: no more `pytest.xfail()` on failing checks; identity quaternion `[0,0,0,1]` in `conftest.py`; weak and unreachable checks repaired; duplicate tests removed.

### Changed interfaces
- `process_csv`: `axis_elevation`, `axis_yaw` and `pitch_rate` (rad/s) in the result; new `simulate_launch`.
- `maximize_range`: new `release_height`; `success=False` and NaN if no valid flight exists.
- `compute_state_derivative`: unused `wind_velocity` parameter removed.
- `physics/forces_moments.py`, `scripts/optimize_vs_v0.py` and `scripts/generate_figures.py` removed.

### Added
- `scripts/regenerate_all.py` runs all studies in order.
- `javelin.analysis`: `wind_study`, `release_speed`, `provenance`.
- `scripts/wind_sweep.py` runs in parallel, only resumes with identical settings and model code, and no longer writes to `Doc/ResearchMemory.md`.
- Tests for flight outputs, transforms, visualization, the public API, the wind study and the sweep script; tests that could not fail were repaired.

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

---

## feat/8.11.2026 — v6 manuscript, numeric traceability map, regenerated results

### Changed
- **`Doc/Paper1/Javelin_FlightModel_v5.tex`**: Added a numeric traceability map (verification step 2) mapping every numeric literal in the abstract, Sections 4–6 to results CSV columns or documented derivations. File legend documents P4/OPT/WIND/PROP/MW/MWF/ATH/K sources.
- **`Doc/Paper1/tables/tab_*.tex`**: All 7 LaTeX tables regenerated from result CSVs; provenance header updated to commit `6289498`.
- **`results/*.csv`**: All 9 result CSVs regenerated with corrected provenance headers (`commit=6289498`) and new generation timestamps.
- **`Doc/Paper1/Javelin_FlightModel_v6.tex`** + **`Javelin_FlightModel_v6.pdf`**: New v6 manuscript compiled from corrected results, alongside build artefacts (`.aux`, `.bbl`, `.blg`, `.brf`, `.synctex.gz`).

### Added
- `src/javelin/analysis/` package: `athlete_validation.py`, `mens_womens.py`, `property_sensitivity.py`, `wind_symmetry.py`, `__init__.py`.
- `scripts/_gen_article_figures.py`, `_gen_athlete_validation.py`, `_gen_latex_tables.py`, `_gen_mens_womens.py`, `_gen_optimal_vs_v0.py`, `_gen_property_sensitivity.py`, `_phase4_profile.py`.
- `results/optimal_per_wind.csv`, `results/wind_sweep.csv`: new sweep outputs.
- `results/_checkpoint.json`: sweep checkpoint state.
- `Doc/Response_to_Collaborator.md`: point-by-point response to collaborator audit.
- `ToDo/Comunicado.md`, `ToDo/Fix_4.11.2026.md`, `ToDo/Fix_7.11.2026.md`: planning/tracking notes.
- `audit/Fix_7.11.2026_report.md`: complete correction report (findings A–K).
- `docs/superpowers/plans/2026-11-07-javelin-v5-article.md` and `docs/superpowers/specs/2026-11-07-javelin-v5-article-design.md`: planning/spec documents.
- `opencode.json`: harness configuration.
- `Doc/Paper1/archive/Javelin_FlightModel_v5_corrections.tex`: archive of v5 corrections.

### Fixed
- All table provenance headers now reference commit `6289498` instead of `4ddaeae`/`aae69bf`/`455ba10`/`3765ea7`.
- All CSV provenance headers updated to commit `6289498` with correct generation timestamps.
- Manuscript v6 numeric traceability entries verified against regenerated CSV sources.

### Performance
- No runtime changes; this session focused on documentation, provenance, and manuscript regeneration.