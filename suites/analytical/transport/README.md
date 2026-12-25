# transport — closed-form references for pollutant transport

Eulerian cases for concentration fields in pipes, tanks and the 2D surface,
and Lagrangian cases for particle tracking, where the comparison is
statistical and each case states the limit that N particles allow.

| case | checks | reference | status |
|---|---|---|---|
| `cstr-square-pulse` | Completely mixed reactor, square concentration pulse (exact ODE solution) | Rossman and Huber (2016); Medina et al. (1981) | reference + tests, no engine run |
| `ogata-banks` | Continuous injection with advection and dispersion (Ogata-Banks) | Ogata and Banks (1961); Rossman and Huber (2016) | reference + tests, no engine run |
| `finite-pulse-dispersion` | Finite-duration inlet pulse with dispersion, with and without decay | Runkel (1996); Ogata and Banks (1961) | reference + tests, no engine run |
| `square-pulse-advection` | Pure advection of a square pulse (numerical diffusion and overshoot) | Leonard (1991); Rossman and Boulos (1996) | reference + tests, no engine run |
| `plug-flow-decay` | First-order decay in steady plug flow, and in reactors in series | Rossman and Huber (2016); Chapra (1997) | reference + tests, no engine run |
| `tanks-in-series-rtd` | Residence-time distribution of completely mixed tanks in series | Rossman and Huber (2016) | reference + tests, no engine run |
| `point-source-2d-gaussian` | Instantaneous point release in uniform 2D flow (Gaussian cloud) | Fischer et al. (1979); Wexler (1992) | reference + tests, no engine run |
| `rotating-gaussian-hill` | Gaussian hill in solid-body rotation, with and without diffusion | Zalesak (1979); LeVeque (1996) | reference + tests, no engine run |
| `particle-cloud-moments` | Particle cloud from a point release: mean, variances and their sampling limits | Yang et al. (2019); Wu and Liang (2018) | reference + tests, no engine run |
| `well-mixed-condition` | Well-mixed condition: a uniform particle field stays uniform under varying diffusivity | Thomson (1987); Hunter et al. (1993) | reference + tests, no engine run |
| `sampling-error-sqrtN` | Sampling error of a particle-count concentration falls as 1 / sqrt(N) | Yang et al. (2019); Nordam et al. (2023) | reference + tests, no engine run |
| `solid-body-rotation-paths` | Particle paths in solid-body rotation: exact circle, and the drift of Euler and Runge-Kutta steps | Lange and van Sebille (2017) | reference + tests, no engine run |

## Status

No case here has been run against an engine. `python run_regression.py --suite
analytical/transport` reports every case as `SKIP`, which the verification badge
counts as unchecked, and `ERROR` if a committed case file no longer matches
what the formulas produce. The tolerances in each `definition.md` are
proposals to be settled when the first engine runs are graded.

## Layout

| path | holds |
|---|---|
| `references.py`, `particles.py` | the closed forms, numpy and the standard library only |
| `cases.py` | the case registry: statement, formulas and their origin, parameters, metric, sources |
| `cases/<id>/definition.md` | what is modelled, what is measured, metric and proposed tolerance |
| `cases/<id>/provenance.yaml` | parameters, column meanings, sources with DOI |
| `cases/<id>/reference.csv` | the reference table (absent for a planned case) |

The three case files are written from the registry:

```
python -m suites.analytical.transport.suite --gen-refs
```

`tests/test_ref_transport.py` and `tests/test_ref_particles.py` checks the closed forms against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- SWMM's network water quality treats each conduit as a completely mixed
  reactor and has no explicit longitudinal dispersion. The dispersion cases
  (`ogata-banks`, `finite-pulse-dispersion`) are for a scheme with a
  dispersion term; for SWMM 5's conduit scheme their definitions point to
  `tanks-in-series-rtd`.
- `rotating-gaussian-hill` and `solid-body-rotation-paths` need a prescribed
  rotational velocity field, and `well-mixed-condition` a prescribed
  diffusivity field. Whether an engine can be given one has not been
  established.
- Particle cases give the expected value and the sampling tolerance for the
  particle count; a result inside the tolerance is consistent with the
  solution, not equal to it.
