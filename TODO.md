# TODO — PyFly

Open work only. Finished work is in `CHANGELOG.md`; detailed analyses, decisions and literature findings are in
`Doc/ResearchMemory.md`. The L-numbers (L1–L18) are the literature items of the earlier versions of this file;
they are kept so that references in other files stay understandable.

- **Standard javelin model:** `best1995_a86` (Best et al. 1995, Apollo Gold new rules, valid 0–33°), women
  `best1995_a91`, since 30 December 2026 (before: `bestbartlett1988` from 26 December, `hubbard1987` from
  21 December 2026). Meta-model `meta` with 95 % confidence intervals for comparison.
- **State 1 January 2027:** 573 tests pass in about 80 s (`.venv`, Python 3.14). All javelin results are
  regenerated; manuscript v7 (`Doc/Paper1`) is written for `best1995_a86`.
- **Needs the owner:** speed–angle relation as the default (Release conditions), pitch damping on or off
  (Suggestions), Chowdhury e-mail (Aerodynamic data), package name and `import javelin` layer, tracking `.idea/`
  and the pptx, rewriting the git history to drop `DataCSV/` (Repository).

**Terms**

| Term | Meaning |
|---|---|
| θ (theta) | Release angle: direction of flight above the horizontal |
| α (alpha) | Angle of attack: angle between the javelin and the airflow, positive with the nose above it |
| β | Yaw (sideslip) angle at release, positive with the nose to the right (+Z) |
| θ*, α* | Angles that give the longest throw |
| COM / CP | Centre of mass / centre of pressure (where the air forces act) |
| K, K_M | Dimensional coefficients of Best & Bartlett: K = F/v² (N·s²/m²), K_M = M/v² (N·m·s²/m²) |
| d(0) | Distance from the release point to the foul line, subtracted from the simulated range |

---

## Validation

- [ ] **Double peaks of R(θ, α)** (L14, formerly 1.1): Best et al. (1995) and Hubbard & Alaways (1987) find two
  peaks and jumps of the optimal α and pitch rate with V_N for all men's javelins. Check whether `maximize_range`
  (Sobol starts + Nelder-Mead) finds the global peak there, e.g. with a fine grid scan at 28–32 m/s for
  `best1995_a86` and `best1995_n86`.
- [ ] **World Championship throws** (added 1 January 2027, `data/measured_throws.csv`, sources `morriss1997`,
  `campos2004`, `tauchi2007`, `lehmann2010`; extraction notes in `Doc/ResearchMemory.md`, section
  "Measured throws: World Championships"). `best1995_a86` is short by 3.1 m on average for the 39 men's throws (1995 −0.6 m, 1999 −6.6 m,
  2007 −4.1 m, 2009 −2.2 m); the error grows with positive angles of attack and small release angles (fit over the 39 championship throws: −0.21 m per
  degree of α, +0.24 m per degree of θ − 35°); `best1995_n86` is closer after 1995. Open: (1) wind of each
  final (official results, the stadium anemometer) and the distance behind the foul line (Lehmann: men 2.68–2.97 m
  as group means, we assume 2.20 m, which makes the predictions 0.5 m too long); (2) the release angle of Tauchi
  et al. (2007) is 0.4–3.1° larger than atan(v_vertical / v_horizontal) of the same table — check which is right;
  (3) velocity of the grip instead of the COM (1995, probably all): estimate the difference from the pitch rate;
  (4) modern javelins (Nemeth, Nordic, OTE) may fly like the rougher N86 rather than the Apollo Gold — consider a
  model with a rougher surface or a fit of the drag factor to these throws (with care: this would tune the model
  to data it is tested on); (5) the 2008 world record of Spotakova (72.28 m, angles only) and Thorkildsen's
  77.80 m throw have no speed and are left out; (6) add the comparison to manuscript v7.
