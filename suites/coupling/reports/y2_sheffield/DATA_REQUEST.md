# Data request: Sheffield sewer/surface rig (brief Y2)

Draft, not sent. Emailing authors needs the project owner's approval.

## Who to ask

The corresponding authors of the Sheffield rig papers (University of Sheffield, Department of
Civil and Structural Engineering): J. D. Shucksmith for the rig and the Co-UDlabs dataset;
M. Rubinato and R. Martins for the 2017 papers. Addresses are on the papers and on the
Zenodo data report; none is copied here.

## What is needed, in order of value

1. **Where the manhole stands on the floodplain**: the distance of its centre from the inlet
   weir and from a side wall. No source gives it as a number. Three drawings (Martins et al.
   2017 Figure 1, Rubinato et al. 2017 Figure 1, Addison-Atkinson et al. 2023 Figure 1) show
   it 1.5 to 1.8 m below the inlet, as far as a perspective drawing can be read; the existing
   decks assumed the centre.
2. **The 3.7 mm difference between the raw surface depth and Table 2 of Rubinato et al.
   (2017)**: in Zenodo record 1434156 the mean of `P7 = Hs` is 3.7 mm above the table's h_s in
   every steady test. Which is the depth above the bed at the sensor, and do the gauge values
   P0 to P5 published with Martins et al. (2017) carry the same offset?
3. **The datum of the pressure heads in Co-UDlabs UOS_001** (doi:10.5281/zenodo.10683906):
   are "Pipe (Upstream Manhole)" and "Pipe (Downstream Manhole)" heights above the pipe
   invert, the pipe centreline, or something else, and is "Surface depth" (P07) measured from
   the floodplain bed at the sensor? Read as invert heights they are about one pipe radius
   higher than Rubinato et al.'s Table 2 at the same exchange.
4. **Surface velocity fields round the surcharging manhole** (Addison-Atkinson et al. 2023,
   tests 7 to 9 and 16 to 18; "available on request"), with the plan dimensions of the street
   blocks. This is the only route to scoring velocity.
5. **Co-UDlabs UOS_001, surface inflow**: the data report says 10 l/s and 5 l/s; the no-grate
   surface-flow sheets hold 2.18 l/s. Which is right?
6. **The surface outlet**: a free overfall at the end of the bed, or a lip or weir?
7. **Uncertainty** of the Co-UDlabs flows and heads, and of the Manning value 0.009 measured
   for the flume, if assessed.
8. **Flume length**: 8.0 m (Rubinato et al. 2017) or 8.2 m (the other three sources)?

## No longer needed

- The unsteady series of Rubinato et al. (2017): found in Zenodo record 1434156 (CC BY 4.0).
- Whether roughness was measured: yes, 0.009 from stage/discharge measurements (Rubinato et
  al. 2017).
- The two papers that refused automated access were supplied by the project owner and read.
