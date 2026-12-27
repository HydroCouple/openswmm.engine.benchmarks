# Bridge flume: nine measured water-surface profiles

Flow through a bridge opening with spill-through abutments and four piers, measured at the
University of Kansas (Parr et al., 2010, K-TRAN KU-03-4R) and printed with its dimensions in
the HEC-RAS verification report (Brunner et al., RD-52, September 2020 edition, section 4.3.9).
Three discharges and three tailwater levels each; 14 piezometers along the channel side.
Lengths are in feet at the report's 20:1 scale.

    python run_regression.py --suite bridge_flume --exe /path/to/openswmm

| File | Content |
|---|---|
| `measured.csv` | Discharges and levels, as printed in RD-52 Table 4-37 |
| `flume.py` | Dimensions, terrain, mesh, 2D and 1D inputs, standard-step backwater profile |
| `suite.py` | Runs, checks and report |

## Measured runs

The 2D solver carries the discharge in over the inlet by conveyance and holds, at the outlet, the
level measured at the most downstream piezometer. Manning's n is the report's 0.0233. Nothing is
adjusted. (RD-52 adjusted the outlet level run by run until that piezometer matched.) That
station is left out of the statistics because it sets the boundary.

`PASS` means that the run finished, its mass balance closed, and the mean level is the same within
0.25 ft in the two halves of the 10-minute averaging window. The fit to the measurements is
reported and never graded.

The primary solver is second order with `TURBULENCE_MODEL MIXING_LENGTH` at its default
coefficient. RD-52 turned turbulence on for every run because the jet spreads by mixing as it
leaves the opening. Without it, large eddies reach the outlet and the level never settles.
RD-52 discounts run 6, whose overbank tailwater was 0.1 ft deep; it is run and marked.

## The same flume without the bridge

The 1D solvers are graded against a standard-step backwater profile within 0.1 ft. The finite
volume solver passes. The dynamic wave is an expected failure (`XFAIL`): it does not settle in this
horizontal compound section and stands 1.3 to 6.7 ft too high. EPA SWMM 5.2.4 gives the same levels
on the same inputs. The cause has not been traced.

## Read before using the data

- RD-52 Table 4-36 prints the right pier at station 126.16 ft. Figure 4-89 shows 15.32 ft between
  the piers, and that is used.
- The streamwise pier spacing (9 ft) is read from Figure 4-98; no text or table gives it.
- Figures 4-86 and 4-93 put the bridge at mid-length (station 240) and Figure 4-87 near 250. 240 is used.
- Only the values printed in RD-52 were used. The flume report itself was not opened, and its
  record states no licence.
