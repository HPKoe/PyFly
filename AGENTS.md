# AGENTS.md — PyFly

## Project
PyFly: general 6-DOF flight simulation of throwing implements (javelin, discus, shot put, hammer). Python-only.

## Research Memory
All design decisions, legacy findings, and detailed analysis are recorded in **`Doc/ResearchMemory.md`**. Always consult it before starting work. Open work is in `TODO.md`.

## Setup
- Activate `.venv/` before running Python: `source .venv/bin/activate`
- Dependencies: `requirements.txt` (exact versions of numpy, scipy, pandas, matplotlib, pytest that the results were made with)
- Development install with pytest: `pip install -e ".[test]"`

## Directory Layout
- `src/pyfly/` — the package
  - `core/` — general simulation: `implement.py` (`Implement`, `AeroModel`, `Table`), `environment.py`, `flight.py` (`fly`, `make_state`, fast derivative), `integrator.py`, `equations.py`, `aerodynamics.py`, `rigid_body.py`, `transforms.py`, `conventions.py`, `wind.py`
  - `implements/javelin/` — `flight.py` (`simulate_release`: one throw), `models.py` (aerodynamic models), `params.py` (javelin constants), `hollow_shell.py`, `segments.py`, `aerodynamics.py` (incl. pitch damping), `javelin_class.py`, `range_optimizer.py`, `flexibility.py` (stub), `studies/`, `data/` (digitised literature curves)
  - `implements/discus/` — properties, release angles, `simulate_throw`, `best_release`, `models.py`, `studies.py`, `data/`
  - `implements/ball.py` — shot put and hammer; `implements/tables.py` — loads the data CSVs
  - `optimization/search.py` — general search (Sobol starts + Nelder-Mead)
  - `analysis/` — `provenance.py` (CSV headers), `robustness.py`, `wind_symmetry.py`
  - `visualization/` — `trajectory_plots.py`, `range_maps.py`
- `scripts/` — `regenerate_all.py` runs everything in order; `scripts/<implement>/results/` holds one script per result file, `scripts/<implement>/figures/` the figure and LaTeX-table scripts (they read only the CSV files)
- `results/javelin/`, `results/discus/` — generated CSV files, never edited by hand
- `tests/` — pytest suite
- `Doc/` — `ResearchMemory.md` (living memory), `Papers/` (LaTeX manuscripts: `Paper_Documentation/` the javelin manuscript v7 with `SportMech.bib`, `figures/`, `tables/`; `Paper_optimization/` the draft `Article2-base`; older versions in the git history), `archive/` (no longer used: `OldStructure/`, all original legacy code — DO NOT MODIFY; outputs from before the physics correction, the old task lists `ToDo/`, the November 2026 audit `audit/`, old reports, notes, the presentation, `Manuscript-1.pdf`, the planning documents `superpowers/` and the configuration of other tools, `opencode.json` and `.mimocode/`)
- `ProjectDefinition_en.md` / `ProjectDefinition_es.md` — project specs (EN/ES)
- `literatur/` — papers, kept locally and not tracked (copyright)

## Key Gotchas
- **Coordinate system**: X = horizontal (throw direction), Y = vertical (up), Z = lateral (right). Body z is the symmetry axis. State vector: `[x,y,z, vx,vy,vz, qx,qy,qz,qw, wx,wy,wz]`, quaternion scalar-last.
- **Wind direction φ**: 0° = headwind, 90° = blowing towards +Z (from the left), 180° = tailwind. Always use `pyfly.core.wind_velocity_from_direction`. Hildebrand et al. count from the tailwind: φ = 180° − γ (`core.wind.wind_from_hildebrand`).
- **Discus mirror symmetry** needs the other hand: a mirrored wind gives the mirrored flight only with the spin reversed.
- **Javelin model**: the standard is `best1995_a86` (owner's decision, 30 December 2026: wind-tunnel lift, drag and moment of the Apollo Gold new-rules men's javelin, Best et al. 1995, Table 2; valid 0–33°; area = length = 1; other javelins scaled by planform area, length and COM shift); women `best1995_a91` (`models.DEFAULT_MODEL_WOMEN`, 0–43°). Also available: `bestbartlett1988` (standard 26–30 December 2026: lift and moment of Best & Bartlett 1988a, drag = K_D at 30° with an assumed shape, 0–30°), `hubbard1987`, `blocken2024`, `chowdhury2013_hart`/`_master`/`_airglider` (with `models.chowdhury_shell`), `gonzalez2019` (CFD polynomials of González-Martínez et al. 2019, centre of pressure at L/2; the legacy code wrongly called them Best et al. 1995), `gonzalez2019_cfd` (the same forces with their digitised CFD moment, Fig. 13), `best1995_n86` (men, 0–33°) and `best1995_a90` (women, 0–43°), ρ = 1.225 assumed for all `best1995_*`; the old-rules A85 is left out. Wind-study files of another model carry its name (`wind_sweep_bestbartlett1988.csv`, `wind_sweep_hubbard1987.csv`). Custom `drag_coeff_func`/`lift_coeff_func` refer to `gonzalez2019` (reference area 0.04725 m²).
- **Javelin constants**: g = 9.81267 m/s², rho = 1.18 kg/m³. Shell model (men): built to World Athletics TR38 (2026) at the limits, checked by `segments.tr38_violations`: 0.810 kg, COM 1.060 m from the tip (rear limit), shaft 30 mm in front of the grip (maximum), grip 36 mm, I_perp 0.460 kg·m² (owner's targets for mass and I_perp), planform area 0.0626 m². It is also the reference javelin for the aerodynamic data, so the standard model assumes the measured javelins had their COM at 1.06 m. The legacy values (0.814 kg, I_perp 0.428) are not used.
- **Discus studies** use rho = 1.23 and g = 9.81 (Hubbard & Cheng).
- **`src/` is not on PYTHONPATH by default.** Use `pip install -e .` or run scripts with `PYTHONPATH=src`.

## Tests
`python -m pytest tests/` (about 10 s). No CI.

## Commands
```bash
source .venv/bin/activate
pip install -e ".[test]"

# Regenerate all results (writes to results/<implement>/ only)
python scripts/regenerate_all.py
python scripts/regenerate_all.py --implement discus
# plus tables and figures of the manuscript
python scripts/regenerate_all.py --paper-dir Doc/Papers/Paper_Documentation

# Legacy javelin demo
python Doc/archive/OldStructure/FlyModels/javelineRigid.py
```

## Adding an implement
Build a `core.Implement` (mass, inertias, `AeroModel`, `lowest_point`, optional `check_landing`/`measure`), fly it with `core.fly`, and add it to `tests/unit/test_all_implements.py`. See the README.
