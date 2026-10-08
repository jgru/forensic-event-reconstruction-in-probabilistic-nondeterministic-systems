"""
Likelihood-ratio interval (Section 5 of the paper). Turns the four
scheduler-extremal probabilities of Eqs. (2) and (3) into the interval of
Definitions 9 and 10, a boundary-case tag, the boolean-SE tag of
Propositions 1 and 2, and an ENFSI verbal band per finite endpoint.
"""
from collections import namedtuple
from fractions import Fraction


class _Infinity:
    """+infinity marker for a refuted denominator (Definition 9)."""

    def __repr__(self):
        return "+inf"

    __str__ = __repr__

    def __eq__(self, other):
        return other is self

    def __hash__(self):
        return id(self)


INF = _Infinity()

# Boundary cases of Definitions 8-10, in dispatch order
CASES = (
    "model_flawed",
    "sigma2_refuted_inf",
    "sigma1_refuted_zero",
    "uninformative",
    "half_open_ceiling_inf",
    "half_open_floor_zero",
    "finite_interval",
    "point_value",
)

LRResult = namedtuple(
    "LRResult",
    "case floor ceiling point band_floor band_ceiling boolean_se_for",
)


def _validate_bound(value, name):
    if not isinstance(value, Fraction):
        raise ValueError(f"{name} must be a Fraction, got {type(value).__name__}: {value!r}")
    if value < 0 or value > 1:
        raise ValueError(f"{name} must lie in the closed unit interval [0, 1], got {value}")


# Verbal scale of the ENFSI Guideline for Evaluative Reporting (2015), p. 17,
# enfsi.eu/wp-content/uploads/2016/09/m1_guideline.pdf. Lower bounds per band.
ENFSI_BANDS = (
    (1, "no support"),
    (2, "weak support"),
    (10, "moderate support"),
    (100, "moderately strong support"),
    (1000, "strong support"),
    (10000, "very strong support"),
    (1000000, "extremely strong support"),
)


def enfsi_band(value):
    """Returns the ENFSI verbal band for a finite LR endpoint, or None for
    INF and 0.

    A value on a threshold gets the higher band (1000 is "strong support"),
    and values between 1 and 2 are "no support". Values below 1 are banded
    by their reciprocal and marked as supporting the competing proposition.
    """
    if value is INF or value == 0:
        return None
    if value < 1:
        return f"{enfsi_band(1 / value)} (for the competing proposition)"
    label = None
    for lower_bound, name in ENFSI_BANDS:
        if value >= lower_bound:
            label = name
    return label


def _bands(floor, ceiling):
    """Bands floor and ceiling separately."""
    band_floor = enfsi_band(floor) if floor is not None else None
    band_ceiling = enfsi_band(ceiling) if ceiling is not None else None
    return band_floor, band_ceiling


def assemble_lr(n_min, n_max, d_min, d_max):
    """Computes the LR interval from the four extremal probabilities.

    All inputs must be Fractions in [0, 1] with min <= max, otherwise a
    ValueError is raised. Returns an LRResult.
    """
    _validate_bound(n_min, "n_min")
    _validate_bound(n_max, "n_max")
    _validate_bound(d_min, "d_min")
    _validate_bound(d_max, "d_max")
    if n_min > n_max:
        raise ValueError(f"n_min ({n_min}) must not exceed n_max ({n_max})")
    if d_min > d_max:
        raise ValueError(f"d_min ({d_min}) must not exceed d_max ({d_max})")

    # Observation impossible in both worlds (not E-relevant). Must come
    # before the d_max == 0 case.
    if n_max == 0 and d_max == 0:
        band_floor, band_ceiling = _bands(None, None)
        return LRResult("model_flawed", None, None, None, band_floor, band_ceiling, None)

    # Competitor refuted, LR = +inf; boolean SE for sigma1 (Props. 1, 2)
    if d_max == 0:
        band_floor, band_ceiling = _bands(INF, INF)
        return LRResult("sigma2_refuted_inf", INF, INF, INF, band_floor, band_ceiling, "sigma1")

    # Target refuted, LR = 0; boolean SE for sigma2
    if n_max == 0:
        band_floor, band_ceiling = _bands(Fraction(0), Fraction(0))
        return LRResult(
            "sigma1_refuted_zero", Fraction(0), Fraction(0), Fraction(0), band_floor, band_ceiling, "sigma2"
        )

    # Both minima zero gives [0, +inf]. Must come before the half-open cases.
    if n_min == 0 and d_min == 0:
        band_floor, band_ceiling = _bands(Fraction(0), INF)
        return LRResult("uninformative", Fraction(0), INF, None, band_floor, band_ceiling, None)

    # D_min = 0 < D_max: ceiling is +inf
    if d_min == 0:
        floor = n_min / d_max
        band_floor, band_ceiling = _bands(floor, INF)
        return LRResult("half_open_ceiling_inf", floor, INF, None, band_floor, band_ceiling, None)

    # N_min = 0 < N_max: floor is 0
    if n_min == 0:
        ceiling = n_max / d_min
        band_floor, band_ceiling = _bands(Fraction(0), ceiling)
        return LRResult("half_open_floor_zero", Fraction(0), ceiling, None, band_floor, band_ceiling, None)

    # Both minima positive. The interval is a point if floor == ceiling.
    floor = n_min / d_max
    ceiling = n_max / d_min
    band_floor, band_ceiling = _bands(floor, ceiling)
    if floor == ceiling:
        return LRResult("point_value", floor, ceiling, floor, band_floor, band_ceiling, None)
    return LRResult("finite_interval", floor, ceiling, None, band_floor, band_ceiling, None)