- [ ] **Study: reproduce the optimisation of Best et al. (1995)** (first run 1 January 2027, scratch script, not
  in the project). Conditions of Best et al.: release height 1.8 m, still air, V = V_N − 0.13·(θ − 35°) (their
  Eq. 2, after Red & Zogaib 1977 and Viitasalo & Korjus 1988), θ, α and pitch rate q optimised (q by a grid of
  −20…20 °/s and a bounded Brent search around the best), models A86, N86 on the men's shell and A91, A90 on the
  women's shell, V_N = 24–32 m/s. Result at V_N = 30 m/s (Best read from Figs. 9–12, ±0.3°, ±1 °/s, ±1 m):

  | Javelin | Best 1995: R / θ* / α* / q* | PyFly: R / θ* / α* / q* |
  |---|---|---|
  | A86 | ≈ 89.5 m / 34.1° / +2.9° / −7.3 °/s | 89.78 m / 33.95° / +2.5° / −8.3 °/s |
  | N86 | ≈ 93 m / 32.3° / +1.9° / −6.5 °/s | 93.20 m / 32.31° / −5.2° / +0.9 °/s (jump not yet reached) |
  | A91 | ≈ 95.5 m / 30.9° / −6.9° / +5.0 °/s | 96.68 m / 30.49° / −7.1° / +6.0 °/s |
  | A90 | ≈ 93.5 m / 32.3° / −7.6° / +4.5 °/s | 93.19 m / 31.62° / −8.1° / +6.3 °/s |

  Text values: dR/dV_N ≈ 5.5 m per m/s (PyFly 5.49), 28 → 30 m/s ≈ 11 m (10.63), N86 − A86 ≈ 3.5 m (3.42),
  A91 − A90 at 28 m/s ≈ 2 m (2.75); jump of α* and q* for the men's javelins (A86 at V_N ≈ 26.9, PyFly between
  26 and 28 m/s, at 28 m/s α* +1.2° / q* −5.7 °/s against Best +1.7° / −5.8 °/s; N86 at 29.3, PyFly between 30
  and 32), women's javelins continuous. With q = 0 the range drops by only 0.0–0.5 m, but α* moves from about
  +2.5° to −5°. The line styles of A86 and A90 in Fig. 11 are hard to tell apart (the other assignment puts θ*
  1.8° and 2.5° off). To do: turn it into `studies/best1995_reproduction.py` with a results script, CSV,
  digitised Best curves (`data/best1995_optima.csv`, Figs. 9–12), a comparison figure and a test (e.g. A86 at
  30 m/s within 1 m and 1°); resolve the N86 jump with a fine V_N scan (see "Double peaks" above); add the
  comparison to manuscript v7. This is a check of the implementation against Best's own simulation, not an
  independent validation (that is the measured M1 throws).
- [ ] **Measured throws with unknown pitch rate** (L17): the Mero (1994) and Best et al. (1993) throws in
  `data/measured_throws.csv` have no printed pitch rate (0 assumed) and an assumed d(0) of 2.2 m; their javelin
  type is unknown. Keep them as a spread check only. See also the suggestion "Measured throws with known javelin
  and pitch rate".
- [ ] **Meta-model wind polar at 180°** (L18): since the Chowdhury smoothing (1 January 2027) the tailwind row of
  `results/javelin/meta_model_wind_polar.csv` is marked invalid (α_max 27.6°); the variant `meta_moment_hi`
  reaches the end of the data (30°) at 165–195°. Find which variant fails and whether the intervals there can be
  reported.

## Aerodynamic data

- [ ] **Origin of `REFERENCE_AREA = 0.04725`** (custom `drag_coeff_func`/`lift_coeff_func`, `gonzalez2019`).
  - The comment (`params.py`) quotes 25 mm × 2.7/2 = 0.03375 m²; 0.04725 needs 35 mm. Planform area of the
    modelled javelins: 0.0626 m² (men), 0.0459 m² (women). With this area the forces have the right order of
    magnitude; the frontal area (about 0.00049 m²) would make them about 100× too small.
  - *Lead (L17):* Chiu (2009) quotes a lateral drag area S_p = 0.04738 m² of the men's javelin from Soong (1982),
    0.3 % from 0.04725. Get Soong (1982) (see Literature), then correct the comment in `params.py` and the
    manuscript's TODO(confirm).
- [ ] **Drag constant of `gonzalez2019`** (L12): the code has 0.0077 (`params.py:156`), González-Martínez et al.
  (2019, eqs. 6–9) print 0.077. Read the area the paper uses (Fig. 11, eqs. 6–9; Ss not printed, about
  0.062 m² men, 0.052 m² women inferred) before changing it.
