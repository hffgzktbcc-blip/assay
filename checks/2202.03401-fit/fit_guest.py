#!/usr/bin/env python3.12
"""Trapezoid fit for machine check: reads fit_window.csv, fits, prints full precision."""
import csv
import hashlib
import sys
import numpy as np
from scipy.optimize import least_squares

def trapezoid(t, t0, depth, t14, tau, base, slope):
    x = np.abs(t - t0)
    half_flat = max(t14/2 - tau, 0.0)
    half_tot = t14/2
    shape = np.where(x <= half_flat, 1.0,
             np.where(x >= half_tot, 0.0, (half_tot - x)/max(tau, 1e-6)))
    return base + slope*(t - t0) - depth*shape

def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <csv_file>", file=sys.stderr)
        sys.exit(1)
    csv_path = sys.argv[1]

    # Read CSV and compute input sha256
    with open(csv_path, 'rb') as f:
        data = f.read()
    input_sha256 = hashlib.sha256(data).hexdigest()

    # Parse CSV (skip header)
    times = []
    fluxes = []
    with open(csv_path, 'r') as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for row in reader:
            times.append(float(row[0]))
            fluxes.append(float(row[1]))
    t = np.array(times, dtype=float)
    y = np.array(fluxes, dtype=float)
    n_rows = len(t)

    # Fixed initial guess from reference script (p0 = [pred_btjd, 0.008, 0.14, 0.02, 1.0, 0.0])
    # pred_btjd from paper ephemeris, cycle n=1456 (only cycle within the window)
    P_PAPER = 3.191524
    T0_PAPER = 2454178.58918
    pred_btjd = T0_PAPER + 1456 * P_PAPER - 2457000.0
    p0 = [pred_btjd, 0.008, 0.14, 0.02, 1.0, 0.0]
    lo = [pred_btjd - 0.2, 0.0, 0.04, 0.002, 0.9, -0.05]
    hi = [pred_btjd + 0.2, 0.04, 0.35, 0.08, 1.1, 0.05]

    def resid(p):
        return trapezoid(t, *p) - y

    sol = least_squares(resid, p0, bounds=(lo, hi), xtol=1e-12, ftol=1e-12)
    t0_fit, depth, t14, tau, base, slope = sol.x
    res = sol.fun
    dof = max(n_rows - len(sol.x), 1)
    s2 = np.sum(res**2) / dof
    try:
        cov = np.linalg.inv(sol.jac.T @ sol.jac) * s2
        err_t0 = float(np.sqrt(cov[0, 0]))
    except Exception:
        err_t0 = float('nan')
    rms = float(np.sqrt(np.mean(res**2)))
    chi2 = float(np.sum(res**2))

    # Print full precision results
    print(f"input_rows={n_rows}")
    print(f"input_sha256={input_sha256}")
    print(f"t0_btjd={t0_fit:.17e}")
    print(f"t0_err={err_t0:.17e}")
    print(f"depth={depth:.17e}")
    print(f"t14={t14:.17e}")
    print(f"tau={tau:.17e}")
    print(f"base={base:.17e}")
    print(f"slope={slope:.17e}")
    print(f"rms={rms:.17e}")
    print(f"chi2={chi2:.17e}")

if __name__ == "__main__":
    main()