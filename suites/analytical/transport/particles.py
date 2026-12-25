#!/usr/bin/env python3
"""Reference statistics for Lagrangian (particle) transport (no engine).

A particle model's output is a random sample, so each reference here is an
expected value together with the sampling tolerance for N particles:

    moments of a particle cloud released at a point in uniform flow
    the well-mixed condition under spatially varying diffusivity
    the 1 / sqrt(N) sampling error of a concentration estimate
    exact paths in solid-body rotation, and what Euler and Runge-Kutta
    steps do to the radius

Standard library only. "Derived here" in a docstring means the statement was
obtained in this repository; ``tests/test_ref_particles.py`` checks each one
by simulation with a seeded generator.
"""
from __future__ import annotations

import math

from .references import rotated_point  # noqa: F401  (exact path, re-exported)


# ── normal and chi-square quantiles ─────────────────────────────────────────
def normal_cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def normal_quantile(p: float) -> float:
    """Inverse of :func:`normal_cdf` by bisection (exact to rounding)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must lie strictly between 0 and 1")
    lo, hi = -40.0, 40.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if normal_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def chi_square_quantile(p: float, dof: int) -> float:
    """Wilson-Hilferty approximation to the chi-square quantile.

    q = dof (1 - 2 / (9 dof) + z sqrt(2 / (9 dof)))^3 with z the normal
    quantile. An approximation, good to a fraction of a percent for dof >= 10;
    the tests check the false-rejection rate it gives by simulation.
    """
    z = normal_quantile(p)
    a = 2.0 / (9.0 * dof)
    return dof * (1.0 - a + z * math.sqrt(a)) ** 3


# ── particle cloud from a point release ─────────────────────────────────────
def cloud_moments(t: float, u: float, v: float, d_l: float, d_t: float,
                  x0: float = 0.0, y0: float = 0.0) -> dict:
    """Mean position and variances of a cloud released at (x0, y0) at t = 0.

    Each particle's displacement is the sum of the mean motion and a Wiener
    process with variance 2 D t per direction, so the cloud is Gaussian with
    mean (x0 + u t, y0 + v t), variances 2 D_L t and 2 D_T t and zero
    covariance (principal axes along the flow). This is the particle form of
    :func:`references.point_source_2d`.
    """
    return {"mean_x": x0 + u * t, "mean_y": y0 + v * t,
            "var_x": 2.0 * d_l * t, "var_y": 2.0 * d_t * t, "cov_xy": 0.0}


def cloud_tolerances(n: int, t: float, d_l: float, d_t: float, z: float = 3.0) -> dict:
    """Sampling limits on the moments estimated from n independent particles.

    Derived here from the sampling distributions for a Gaussian population:
    the sample mean has standard deviation sigma / sqrt(n); the unbiased
    sample variance has standard deviation sigma^2 sqrt(2 / (n - 1)); the
    sample covariance of two independent components has standard deviation
    sigma_x sigma_y / sqrt(n - 1). Each limit is z of those standard
    deviations; z = 3 passes a correct model 99.7 % of the time per moment.
    """
    sx, sy = math.sqrt(2.0 * d_l * t), math.sqrt(2.0 * d_t * t)
    return {"mean_x": z * sx / math.sqrt(n), "mean_y": z * sy / math.sqrt(n),
            "var_x": z * sx * sx * math.sqrt(2.0 / (n - 1)),
            "var_y": z * sy * sy * math.sqrt(2.0 / (n - 1)),
            "cov_xy": z * sx * sy / math.sqrt(n - 1)}


# ── well-mixed condition ────────────────────────────────────────────────────
def diffusivity(x: float, k0: float, a: float, length: float) -> float:
    """K(x) = K0 (1 + a cos(2 pi x / L)), 0 <= a < 1; zero gradient at both walls."""
    return k0 * (1.0 + a * math.cos(2.0 * math.pi * x / length))


def diffusivity_gradient(x: float, k0: float, a: float, length: float) -> float:
    w = 2.0 * math.pi / length
    return -k0 * a * w * math.sin(w * x)


def _inverse_k_integral(x: float, a: float, length: float) -> float:
    """Integral from 0 to x of dx' / (1 + a cos(2 pi x' / L)), 0 <= x <= L."""
    s = math.sqrt(1.0 - a * a)
    theta = 2.0 * math.pi * x / length
    turns = math.floor((theta + math.pi) / (2.0 * math.pi))
    half = 0.5 * (theta - 2.0 * math.pi * turns)
    angle = math.atan(math.sqrt((1.0 - a) / (1.0 + a)) * math.tan(half)) + math.pi * turns
    return length / (2.0 * math.pi) * 2.0 / s * angle


def uniform_fraction(x_a: float, x_b: float, length: float) -> float:
    """Expected share of particles in [x_a, x_b] when the field is well mixed."""
    return (x_b - x_a) / length


def naive_walk_fraction(x_a: float, x_b: float, a: float, length: float) -> float:
    """Share of particles in [x_a, x_b] at the steady state of a naive walk.

    Derived here. A walk with step sqrt(2 K(x) dt) and no drift correction
    obeys dp/dt = d2(K p)/dx2, whose steady state between reflecting walls is
    p proportional to 1 / K: particles collect where mixing is weak. With the
    correction (drift dK/dx) the equation is dp/dt = d/dx (K dp/dx) and the
    steady state is uniform, which is the well-mixed condition of Thomson
    (1987). The integral of 1 / K over the domain is L / (K0 sqrt(1 - a^2)).
    """
    total = _inverse_k_integral(length, a, length)
    return (_inverse_k_integral(x_b, a, length) - _inverse_k_integral(x_a, a, length)) / total


def chi_square_statistic(counts, expected_fractions) -> float:
    """Pearson statistic sum (n_i - N f_i)^2 / (N f_i) of binned particle counts."""
    n = float(sum(counts))
    return sum((c - n * f) ** 2 / (n * f) for c, f in zip(counts, expected_fractions))


def well_mixed_limit(bins: int, p: float = 0.999) -> float:
    """Largest chi-square statistic a well-mixed field should give.

    With independent particles the bin counts are multinomial and the Pearson
    statistic is chi-square with bins - 1 degrees of freedom (for expected
    counts of five or more). A correct scheme exceeds this limit with
    probability 1 - p.
    """
    return chi_square_quantile(p, bins - 1)


def visser_time_step(k0: float, a: float, length: float) -> float:
    """Upper scale for the time step: min of 1 / |K''| over the domain.

    Visser (1997) is cited for the requirement that the step be small against
    the scale on which the diffusivity gradient changes; the form used here,
    dt << 1 / max |d2K/dx2| = (L / (2 pi))^2 / (K0 a), is derived for this
    profile and is a scale, not a sharp bound.
    """
    return (length / (2.0 * math.pi)) ** 2 / (k0 * a)


# ── sampling error ──────────────────────────────────────────────────────────
def count_relative_error(n: int, p: float) -> float:
    """Relative standard error of a concentration estimated by counting.

    The number of n independent particles that fall in a region holding a
    share p of the mass is binomial, so the count has mean n p and standard
    deviation sqrt(n p (1 - p)); the relative error is sqrt((1 - p) / (n p)).
    Derived here. It falls as 1 / sqrt(n).
    """
    return math.sqrt((1.0 - p) / (n * p))


def particles_for_error(p: float, rel_error: float) -> int:
    """Smallest n that gives the stated relative standard error in a cell."""
    return math.ceil((1.0 - p) / (p * rel_error * rel_error))


# ── integration error in solid-body rotation ────────────────────────────────
def radius_growth_per_step(scheme: str, omega_dt: float) -> float:
    """Factor by which one time step changes the radius of the path.

    In complex form the rotation is dz/dt = i omega z and one step multiplies
    z by a polynomial in h = omega dt. Derived here:

        euler     |1 + i h|                         = sqrt(1 + h^2)
        midpoint  |1 + i h - h^2/2|                 = sqrt(1 + h^4/4)
        rk4       |1 + i h - h^2/2 - i h^3/6 + h^4/24|
                                                    = sqrt(1 - h^6/72 + h^8/576)

    Euler spirals outward, classical Runge-Kutta slowly inward.
    """
    h = omega_dt
    if scheme == "euler":
        return math.sqrt(1.0 + h * h)
    if scheme == "midpoint":
        return math.sqrt(1.0 + h ** 4 / 4.0)
    if scheme == "rk4":
        return math.sqrt(1.0 - h ** 6 / 72.0 + h ** 8 / 576.0)
    raise ValueError(scheme)


def radius_after_revolution(scheme: str, steps_per_revolution: int) -> float:
    """Radius after one revolution relative to the start, for equal steps."""
    h = 2.0 * math.pi / steps_per_revolution
    return radius_growth_per_step(scheme, h) ** steps_per_revolution


_ORDER = {"euler": 1, "midpoint": 2, "rk4": 4}


def phase_error_per_step(scheme: str, omega_dt: float) -> float:
    """Angle turned in one step minus the exact angle omega dt.

    The step multiplies z by G = exp(i h) - R, where R is the tail of the
    exponential series beyond the scheme's order, so the error is the argument
    of 1 - R exp(-i h). Summing the tail directly avoids subtracting two
    nearly equal angles. Leading terms: Euler -h^3/3, midpoint +h^3/6,
    RK4 -h^5/120.
    """
    h = omega_dt
    tail, term = 0j, 1 + 0j
    for k in range(1, 60):
        term *= 1j * h / k
        if k > _ORDER[scheme]:
            tail += term
    w = 1.0 - tail * complex(math.cos(h), -math.sin(h))
    return math.atan2(w.imag, w.real)


def phase_error_after_revolution(scheme: str, steps_per_revolution: int) -> float:
    h = 2.0 * math.pi / steps_per_revolution
    return steps_per_revolution * phase_error_per_step(scheme, h)
