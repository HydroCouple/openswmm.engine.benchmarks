#!/usr/bin/env python3
"""Independent check of the `rapid-fill` transition case's front speed.

Not the engine and not the suite's code: a first-order Godunov (HLL) solution of
the Saint-Venant equations in a circular pipe with a narrow Preissmann slot,
Manning friction, horizontal bed.

Setup (from suites/analytical/transitions/translib/cases.py, case "rapid-fill"):
  L = 500 m, D = 1.0 m, n = 0.010, water at rest at depth 0.20 m,
  step inflow Q = 2.0 m3/s at the upstream end, outfall stage 0.20 m.

Two questions:
  1. Frictionless jump conditions: does Q = 2.0 give a pipe-filling bore?
  2. With friction: at what speed does the pressurisation front (suite
     definition: downstream end of the contiguous run with depth >= 0.95 D
     from the upstream end) travel over 150-450 m, and the leading bore?

Usage: python rapid_fill_independent.py [n_manning] [slot_celerity] [depth_ahead] [inflow]
(the last two default to the rapid-fill case; 0.5 and 2.5 give rapid-fill-deep)
Writes rapid_fill_independent_<tag>.csv beside this file.
"""
import math, sys, pathlib
import numpy as np

G = 9.81
D, L, H0, QIN = 1.0, 500.0, 0.20, 2.0

# ---- section tables: width b(y) = max(circle width, Ts) below crown, Ts above
def tables(ts, hmax=40.0, nlo=40001):
    y = np.concatenate([np.linspace(0.0, D, nlo), np.linspace(D, hmax, 4001)[1:]])
    b = np.where(y <= D, 2.0 * np.sqrt(np.clip(y * (D - y), 0.0, None)), ts)
    b = np.maximum(b, ts)
    dy = np.diff(y)
    A = np.concatenate([[0.0], np.cumsum(0.5 * (b[1:] + b[:-1]) * dy)])
    # I(h) = int_0^h (h-y) b dy  ->  dI/dh = A
    I = np.concatenate([[0.0], np.cumsum(0.5 * (A[1:] + A[:-1]) * dy)])
    # wetted perimeter of the circle, capped at the full perimeter
    th = 2.0 * np.arccos(np.clip(1.0 - 2.0 * np.minimum(y, D) / D, -1.0, 1.0))
    P = np.maximum(0.5 * D * th, 1e-9)
    return y, A, I, b, P

def jump_free_surface(q, y, A, I):
    """Depth behind a frictionless bore moving into still water at H0 fed by q.
    Mass: w (A1 - A0) = q.  Momentum: q^2 A0 / (A1 (A1 - A0)) = g (I1 - I0)."""
    a0, i0 = np.interp(H0, y, A), np.interp(H0, y, I)
    f = lambda h: q * q * a0 / (np.interp(h, y, A) * (np.interp(h, y, A) - a0)) \
        - G * (np.interp(h, y, I) - i0)
    lo, hi = H0 + 1e-6, 30.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    h1 = 0.5 * (lo + hi)
    return h1, q / (np.interp(h1, y, A) - a0)

def circle_only_tables():
    yy = np.linspace(0.0, D, 200001)
    bb = 2.0 * np.sqrt(np.clip(yy * (D - yy), 0.0, None))
    AA = np.concatenate([[0.0], np.cumsum(0.5 * (bb[1:] + bb[:-1]) * np.diff(yy))])
    II = np.concatenate([[0.0], np.cumsum(0.5 * (AA[1:] + AA[:-1]) * np.diff(yy))])
    return yy, AA, II

def threshold_q():
    yy, AA, II = circle_only_tables()
    a0, i0 = np.interp(H0, yy, AA), np.interp(H0, yy, II)
    return math.sqrt(G * (II[-1] - i0) * AA[-1] * (AA[-1] - a0) / a0)

