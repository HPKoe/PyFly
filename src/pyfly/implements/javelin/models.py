"""Aerodynamic models of the javelin.

``build_model(name, shell)`` returns an :class:`~pyfly.core.implement.AeroModel`
for one javelin; ``list_models()`` describes the available ones.  Coefficients,
reference area and reference length of a model belong together and must not be
mixed.
"""

from math import pi

from pyfly.core.implement import AeroModel, Table
from pyfly.implements.javelin import params
from pyfly.implements.tables import column, load

#: Standard model (owner's decision, 30 December 2026): wind-tunnel lift, drag
#: and moment of the Apollo Gold new-rules men's javelin, Best et al. (1995).
DEFAULT_MODEL = "best1995_a86"
#: Standard model of the women's javelin: the Apollo Gold new-rules women's
#: javelin of the same paper (measured on a women's javelin, not scaled).
DEFAULT_MODEL_WOMEN = "best1995_a91"
_MODELS = {}


def register_model(name, build, description):
    """Add a model.  ``build(shell) -> AeroModel``."""
    _MODELS[name] = (build, description)


def list_models():
    """Names and descriptions of all models."""
    return {name: description for name, (_, description) in _MODELS.items()}


def build_model(name, shell):
    """The aerodynamic model ``name`` for the javelin ``shell``."""
    try:
        build, _ = _MODELS[name]
    except KeyError:
        raise KeyError(f"unknown aerodynamic model {name!r}, "
                       f"available: {', '.join(_MODELS)}") from None
    return build(shell)


def _polynomial(name, drag, lift):
    def build(shell):
        # The reference area belongs to the men's javelin; another javelin
        # gets it in proportion to its planform area.
        area = params.REFERENCE_AREA * shell.planform_area / params.DEFAULT_SHELL.planform_area
        return AeroModel(
            name=name, area=area, length=shell.length,
            drag=drag, lift=lift,
            cp_offset=shell.com_from_tip - shell.length / 2.0,
            valid_deg=(params.ALPHA_VALIDITY_MIN, params.ALPHA_VALIDITY_MAX),
            source="cubic fits of the CFD coefficients of Gonzalez-Martinez "
                   "et al. (2019, eqs. 6-9); see the note below")
    return build


register_model(
    "gonzalez2019",
    _polynomial("gonzalez2019", params.drag_coefficient_men, params.lift_coefficient_men),
    "CFD polynomials for the men's javelin (Gonzalez-Martinez et al. 2019), "
    "fixed centre of pressure at half the length")

# Note on the polynomials.  They are the cubic fits of Gonzalez-Martinez et
# al. (2019, eqs. 6-9, "Ca" and "Cs", fitted to their own CFD results of
# Fig. 11, 0-75 deg), with one difference: the paper's drag constant is 0.077,
# here it is 0.0077.  The paper divides the forces by Ss cos(alpha) or
# Ss sin(alpha), with the planform area Ss, which it does not state.  The
# legacy code attributed them to Best et al. (1995); that paper gives other
# fits (quadratic K = F/V^2 per javelin, Table 2).  The pair with
# REFERENCE_AREA is kept unchanged until the drag constant is resolved.

# Dimensional data: forces [N] and moments [N m] measured at one speed are
# turned into coefficients with area 1 m² and length 1 m, so that
# F = C * 0.5 rho V² for any speed and density (reference javelin; other
# javelins see _scaled).
_HUBBARD_SPEED = 30.48      # [m/s] (100 ft/s), Hubbard & Rust (1984), Fig. 1
_HUBBARD_RHO = 1.2          # [kg/m³] assumed; the papers do not print it
_Q_HUBBARD = 0.5 * _HUBBARD_RHO * _HUBBARD_SPEED**2


def _new_rules_moment():
    """Estimated moment of the new-rules men's javelin (Terauds 1985), as
    shown by Hubbard & Alaways (1987, Fig. 2b); the authors call it probably
    within 30 %.  Not readable beyond 44.8 deg."""
    frame = load("javelin", "hubbard_terauds_pitching_moment_Nm")
    return column(frame, "M_NewRules_Terauds1985_Nm", 1.0 / _Q_HUBBARD)


