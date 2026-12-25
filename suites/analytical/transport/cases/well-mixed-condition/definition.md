# well-mixed-condition

**Well-mixed condition: a uniform particle field stays uniform under varying diffusivity**

Suite `analytical/transport`, domain: pollutant transport, Lagrangian particles.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

Particles spread evenly along a closed channel 100 m long must stay
evenly spread, however the diffusivity varies along it. A random walk whose
step depends on the local diffusivity but lacks the drift correction fails:
particles collect where mixing is weak. The table gives the expected share of
particles in each of 20 bins for a correct scheme (uniform) and for the
uncorrected walk, and the chi-square limit that separates them.

## Reference solution

**Well-mixed (correct) steady state**

```
p(x) = 1 / L
```

Origin: the well-mixed condition of Thomson (1987): with the drift term dK/dx the density obeys dp/dt = d/dx (K dp/dx), whose steady state between reflecting walls is uniform.

**Uncorrected walk, steady state**

```
p(x) = sqrt(1 - a^2) / (L (1 + a cos(2 pi x / L)))
```

Origin: derived here: without the drift term the density obeys dp/dt = d2(K p)/dx2, so K p is uniform.

**Pass criterion**

```
X2 = sum (n_i - N / B)^2 / (N / B) < chi-square quantile(0.999, B - 1)
```

Origin: derived here from multinomial counts of independent particles; the quantile by the Wilson-Hilferty approximation. The tests confirm the false-rejection rate, and that a corrected walk passes and an uncorrected one fails, by simulation.

## Parameters

| Parameter | Value |
|---|---|
| `length_m` | 100 |
| `k0_m2_per_s` | 0.1 |
| `amplitude_a` | 0.8 |
| `bins` | 20 |
| `duration_s` | 20000 |
| `time_step_s` | 10 |
| `chi_square_limit` | 43.9487 |
| `time_step_scale_s` | 3166.29 |

## Assumptions and limits

Independent particles. The time step must be small against the scale on
which the diffusivity gradient changes (about
3166 s here); a step that is too long
fails the test for that reason, which is part of what it detects. By the
end of the run the uncorrected walk is within about 0.3 % of its steady
shares, so the `naive_walk_fraction` column is, to that accuracy, what an
uncorrected walk shows at the end of the run.

## Engine model

A closed channel (reflecting ends) with still water and diffusivity
K(x) = 0.1 (1 + 0.8 cos(2 pi x / 100)) m2/s, which has zero
gradient at both ends. Release N particles uniformly, run 20000 s with a
step of about 10 s, count particles in the 20 bins. Use
N >= 5000 so each bin expects 250 or more. In a hydrodynamic
run the diffusivity field must be imposed or produced by a depth or
velocity variation; no deck has been written.

## What is measured

Particle counts in the bins at the end of the run.

## Metric and proposed tolerance

The chi-square statistic against the uniform shares.

| Quantity | Proposed limit |
|---|---|
| `chi_square_max` | 43.9487 |

Basis: statistical: a correct scheme exceeds it once in about a thousand runs.

## Reference dataset

`reference.csv` columns:

- `bin`: bin index
- `x_lo_m`: bin start
- `x_hi_m`: bin end
- `diffusivity_mid_m2_per_s`: diffusivity at the bin centre
- `well_mixed_fraction`: expected share of particles, correct scheme
- `naive_walk_fraction`: steady share for a walk without the drift term

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Thomson (1987). J. Fluid Mech. 180:529-556. doi:10.1017/S0022112087001940 *Role:* the well-mixed condition *Catalogue check:* opened: Crossref record.
- Hunter, Craig and Phillips (1993). On the use of random walk models with spatially variable diffusivity. J. Comput. Phys. 106(2):366-376. doi:10.1006/jcph.1993.1114 *Role:* random walks with spatially variable diffusivity *Catalogue check:* opened: Crossref record.
- Visser (1997). Mar. Ecol. Prog. Ser. 158:275-281. doi:10.3354/meps158275 *Role:* the corrected random walk and its time-step requirement *Catalogue check:* opened: Crossref record.
- Ross and Sharples (2004). Limnol. Oceanogr. Methods 2(9):289-302. doi:10.4319/lom.2004.2.289 *Role:* tests of random-walk schemes against the well-mixed condition *Catalogue check:* opened: Crossref record.
- Gräwe (2011). Ocean Modelling 36(1-2):80-89. doi:10.1016/j.ocemod.2010.10.002 *Role:* higher-order schemes for the same problem *Catalogue check:* opened: Crossref record.
- Spivakovskaya, Heemink and Deleersnijder (2007). Lagrangian modelling of multi-dimensional advection-diffusion with space-varying diffusivities: theory and idealized test cases. Ocean Dynamics 57(3):189-203. doi:10.1007/s10236-007-0102-9 *Role:* idealised test cases with space-varying diffusivity *Catalogue check:* opened: Crossref record.
