# sampson-canal-2d — Sampson–Easton–Singh parabolic canal (frictionless limit scored)

Source: J. Sampson, A. Easton, M. Singh (2006), *Moving boundary shallow water flow above
parabolic bottom topography*, ANZIAM J. 47 (EMAC2005) C373–C387, §4.1 (flow for τ < p),
eqs (43)–(50). The solution is also documented as SWASHES §4.2.3 "Planar surface in a parabola with friction" (Delestre et al. 2013, arXiv:1110.0288): same a, h0, τ, B; SWASHES uses L = 10 000 m, here 9 000 m. Implemented independently from the paper and cross-checked against the SWASHES §4.2.3 formulas (`swasheslib/tests/test_sampson.py::test_agrees_with_swashes_4_2_3`). The formulas were
read from the published PDF and implemented independently in `swasheslib/analytic.py`
(`sampson_canal`, `sampson_zeta`, `sampson_shore`; `tau` is a required keyword); no data were vendored.

## What it is (and is not)

- The bed is a parabolic **canal**, `h = h0 (1 − x²/a²)` (eq 34): it depends on x only and the flow
  is uniform in y (V = 0). It is not a paraboloid ("bowl"); the 2D mesh is a strip with wall
  boundaries, so the 2D solver must keep the flow one-dimensional.
- Model: shallow water with **linear** bottom friction `τU` (eqs 27–29). Solution: `U = u0(t)`,
  `ζ = ζ0(t) + x ζ1(t)` (planar surface), `u0 = B e^{−τt/2} sin(st)` (43), `s = √(p²−τ²)/2` (44),
  `p = √(8 g h0)/a` (42); shorelines `x = a² ζ1/(2 h0) ± a` (50).
- Parameters (the paper's example): a = 3000 m, h0 = 10 m, B = 5 m/s, τ = 0.001 s⁻¹ (p = 0.00934 s⁻¹,
  so under-damped), domain 9000 m, g = 9.81. Strip width 200 m.
- Regimes implemented: **under-damped only** (τ < p). Critical (τ = p, §4.3) and over-damped (τ > p,
  §4.2) raise `NotImplementedError`.

## Formulation mismatch (read this)

The 2D engine has **Manning friction only** (`FULL_SWE` cell friction, `n ≤ 0` rejected). It has no
linear (Rayleigh) friction, so the τ = 1e-3 s⁻¹ solution cannot be reproduced by any setting of the
engine. Manning is **not** substituted. Therefore:

| file | content | graded against the engine? |
|---|---|---|
| `reference.csv` | τ = 0 (frictionless) solution, strip-mean h and q = hu | **yes** — the deck uses n = 1e-8 (gen2d's substitute for n = 0) |
| `reference_frictional.csv` | τ = 1e-3 s⁻¹ solution (the paper's case) | **no** — "formulation mismatch, not scored" |

The suite matrix (`run_swashes.py run`) has no `CellPolicy` for this case, so it is skipped there;
it is scored only by `python run_swashes.py convergence-2d run` (reports/convergence_2d/).

The τ = 0 limit with u0(0) = 0 equals SWASHES 4.2.1 (`thacker_planar_1d`) — confirmed by a unit test
(`tests/test_swashes_sampson.py`) — but at the paper's km scale and on a 2D strip.

## Tiers (open question)

The brief asks for `metadata.yaml` tiers `[nightly]` (coarse level) and `[weekly]` (finest level). This
suite has no `metadata.yaml` and no tier field, and no keys were invented. Intended tiers: nightly =
the coarsest level (nx = 90) of each case × scheme; weekly = all three levels. Open question for the
maintainers: where the tier belongs for the SWASHES suite.

## Reproduce

    python run_swashes.py gen-refs --cases sampson-canal-2d
    python -m pytest tests/test_swashes_sampson.py        # from the repo root
    python run_swashes.py convergence-2d run --cases sampson-canal-2d