- [ ] **Chowdhury et al. (2013) moment** (L9). The data are smoothed since 1 January 2027
  (`models.chowdhury2013_fit`, `CHOWDHURY_FORMS`), but these problems remain; the owner is drafting an e-mail to
  the authors (RMIT):
  - *Reference point:* divided by the normal force (L cos α + D sin α), the moment puts the CP 70–95 cm behind the
    COM at 20–30°, 1.3–1.6 m at 5–10° (Airglider) and 4.9 m at 5° (Master); the tail is only about 1.55 m behind
    the COM. Best & Bartlett give a constant 25.5 cm. Likely the moment is taken about the JR3 load-cell mount,
    whose position is not stated; the 0.7–1.2 N·m offset at 0° (now dropped as a tare error) points the same way.
    The models take the moment about the COM, so they push the nose down 3–4× more than Best & Bartlett at 30°.
    Fix once known: M_COM = M_mount − N·(x_mount − x_COM).
  - *Sign:* printed positive (nose up), against all other sources; taken as nose-down.
  - *25° and 30° values* of drag and lift are identical in the figures; 35° is unreliable (vibration).
  - *Per-speed data:* forces are averaged over 25–33 m/s (taken at 29 m/s, ρ = 1.2); ask for the values per speed.
  - Until then use the models as a rough comparison only (left out of `wind_models_polar.png`).
- [ ] **Meta-model sources** (L18)
  - *Step at 20°:* still there after the smoothing: the drag mean jumps from 0.00319 to 0.00458 (area and length 1)
    between 20° and 20.5°, where the Chowdhury forces drop out (`models.META_ALPHA_LIMITS`, 20°). Now that the
    Chowdhury data are smooth fits, reconsider the limit: use them up to 25° (end of the fit), taper the weight
    from 15° to 20°, or leave Chowdhury out.
  - *Moment from only three sources* (`best1995_a86`, `best1995_n86`, `bestbartlett1988`): the moment and the drag
    dominate the interval of the range (±7 m). More moment data (Seo 2023 men's javelin if it exists, Chowdhury
    with the correct reference point) would narrow it most.
- [ ] **Women's javelin coefficients** (L2, L13)
  - Check `best1995_a91` (an old 1991 design) against Seo et al. (2023, women's javelin, model `seo2023_women`).
  - The women's moment of Best & Bartlett (1987b) is digitised (`bestbartlett1988_moment_Km.csv`, column
    `Km_women`, Apollo Aerodyne DR, 5–30°) but not used by any model. Comparison values (Best & Bartlett 1987b):
    optimum 78.88 m at 28.5 m/s, 36.5°, α 0.8°, pitch rate −20°/s; ±5° in θ or α costs < 1.5 m; a 1 m/s tailwind
    adds 4 cm; L/D lower than for the men's javelin.
  - `aerodynamics.moment_coefficient_women` still raises `NotImplementedError`: remove it or point it to
    `best1995_a91`.
- [ ] **Separate pitch and sideslip coefficient sets.** Today one set is used for the total angle of attack.
- [ ] **Magnus force** (L5): no measured Magnus coefficient exists for a javelin, so only a sensitivity study is
  possible. Bartlett (1987) expects little effect (axial inertia < 0.1 % of transverse). Best et al. (1995) found
  negative release yaw in 8 of 9 throws and expect Magnus effects.
- [ ] *Optional:* crossflow force model after Soong/Chiu (C_df = 0.003 on S_f = 0.16016 m², C_dp = 1.2 on
  S_p = 0.04738 m²) as `soong1982_crossflow`, with d(α) from Terauds (1985) (L17). Low priority: the inputs are not
  measured. Already drawn (drag and lift) in `javelin_aero_coefficients_all.png`.

## Release conditions

