# ToDo1 — Project Structuring and Legacy Code Analysis

## General Objective
Structure the `JavelinDynamicsSuite` project, analyze existing code in `OldStructure/`, and prepare an orderly migration to the new architecture in `src/`. Additionally, create and maintain `Doc/ResearchMemory.md` as the living memory of the development process.

---

## Task 1: Create `Doc/ResearchMemory.md`

Create the file `Doc/ResearchMemory.md` with the following initial content and link it from `AGENTS.md`:

### Minimum initial structure for ResearchMemory.md:

```markdown
# Research Memory — Javelin Dynamics Suite

## Purpose
This document is the living memory of the project. It records design decisions, findings, corrections, and the current state of development. It must be updated at the end of every significant work session.

---

## Current Project Status
- **Phase:** Initial structuring and legacy code analysis.
- **Last updated:** [DATE]

---

## Legacy Code Findings (OldStructure/)

### 1. Transverse Moment of Inertia Inconsistency
- **File:** `OldStructure/ProcessCSV/processCVSJ.py`
- **Current value:** `I_perp = 0.428 kg·m²`
- **Issue:** Physically inconsistent for a regulation javelin (~0.8 kg, ~2.6 m). An expected value would fall in the range 0.06–0.08 kg·m².
- **Impact:** Affects all rotational dynamics calculations and flight model accuracy.
- **Planned solution:** The new hollow shell model (`src/javelin/geometry/hollow_shell.py`) will replace this hardcoded value with a computation based on geometry, densities, and thicknesses validated against World Athletics standards.

### 2. Y↔Z Coordinate Swap
- **File:** `OldStructure/ProcessCSV/processCVSJ.py` (comments: `Y <--> Z are exchanges`)
- **Issue:** `CG_JAVY` is mapped to the world Z axis, and `CG_JAVZ` is mapped to the world Y axis. This introduces confusion and potential errors in downstream transformations.
- **Impact:** Any code assuming consistency between reference frames will inherit this swap.
- **Planned solution:** In the new architecture (`src/javelin/physics/javelin_class.py`), explicitly define the canonical coordinate system and document it. During migration of `processCVSJ.py`, correct the mapping so that Y_sensor → Y_world and Z_sensor → Z_world. Data in `DataCSV/` must either be reprocessed or documented as retaining the swap for historical compatibility.

### 3. Non-Modularized Code
- **Files:** `OldStructure/FlyModels/javelineRigid.py`, `OldStructure/ProcessCSV/processCVSJ.py`
- **Issue:** Classes and functions exist as flat scripts, not as importable Python packages. There is no clear separation of concerns.
- **Impact:** Difficult maintenance, impossible to reuse from `src/` without refactoring.
- **Planned solution:** Migrate functionality to the package structure in `src/javelin/` according to the mapping defined in Task 3.

---

## Decision Log

| Date | Decision | Rationale |
|------|----------|-----------|
| [DATE] | Coordinate system: X=throw direction, Y=vertical up, Z=lateral right (right-hand rule) | Consistent with flight dynamics literature and avoids ambiguities from legacy code |
| [DATE] | Hollow shell model as first module to implement | Corrects the I_perp error and establishes a solid physical foundation for the entire model |

---

## Next Steps
- [ ] Complete analysis of `javelineRigid.py` (methods, dependencies, reusability)
- [ ] Complete analysis of `processCVSJ.py` (processing pipeline, constants, formulas)
- [ ] Map each legacy function/method to its location in the new structure
- [ ] Implement `HollowShellSegment` and `JavelinHollowShell` in `src/javelin/geometry/`
```

### Agent instructions:
- Create `Doc/ResearchMemory.md` with the base content above.
- Add the following line in a visible section of `AGENTS.md`: `Research memory: Doc/ResearchMemory.md`.
- The `[DATE]` placeholder must be replaced with the actual creation date.
- This document must be updated at the end of every significant task. The agent is responsible for maintaining it.

---

## Task 2: Analyze Legacy Code

Perform an exhaustive analysis of each file in `OldStructure/` and document findings in `ResearchMemory.md`.
Use de local virtual enviroment to the development `venv/` throw `source venv/bin/activate`.

### 2.1 Analyze `OldStructure/FlyModels/javelineRigid.py`
- Identify the `Javelin` class and all its methods.
- Document attributes, computed properties, and external dependencies.
- Assess which methods are directly reusable and which require refactoring.
- Identify hardcoded physical constants and compare them against expected values.
- Verify the implementation of body↔world coordinate transformations.
- **Record findings in ResearchMemory.md.**

### 2.2 Analyze `OldStructure/ProcessCSV/processCVSJ.py`
- Document the complete processing pipeline: input → computations → output.
- Identify all physical constants and acceleration model parameters.
- Locate and explicitly document the Y↔Z swap (which columns are assigned to which variables).
- Extract acceleration model formulas (shape functions, curve fitting).
- Assess library dependencies (pingouin, statsmodels, sklearn) and justify their necessity.
- **Record findings in ResearchMemory.md.**

