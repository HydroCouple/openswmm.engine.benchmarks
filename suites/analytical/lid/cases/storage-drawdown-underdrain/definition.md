# storage-drawdown-underdrain

**Storage-layer drawdown through an underdrain (orifice-type drain law)**

Suite `analytical/lid`, domain: LID.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A storage layer starts with water 300 mm deep and empties through its
underdrain, with no inflow and no seepage. With the drain exponent 0.5 (an
orifice) the square root of the head on the drain falls linearly and the
level reaches the drain offset in a finite time; with exponent 1 it decays
exponentially. Both are tabulated. The case isolates the drain law and the
layer's void fraction from everything else in an LID unit.

## Reference solution

**Drawdown**

```
phi dh/dt = -C (h - Hd)^n
n = 0.5:  sqrt(h - Hd) = sqrt(h0 - Hd) - C t / (2 phi),   T = 2 phi sqrt(h0 - Hd) / C
n = 1:    h - Hd = (h0 - Hd) exp(-C t / phi)
```

Origin: derived here by separating variables; exact for the stated exponents. The tests compare both with a Runge-Kutta integration.

## Parameters

| Parameter | Value |
|---|---|
| `initial_level_mm` | 300 |
| `drain_offset_mm` | 50 |
| `void_fraction` | 0.4 |
| `coefficient_n05` | 2 |
| `coefficient_n1` | 0.1 |
| `emptying_time_n05_h` | 6.32456 |

## Assumptions and limits

No inflow, seepage or evaporation; the drain law holds down to the offset; water below the offset stays.

## Engine model

The underdrain law assumed is q = C (h - Hd)^n, with h the water level in the
storage layer above its bottom, Hd the drain offset and q a depth rate over
the unit's area: the orifice-type equation that Niazi et al. (2017) describe
for the SWMM LID module, in the form of the SWMM user's manual. C has units
that depend on n; here lengths are millimetres and times hours. How the engine
defines h for each unit type (and whether saturated soil above the storage
layer adds to it) must be checked when the deck is written.

A unit with a storage layer only (a rain barrel, or an infiltration trench
with zero seepage), void fraction 0.4 (void ratio
0.6667), drain offset 50 mm, initial level
300 mm, no rain. Whether the engine lets a storage layer start with
water in it must be checked; if not, fill it first and take t = 0 when the
inflow stops. No deck has been written.

## What is measured

Storage level and drain flow every 15 minutes for 8 hours.

## Metric and proposed tolerance

Maximum level error as a fraction of the initial head on the drain; error of the time the drain stops; drained volume against the change in storage.

| Quantity | Proposed limit |
|---|---|
| `level_frac_of_initial_head` | 0.02 |
| `emptying_time_frac` | 0.03 |
| `volume_balance_frac` | 0.001 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_h`: time
- `level_n05_mm`: storage level, exponent 0.5
- `drain_n05_mm_per_h`: drain flow, exponent 0.5
- `level_n1_mm`: storage level, exponent 1
- `drain_n1_mm_per_h`: drain flow, exponent 1

Regenerate with `python -m suites.analytical.lid.suite --gen-refs`.

## Related cases

`exfil-storage-constant-area` and the other exfiltration cases of the manufactured suite cover seepage from storage nodes, not LID units.

## Sources

- Niazi, M., Nietch, C., Maghrebi, M., Jackson, N., Bennett, B.R., Tryby, M. and Massoudieh, A. (2017). Storm Water Management Model: Performance Review and Gap Analysis. J. Sustain. Water Built Environ. 3(2):04017002. doi:10.1061/JSWBAY.0000817 *Role:* description of the SWMM LID module: layers, exponential percolation, constant seepage, orifice-type underdrain *Catalogue check:* opened: NCBI full text.
- Rossman, L.A. and Simon, M.A. (2022). Storm Water Management Model User's Manual Version 5.2. EPA/600/R-22/030, U.S. EPA Office of Research and Development. https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf *Role:* LID control parameters, including the drain coefficient, exponent and offset *Catalogue check:* opened: PDF.
- Rossman, L.A. (2010). Modeling Low Impact Development Alternatives with SWMM. J. Water Management Modeling R236-11. doi:10.14796/jwmm.r236-11 *Role:* the SWMM LID representation *Catalogue check:* opened: Crossref record and OpenAlex abstract.