- [ ] **Release speed falling with angle as the default?** (formerly 1.11, L14; owner's decision). Best et al.
  (1995) use V(0) = V_N − 0.13 (θ − 35°), PyFly offers 0.127 m/s per degree (Red & Zogaib 1977,
  `speed_per_degree`, default 0). Best et al. say optimal angles near 40° (Soong, Qian) come from ignoring it.
  At 30 m/s `best1995_a86` gives 91.14 m at 40.2° with a fixed speed and 89.80 m at 33.6° with the relation.
- [ ] **Robustness study with measured scatter** (L6). `studies/robustness.py` uses only 1°/2°. Add a case with
  - elite scatter (Bartlett et al. 1996, n = 6): v 27.0 ± 0.9 m/s, θ 37.1 ± 2.6°, α 0.3 ± 4.3°, yaw −3.3 ± 3.1°,
    incidence 4.7 ± 2.4°;
  - measurement errors: Miller & Munro v 4–7 %, θ about 1°, α 2–3°; Hubbard & Alaways (1987b) θ ±0.97°, pitch rate
    ±6.3°/s; including the yaw error (`sideslip_deg`).

## Environment

- [ ] **Wind that changes with height** (L4). Near the ground the wind falls to zero; Bartlett & Best (1988) note
  that an optimal wind speed means little without the measuring height (standard 2 m); Hildebrand (2001, discus)
  uses wind increasing with height. *Fix:* `Environment.wind` as a function of height (logarithmic or power law
  with reference height and roughness length), default constant so that results stay comparable; gusts optional.
- [ ] **Air density study** (L8). Hubbard (1984): 20 % lower density (Mexico City) costs 2 % of range and raises
  the best angle by 3° (old rules); humid air is lighter. `Environment` already takes the density; only a short
  study and a script are needed.

## Javelin geometry

- [ ] **Women's shell breaks two TR38 rules** (L9): `segments.tr38_violations` finds a metal head of 220 mm (rule
  250–330 mm) and 22 mm at half way from the tip to the COM (rule ≤ 0.9 D0 = 19.8 mm, because the shaft is
  cylindrical). *Fix:* build it like the men's shell (600 g class, D0 20–25 mm, tapered profile). No measured grip
  diameter exists for women's javelins. The 2025 rule change for the women's javelin is not yet checked.
- [ ] **Check the men's mass targets** (L9, L13): 810 g and I_perp 0.460 kg·m² are the owner's targets (head
  222 g, tail 178 g). Measured I_y of the men's javelins of Best et al. (1995): 0.415–0.428 (mean
  0.423 ± 0.007); 0.460 lies 9 % above the highest. Find a measured head mass or I_perp of a modern javelin.
- [ ] **Flexibility model with vibration damping** (L10; `implements/javelin/flexibility.py` is a stub).
  - First bending mode about 24 Hz, second about 59 Hz; first-mode amplitude at release about 10 cm (Hubbard &
    Alaways 1987b). Vibration raises drag and lowers lift (Bartlett 1987: larger effect for new-rules javelins).
  - Hubbard & Laporte (1997): at α = 0° air and material damping both matter, at α = 15.5° (30 m/s) more than 90 %
    comes from the air. Held Custom III: material damping constant 2.0 N/m, damping ratio about 0.0007; air damping
    alone halves a 3.5 cm tail vibration during the flight at 4–8 m/s crossflow.
  - Effect on range small (about 1 % at best); Maryniak et al. (2009) also find that the first mode "does not
    visibly affect the trajectory" (L16). Low priority.

## Discus and other implements

- [ ] **Discus rules:** check the 34.92° sector and the distance from the throwing circle against the World
  Athletics rulebook (`literatur/WorldAthletics_2026_Competition_and_Technical_Rules.pdf`), and the mass and size
  limits.

## Tests

- [ ] Numeric reference values for C_D and C_L of `gonzalez2019` (the last open part of the old test list; the
  best1995 models are checked in `test_best1995_models.py`).
- [ ] Coverage: last measured (December 2026) `transforms.py` 41 %, `javelin_class.py` 62 %, `aerodynamics.py` 77 %,
  `integrator.py` 79 %. Measure again and raise the lowest.

## Manuscript v7

`Doc/Paper1/Javelin_FlightModel_v7.tex` (1 January 2027) is written for `best1995_a86`; still open:

- [ ] The `TODO(confirm)` comments at the end of v7: air density of the Best et al. (1995) reduction (1.225
  assumed) and the COM of their javelins (1.060 m assumed); the 1986 rule change against a primary source
  (cited via Hubbard & Alaways 1987); origin of A_ref = 0.04725 m² and the drag constant (0.0077 vs 0.077) of
  the `gonzalez2019` polynomials; the `\todo` for the repository URL, release tag and DOI.