### 2.3 Analyze `OldStructure/DsetToCSV/pyDsetToCSV.py`
- Document input format (IMU `.txt`) and output format (tab-separated `.csv`).
- Identify generated columns and their meaning.
- Assess whether modification is needed to fix the Y↔Z swap or whether it should be preserved for compatibility.
- **Record findings in ResearchMemory.md.**

---

## Task 3: Map Legacy Code → New Structure

Create a mapping table relating each legacy code component to its planned location in `src/javelin/`. This table must be included in `ResearchMemory.md`.

### Expected mapping (to be verified and completed by the agent):

| Legacy Component | Current Location | New Location | Status |
|------------------|------------------|--------------|--------|
| `Javelin` class (rigid shell, aerodynamics) | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/javelin_class.py` | To refactor |
| Hardcoded inertial properties | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/geometry/hollow_shell.py` | To replace with hollow shell model |
| Body↔world transformations | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/javelin_class.py` | To refactor |
| Aerodynamic force/moment calculations | `OldStructure/FlyModels/javelineRigid.py` | `src/javelin/physics/aerodynamics.py` | To extract |
| CSV processing to launch parameters | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/data/processor.py` | To refactor |
| TXT → CSV conversion | `OldStructure/DsetToCSV/pyDsetToCSV.py` | `scripts/pyDatasetToCSV.py` | Migrate with adjustments |
| Acceleration model | `OldStructure/ProcessCSV/processCVSJ.py` | `src/javelin/dynamics/acceleration.py` | To extract |
| 6-DOF equations of motion | Not yet implemented | `src/javelin/dynamics/equations_6dof.py` | New |
| ODE integrator | Not yet implemented | `src/javelin/dynamics/integrator.py` | New |
| Range optimization | Not yet implemented | `src/javelin/optimization/range_optimizer.py` | New |
| Flexibility corrections | Not yet implemented | `src/javelin/physics/flexibility.py` | New |
| Visualization | Not yet implemented | `src/javelin/visualization/` | New |

---

## Task 4: Create Package Structure in `src/`

Initialize `src/javelin/` as an importable Python package with the following minimal structure:

```
src/
└── javelin/
    ├── __init__.py
    ├── geometry/
    │   ├── __init__.py
    │   ├── hollow_shell.py
    │   └── segments.py
    ├── physics/
    │   ├── __init__.py
    │   ├── javelin_class.py
    │   ├── aerodynamics.py
    │   ├── forces_moments.py
    │   └── flexibility.py
    ├── dynamics/
    │   ├── __init__.py
    │   ├── equations_6dof.py
    │   ├── integrator.py
    │   └── acceleration.py
    ├── optimization/
    │   ├── __init__.py
    │   └── range_optimizer.py
    ├── visualization/
    │   ├── __init__.py
    │   ├── trajectory_plots.py
    │   └── range_maps.py
    └── data/
        ├── __init__.py
        └── processor.py
```

### Requirements:
- Each `__init__.py` must include a docstring describing the submodule's purpose.
- The main `javelin/__init__.py` must expose the package version (`__version__ = "0.1.0"`).
- The `.py` files (`hollow_shell.py`, `javelin_class.py`, etc.) should be created as empty stubs with only a module-level docstring stating their intended purpose. No implementation code yet.
- Verify that `src/` is in the `PYTHONPATH` or provide instructions for development mode installation (`pip install -e .`).

---

## Task 5: Update `AGENTS.md`

After completing the above tasks, update `AGENTS.md` to reflect:

1. Link to `Doc/ResearchMemory.md` in a visible section.
2. New directory structure including `src/javelin/`.
3. Updated commands for running modules from the new location.
4. Any new gotchas identified during analysis.
5. Instructions for installing the package in development mode.

---

## Precautions and Guidelines

### What NOT to do:
- **Do not modify any file inside `OldStructure/`.** It is reference code that must be preserved intact.
- **Do not modify, move, or reprocess files in `DataCSV/`.**
- **Do not generate code implementations yet.** This task is solely about analysis, documentation, structuring, and mapping. Concrete implementations (such as `hollow_shell.py`) will be addressed in subsequent tasks.
- **Do not install new dependencies** without prior discussion.

### What MUST be done:
- Create `Doc/ResearchMemory.md` with the base content and analysis findings.
- Create the directory structure and `__init__.py` files in `src/javelin/`.
- Update `AGENTS.md` with the relevant changes.
- Document all findings, decisions, and the mapping table in `ResearchMemory.md`.

### Acceptance Criteria:
- [ ] `Doc/ResearchMemory.md` exists and contains: purpose, current status, legacy code findings (with the 3 identified issues), decision log, and mapping table.
- [ ] `AGENTS.md` links to `ResearchMemory.md` and reflects the new structure.
- [ ] `src/javelin/` contains all `__init__.py` files with appropriate docstrings.
- [ ] The analysis of the 3 legacy files is complete and documented.
- [ ] The mapping table covers all identified components.
- [ ] `OldStructure/` and `DataCSV/` remain unmodified.
