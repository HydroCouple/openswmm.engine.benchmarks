# boussinesq-recession-outflow

**Boussinesq drainage recession: outflow, head and storage in time**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

The decay that goes with `boussinesq-recession-profile`: the head at the
divide falls as 1 / (1 + a t), the outflow to the channel as its square, and
the outflow obeys -dq/dt = k q^(3/2). This is the relation recession analysis
uses to infer aquifer properties from streamflow.

## Reference solution

**Outflow per unit length of channel, one side**

```
q(t) = (B(2/3,1/2) / 3) K D^2 / B / (1 + a t)^2 = 0.8624 K D^2 / (B (1 + a t)^2)
```

Origin: derived here: K h dh/dx of the similarity profile at the channel.

**Storage**

```
S(t) = f D B (2 / B(2/3,1/2)) / (1 + a t) = 0.7731 f D B / (1 + a t)
```

Origin: derived here: the profile's mean height; dS/dt = -q, which the tests check.

**Recession relation**

```
-dq/dt = k q^(3/2),   k = 2.4025 sqrt(K) / (f B^(3/2))
```

Origin: derived here from q(t). For a basin of area A and channel length L drained from both sides it reads -dQ/dt = 4.805 sqrt(K) L / (f A^(3/2)) Q^(3/2), the late-time form of Brutsaert and Nieber (1977); their paper was not read to compare the constant.

## Parameters

| Parameter | Value |
|---|---|
| `breadth_m` | 100 |
| `initial_head_at_divide_m` | 2 |
| `hydraulic_conductivity_m_per_s` | 0.0001 |
| `drainable_porosity` | 0.1 |
| `rate_a_per_s` | 2.23105e-07 |
| `recession_constant` | 0.000240249 |

## Assumptions and limits

As `boussinesq-recession-profile`.

## Engine model

As `boussinesq-recession-profile`, same run.

## What is measured

Outflow to the channel, head at the divide and stored volume every five days for 120 days.

## Metric and proposed tolerance

Relative error of each series; the fitted exponent of -dq/dt against q (reference 1.5); storage change against cumulative outflow.

| Quantity | Proposed limit |
|---|---|
| `outflow_frac` | 0.05 |
| `head_at_divide_frac` | 0.02 |
| `exponent_abs` | 0.05 |
| `balance_frac` | 0.001 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_days`: time
- `head_at_divide_m`: water-table height at x = B
- `outflow_m2_per_s`: outflow per unit length of channel, one side
- `storage_m2`: drainable water per unit length of channel, one side

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Sources

- Brutsaert and Nieber (1977). Regionalized drought flow hydrographs from a mature glaciated plateau. Water Resour. Res. 13(3):637-643. doi:10.1029/wr013i003p00637 *Role:* recession analysis: -dQ/dt = a Q^b *Catalogue check:* opened: Crossref record.
- Troch, Berne, Bogaart, Harman, Hilberts, Lyon, Paniconi, Pauwels and et al. (2013). The importance of hydraulic groundwater theory in catchment hydrology: The legacy of Wilfried Brutsaert and Jean-Yves Parlange. Water Resour. Res. 49(9):5099-5116. doi:10.1002/wrcr.20407 *Role:* review of hydraulic (Dupuit-Boussinesq) groundwater theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