- [ ] Bibliography: check the authors and pages of Bartlett et al. (1996) (the PDF in `literatur/` is a scan
  without readable text) and the title of Best et al. (1993) against the original (now as cited by Chiu 2009).
- [ ] L3 remainder: compare the wind effect with Chiu (2009, Table 5, L17): AONR best with a 3 m/s tailwind
  (+0.13 m), AL 2 m/s tailwind (+0.06 m), HNR 4 m/s headwind (+3.16 m): a long CP distance favours tailwind, a
  short one headwind. (Best & Bartlett and `hubbard1987` are already compared in v7.)
- [ ] L6: the measured mean θ of 37.1° (Bartlett et al. 1996) against the optimum; measured α ≈ 0°.
- [ ] L7/L14: sensitivity table against the literature (PyFly column to be redone for `best1995_a86`):

  | Quantity | Literature |
  |---|---|
  | dR/dz₀ (range per metre of release height) | 1.17; women 1.20; old rules 1.5 (Hubbard 1984) |
  | dR/dv₀ at 30 m/s | 5.64 s; women 5.34 s (Best & Bartlett 1987a); about 5.5 (Best et al. 1995; 28 → 30 m/s about 11 m) |
  | +10 g mass | +1 cm |
  | CP 1 cm further forward | +10 cm |
  | Moment of inertia of the Held Mk IV | −15 cm |
  | ∂R/∂α, ∂R/∂θ near the optimum | 0.25 m/°, ≈ 0; away from it 1 m/° and 0.5 m/° (N86, θ 40°) |
  | More positive H(α) | longer throw, flatter landing (N86 +3.5 m, A85 +11 m against A86) |

  Hubbard & Alaways' fit R = 1.248 + 0.0397 v + 0.1088 v² gives 100.36 m at 30 m/s (`hubbard1987`: 100.27 m).
- [ ] L14: numerics remark: Best et al. used RK4 with 0.05 s and 0.0005 s for the landing; cite next to PyFly's
  integrator check.
- [ ] L17: comparison at fixed speed, still air, pitch rate 0 (Chiu 2009, Tables 2–4; release height 1.88 m men,
  1.66 m women; treat as comparison, not reference data):

  | v₀ [m/s] | AONR R / θ / α | HNR R / θ / α | AL (women) R / θ / α |
  |---|---|---|---|
  | 24 | — | — | 59.41 m / 42.0° / −10.0° |
  | 26 | — | — | 68.89 m / 42.6° / −8.2° |
  | 28 | — | — | 79.23 m / 43.0° / −7.0° |
  | 29 | 85.85 m / 41.9° / −9.8° | 92.26 m / 38.3° / −7.8° | — |
  | 30 | 91.43 m / 42.2° / −8.6° | 98.75 m / 37.2° / −5.5° | — |
  | 31 | 97.23 m / 42.5° / −7.2° | 105.80 m / 37.0° / −4.0° | — |
  | 33 | 109.37 m / 43.0° / −6.2° | 120.49 m / 37.3° / −3.3° | — |

  The optimum near 42–43° at fixed speed agrees with Soong (1982, 43°); the measured mean of 36° (Whiting et al.
  1991, n = 85) is closer to HNR.
- [ ] Orphaned files in `Doc/Paper1/figures/`, used by no manuscript (v7 or archive): `includeF1.lyx`,
  `includeF1.tex`, `trajectory_3d_overlay.png`, `standard_model_polar.png`, `javelin_aero_coefficients_all.png`,
  `javelin_aero_comparison.png`, `javelin_geometry_comparison.png` (the last four are written by the paper
  step); `range_map_data.npz` is the data of `range_map.png`. Decide whether to delete them or stop writing them.

## Documentation

- [ ] `Doc/ResearchMemory.md`, "Current key numbers", still gives `bestbartlett1988` values (91.04 m at
  42.48°/−5.77°); update to `best1995_a86` and the meta-model.
