# finite-pulse-dispersion

**Finite-duration inlet pulse with dispersion, with and without decay**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

The flow of `ogata-banks`, with the inlet held at C0 for 600 s and
clean afterwards. The pulse travels downstream, spreads and, in the second
column, decays at 0.0005 per second. It is the usual shape of a spill or
a tracer test.

## Reference solution

**Continuous injection with first-order decay**

```
A(x, t) = 1/2 exp((v - u) x / (2 D)) erfc((x - u t) / (2 sqrt(D t)))
        + 1/2 exp((v + u) x / (2 D)) erfc((x + u t) / (2 sqrt(D t)))
u = sqrt(v^2 + 4 lambda D)
```

Origin: the standard extension of the Ogata-Banks solution to first-order decay. The compendium usually cited for it (van Genuchten and Alves 1982) is unconfirmed in the catalogue, so the tests check the expression against the equation.

**Pulse**

```
C / C0 = A(x, t) - A(x, t - t_p)   for t > t_p
```

Origin: superposition, derived here. Runkel (1996) gives an exact solution for a load of finite duration; its boundary treatment was not read and may differ from the fixed concentration used here.

## Parameters

| Parameter | Value |
|---|---|
| `velocity_m_per_s` | 0.5 |
| `dispersion_m2_per_s` | 5 |
| `pulse_duration_s` | 600 |
| `decay_per_s` | 0.0005 |
| `length_m` | 2000 |
| `sample_spacing_m` | 50 |

## Assumptions and limits

As `ogata-banks`.

## Engine model

The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.
As `ogata-banks`, with the inlet concentration returned to zero after the pulse.

## What is measured

Concentration along the channel at 1200 and 2400 s.

## Metric and proposed tolerance

Root-mean-square and maximum error of C / C0; peak value, peak position and the mass in the channel.

| Quantity | Proposed limit |
|---|---|
| `c_over_c0_rms` | 0.02 |
| `peak_frac` | 0.05 |
| `peak_position_m` | 25 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `x_m`: distance from the inlet
- `c_over_c0`: conservative
- `c_over_c0_decay`: with first-order decay

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Runkel, R.L. (1996). Solution of the advection-dispersion equation: continuous load of finite duration. J. Environ. Eng. 122(9):830-832. doi:10.1061/(ASCE)0733-9372(1996)122:9(830) *Role:* exact solution for a load of finite duration *Catalogue check:* opened: Crossref record.
- Ogata, A. and Banks, R.B. (1961). A solution of the differential equation of longitudinal dispersion in porous media. Professional Paper 411-A, U.S. Geological Survey. doi:10.3133/pp411A *Role:* the continuous-injection solution it is built from *Catalogue check:* opened: Crossref record.