def run(n_man, c_slot, dx, t_end=260.0, cfl=0.8):
    af = math.pi * D * D / 4.0
    ts = G * af / c_slot ** 2
    y, A_t, I_t, b_t, P_t = tables(ts)
    nc = int(round(L / dx))
    x = (np.arange(nc) + 0.5) * dx
    a0 = float(np.interp(H0, y, A_t))
    A = np.full(nc, a0); Q = np.zeros(nc)
    t, out_t, out_p, out_b = 0.0, [], [], []
    next_rep = 0.0
    while t < t_end:
        h = np.interp(A, A_t, y)
        b = np.interp(h, y, b_t)
        c = np.sqrt(G * A / b); u = Q / A
        dt = cfl * dx / float(np.max(np.abs(u) + c))
        if t >= next_rep:
            full = h >= 0.95 * D
            k = 0
            while k < nc and full[k]:
                k += 1
            wet = np.nonzero(h >= H0 + 0.05)[0]
            out_t.append(t); out_p.append(k * dx)
            out_b.append((wet[-1] + 1) * dx if wet.size else 0.0)
            next_rep += 1.0
        I = np.interp(h, y, I_t)
        # ghost cells: upstream closed wall, downstream fixed stage H0
        Ag = np.concatenate([[A[0]], A, [a0]]); Qg = np.concatenate([[-Q[0]], Q, [Q[-1]]])
        Ig = np.concatenate([[I[0]], I, [float(np.interp(H0, y, I_t))]])
        cg = np.concatenate([[c[0]], c, [math.sqrt(G * a0 / float(np.interp(H0, y, b_t)))]])
        ug = Qg / Ag
        F1, F2 = Qg, Qg * ug + G * Ig
        sl = np.minimum(ug[:-1] - cg[:-1], ug[1:] - cg[1:])
        sr = np.maximum(ug[:-1] + cg[:-1], ug[1:] + cg[1:])
        den = np.where(sr - sl == 0, 1.0, sr - sl)
        def hll(fl, fr, ul, ur):
            mid = (sr * fl - sl * fr + sl * sr * (ur - ul)) / den
            return np.where(sl >= 0, fl, np.where(sr <= 0, fr, mid))
        f1 = hll(F1[:-1], F1[1:], Ag[:-1], Ag[1:])
        f2 = hll(F2[:-1], F2[1:], Qg[:-1], Qg[1:])
        f1[0] = 0.0                                  # wall: no mass flux
        A = A - dt / dx * (f1[1:] - f1[:-1])
        Q = Q - dt / dx * (f2[1:] - f2[:-1])
        A[0] += dt * QIN / dx                        # inflow as a mass source, no momentum
        h = np.interp(A, A_t, y)
        R = A / np.interp(h, y, P_t)
        Q = Q / (1.0 + dt * G * n_man ** 2 * np.abs(Q) / (A * R ** (4.0 / 3.0)))
        t += dt
    return np.array(out_t), np.array(out_p), np.array(out_b), x, h, Q

def fit_speed(t, xf, lo=150.0, hi=450.0):
    m = (xf >= lo) & (xf <= hi)
    if m.sum() < 3:
        return float("nan"), float("nan")
    s, i = np.polyfit(t[m], xf[m], 1)
    return float(s), float(-i / s)

if __name__ == "__main__":
    n_man = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010
    c_slot = float(sys.argv[2]) if len(sys.argv) > 2 else 40.0
    if len(sys.argv) > 4:
        H0, QIN = float(sys.argv[3]), float(sys.argv[4])
    yy, AA, II = circle_only_tables()
    a0 = float(np.interp(H0, yy, AA)); af = AA[-1]
    h1, w1 = jump_free_surface(QIN, yy, AA, II)
    print(f"A0 = {a0:.4f} m2, A_full = {af:.4f} m2")
    print(f"suite reference   w = Q/(A_full-A0)          = {QIN/(af-a0):.3f} m/s")
    print(f"frictionless: pipe-filling threshold inflow    = {threshold_q():.2f} m3/s (this run uses {QIN})")
    print(f"frictionless free-surface bore: depth behind   = {h1:.3f} m ({h1/D:.2f} D), speed = {w1:.3f} m/s")
    here = pathlib.Path(__file__).parent
    for dx in (2.0, 1.0, 0.5):
        t, xp, xb, x, h, Q = run(n_man, c_slot, dx)
        sp, t0p = fit_speed(t, xp); sb, t0b = fit_speed(t, xb)
        gap = [float(np.interp(tt, t, xb) - np.interp(tt, t, xp)) for tt in (60, 90, 120, 150)]
        print(f"n={n_man:g} c_slot={c_slot:g} dx={dx:g}: pressurisation front {sp:.3f} m/s (intercept {t0p:.1f} s); "
              f"leading bore {sb:.3f} m/s (intercept {t0b:.1f} s); gap at 60/90/120/150 s = "
              + "/".join(f"{g:.0f}" for g in gap) + " m")
    tag = f"n{n_man:g}_c{c_slot:g}_h{H0:g}_q{QIN:g}".replace(".", "p")
    np.savetxt(here / f"rapid_fill_independent_{tag}.csv", np.c_[t, xp, xb], delimiter=",",
               header="t_s,x_pressurisation_front_m,x_leading_bore_m", comments="", fmt="%.3f")
