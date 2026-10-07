"""
The likelihood-ratio assembly ("Forensic Event Reconstruction in
Probabilistic-Nondeterministic Systems", Section 5): one
total function that turns the four scheduler-extremal probabilities of Def. 1
into the evidential likelihood-ratio interval, its Section 5.4 boundary-case
tag, the Proposition 1 boolean-SE tag, and an ENFSI verbal band for each
finite endpoint.

The cross-world pairing rule is the one place this project is easy to get
wrong:

    floor   = N_min / D_max   (most sceptical reading: worst case for the
                                target hypothesis, best case for the
                                competitor)
    ceiling = N_max / D_min   (most favourable reading)

In the paper's notation, N_min/N_max are p^min_{AI,E}/p^max_{AI,E} and
D_min/D_max are p^min_{AJ,E}/p^max_{AJ,E}; the floor is LR^min and the ceiling
is LR^max. This module's dispatch is extensionally identical to the paper's
case distinctions on E-relevant inputs, checked case by case: the refutation,
half-open, uninformative, finite, and point cases all agree, and the
model_flawed case below is exactly the "not E-relevant" precondition. The
paper states it as a precondition on models; this module makes it the first,
highest-priority dispatch case. Same inputs rejected, same verdicts
everywhere else. The internal identifiers keep their historical names; only
the display surfaces use the paper's spelling.

N_min/N_max are the infimum and supremum of Pr(e) over schedulers in the world
restricted to the target candidate; D_min/D_max are the same over the world
restricted to the competing candidate. Each is a separate extremal query.
Never divide two bounds drawn from the same world (say N_min/N_max, or
N_min/D_min): that gives a number that looks publishable and is wrong. The
only two divisions anywhere in this module's dispatch chain are the two named
above.

This module imports only `fractions` and `collections` from the standard
library, nothing from Storm. It is the pure-logic tier and stays importable
without the project virtualenv.
"""
from collections import namedtuple
from fractions import Fraction


class _Infinity:
    """
    Singleton +infinity marker for a refuted denominator (a Def. 1 boundary
    case), never a floating-point value: this module's contract is exactness,
    and a float infinity would silently break it by contaminating later
    arithmetic with rounding. Compares equal only to itself.
    """

    def __repr__(self):
        return "+inf"

    __str__ = __repr__

    def __eq__(self, other):
        return other is self

    def __hash__(self):
        return id(self)


INF = _Infinity()

# One case tag per row of the Section 5.4 boundary-case table, in dispatch
# order, so callers can assert against a name (lr_interval.CASES[i]) rather
# than typing the string literal twice.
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


