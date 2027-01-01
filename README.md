# PyFly

**6-DOF flight simulation of throwing implements in Python**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](License.txt)

---

## Overview

PyFly simulates the flight of a thrown implement as a rigid body with six
degrees of freedom: position, attitude (quaternion), velocity and angular
velocity, under gravity, aerodynamic force and moment, and wind.  The core
knows nothing about a particular implement; an implement is described by its
mass, its two moments of inertia, an aerodynamic model and a landing rule.

Implements included:

| Implement | Module | Aerodynamics |
|-----------|--------|--------------|
| Javelin (men, women) | `pyfly.implements.javelin` | Standard: wind-tunnel lift, drag and moment of the Apollo Gold javelin, Best et al. 1995 (`best1995_a86`, men, 0–33°; women `best1995_a91`, 0–43°). Alternatives: `best1995_n86`, `best1995_a90`, Best & Bartlett 1988 (`bestbartlett1988`), Hubbard & Alaways 1987 (`hubbard1987`, old-rules javelins), Blocken et al. 2024, Chowdhury et al. 2013 (three javelins), Seo et al. 2023 (women), CFD polynomials of González-Martínez et al. 2019 (`gonzalez2019`), and the meta-model `meta` (mean of the measured data with 95 % confidence interval) |
| Discus (men, women) | `pyfly.implements.discus` | Hubbard & Cheng 2007 (default), Seo et al. 2015 |
| Shot put, hammer | `pyfly.implements.ball` | Constant drag (point mass) |

The javelin geometry (mass, centre of mass, inertia) comes from a hollow-shell
model of tip, shaft, tail and grip.  The studies in `results/` look for the
best release, and at the effect of wind, javelin properties, spin and release
errors.

---

## Installation

```bash
git clone <repository-url>
cd PyFly
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # the versions the results were made with
pip install -e ".[test]"
```

---

## Examples

### Javelin

```python
from pyfly.implements.javelin import simulate_release, maximize_range
from pyfly.core import wind_velocity_from_direction

# 30 m/s, release angle 40 deg, angle of attack -8 deg, standard model
flight = simulate_release(30.0, 40.0, -8.0)
print(f"{flight['tip_distance']:.2f} m, tip first: {flight['tip_first']}")

# The same throw in a 5 m/s headwind (0 deg = headwind, 180 deg = tailwind)
flight = simulate_release(30.0, 40.0, -8.0,
                          wind_velocity=wind_velocity_from_direction(0.0, 5.0))

# Another aerodynamic model, and the optional pitch damping
flight = simulate_release(30.0, 42.5, -5.8, model="bestbartlett1988")
flight = simulate_release(30.0, 40.0, -8.0, model="meta")
flight = simulate_release(30.0, 40.0, -8.0, pitch_damping=True)

# Best release angles at 30 m/s (a few seconds)
best = maximize_range(30.0, grid_theta_step=5.0, grid_alpha_step=5.0)
print(best["theta_opt"], best["alpha_opt"], best["range_opt"])
```

`pyfly.implements.javelin.list_models()` lists the aerodynamic models.  Other
javelins than the reference shell (0.810 kg, centre of mass 1.06 m from the
tip) are scaled by planform area, length and the shift of the centre of mass.

### Discus

```python
from pyfly.implements.discus import simulate_throw, best_release

# 25 m/s, flight angle 35 deg, pitch 30 deg, roll 55 deg, right-handed
throw = simulate_throw(25.0, 35.0, 30.0, 55.0, sex="men")
print(throw["distance"], throw["valid"])     # valid: lands inside the sector

best = best_release(25.0, sex="women")       # every distinct optimum is kept
print(best.x, best.value)
```

Angles follow Hubbard & Cheng (2007); the distance is measured from the
throwing circle as in competition.

### Shot put and hammer

```python
from pyfly.implements.ball import shot_put, hammer, simulate_ball

flight = simulate_ball(shot_put("men"), speed=14.0, angle_deg=38.0, height=2.1)
print(flight["distance"])
```

---

## Adding an implement

1. Describe the aerodynamics with `pyfly.core.AeroModel`: reference area and
   length, drag and lift coefficients as functions of the angle of attack
   (in degrees; `pyfly.core.Table` interpolates measured points), and either a
   moment coefficient or a fixed centre of pressure.  `angle="axis"` measures
   the angle of attack from the symmetry axis (javelin), `angle="plane"` from
   the plane of a disc.  `valid_deg` is the range the data cover.
2. Build a `pyfly.core.Implement` with mass, axial and transverse inertia, the
   aerodynamic model and `lowest_point(axis_up)`, the height of the lowest
   point below the centre of mass for a given attitude.  Optional:
   `check_landing(state)` for rules such as a sector, `measure(state)` for how
   the distance is measured.