- [ ] Record in `Doc/ResearchMemory.md` that the legacy constants 0.814 kg and I_perp 0.428 kg·m² are the
  Nemeth N86 (Best et al. 1995, Table 1), a rough-surfaced javelin banned since 1991 (L13).
- [ ] AGENTS.md says the tests take about 10 s; they now take about 80 s.
- [ ] Migrate `Doc/archive/OldStructure/Analitic1.ipynb` to `notebooks/` (copy; the archive stays unchanged).

## Repository and packaging

- [ ] Choose a package name before publishing: `pyfly` is taken on PyPI by an unrelated project.
- [ ] Decide whether `import javelin` should keep working for a while with a warning (only useful if someone
  else uses the package).
- [ ] Decide whether to track `.idea/` (tracked today) and the 16 MB `Doc/archive/Javelin_Dynamics_Suite.pptx`.
- [ ] `DataCSV/` (movement data of real people) is still in the git history. If the repository is or becomes
  public, decide whether to rewrite the history (force push).

## Literature to get

- [ ] Best & Bartlett (1988a), "Aerodynamic characteristics of new-rules javelins", Biomechanics in Sport, IMechE,
  33–40 (the measurements behind `bestbartlett1988`).
- [ ] Best & Bartlett (1987a), "Computer flight simulation of the men's new-rules javelin", ISB Amsterdam.
- [ ] Best & Bartlett (1987b), "Ladies' javelin: aerodynamics, flight simulation and biomechanical
  considerations", ISBS Athens.
- [ ] Best, Bartlett & Morriss (1993a, b): 3D release parameters, and simulation within ±2.5 m of measured throws.
- [ ] Hatton (2007), "Optimising the javelin throw in the presence of prevailing winds" (available online).
- [ ] Soong (1982), "Biomechanical analyses and applications of shot put and discus and javelin throws", in
  Ghista (ed.), Human Body Dynamics, Clarendon, 462–497 (origin of `REFERENCE_AREA`).
- [ ] Jiang & Zhou (2014): wind tunnel with moment, optimum 40°/11° at 25–30 m/s (cited by Chiu 2009).
- [ ] Chowdhury et al. (2013): moment reference point and per-speed data from the authors (e-mail being drafted).

---

## Suggestions (2027-01-01)

Not yet decided; each with the reason and a first step.

- [ ] **Optimise the release pitch rate as a third parameter.** Best et al. (1995) find an optimal pitch rate of
  about +10 to −10 °/s at 30 m/s, falling with V_N, and Best & Bartlett (1987a) optimise it too (−8.3 °/s); PyFly
  fixes it at 0, so its optimum is not comparable. *First step:* let `maximize_range` search `omega_pitch` within
  ±0.5 rad/s with `optimization.search.maximize` and compare the gain for `best1995_a86` at 30 m/s.
- [ ] **Decide on pitch damping.** The optional crossflow damping (`pitch_damping`, off by default) changes the
  standard optimum by about 2.5 m (91.1 → 93.6 m), more than most effects studied. No sourced coefficient exists.
  *First step:* search the wind-tunnel and free-flight literature (Hubbard & Alaways 1989, Hubbard & Laporte
  1997, Seo 2023) for a measured C_mq, and report every headline number with and without damping until decided.
- [ ] **Monte-Carlo or bootstrap uncertainty for the meta-model.** The interval is linearised (±1 SE per
  coefficient × t); with two separate optima (L14) a linear shift can jump between peaks, and the full 95 % shift
  leaves the data. *First step:* draw the source sets with replacement (bootstrap over sources) or sample the
  coefficients from their t-distribution, optimise each draw, and report percentiles of R, θ*, α*.
- [ ] **Treat the three Chowdhury javelins as one source in the meta-model.** They come from one tunnel and one
  method, so counting them as three independent sources inflates n and narrows the t-interval. *First step:*
  average them first (or use a random-effects mean by lab) and compare the intervals.
- [ ] **Speed up the simulation.** Monte-Carlo runs need thousands of optimisations; the test suite takes 80 s and
  a full regeneration minutes. *First step:* profile `core.flight` (fast derivative) and the RK4 loop; try
  `numba` on the derivative or integrate many release states at once with a vectorised RK4.