def _scaled(shell):
    """Area, length and centre-of-pressure shift that carry measured forces
    and moments [N, N m] of the reference men's javelin to ``shell``.

    Assumption: the measured javelin is ``params.DEFAULT_SHELL``, and another
    javelin is geometrically similar.  Forces scale with the planform area,
    lever arms with the length.  A centre of mass that lies further back
    than in the scaled reference javelin by ``d`` adds the moment of the
    aerodynamic force about it (``cp_offset = d``, positive towards the tip).
    For the reference javelin itself: 1, 1, 0.
    """
    ref = params.DEFAULT_SHELL
    area = shell.planform_area / ref.planform_area
    length = shell.length / ref.length
    shift = shell.com_from_tip - length * ref.com_from_tip
    return area, length, shift


def _hubbard1987(shell):
    forces = load("javelin", "hubbard_terauds1972_lift_drag_N")
    area, length, shift = _scaled(shell)
    return AeroModel(
        name="hubbard1987", area=area, length=length, cp_offset=shift,
        drag=column(forces, "drag_lo_N", 1.0 / _Q_HUBBARD),
        lift=column(forces, "lift_lo_N", 1.0 / _Q_HUBBARD),
        moment=_new_rules_moment(), valid_deg=(0.0, 44.8),
        source="Hubbard & Alaways (1987), Fig. 2: lift and drag of old-rules "
               "javelins (Terauds 1972, lower envelope), moment estimate for "
               "the new-rules javelin (Terauds 1985)")


def _blocken2024(shell):
    areas = load("javelin", "blocken2024_CdA_ClA")
    area, length, shift = _scaled(shell)
    return AeroModel(
        name="blocken2024", area=area, length=length, cp_offset=shift,
        drag=column(areas, "CdA_pointed_WT"), lift=column(areas, "ClA_pointed_WT"),
        moment=_new_rules_moment(), valid_deg=(0.0, 30.0),
        source="Blocken et al. (2024), Fig. 1: wind tunnel, pointed nose; "
               "moment from Hubbard & Alaways (1987)")


#: Wind-tunnel data of Best & Bartlett as K = F / v² [N s²/m²]: with area and
#: length 1 the coefficient is C = 2 K / rho.  Density assumed as for Hubbard.
_BEST_BARTLETT_RHO = _HUBBARD_RHO
#: Drag at 30 deg, Best & Bartlett (1988a), shown in Bartlett & Best (1988), Fig. 9.
_BEST_BARTLETT_KD30 = 3.55e-3


def _from_zero(table):
    """The table with lift or moment 0 at 0 deg added (symmetric javelin)."""
    return Table([0.0, *table.alpha], [0.0, *table.values])


def _bestbartlett1988(shell):
    to_coeff = 2.0e-3 / _BEST_BARTLETT_RHO          # K x 1e-3 -> C (area, length 1)
    moment = load("javelin", "bestbartlett1988_moment_Km")
    lift = load("javelin", "bestbartlett1988_lift_KL")
    # Only K_D at 30 deg is printed.  Assumption: the drag has the shape of
    # the wind-tunnel drag of Blocken et al. (2024, pointed nose), scaled to it.
    areas = load("javelin", "blocken2024_CdA_ClA")
    cda_30 = float(areas.loc[areas["alpha_deg"] == 30, "CdA_pointed_WT"].iloc[0])
    drag_scale = 2.0 * _BEST_BARTLETT_KD30 / _BEST_BARTLETT_RHO / cda_30
    area, length, shift = _scaled(shell)
    return AeroModel(
        name="bestbartlett1988", area=area, length=length, cp_offset=shift,
        drag=column(areas, "CdA_pointed_WT", drag_scale),
        lift=_from_zero(column(lift, "KL_men_e3", to_coeff)),
        moment=_from_zero(column(moment, "Km_men_e3", -to_coeff)),
        valid_deg=(0.0, 30.0),
        source="Best & Bartlett (1988a) wind tunnel, Apollo new-rules men's "
               "javelin, as shown in Bartlett & Best (1988), Figs. 6, 8, 9: "
               "lift and moment measured; drag = K_D at 30 deg with the shape "
               "of Blocken et al. (2024)")


