# Javelin Dynamics Suite

**Integrated Platform for Biomechanical Modeling and 6-DOF Flight Simulation in Python**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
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
├── notebooks/                   # Analysis notebooks
└── venv/                        # Python virtual environment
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
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Install package in development mode
pip install -e .
```

### Verify Installation

```bash
python -c "import javelin; print(javelin.__version__)"
```

---

## Quick Start

```python
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics.javelin_class import Javelin
from javelin.dynamics.integrator import integrate_flight
from javelin.optimization.range_optimizer import maximize_range

# 1. Build a regulation javelin from hollow shell model
config = [...]  # nose, body, grip segment definitions
shell = JavelinHollowShell(config)
props = shell.get_all_properties()

# 2. Create a Javelin instance with initial launch conditions
javelin = Javelin(
    mass=props['mass'],
    I_parallel=props['I_parallel'],
    I_perp=props['I_perp'],
    com_position=props['com_position'],
    length=props['total_length']
)
javelin.position = [0, 1.8, 0]     # Release point
javelin.velocity = [28, 8, 0]      # 28 m/s at 16° release angle

# 3. Simulate 6-DOF flight
state_history = integrate_flight(javelin, t_span=(0, 10), dt=0.01)

# 4. Optimize release conditions
optimal = maximize_range(javelin, max_speed=30.0)
print(f"Optimal θ0: {optimal.theta0:.2f}°, Range: {optimal.range:.2f} m")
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
| I⊥ (transverse) | ~0.06–0.08 kg·m² | Hollow shell model (this work) |
| Reference area | 0.04725 m² | Estimated from max diameter |
| Air density (standard) | 1.18 kg/m³ | 25°C, sea level |

---

## Testing

The project uses `pytest` for automated testing:

```bash
source venv/bin/activate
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