- [ ] **Extrapolate beyond the end of the data instead of stopping.** A flight whose α leaves the data (30°/33°)
  is invalid (`Table` holds the end values only for the lookup), which makes strong pitch rates and some wind
  cases unusable. *First step:* blend each model above its last angle into a crossflow model (Soong/Chiu:
  C_N ∝ sin²α, CP moving to the planform centre) and flag such flights as "extrapolated" rather than invalid.
- [ ] **Report the speed–angle relation as a headline case.** Whatever the default, the measured relation
  (0.127 m/s per degree) gives the physically relevant optimum (about 34° against 40°). *First step:* add the
  relation to every headline table (optimum, wind, sensitivity) as a second column.
- [ ] **Use a measured release height for the headline case.** PyFly uses 2.0 m; Best et al. (1995) use 1.8 m,
  Chiu 1.88 m, the measured throws 1.81–1.88 m. 0.15 m is about 0.15 m of range and matters in comparisons.
  *First step:* use 1.85 m (or the source's height) in the comparisons with the literature.
- [ ] **One table of air densities.** Flights use 1.18 (javelin), 1.23 (discus); the data conversions assume 1.2
  (`hubbard1987`, `bestbartlett1988`, Chowdhury) and 1.225 (`best1995_*`, `gonzalez2019_cfd`). A conversion
  density error of 2 % changes every coefficient by 2 %. *First step:* list the conversion density of each model
  in `Doc/ResearchMemory.md`, write the flight density into every CSV header, and check whether 1.18 or 1.225 is
  the better default.
- [ ] **Reynolds-number check.** Best et al. (1995) found no Reynolds effect for Re < 80 000 (5–30 m/s); at
  30 m/s and 30 mm Re is about 60 000, at 35 m/s about 70 000, and Chowdhury averaged 25–33 m/s. *First step:*
  store the measured speed range in each `AeroModel` and warn when a flight leaves it.
- [ ] **Measured throws with known javelin and pitch rate.** The regression test lacks pitch rate and, except for
  M1, the javelin type. Hubbard & Alaways (1989, in `literatur/`) estimate release conditions including pitch rate
  from film; the original Best et al. (1993) may print more. *First step:* extract their throws into
  `data/measured_throws.csv` with source and javelin columns and add them to `test_measured_throws.py`.
- [ ] **Automatic test runs.** There is no CI, so a failing test is only seen when someone runs the suite.
  *First step:* a GitHub Actions workflow (or a pre-commit hook) that runs `python -m pytest tests/` on every push,
  with the pinned `requirements.txt`.
- [ ] **Per-model provenance fingerprints.** `analysis.provenance.model_fingerprint` hashes every `.py` file in
  `core/`, `implements/` and `optimization/` (without `studies/`) but no data file: a change in the discus code
  marks all javelin results stale, while a changed digitised CSV in `implements/javelin/data/` (e.g. the Chowdhury
  data) leaves the fingerprint unchanged. *First step:* hash the core code plus the model's own builder and the
  data files it loads (`tables.load` can record them).
- [ ] **Faster test suite.** 573 tests take about 80 s (AGENTS.md promises 10 s). *First step:*
  `pytest --durations=20`, mark the optimiser and study tests `slow`, run them with `pytest-xdist` or only before
  a commit.
- [ ] **Discus validation like the javelin.** The discus is checked against the reference throws of Hubbard & Cheng
  (2007) and Seo et al. (2015) only. *First step:* collect measured discus throws with release values (e.g.
  Hildebrand 2001, Seo et al. 2014) into a `measured_throws.csv` for the discus, and build a discus meta-model of
  the two moment curves (`hubbard2007`, `seo2015`) with the same interval method.
- [ ] **Remove the legacy coefficient functions.** `params.py`/`aerodynamics.py` still hold the `gonzalez2019`
  polynomials, `moment_coefficient_men` and `moment_coefficient_women` (raises `NotImplementedError`) beside the
  model registry. *First step:* find their callers; keep only `models.build_model` and the custom
  `drag_coeff_func`/`lift_coeff_func` path.
- [ ] **Keep TODO and CHANGELOG in step.** Done items piled up here for weeks. *First step:* add to AGENTS.md:
  "when an item is done, add a CHANGELOG line and delete it from TODO.md in the same commit".