#: Best et al. (1995) reduced their data to standard conditions without printing
#: the density; assumed: standard sea-level air.
_BEST1995_RHO = 1.225
#: Angle step of the tables sampled from the polynomials [deg].
_BEST1995_STEP = 0.5


def _womens_reference_shell():
    from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
    from pyfly.implements.javelin.segments import womens_competition_javelin
    return JavelinHollowShell(womens_competition_javelin())


def _scaled_to(shell, ref):
    """As :func:`_scaled`, with the reference javelin ``ref``."""
    area = shell.planform_area / ref.planform_area
    length = shell.length / ref.length
    return area, length, shell.com_from_tip - length * ref.com_from_tip


def _best1995(javelin):
    """Wind-tunnel model of one javelin of Best, Bartlett & Sawyer (1995).

    The quadratic and cubic fits of Table 2 give K = F/V^2 and K_M = M/V^2;
    with area and length 1 the coefficients are C = 2 K / rho.  K_M > 0 turns
    the nose down.  The javelin's centre of mass is not printed: as for the
    other dimensional data, the measured javelin is taken to be the PyFly
    shell of its sex (men ``params.DEFAULT_SHELL``, women the women's shell).
    """
    def build(shell):
        frame = load("javelin", "best1995_K_polynomials").set_index("javelin")
        row = frame.loc[javelin]
        ref = params.DEFAULT_SHELL if row["sex"] == "men" else _womens_reference_shell()
        hi = float(row["alpha_max_deg"])
        a = [i * _BEST1995_STEP for i in range(int(round(hi / _BEST1995_STEP)) + 1)]
        k = 2.0 / _BEST1995_RHO
        lift = [k * (row["l3"] * x**3 + row["l2"] * x**2 + row["l1"] * x) for x in a]
        drag = [k * (row["d2"] * x**2 + row["d1"] * x + row["d0"]) for x in a]
        moment = [-k * (row["m2"] * x**2 + row["m1"] * x) for x in a]
        area, length, shift = _scaled_to(shell, ref)
        return AeroModel(
            name=f"best1995_{javelin.lower()}", area=area, length=length, cp_offset=shift,
            drag=Table(a, drag), lift=Table(a, lift), moment=Table(a, moment),
            valid_deg=(0.0, hi),
            source=f"Best, Bartlett & Sawyer (1995), Table 2, {javelin}: wind tunnel, "
                   "quadratic fits of lift, drag and moment about the centre of "
                   "mass; rho = 1.225 assumed")
    return build


#: Javelins of Best et al. (1995) available as models (A85, old rules, left out).
BEST1995_JAVELINS = {"a86": "Apollo Gold new-rules men's javelin",
                     "n86": "Nemeth new-rules men's javelin with surface roughness (illegal since 1991)",
                     "a91": "Apollo Gold new-rules women's javelin",
                     "a90": "Apollo Laser pre-1991 women's javelin"}


#: The three javelins of Chowdhury et al. (2013), Table 1: length and
#: centre of mass from the tip [m].
CHOWDHURY_JAVELINS = {"hart": (2.606, 1.053), "master": (2.602, 1.053),
                      "airglider": (2.607, 1.060)}
#: The forces are averages over 25-33 m/s; taken at the middle speed.
_CHOWDHURY_SPEED = 29.0
_Q_CHOWDHURY = 0.5 * _HUBBARD_RHO * _CHOWDHURY_SPEED**2


def _scaled_from(shell, ref_length, ref_com):
    """As :func:`_scaled`, for data measured on a javelin of known length and
    centre of mass (planform area assumed equal to the reference javelin)."""
    area = shell.planform_area / params.DEFAULT_SHELL.planform_area
    length = shell.length / ref_length
    return area, length, shell.com_from_tip - length * ref_com


