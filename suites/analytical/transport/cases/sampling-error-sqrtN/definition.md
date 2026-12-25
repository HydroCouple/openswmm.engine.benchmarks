# sampling-error-sqrtN

**Sampling error of a particle-count concentration falls as 1 / sqrt(N)**

Suite `analytical/transport`, domain: pollutant transport, Lagrangian particles.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A concentration read from a particle model is a count, and a count of
independent particles is binomial. Its relative error depends only on the
number of particles released and the share of the mass in the sampled cell.
The table gives it; a model's cell concentrations, repeated over seeds,
should scatter by this much and no less, and the scatter should fall by ten
when the particle number rises by a hundred.

## Reference solution

**Relative standard error of a cell count**

```
sqrt((1 - p) / (N p)),   p = share of the mass in the cell
```

Origin: derived here from the binomial distribution. That sampling error falls as one over the square root of the sample size is general; the statement of it for particle models that the catalogue found is from a snippet only.

**Particles needed**

```
N = (1 - p) / (p e^2)   for relative error e
```

Origin: the same expression solved for N.

## Parameters

| Parameter | Value |
|---|---|
| `particle_numbers` | 100 to 1 000 000 |
| `shares` | 0.01, 0.05, 0.2 |

## Assumptions and limits

Independent particles of equal mass, plain counting (no kernel smoothing, which trades this error for bias).

## Engine model

Any particle run with a known expected concentration field (for example
`point-source-2d-gaussian`), repeated with at least 20 seeds at each of
three or more particle numbers. No deck has been written.

## What is measured

Standard deviation over seeds of a cell's concentration, divided by its expected value, at each particle number.

## Metric and proposed tolerance

Slope of log error against log N (reference -0.5), and the ratio of the measured to the tabulated error.

| Quantity | Proposed limit |
|---|---|
| `slope_abs` | 0.05 |
| `error_ratio` | 0.7 to 1.4 with 20 seeds |

Basis: statistical: the standard deviation estimated from 20 samples has a relative uncertainty of about 16 %.

## Reference dataset

`reference.csv` columns:

- `particles`: N
- `rel_error_p0.01`: relative error, 1 % of the mass in the cell
- `rel_error_p0.05`: relative error, 5 %
- `rel_error_p0.2`: relative error, 20 %

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Yang, F., Liang, D., Wu, X. and Xiao, Y. (2019). On the application of the depth-averaged random walk method to solute transport simulations. J. Hydroinformatics 22(1):33-45. doi:10.2166/hydro.2019.015 *Role:* parametric study of particle number in a depth-averaged random-walk model *Catalogue check:* opened: repository page.
- Nordam, T., Kristiansen, R., Nepstad, R., van Sebille, E. and Booth, A.M. (2023). Geosci. Model Dev. 16(18):5339-5363. doi:10.5194/gmd-16-5339-2023 *Role:* Eulerian and Lagrangian solutions compared, with their error behaviour *Catalogue check:* opened: journal page.
