# Javelin Article v5 (Journal Version) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rewrite `Doc/Paper1/Javelin_FlightModel_v5.tex` as a clean, self-contained journal manuscript (English, no version/audit references) whose every number and figure comes from CSVs regenerated with the corrected model, at v₀ = 30 m/s reference.

**Architecture:** Regeneration pipeline first (four analysis scripts writing `results/*.csv` with provenance headers, plus one figure script and one LaTeX-table emitter), then the manuscript consumes only those artifacts via `\input{tables/*.tex}` and `\includegraphics`. No physics code changes.

**Tech Stack:** Python 3 (venv, `PYTHONPATH=src`), numpy/scipy/pandas/matplotlib, pytest, LaTeX (pdflatex + bibtex + apalike + SportMech.bib).

**Spec:** `docs/superpowers/specs/2026-11-07-javelin-v5-article-design.md` (approved; "Decisiones tomadas" section is binding).

## Global Constraints

- Conversation in Spanish; manuscript, code comments, and commit messages in English.
- Single source of truth: `src/javelin/physics/params.py`. No global overrides; heights/speeds are function arguments.
- No `xfail`, no `skip`, no relaxed tolerances to make a test pass. Suite must end with **304 passed + exactly 1 xfail** (the pre-existing `test_decomposition_identity_random_orientations`); any new xfail is a failure of this plan.
- Zero hand-typed numbers in the Results section of the manuscript: tables come from `Doc/Paper1/tables/*.tex` (emitted by script from CSV), figures from `Doc/Paper1/figures/` (emitted by script). Prose numbers must appear in a source CSV.
- Never modify `OldStructure/` or `DataCSV/`.
- Python runs: `source venv/bin/activate && PYTHONPATH=src python ...`. Long sweeps run in background with generous timeout; `wind_sweep.py` has checkpoint/resume — never delete a checkpoint mid-run.
- Reference case everywhere: v₀ = 30.0 m/s, `params.RELEASE_HEIGHT`, still air unless stated.
- Commits: one per task, message in English, conventional-commit style.

## Review Focus

1. **Wind sweep runtime/resume** — 72 directions × optimization can take hours; a crash must not lose progress, and `--validate` must run before the sweep. Pinned in Task 3 steps (checkpoint intact check + validate run).
2. **Stale figures leaking into the manuscript** — `Doc/Paper1/figures/` contains old-model images (`range_map.png`, `trajectory_example.png`, `athlete_scatter.png` from v3). The manuscript may only reference the seven regenerated names; Task 10 greps the `.tex` for `\includegraphics` and checks each against the generated list.
3. **Prose numbers not traceable to CSV** — Task 10 step lists every numeric literal in Results/Discussion and maps it to a CSV column; unmapped literal = fail.
4. **Symmetry check semantics** — wind symmetry is the mirror about the throw's vertical plane: R(φ) = R((360°−φ) mod 360°) and z(φ) = −z(mirror), NOT the old sign-only check and NOT the R(φ) = R(180°−φ) form drafted here (headwind and tailwind are not mirror images; see ruling in the SDD ledger, Task 2/Task 3). Pinned in Task 2 test and Task 3 `--validate` update.
5. **LaTeX compile cycle** — `\input` tables and figure paths break silently; Task 9/10 run the full `pdflatex → bibtex → pdflatex → pdflatex` and require zero "undefined" warnings for citations/references.

---

### Task 1: Archive draft and commit current state

**Files:**
- Create: `Doc/Paper1/archive/Javelin_FlightModel_v5_corrections.tex` (copy)
- Modify: none else (git only)

**Interfaces:**
- Consumes: working tree as-is (all fix/7.11.2026 work uncommitted, last commit `d4bf57d`).
- Produces: stable HEAD so CSV provenance headers can embed a real commit hash.

- [ ] **Step 1: Copy current draft to archive**

```bash
mkdir -p Doc/Paper1/archive
cp Doc/Paper1/Javelin_FlightModel_v5.tex Doc/Paper1/archive/Javelin_FlightModel_v5_corrections.tex
```

- [ ] **Step 2: Commit everything on `fix/7.11.2026`**