def _zero_at_zero(table):
    """A symmetric javelin has no lift and no moment at 0 deg; the measured
    offset is dropped (with it the moment would change sign abruptly when
    the angle passes 0 and hold the javelin there).  A missing 0 deg point
    is added."""
    if table.alpha[0] > 0.0:
        return _from_zero(table)
    return Table(table.alpha, [0.0 if a == 0.0 else v
                               for a, v in zip(table.alpha, table.values)])


def _chowdhury2013(javelin):
    def build(shell):
        frame = load("javelin", "chowdhury2013_forces_moment")
        area, length, shift = _scaled_from(shell, *CHOWDHURY_JAVELINS[javelin])
        return AeroModel(
            name=f"chowdhury2013_{javelin}", area=area, length=length, cp_offset=shift,
            drag=column(frame, f"D_{javelin}_N", 1.0 / _Q_CHOWDHURY),
            lift=_zero_at_zero(column(frame, f"L_{javelin}_N", 1.0 / _Q_CHOWDHURY)),
            # Printed as a positive magnitude; taken as nose-down about the
            # centre of mass, as in every other source (reference point not stated).
            moment=_zero_at_zero(column(frame, f"PM_{javelin}_Nm", -1.0 / _Q_CHOWDHURY)),
            valid_deg=(0.0, 30.0),
            source=f"Chowdhury et al. (2013), Figs. 5 and 7, {javelin} javelin: "
                   "wind tunnel, forces averaged over 25-33 m/s (taken at 29 m/s), "
                   "moment taken as nose-down about the centre of mass")
    return build


def chowdhury_shell(javelin):
    """The men's shell with the centre of mass of a Chowdhury et al. (2013)
    javelin (length differences of at most 7 mm are ignored)."""
    from pyfly.implements.javelin.studies.property_sensitivity import build_variant_shell
    return build_variant_shell("com_shift", CHOWDHURY_JAVELINS[javelin][1])


def _seo2023_women(shell):
    frame = load("javelin", "seo2023_javelin_msbs")
    return AeroModel(
        name="seo2023_women", area=pi * 0.0247**2 / 4.0, length=2.21,
        drag=column(frame, "CD_static"), lift=column(frame, "CL_static"),
        moment=column(frame, "Cm_static"), valid_deg=(0.0, 18.0),
        source="Seo et al. (2023), Fig. 12: magnetic suspension, women's "
               "javelin, static")


register_model("hubbard1987", _hubbard1987,
               "forces of old-rules javelins with the estimated moment of the "
               "new-rules men's javelin, as used by Hubbard & Alaways (1987)")
register_model("blocken2024", _blocken2024,
               "measured forces up to 30 deg (Blocken et al. 2024) with the "
               "moment of hubbard1987")
register_model("bestbartlett1988", _bestbartlett1988,
               "wind-tunnel lift and moment of a new-rules men's javelin up to "
               "30 deg (Best & Bartlett 1988a); centre of pressure about 25 cm "
               "behind the centre of mass; drag shape assumed")
for _name, _label in (("hart", "Hart Sports"), ("master", "Nordic Master 60"),
                     ("airglider", "Nordic Airglider")):
    register_model(f"chowdhury2013_{_name}", _chowdhury2013(_name),
                   f"wind-tunnel forces and moment of the {_label} javelin up to "
                   f"30 deg (Chowdhury et al. 2013); scattered data, moment "
                   f"reference point not stated")
for _name, _label in BEST1995_JAVELINS.items():
    register_model(f"best1995_{_name}", _best1995(_name.upper()),
                   f"wind-tunnel lift, drag and moment of the {_label} "
                   f"(Best et al. 1995, Table 2)")
register_model("seo2023_women", _seo2023_women,
               "measured forces and moment of a women's javelin up to 18 deg; "
               "nose-up moment below about 12 deg")
register_model(
    "gonzalez2019_women",
    _polynomial("gonzalez2019_women", params.drag_coefficient_women,
                params.lift_coefficient_women),
    "CFD polynomials for the women's javelin (Gonzalez-Martinez et al. 2019), "
    "fixed centre of pressure at half the length")
