# Next Paper Notes: Simulating Different Javelin Types

## 1. Data Requirements per Javelin Model

### Regulatory Parameters (World Athletics)
These are publicly available for all competition javelins:

| Parameter | Men's | Women's | Source |
|-----------|-------|---------|--------|
| Mass | 0.800 ± 0.005 kg | 0.600 ± 0.005 kg | WA Rule C3.1 |
| Length | 2.60–2.70 m | 2.20–2.30 m | WA Rule C3.1 |
| COM from tip | 0.90–1.06 m | 0.80–0.92 m | WA Rule C3.2 |
| Max diameter | 25–30 mm at grip | 20–25 mm at grip | WA Rule C3.3 |
| Min diameter at grip | ≤ grip+8 mm | — | WA Rule C3.3 |

### Inertial Parameters (Need Measurement)
- **Radius profile R(x):** Required for hollow-shell model. For a men's
  javelin we used a 5-segment approximation based on published profiles.
  For other models, CT scans or manufacturer drawings would be needed.
- **Wall thickness:** Assumed 2.0 mm carbon fibre (men's). Not publicly
  available for other models.
- **Material densities:** Steel tip (7850 kg/m³), carbon fibre (1550 kg/m³),
  rubber grip (700 kg/m³). Reasonably consistent across manufacturers.
- **I∥, I⊥ measured:** Torsion pendulum (I∥) and bifilar suspension (I⊥)
  as described in Manuscript §4.8. These are the gold standard but require
  physical access to the implements.

### Aerodynamic Parameters (Need Wind Tunnel or CFD)
- CL(α), CD(α), CM(α) **or** COP(α) per model
- Reynolds number range: ~1.5–2.5×10⁵ (based on V0 and diameter)
- Reference area convention: must match the coefficient source

Without model-specific aerodynamics, the current polynomial fits from
Best et al. (1995) would be applied as a first approximation — but these
are specific to the 1986-regulation men's javelin tested in that study.

---

## 2. Women's Javelin

### Existing Data
The source `bestLadiesJavelinAerodynamics1987` (Best & Bartlett, 1987,
*The aerodynamics of the new ladies javelin*) provides:
- Wind tunnel measurements on a full-size women's javelin
- CD(α) and CL(α) curves (polynomial fits, similar form to men's)
- Pitching moment data showing CP movement with α

### Gaps
- The polynomials in the current code (`aerodynamics.py` women's functions)
  are not sourced from this paper — they were added as placeholders and
  carry `TODO(verify)` tags.
- No published COP(α) curve for the women's javelin.
- The I∥ value for women's javelins is not standardised; the hollow-shell
  model would need a specific segment configuration.

### Current Code Status
The women's coefficient functions exist but:
- `moment_coefficient_women()` raises `NotImplementedError`
- The `aerodynamic_forces_and_moments()` function does support `use_men_coefficients=False`
- No women's hollow-shell segment configuration exists in `segments.py`

---

## 3. Other Implement Types

### Pre-1986 Rule Javelins
- COM was further back (as low as 0.60 m from tip for some)
- This produced more nose-down pitching moment, making the javelin "stick"
  into the ground at a steeper angle, reducing range
- The rule change in 1986 moved COM forward to prevent this
- Data: Some wind tunnel results exist from Hubbard (1984) and Best (1995)

### Junior Javelins
- Reduced mass (0.600 kg for U18 men, 0.500 kg for U18 women)
- Similar length but thicker shafts
- Very little published aerodynamic data
- Could be approximated by scaling the men's coefficients

### Training Javelins
- Often have thicker shafts, different tail designs
- Some have weighted tips for strength training
- Almost no public aerodynamic data

### Different Manufacturers (Nemeth, Sandvik, Nordic, Held)
- Minor variations in radius profile, grip position, taper shape
- These affect the CP position and thus the pitching moment
- Blocken et al. (2024) showed that point geometry alone can alter CD by
  up to 8% in the 20–40° α range

---

## 4. Minimum Plan

### Phase 1: Regulation-Only (No New Measurements)
**What can be done:** Simulate women's javelin using:
- WA regulation parameters for mass, length, COM range
- Two- or three-segment approximation for inertia (uniform rod + tip)
- Men's aerodynamic coefficients as a first approximation
- Sensitivity analysis on COM position within the allowed range

**Limitations:** Unvalidated — no experimental data to compare against.

### Phase 2: Existing Literature Data
**What can be done:** Implement the actual women's coefficients from
`bestLadiesJavelinAerodynamics1987` (requires digitising the published
graphs or using the polynomial fits if provided in the paper).

### Phase 3: New Measurements Required
**For:** Junior javelins, training javelins, manufacturer comparisons,
and any model-specific predictions.
**Needed:**
- Radius profile measurement (calliper or CT)
- Inertia measurement (pendulum/bifilar)
- Wind tunnel or CFD for aerodynamics