# ENFSI Guideline for Evaluative Reporting (STEOFRAE, approved v3.0, Sheila
# Willis, 2015), retrieved from
# enfsi.eu/wp-content/uploads/2016/09/m1_guideline.pdf, page 17 (the table
# before the "5.0 Glossary" section). Seven rows, with exact integer lower
# bounds; this is the verbal band a reported ratio carries.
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
    """
    ENFSI verbal band for one finite LR endpoint. Returns None for a
    refutation (`INF` or `Fraction(0)`), which sits outside the seven-row
    verbal scale. Two conventions pin down the published table's shared
    endpoints, both fixed by exact `Fraction` comparison (no rounding, no
    tie-breaking):

    - a value exactly on a threshold takes the higher band. 1000 reads as
      "strong support", which is why the guideline's own text contrasts 999
      ("moderately strong support") with 1001 ("only trivially different");
    - a value strictly between 1 and 2 reads as "no support".

    For 0 < value < 1, bands the reciprocal and appends a suffix, because
    the scale is symmetric around 1 and a ratio below one supports the
    competing proposition.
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
    """Bands each endpoint independently, so an interval carries a band per
    side rather than one band for the whole interval."""
    band_floor = enfsi_band(floor) if floor is not None else None
    band_ceiling = enfsi_band(ceiling) if ceiling is not None else None
    return band_floor, band_ceiling


def assemble_lr(n_min, n_max, d_min, d_max):
    """
    The full boundary-case dispatch: four scheduler-extremal `Fraction`
    probabilities in, an `LRResult` out. It validates the input, then
    dispatches through the boundary-convention table in the priority order
    documented inline, each branch noting the Section 5.4 clause it realizes.

    Raises `ValueError` naming the offending bound if any input is not a
    `Fraction` in [0, 1], or if a minimum exceeds its maximum.
    """
    _validate_bound(n_min, "n_min")
    _validate_bound(n_max, "n_max")
    _validate_bound(d_min, "d_min")
    _validate_bound(d_max, "d_max")
    if n_min > n_max:
        raise ValueError(f"n_min ({n_min}) must not exceed n_max ({n_max})")
    if d_min > d_max:
        raise ValueError(f"d_min ({d_min}) must not exceed d_max ({d_max})")

    # 1. "N_max = D_max = 0": the model cannot produce the observation under
    #    either candidate at all, a diagnostic rather than a ratio. Checked
    #    first, because this input also satisfies case 2's guard (D_max == 0),
    #    and the priority matters: a model that cannot produce the observation
    #    under either candidate must never be misread as refuting only the
    #    competitor.
    if n_max == 0 and d_max == 0:
        band_floor, band_ceiling = _bands(None, None)
        return LRResult("model_flawed", None, None, None, band_floor, band_ceiling, None)

    # 2. "D_max = 0, N_max > 0": the observation is impossible under every
    #    scheduler of the competing candidate but possible under the target,
    #    so LR = +inf and the competitor is refuted. Prop. 1 makes this
    #    exactly the boolean-SE class for the target candidate (sigma1).
    if d_max == 0:
        band_floor, band_ceiling = _bands(INF, INF)
        return LRResult("sigma2_refuted_inf", INF, INF, INF, band_floor, band_ceiling, "sigma1")

    # 3. "N_max = 0, D_max > 0" (symmetric to case 2): the target candidate is
    #    refuted, and boolean SE for the competitor (sigma2) holds under the
    #    same provisos.
    if n_max == 0:
        band_floor, band_ceiling = _bands(Fraction(0), Fraction(0))
        return LRResult(
            "sigma1_refuted_zero", Fraction(0), Fraction(0), Fraction(0), band_floor, band_ceiling, "sigma2"
        )

    # 4. "if both minima vanish, the interval is [0, infty] and reported as
    #    uninformative". Checked before the two half-open branches below,
    #    since an input with both minima zero would otherwise satisfy either
    #    of them individually.
    if n_min == 0 and d_min == 0:
        band_floor, band_ceiling = _bands(Fraction(0), INF)
        return LRResult("uninformative", Fraction(0), INF, None, band_floor, band_ceiling, None)

    # 5. "D_min = 0 < D_max, N_max > 0": the ceiling is +infty while the floor
    #    stays finite.
    if d_min == 0:
        floor = n_min / d_max
        band_floor, band_ceiling = _bands(floor, INF)
        return LRResult("half_open_ceiling_inf", floor, INF, None, band_floor, band_ceiling, None)

    # 6. Symmetric case: "N_min = 0 < N_max with D_max > 0 pins the floor to
    #    0" while the ceiling stays finite.
    if n_min == 0:
        ceiling = n_max / d_min
        band_floor, band_ceiling = _bands(Fraction(0), ceiling)
        return LRResult("half_open_floor_zero", Fraction(0), ceiling, None, band_floor, band_ceiling, None)

    # 7. Otherwise both minima are strictly positive, so the full Def. 1
    #    cross-world pairing applies. The interval contracts to a point (the
    #    "Point Values as the Special Case") exactly when floor and ceiling
    #    coincide.
    floor = n_min / d_max
    ceiling = n_max / d_min
    band_floor, band_ceiling = _bands(floor, ceiling)
    if floor == ceiling:
        return LRResult("point_value", floor, ceiling, floor, band_floor, band_ceiling, None)
    return LRResult("finite_interval", floor, ceiling, None, band_floor, band_ceiling, None)