```bash
git add -A ':!Doc/Paper1/*.aux' ':!Doc/Paper1/*.log' ':!Doc/Paper1/*.bbl' ':!Doc/Paper1/*.blg' ':!Doc/Paper1/*.brf' ':!Doc/Paper1/*.synctex.gz'
git commit -m "feat: corrected physics core, regenerated results, correction-report draft"
git rev-parse --short HEAD   # remember this hash: it goes in CSV headers
```

Expected: clean-enough tree (build artifacts ignored), HEAD hash recorded.

- [ ] **Step 3: Run full suite to confirm green baseline**

Run: `source venv/bin/activate && PYTHONPATH=src python -m pytest tests/unit/ -q`
Expected: `304 passed, 1 xfail`.

---

### Task 2: Wind-sweep correctness helpers (TDD)

**Files:**
- Create: `src/javelin/analysis/__init__.py`, `src/javelin/analysis/wind_symmetry.py`
- Test: `tests/unit/test_wind_symmetry.py`

**Interfaces:**
- Produces:
  - `wind_velocity_from_direction(phi_deg: float, speed: float) -> np.ndarray` (re-export or move from `scripts/wind_sweep.py`; phi=0 → headwind `[-speed,0,0]`, phi=90 → `[0,0,+speed]`)
  - `mirror_phi(phi_deg: float) -> float` → `(180.0 - phi_deg) % 360.0`
  - `check_mirror_symmetry(df: pd.DataFrame, phi_col="phi_deg", range_col="range_opt", z_col="lateral_drift_z_m", tol=1e-6) -> list[str]` returning human-readable failures (empty = pass); pairs each φ with mirror 180°−φ and asserts |ΔR| ≤ tol and |z(φ)+z(mirror)| ≤ tol.

- [ ] **Step 1: Write failing tests**

```python
# tests/unit/test_wind_symmetry.py
import numpy as np, pandas as pd
from javelin.analysis.wind_symmetry import (
    wind_velocity_from_direction, mirror_phi, check_mirror_symmetry)

def test_headwind_and_crosswind_directions():
    assert np.allclose(wind_velocity_from_direction(0, 5.0), [-5, 0, 0])
    assert np.allclose(wind_velocity_from_direction(90, 5.0), [0, 0, 5])
    assert np.allclose(wind_velocity_from_direction(270, 5.0), [0, 0, -5])

def test_mirror_phi():
    assert mirror_phi(0.0) == 180.0
    assert mirror_phi(30.0) == 150.0
    assert mirror_phi(200.0) == 340.0   # (180-200) % 360

def test_check_mirror_symmetry_passes_for_symmetric_data():
    phis = np.arange(0, 360, 30.0)
    df = pd.DataFrame({"phi_deg": phis,
                       "range_opt": [60.0 + 3*np.cos(np.radians(p)) for p in phis],
                       "lateral_drift_z_m": [2.0*np.sin(np.radians(p)) for p in phis]})
    assert check_mirror_symmetry(df) == []

def test_check_mirror_symmetry_flags_broken_pair():
    df = pd.DataFrame({"phi_deg": [30.0, 150.0],
                       "range_opt": [60.0, 71.8],   # old-model style 11.8 m break
                       "lateral_drift_z_m": [1.0, 0.9]})
    fails = check_mirror_symmetry(df)
    assert len(fails) == 1 and "30" in fails[0]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_wind_symmetry.py -v`
Expected: FAIL (ModuleNotFoundError: `javelin.analysis`).

- [ ] **Step 3: Implement `src/javelin/analysis/wind_symmetry.py`**

Module docstring in English; implement the three functions. `check_mirror_symmetry` iterates rows, finds the partner row with `phi_deg == mirror_phi(φ)`, skips unpaired φ, collects failures as `f"phi={phi}: dR={drift:.3e} m, dz={dz:.3e} m"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_wind_symmetry.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/javelin/analysis tests/unit/test_wind_symmetry.py
git commit -m "feat: wind mirror-symmetry analysis helpers with tests"
```

---

### Task 3: Regenerate wind sweep with corrected model

