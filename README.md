# Javelin Dynamics Suite

**Integrated Platform for Biomechanical Modeling and 6-DOF Flight Simulation in Python**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](Licence.txt)
[![Status](https://img.shields.io/badge/Status-Active%20Development-orange.svg)]()

---

## Overview

The **Javelin Dynamics Suite** is a computational ecosystem that couples the biomechanics of the thrower's acceleration phase with a six-degree-of-freedom (6-DOF) rigid-body flight simulation. Its goal is to optimize the horizontal range of a competition javelin by identifying ideal release parameters and translating them into actionable training strategies.

The project addresses known limitations in existing javelin models:
- **Corrected inertia model:** A three-segment hollow shell formulation replaces hardcoded, physically inconsistent moment of inertia values.
- **Full 6-DOF flight:** Includes axial spin, gyroscopic effects, and 3D wind interaction.
- **Validated against real athletes:** Processes and analyzes data from 28 competitive throwers captured at 300 Hz.
- **Actionable output:** Generates range maps, sensitivity analyses, and per-athlete training recommendations.

---

## Features

| Module | Description |
|--------|-------------|
| **Hollow Shell Geometry** | Computes mass distribution, center of mass, and moments of inertia (I∥, I⊥) from segment dimensions, wall thicknesses, and material densities. Validated against World Athletics equipment standards. |
| **6-DOF Flight Dynamics** | Full rigid-body equations of motion with quaternion-based orientation, solved via Runge-Kutta or adaptive ODE integrators. |
| **Aerodynamic Model** | Angle-of-attack-dependent lift, drag, and pitching moment coefficients sourced from wind tunnel and CFD literature. |
| **Acceleration Phase Model** | Three-regime parametric fit (linear → exponential → polynomial decay) to extract release parameters from motion capture data. |
| **Range Optimizer** | Numerically finds the combination of release angle, attack angle, and spin that maximizes horizontal distance for a given athlete's physical capacity. |
| **Flexibility Corrections** | Theoretical adjustments for elastic bending oscillations and their effect on drag during flight. |
| **Visualization** | 2D/3D trajectory plots, range sensitivity heatmaps, and animated flight paths. |

---

## Project Structure

```
javelin_dynamics_suite/
│
├── src/javelin/                 # Main package (refactored code)
│   ├── geometry/                # Hollow shell inertia model
│   ├── physics/                 # Javelin class, aerodynamics, forces, flexibility
│   ├── dynamics/                # 6-DOF equations, integrators, acceleration model
│   ├── optimization/            # Range maximization routines
│   ├── analysis/                # Studies behind the result tables
│   ├── visualization/           # Trajectory and range map plotting
│   └── data/                    # Sensor data processing pipeline
│
├── OldStructure/                # Legacy code (reference only — do not modify)
│   ├── FlyModels/               # Original Javelin class
│   ├── DsetToCSV/               # Raw IMU → CSV converter
│   └── ProcessCSV/              # CSV → launch parameters processor
│
├── DataCSV/                     # 28 pre-processed athlete files (300 Hz)
├── Doc/                         # Research memory and LaTeX paper source
├── scripts/                     # Utility scripts
├── tests/                       # Unit and integration tests
└── results/                     # Generated result tables (CSV)
```

---

## Installation

### Prerequisites
- Python 3.10 or higher
- Virtual environment (recommended)

### Setup

```bash
# Clone the repository
git clone <repository-url>
cd javelin_dynamics_suite

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Install the package with its dependencies and pytest
pip install -e ".[test]"
```

### Verify Installation

```bash
python -c "import javelin; print(javelin.__version__)"
```

---

## Quick Start

```python
from javelin.dynamics.flight import simulate_release
from javelin.optimization.range_optimizer import maximize_range
from javelin.data.processor import process_csv
from javelin.analysis.wind_symmetry import wind_velocity_from_direction

# 1. One throw: 30 m/s, 36 deg release angle, 5 deg angle of attack
flight = simulate_release(30.0, 36.0, 5.0)
print(f"{flight['tip_distance']:.2f} m, tip first: {flight['tip_first']}")

# 2. The same throw in a 5 m/s headwind (0 deg = headwind, 180 deg = tailwind)
wind = wind_velocity_from_direction(0.0, 5.0)
flight = simulate_release(30.0, 36.0, 5.0, wind_velocity=wind)

# 3. Best release angles for this speed (takes about half a minute)
best = maximize_range(30.0, grid_theta_step=5.0, grid_alpha_step=5.0)
print(f"theta {best['theta_opt']:.1f} deg, alpha {best['alpha_opt']:.1f} deg, "
      f"{best['range_opt']:.2f} m")

# 4. Release parameters and simulated range of a recorded throw
launch = process_csv("DataCSV/AH_03.csv", use_6dof_range=True)
print(launch["v0"], launch["theta"], launch["range_6dof"])
```

---

## Workflow

1. **Data Conversion:** Raw IMU `.txt` → tab-separated `.csv` (legacy: `pyDsetToCSV.py`)
2. **Launch Parameter Extraction:** `.csv` → v₀, θ₀, α₀, ω₀ (`src/javelin/data/processor.py`)
3. **Flight Simulation:** 6-DOF integration from release to ground impact
4. **Optimization:** Search for release parameters that maximize range
5. **Visualization:** Trajectory plots, range maps, sensitivity curves

---

## Coordinate System

| Axis | Direction | Description |
|------|-----------|-------------|
| X | Forward | Horizontal throw direction |
| Y | Up | Vertical (positive upward) |
| Z | Right | Lateral (right-hand rule) |

> **Note:** Legacy data files in `DataCSV/` use a swapped Y↔Z convention from the original IMU system. The new `data/processor.py` applies this correction transparently. See `Doc/ResearchMemory.md` for details.

---

## Key Physical Parameters

| Parameter | Value | Source |
|-----------|-------|--------|
| Mass (men's) | 0.800 kg | World Athletics |
| Length (men's) | 2.60–2.70 m | World Athletics |
| COM from tip (men's) | 0.90–1.06 m | World Athletics |
| I⊥ (transverse) | 0.483 kg·m² | Hollow shell model (this work) |
| Reference area | 0.04725 m² | Estimated from max diameter |
| Air density (standard) | 1.18 kg/m³ | 25°C, sea level |

---

## Testing

The project uses `pytest` for automated testing:

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

To run a specific test suite:
```bash
python -m pytest tests/unit/ -v
python -m pytest tests/unit/test_symmetry.py -v
```

All tests must pass before submitting changes. The test suite includes:
- Symmetry tests: `range(φ) = range(-φ)` for zero spin
- Sign convention tests: CP offset sign, moment direction
- Angle identity tests: `cos(α_total) = cos(α_pitch) · cos(β_sideslip)`
- NaN/inf detection and rejection
- Parameter consistency

## Running Simulations

```bash
# Everything, in the right order (writes to results/ only)
python scripts/regenerate_all.py

# The same plus tables and figures below another folder
python scripts/regenerate_all.py --paper-dir build/paper

# Single studies
python scripts/wind_sweep.py --validate          # physical and numerical checks
python scripts/wind_sweep.py --sweep             # optimum for 72 wind directions
python scripts/wind_sweep.py --rq4               # spin and pitch rate study
python scripts/_gen_optimal_vs_v0.py             # optimum vs release speed and height
```

For strict numerical checking (raises exception on any NaN/inf/overflow):
```bash
PYTHONWARNINGS=error python -W error scripts/wind_sweep.py --validate
```

## Documentation

- **Project Definition:** [`ProjectDefinition_en.md`](ProjectDefinition_en.md)
- **Research Memory:** [`Doc/ResearchMemory.md`](Doc/ResearchMemory.md) — living document with design decisions, legacy findings, and development log.
- **Agent Instructions:** [`AGENTS.md`](AGENTS.md) — setup and workflow for AI-assisted development.
- **Paper:** [`Doc/Paper1/Javelin_FlightModel_v4.tex`](Doc/Paper1/) — LaTeX manuscript (v4 with corrections).

---

## Contributing

This project uses an AI-assisted development workflow. Development tasks are specified in `ToDo/` and executed via an agent. The agent maintains `Doc/ResearchMemory.md` as the authoritative record of all changes.

Guidelines:
- `OldStructure/` and `DataCSV/` are **read-only reference** — never modify them.
- All new code goes in `src/javelin/` following the package structure.
- Write unit tests for every new module.
- Update `ResearchMemory.md` after each significant change.

---

## License

This project is licensed under the MIT License. See `LICENSE` for details.

---

## Acknowledgments

- **World Athletics** — equipment specifications and competition rules.
- **Best et al. (1995)** — foundational javelin biomechanics research referenced in the legacy code.
- The 28 athletes whose motion capture data enables real-world validation of this model.