3. Build a release state with `pyfly.core.make_state` and fly it with
   `pyfly.core.fly`.  `pyfly.optimization.search.maximize` finds the best
   release over any set of variables.
4. Add the implement to `tests/unit/test_all_implements.py`, which checks
   every implement against the vacuum parabola, energy conservation and a
   fixed spin axis.

`pyfly/implements/ball.py` is the shortest example.

---

## Layout

```
src/pyfly/
├── core/            equations of motion, integrators, Implement, AeroModel, Environment, wind
├── implements/
│   ├── javelin/     geometry, aerodynamic models, optimizer, studies/
│   ├── discus/      properties, models, release, studies
│   └── ball.py      shot put and hammer
├── optimization/    general search (Sobol starts + Nelder-Mead)
├── analysis/        CSV provenance, wind symmetry, robustness
└── visualization/   trajectory and range-map plots
scripts/
├── regenerate_all.py   runs every script in order
├── javelin/results/    one script per result file in results/javelin/
├── javelin/figures/    figures and LaTeX tables, read only results/javelin/
└── discus/results/     results/discus/
results/<implement>/ generated CSV files (never edited by hand)
tests/               pytest suite
Doc/                 research memory, manuscript, figures; archive/ (old files and the
                     original legacy code OldStructure/, reference only, do not modify)
```

---

## Coordinate system

| Axis | Direction |
|------|-----------|
| X | forward (throw direction) |
| Y | up |
| Z | right (right-hand rule) |

Wind direction φ: 0° headwind, 90° blowing towards +Z (from the thrower's
left), 180° tailwind.  Use `pyfly.core.wind_velocity_from_direction`.

---

## Results

```bash
python scripts/regenerate_all.py                       # all implements
python scripts/regenerate_all.py --implement discus    # one implement
python scripts/regenerate_all.py --paper-dir Doc/Papers/Paper_Documentation  # plus tables and figures
```

Each CSV starts with a comment line naming the commit and a fingerprint of the
model code it was made with.

### Javelin, standard model `best1995_a86`

Men's javelin, release speed 30 m/s, release height 2 m, wind 5 m/s; release
angle θ, angle of attack α and yaw angle β optimised together
(`results/javelin/wind_sideslip.csv`, `model_comparison.csv`).

| Wind | Range | θ* | α* | β* |
|------|-------|----|----|----|
| still air | 91.14 m | 40.2° | −8.6° | 0° |
| headwind | 90.26 m | 39.7° | −12.0° | ≈ 0° |
| crosswind (90°) | 91.59 m | 40.2° | −8.3° | −7.5° |
| tailwind | 91.98 m | 40.7° | −3.6° | ≈ 0° |

With the speed falling by 0.127 m/s per degree of release angle the optimum is
89.80 m at 33.6° / −5.2°.

### Meta-model

`meta` is the mean of the plausible measured data sets per coefficient
(`models.META_SOURCES`), with a Student-t 95 % confidence interval of the mean;
valid 0–30°.  In still air: 91.45 m [84.4; 98.5], θ* 40.9° [38.6; 43.1],
α* −7.9° [−20.2; 4.4].  The release angle is well determined, the angle of
attack hardly; the interval comes mostly from the moment (three data sets)
and the drag.

Figures in `Doc/figures/` (`python scripts/javelin/figures/_gen_meta_model_figures.py`):

- `meta_model_coefficients.png`: C_D, C_L, C_M of the sources, mean and 95 % CI
- `meta_model_polar.png`: best release against the wind direction, mean and 95 % CI
- `standard_model_polar.png`: the same for `best1995_a86`, with the meta-model behind
- `wind_models_polar.png`: the same for the men's models, one line each (without the Chowdhury models)
- `javelin_aero_coefficients_all.png`: coefficients of all javelin models

---

## Tests

```bash
python -m pytest tests/
```

The suite takes about half a minute.  It checks known motions (vacuum parabola, lift
circle, gyroscopic precession), the agreement of the fast and the vector
form of the equations, mirror symmetry in wind, every implement against
published throws, and the studies.

---

## Documentation

- [`Doc/ResearchMemory.md`](Doc/ResearchMemory.md): design decisions and findings.
- [`TODO.md`](TODO.md): open work.
- [`CHANGELOG.md`](CHANGELOG.md): what changed.
- [`Doc/Papers/Paper_Documentation/`](Doc/Papers/Paper_Documentation/): javelin manuscript (v7), *Six-Degree-of-Freedom Simulation of Javelin Flight with Wind-Tunnel Aerodynamics: Optimal Release, Wind and Model Uncertainty*.

---

## License

MIT, see [`License.txt`](License.txt).