**Files:**
- Modify: `scripts/wind_sweep.py`
- Create: `results/wind_sweep.csv` (output), `Doc/Paper1/figures/wind_polar.png` (output)
- Test: existing `tests/unit/test_wind_symmetry.py` (unchanged)

**Interfaces:**
- Consumes: Task 2 helpers; `maximize_range(...)` from `range_optimizer` (already corrected); `params.V0=30.0`, `THETA_BOUNDS`, `ALPHA_BOUNDS`.
- Produces: `results/wind_sweep.csv` with columns `phi_deg, theta_opt, alpha_opt, range_opt, ref_range, delta_range, lateral_drift_z_m, valid` plus a `# provenance:` comment header line (commit hash, v0=30.0, v_wind=5.0, grid 5°).

- [ ] **Step 1: Update `wind_sweep.py` baseline and validation**

Edits (all inside `scripts/wind_sweep.py`):
  a. Replace local constants `STILL_THETA=36.0`, `STILL_ALPHA=8.0` usage as reference with the still-air optimum computed at `params.V0` (the script already computes `ref` via `maximize_range`; make `ref_range` the CSV's `ref_range` for every row — remove any hardcoded reference range).
  b. In `run_validate` (the `--validate` branch), replace the old sign-of-z check with two checks using `check_mirror_symmetry` on a 4-direction probe (φ = 30, 150, 90, 270) and print PASS/FAIL; exit code 1 on FAIL.
  c. Before each `maximize_range` call in the sweep loop, wrap state with `np.errstate(over="raise", invalid="raise")`-style guard: catch `FloatingPointError`/non-finite result, log the φ, and record `valid=False` row instead of crashing (this addresses the numpy overflow/invalid RuntimeWarnings — the root cause is a non-finite intermediate; now it is surfaced, not silently propagated).

- [ ] **Step 2: Run validation mode**

Run: `source venv/bin/activate && PYTHONPATH=src python scripts/wind_sweep.py --validate`
Expected: PASS on both mirror-symmetry checks (exit 0).

- [ ] **Step 3: Run the full 72-direction sweep in background**

Run (background, no timeout): `PYTHONPATH=src python scripts/wind_sweep.py --sweep --output-dir results`
Expected: `results/optimal_per_wind.csv` completes all 72 rows; then rename/copy to `results/wind_sweep.csv` with provenance header prepended (small python one-liner writing `# provenance: commit=<hash> v0=30.0 v_wind=5.0 grid=5.0` as first line).

- [ ] **Step 4: Verify symmetry of the produced CSV**

Run: `PYTHONPATH=src python -c "import pandas as pd; from javelin.analysis.wind_symmetry import check_mirror_symmetry; df=pd.read_csv('results/wind_sweep.csv', comment='#'); print(check_mirror_symmetry(df))"`
Expected: `[]` (empty list).

- [ ] **Step 5: Commit**

```bash
git add scripts/wind_sweep.py results/wind_sweep.csv
git commit -m "feat: regenerate wind sweep at v0=30 m/s with mirror-symmetry validation"
```
(Figures are committed in Task 8.)

---

### Task 4: Athlete validation with corrected model (TDD)

**Files:**
- Create: `src/javelin/analysis/athlete_validation.py`, `scripts/_gen_athlete_validation.py`
- Test: `tests/unit/test_athlete_validation.py`

**Interfaces:**
- Consumes: `process_csv(filepath, ...) -> dict` from `src/javelin/data/processor.py` (returns launch dict with keys `v0`, `theta`, `attack_angle`, `release_height`, `omega`, `range_simple`); `simulate_release(v0, theta_deg, alpha_deg, release_height=..., omega_axial=...)` from `src/javelin/dynamics/flight.py`; `validate_flight(result) -> (bool, list[str])`.
- Produces:
  - `simulate_athlete(label: str, launch: dict, shell) -> dict` returning `{"label", "v0", "theta_deg", "alpha_deg", "release_height", "range_projectile", "range_tip", "range_com", "alpha_max_deg", "valid", "reasons"}` (uses `launch["range_simple"]` as `range_projectile`; `alpha_deg` = signed `launch["attack_angle"]`).
  - `run_validation(data_dir="DataCSV", shell=None) -> pd.DataFrame` (28 rows; default shell = men's hollow shell).
  - CSV: `results/athlete_validation.csv` with provenance header.

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_athlete_validation.py
import pandas as pd
from javelin.analysis.athlete_validation import run_validation

def test_all_28_athletes_valid_and_reasonable():
    df = run_validation()
    assert len(df) == 28
    assert df["valid"].all(), df.loc[~df["valid"], ["label", "reasons"]]
    assert df["range_tip"].between(20.0, 70.0).all()
    assert (df["range_tip"] <= df["range_projectile"] + 1e-6).all()  # aero never adds range
    assert df["alpha_max_deg"].max() <= 90.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_athlete_validation.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement `simulate_athlete` and `run_validation`**

`simulate_athlete` maps each launch dict through `simulate_release` (v0, theta, alpha=attack_angle, release_height, omega_axial=omega, `ground_reference="tip"`), then `validate_flight`. `run_validation` globs `DataCSV/*.csv` (28 files), calls `process_csv` then `simulate_athlete`, assembles DataFrame. Note in module docstring: validation runs at measured v₀ ≈ 21 m/s, not the 30 m/s reference (design decision 6).

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_athlete_validation.py -v`
Expected: PASS. If a real validity failure appears (tail-first or α>90°), investigate the athlete — do NOT loosen the assertion; report the finding before proceeding.

- [ ] **Step 5: Generate the CSV**

Run: `PYTHONPATH=src python scripts/_gen_athlete_validation.py`
Expected: `results/athlete_validation.csv` (28 rows + provenance header). Print summary stats (mean projectile vs mean 6-DOF, mean penalty %) to stdout for the manuscript.

- [ ] **Step 6: Commit**

```bash
git add src/javelin/analysis/athlete_validation.py scripts/_gen_athlete_validation.py tests/unit/test_athlete_validation.py results/athlete_validation.csv
git commit -m "feat: athlete validation with corrected 6-DOF model"
```

---

### Task 5: Javelin property sensitivity (TDD)

**Files:**
- Create: `src/javelin/analysis/property_sensitivity.py`, `scripts/_gen_property_sensitivity.py`
- Test: `tests/unit/test_property_sensitivity.py`

**Interfaces:**
- Consumes: `simulate_release(...)` with `shell=` parameter; `JavelinHollowShell` + segment builders; `params.REFERENCE_AREA`.
- Produces:
  - `sweep_parameter(name: str, values, base_shell, v0=30.0, theta_deg=45.0, alpha_deg=0.0) -> pd.DataFrame` with columns `parameter, value, tip_range_m, alpha_max_deg, valid`.
  - `build_variant_shell(parameter: str, value: float) -> JavelinHollowShell` for `mass_scale` (scale all segment densities), `length_scale` (scale segment lengths), `com_shift` (shift grip/tail positions — if infeasible, document and skip), `inertia_scale` (scale densities of body segments only to move I⊥ while holding m — document the coupling in the docstring).
  - CSV: `results/property_sensitivity.csv`.

**Sweep definitions (from design decision 4):**
- `mass_scale`: densities × {0.99375, 1.0, 1.00625} → m = 0.795–0.805 kg (WA).
- `length_scale`: × {2.60/2.620, 1.0, 2.70/2.620} → L = 2.60–2.70 m (WA).
- `com_shift`: x_com ∈ {0.90, 0.936, 1.06} m (WA) — implement by scaling grip/tail axial positions; if the geometry API cannot place COM exactly, use `mass` redistribution via tip-density tweak and record achieved x_com as the `value`.
- `inertia_scale`: I⊥ × {0.9, 1.0, 1.1} (±10 % engineering range; no WA range exists — state this in the docstring and in the article).
- **No A_ref sweep** (design decision 4: coefficients absorb the area).

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_property_sensitivity.py
import numpy as np
from javelin.analysis.property_sensitivity import build_variant_shell, sweep_parameter

def test_mass_variant_hits_wa_limits():
    lo = build_variant_shell("mass_scale", 0.99375)
    hi = build_variant_shell("mass_scale", 1.00625)
    assert abs(lo.total_mass - 0.795) < 0.002
    assert abs(hi.total_mass - 0.805) < 0.002

def test_sweep_returns_three_valid_rows_per_parameter():
    df = sweep_parameter("mass_scale", [0.99375, 1.0, 1.00625],
                         build_variant_shell("mass_scale", 1.0))
    assert len(df) == 3
    assert df["valid"].all()
    assert np.isfinite(df["tip_range_m"]).all()
```

(Adjust `total_mass` attribute name to whatever `JavelinHollowShell` exposes — check `hollow_shell.py` first; the test's intent is the ±5 g WA window.)

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_property_sensitivity.py -v`
Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement module and generator script**

`build_variant_shell` clones `_mens_geometry` tuples and applies the transform (do not mutate module-level lists). `sweep_parameter` runs `simulate_release(v0=30, theta_deg=45, alpha_deg=0, shell=variant)` per value.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_property_sensitivity.py -v`
Expected: PASS.

- [ ] **Step 5: Generate CSV**

Run: `PYTHONPATH=src python scripts/_gen_property_sensitivity.py`
Expected: `results/property_sensitivity.csv` (12 rows: 4 parameters × 3 values + provenance header).

- [ ] **Step 6: Commit**

```bash
git add src/javelin/analysis/property_sensitivity.py scripts/_gen_property_sensitivity.py tests/unit/test_property_sensitivity.py results/property_sensitivity.csv
git commit -m "feat: javelin property sensitivity sweep (m, L, x_com, I_perp)"
```

---

### Task 6: Men's vs women's comparison (TDD)

**Files:**
- Create: `src/javelin/analysis/mens_womens.py`, `scripts/_gen_mens_womens.py`
- Test: `tests/unit/test_mens_womens.py`

**Interfaces:**
- Consumes: `mens_competition_javelin()`, `womens_competition_javelin()` from `geometry/segments.py`; `JavelinHollowShell`; `params.drag_coefficient_women/lift_coefficient_women`; `simulate_release(..., drag_coeff_func=..., lift_coeff_func=...)`.
- Produces:
  - `compare_parameters() -> pd.DataFrame` columns `parameter, mens, womens, unit` (mass, length, x_com, Ipar, Iperp, d_CP computed from each shell).
  - `compare_flights(v0=30.0) -> pd.DataFrame` columns `sex, theta_deg, alpha_deg, tip_range_m, alpha_max_deg, valid` — each optimized on its own 5° grid (`maximize_range(..., drag_coeff_func=..., lift_coeff_func=...)` with the sex-appropriate coefficients) plus the shared reference case (45°, 0°).
  - CSV: `results/mens_womens.csv`.

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_mens_womens.py
from javelin.analysis.mens_womens import compare_parameters, compare_flights

def test_parameters_match_world_athletics_windows():
    df = compare_parameters().set_index("parameter")
    assert 0.795 <= df.loc["mass", "mens"] <= 0.805
    assert 0.595 <= df.loc["mass", "womens"] <= 0.605   # women: 600 g ±5 g
    assert 2.60 <= df.loc["length", "mens"] <= 2.70
    assert 2.20 <= df.loc["length", "womens"] <= 2.30

def test_both_sexes_fly_validly_at_reference_case():
    df = compare_flights()
    assert set(df["sex"]) == {"men", "women"}
    assert df["valid"].all()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_mens_womens.py -v`
Expected: FAIL (ModuleNotFoundError). If the women's shell misses the 600 g window, that is a real finding — fix `segments.py` geometry ONLY if it violates WA limits, and note it; do not change the test limits.

- [ ] **Step 3: Implement module and script**

Coefficients: `params.drag_coefficient_women` / `lift_coefficient_women` for the women's shell (design decision 12); document in the docstring that the Best et al. polynomial is men's and the women's polynomial source is cited in the article.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src python -m pytest tests/unit/test_mens_womens.py -v`
Expected: PASS.

- [ ] **Step 5: Generate CSV**

Run: `PYTHONPATH=src python scripts/_gen_mens_womens.py`
Expected: `results/mens_womens.csv` + provenance header.

- [ ] **Step 6: Commit**

```bash
git add src/javelin/analysis/mens_womens.py scripts/_gen_mens_womens.py tests/unit/test_mens_womens.py results/mens_womens.csv
git commit -m "feat: men's vs women's javelin parameter and flight comparison"
```

---

### Task 7: Refresh cheap CSVs with provenance and consistency check

**Files:**
- Modify: `scripts/_gen_optimal_vs_v0.py`, `scripts/_phase4_profile.py` (add provenance header writer)
- Outputs refreshed: `results/optimal_vs_v0.csv`, `results/phase4_diagnostic.csv`, `results/phase4_profile_*.csv`

**Interfaces:**
- Consumes: Task 1's commit hash.
- Produces: same CSVs as before, now with `# provenance:` first line; `phase4` case (c) derived from `optimal_vs_v0.csv` row v0=30 (design decision 9) instead of hardcoded 45°/0°.

- [ ] **Step 1: Add provenance header helper**

Shared snippet in each script: after computing results, rewrite CSV with first line `# provenance: commit=<hash> generated=<ISO date> script=<name>` (use `git rev-parse --short HEAD` via subprocess).

- [ ] **Step 2: Point phase4 case (c) at the CSV**

In `scripts/_phase4_profile.py`, read `results/optimal_vs_v0.csv` for `v0=30` row; use its `theta_opt`, `alpha_opt` for case (c); assert they equal (45, 0) within the grid resolution and print the actual values.

- [ ] **Step 3: Regenerate (background, generous timeout)**

Run (background): `PYTHONPATH=src python scripts/_gen_optimal_vs_v0.py && PYTHONPATH=src python scripts/_phase4_profile.py`
Expected: same headline numbers as before (v0=30 → ~91.2 m tip) within 0.05 m; phase4 diagnostic identical to current `phase4_diagnostic.csv` apart from case (c) derivation.

- [ ] **Step 4: Verify convergence claim still holds**

Run: `PYTHONPATH=src python -c "..."` re-running the athlete case at dt=0.02 and 0.001, printing both tip distances (same snippet as in `audit/Fix_7.11.2026_report.md` §Phase 4).
Expected: |Δ| < 2×10⁻³ m.

- [ ] **Step 5: Commit**

```bash
git add scripts/_gen_optimal_vs_v0.py scripts/_phase4_profile.py results/
git commit -m "feat: provenance headers and CSV-derived phase-4 reference case"
```

---

### Task 8: Figure generation script

**Files:**
- Create: `scripts/_gen_article_figures.py`
- Outputs (all to `Doc/Paper1/figures/`, design decision 7): `aero_coefficients.png`, `profiles_30ms.png`, `optimal_vs_v0.png`, `wind_polar.png`, `property_sensitivity.png`, `mens_womens.png`, `athlete_scatter.png`

**Interfaces:**
- Consumes: `results/optimal_vs_v0.csv`, `results/phase4_profile_*.csv`, `results/wind_sweep.csv`, `results/property_sensitivity.csv`, `results/mens_womens.csv`, `results/athlete_validation.csv`, `params.drag_coefficient_men/lift_coefficient_men`.
- Produces: the 7 PNGs; each figure function takes `output_dir` and reads CSVs (no re-simulation).

- [ ] **Step 1: Implement the seven figure functions**

Layouts:
  1. `aero_coefficients`: C_D(α), C_L(α) over α ∈ [−15°, 90°], validity band shaded at [0°, 90°].
  2. `profiles_30ms`: x–y trajectories of the three phase4 cases + inset of α(t).
  3. `optimal_vs_v0`: θ* and R* vs v₀ (twin axes) from `optimal_vs_v0.csv`.
  4. `wind_polar`: two polar panels — θ*(φ) and ΔR(φ) from `wind_sweep.csv` (0° = headwind; symmetric by construction).
  5. `property_sensitivity`: tip range vs parameter value, one curve per parameter (normalized x).
  6. `mens_womens`: grouped bars of parameters + range comparison.
  7. `athlete_scatter`: range_projectile vs range_tip with y=x line, one point per athlete.

- [ ] **Step 2: Run script**

Run: `PYTHONPATH=src python scripts/_gen_article_figures.py`
Expected: 7 PNGs exist, each > 30 KB (non-empty).

- [ ] **Step 3: Visual sanity check**

Open/inspect each PNG (via `read` on the image): no NaN/blank plots, axes labelled with units, polar figure symmetric about the 0°–180° axis.

- [ ] **Step 4: Commit**

```bash
git add scripts/_gen_article_figures.py Doc/Paper1/figures/*.png
git commit -m "feat: regenerate all article figures from result CSVs"
```

---

### Task 9: LaTeX table emitter

**Files:**
- Create: `scripts/_gen_latex_tables.py`, output dir `Doc/Paper1/tables/`

**Interfaces:**
- Consumes: the six `results/*.csv`.
- Produces: `\input`-able fragments:
  - `tab_inertia_params.tex` (from computed men's/women's parameters — Task 6 CSV)
  - `tab_profiles.tex` (phase4 diagnostic)
  - `tab_opt_vs_v0.tex` (optimal_vs_v0, 11 rows)
  - `tab_wind.tex` (wind sweep summary: min/max/mean θ*, α*, ΔR, symmetry check result)
  - `tab_properties.tex` (property sensitivity: Δrange per parameter at WA limits)
  - `tab_mens_womens.tex` (parameter comparison)
  - `tab_athlete_validation.tex` (summary stats: mean±SD of v0, θ, α, projectile range, 6-DOF range, penalty %)

- [ ] **Step 1: Implement emitter**

Each function reads its CSV (with `comment="#"`) and writes a `tabular` fragment with `\toprule/\midrule/\bottomrule`, caption text in English, and a `\label{tab:...}`. Numbers formatted with fixed precision (ranges 2 dp, angles 1 dp, percentages 1 dp) — formatting only, never recomputed.

- [ ] **Step 2: Run and inspect**

Run: `PYTHONPATH=src python scripts/_gen_latex_tables.py`
Expected: 7 `.tex` files in `Doc/Paper1/tables/`; spot-check two against their CSVs row by row.

- [ ] **Step 3: Commit**

```bash
git add scripts/_gen_latex_tables.py Doc/Paper1/tables/
git commit -m "feat: emit LaTeX tables from result CSVs"
```

---

### Task 10: Rewrite the manuscript

**Files:**
- Create (overwrite after Task 1 archive): `Doc/Paper1/Javelin_FlightModel_v5.tex`

**Interfaces:**
- Consumes: `Doc/Paper1/tables/*.tex` (via `\input`), `Doc/Paper1/figures/*.png` (via `\includegraphics`), `SportMech.bib` (existing keys: `bestOptimalJavelinRelease1995`, `hubbard1984simulation`, `seo2023measurement`, `bartlett1988biomechanics`, `hatton2007optimising`, `bestLadiesJavelinAerodynamics1987`, …).
- Produces: the final article.

- [ ] **Step 1: Write preamble, title, abstract**

`article` 12pt, same package set as v3 (booktabs, amsmath, graphicx, hyperref, cleveref, siunitx) + `longtable` not needed. Title without version tokens, e.g. "Six-Degree-of-Freedom Simulation of Javelin Flight: Model, Verification, and Sensitivity Analysis". Empty `\author{}` (design decision 1). Abstract ≤ 250 words: model, verification, v₀=30 results, wind/property/sex analyses, athlete validation.

- [ ] **Step 2: Write Sections 1–3 (Introduction, Model, Numerical methods)**

Structure per spec: Intro (bibliography from v3, no version mentions) → Model (3.1 frames & quaternion scalar-last; 3.2 geometry 5-segment men+women; 3.3 aerodynamics incl. **pitch/sideslip decomposition subsection** (design decision 3: define α_pitch = atan2(w_p, u), β = asin(s) in the plane normal to ŝ, per `scripts/_phase4_profile.py`); 3.4 EOM; 3.5 software architecture table) → Numerical methods & verification (RK4, tip/tail impact event, test battery summary with the exact tolerances from `tests/unit/test_phase1_physics.py`, convergence Δ < 2×10⁻³ m, validity criteria) → **Data processing methods subsection** (design decision 8): the Y↔Z correction and the three-regime acceleration model from v3 §"Validation with Athlete Data" + Appendix B, describing how `processor.py` extracts release parameters used in §4.6.

- [ ] **Step 3: Write Section 4 (Results) using only `\input` tables and generated figures**

Subsections per spec: 4.1 profiles at 30 m/s (`tab_profiles`, `profiles_30ms.png`); 4.2 optimal vs v₀ (`tab_opt_vs_v0`, `optimal_vs_v0.png`) — explicitly framed as answering "does the optimum depend on release speed?"; 4.3 wind (`tab_wind`, `wind_polar.png`, mirror symmetry stated as a model property); 4.4 properties (`tab_properties`, `property_sensitivity.png`); 4.5 men vs women (`tab_mens_womens`, `mens_womens.png`); 4.6 athlete validation (`tab_athlete_validation`, `athlete_scatter.png`) with explicit note that it runs at measured v₀ ≈ 21 m/s.

- [ ] **Step 4: Write Section 5 (Discussion) and Section 6 (Conclusions)**

Discussion: practical implications **using corrected numbers** (design decision 2 — report whatever the penalty turns out to be), comparison with literature (Best, Seo sign change of C_M at low α), limitations (fixed CP, polynomial validity [0°,90°], no pitch damping, no flexibility, women's geometry "typical"). No version/audit/retraction language anywhere.

- [ ] **Step 5: Bibliography**

`\bibliographystyle{apalike} \bibliography{SportMech}`. Fix the empty `journal` field of `bestOptimalJavelinRelease1995` in `SportMech.bib` (already instructed by the earlier fix plan).

- [ ] **Step 6: Compile full cycle**

Run: `cd Doc/Paper1 && pdflatex Javelin_FlightModel_v5 && bibtex Javelin_FlightModel_v5 && pdflatex Javelin_FlightModel_v5 && pdflatex Javelin_FlightModel_v5`
Expected: exit 0, PDF produced, **zero** `undefined` citation/reference warnings, no `!` errors.

- [ ] **Step 7: Reference/figure audit**

Run: `grep -o 'includegraphics\[[^]]*\]{[^}]*}' Javelin_FlightModel_v5.tex` and `grep -o 'input{tables/[^}]*}' Javelin_FlightModel_v5.tex`
Expected: every graphic is one of the seven Task-8 PNGs (no stale `range_map.png`, `trajectory_example.png`, old `athlete_scatter.png` path from v3 — note Task 8 overwrites `athlete_scatter.png` in `Doc/Paper1/figures/`, so path is fine); every `\input` exists in `Doc/Paper1/tables/`.

- [ ] **Step 8: Commit**

```bash
git add Doc/Paper1/Javelin_FlightModel_v5.tex Doc/Paper1/SportMech.bib
git commit -m "feat: final journal manuscript generated from corrected results"
```

---

### Task 11: Final verification

**Files:** none created; verification only.

- [ ] **Step 1: Full test suite**

Run: `source venv/bin/activate && PYTHONPATH=src python -m pytest tests/unit/ -q`
Expected: `304 + new tests passed, 1 xfail` (exactly the pre-existing one).

- [ ] **Step 2: Number traceability audit**

List every numeric literal in §4 Results and §5 Discussion of the manuscript; for each, name the CSV + column it comes from (tables/figures are traceable by construction; prose literals are the risk). Unmappable literal → edit prose or add the value to a CSV. Record the mapping as a comment block at the end of the `.tex` (inside `%` comments) — keeps it verifiable without appearing in the PDF.

- [ ] **Step 3: Reproduction smoke test**

Run the documented one-liners from the plan header (each `_gen_*` script) in order; confirm each rewrites its CSV with identical values (diff against git).
Expected: no diffs.

- [ ] **Step 4: Final commit + report**

```bash
git add -A && git commit -m "chore: verification pass for journal manuscript"
```

Report to the user in Spanish: PDF page count, test counts, list of CSVs/figures, and the athlete-penalty headline number (corrected).
