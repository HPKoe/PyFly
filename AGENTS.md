# AGENTS.md — Javelin Simulation

## Project
Javelin Dynamics Suite: 6-DOF flight simulation + biomechanical modeling of javelin throws. Python-only.

## Research Memory
All design decisions, legacy findings, and detailed analysis are recorded in **`Doc/ResearchMemory.md`**. Always consult it before starting work.

## Setup
- Activate `venv/` before running Python: `source venv/bin/activate`
- Dependencies: `requeriments.txt` (pip freeze — numpy, scipy, pandas, matplotlib, pingouin, statsmodels, scikit-learn, seaborn, plotly, jupyter)
- Development install: `pip install -e .` (once `pyproject.toml` or `setup.py` is created)

## Directory Layout
- `src/` — refactored package code
  - `javelin/` — main package
    - `geometry/` — `hollow_shell.py`, `segments.py` (mass distribution, inertia)
    - `physics/` — `javelin_class.py`, `aerodynamics.py`, `forces_moments.py`, `flexibility.py`
    - `dynamics/` — `equations_6dof.py`, `integrator.py`, `acceleration.py`
    - `optimization/` — `range_optimizer.py`
    - `visualization/` — `trajectory_plots.py`, `range_maps.py`
    - `data/` — `processor.py`
- `OldStructure/` — all original legacy code (DO NOT MODIFY)
  - `FlyModels/javelineRigid.py` — `Javelin` class (reference only)
  - `DsetToCSV/pyDsetToCSV.py` — raw IMU `.txt` → tab-separated `.csv`
  - `ProcessCSV/processCVSJ.py` — processes CSV sensor data into launch parameters
  - `Analitic1.ipynb` — analysis notebook
- `DataCSV/` — 28 pre-processed athlete CSV files (300 Hz, already in CSV format)
- `Doc/` — `ResearchMemory.md` (living memory), `Paper1/` (LaTeX paper source)
- `ProjectDefinition_en.md` / `ProjectDefinition_es.md` — project specs (EN/ES)

## Key Gotchas
- **Coordinate system**: X = horizontal (throw direction), Y = vertical (up), Z = lateral. Old CSV code has `Y <--> Z are exchanges` — `CG_JAVY` maps to Z, `CG_JAVZ` maps to Y. The new `src/javelin/data/processor.py` applies this correction transparently.
- **Sampling**: `dt = 1/300.0` (300 Hz capture)
- **Javelin physical constants** (legacy `processCVSJ.py`): mass = 0.814 kg, g = 9.81267 m/s², I_perp = 0.428 kg·m² (physically inconsistent — see ResearchMemory.md), area = 0.04725 m², rho = 1.18 kg/m³
- **`OldStructure/` and `DataCSV/` are reference-only — never modify.** All refactoring happens in `src/javelin/`.
- **`src/` is not on PYTHONPATH by default.** Either use `pip install -e .` or run scripts from the repo root with `PYTHONPATH=src`.

## Tests
None. No test framework, no CI.

## Commands
```bash
# Activate environment
source venv/bin/activate

# Install package in development mode (after setup.py/pyproject.toml is created)
pip install -e .

# Data conversion (TXT → CSV) — legacy
python OldStructure/DsetToCSV/pyDsetToCSV.py input.txt output.csv

# Process athlete CSV → launch metrics — legacy
python OldStructure/ProcessCSV/processCVSJ.py input.csv output_metrics.csv

# Javelin class standalone demo — legacy
python OldStructure/FlyModels/javelineRigid.py

# Run new package code (with PYTHONPATH)
PYTHONPATH=src python -c "import javelin; print(javelin.__version__)"
```

## Workflow
1. Convert raw IMU `.txt` → `.csv` (`pyDsetToCSV.py` or new `scripts/pyDatasetToCSV.py`)
2. Process `.csv` → launch parameters (`src/javelin/data/processor.py`)
3. Use `Javelin` class for flight simulation / optimization (`src/javelin/physics/javelin_class.py`)
4. Visualize with `src/javelin/visualization/`
