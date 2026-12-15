#!/usr/bin/env python3
"""Paper check: the CMB monopole spectrum is a blackbody at 2.725 K (COBE/FIRAS).

Paper: D. J. Fixsen, E. S. Cheng, J. M. Gales, J. C. Mather, R. A. Shafer, E. L. Wright,
"The Cosmic Microwave Background Spectrum from the Full COBE FIRAS Data Set",
ApJ 473, 576 (1996), doi:10.1086/178173; and D. J. Fixsen & J. C. Mather,
"The Spectral Results of the Far-Infrared Absolute Spectrophotometer Instrument on COBE",
ApJ 581, 817 (2002), doi:10.1086/344402.
Data: NASA LAMBDA firas_monopole_spec_v1.txt (Table 4 of the 1996 paper), fetched
by fetch_data.py and verified by SHA-256 before it is read.

The check reimplements the paper's simplest statement with its own method: a
weighted least-squares fit of a Planck spectrum, I(nu) = A*B(nu,T), to the 43
released points, and a chi-square test of the published residual column.
See CLAIMS.md for the claim, the pre-registered rule and the controls.

Standard library only (no numpy): deterministic on any platform.
Usage: python3 check.py [--control]
"""
import hashlib
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "firas_monopole_spec_v1.txt"

# SHA-256 of the file check.py reads; fetch_data.py writes exactly this file.
PINNED = {
    "firas_monopole_spec_v1.txt":
        "df793c3dca09ebfa7dbc5aa0ec1951daa8884431bc30eff28a710d7516cf50fa",
}

# SI constants (CODATA 2018).
H_PLANCK = 6.62607015e-34      # J s
K_BOLTZMANN = 1.380649e-23     # J / K
C_LIGHT = 299792458.0          # m / s
MJS = 1e-20                   # 1 MJy/sr in W m^-2 Hz^-1 sr^-1
KJS = 1e-23                   # 1 kJy/sr in W m^-2 Hz^-1 sr^-1
CM = 2.99792458e10            # 1 cm^-1 in Hz (100 * c)

# The rule, fixed before the recorded run (CLAIMS.md).
T_PAPER = 2.725               # K, Fixsen & Mather 2002 (the 1996 paper: 2.728 +/- 0.004, 95%)
T_TOL = 0.005                 # K, 5x the quoted 1-sigma; also covers the 1996 value
CHI2_MAX = 2.0                # max chi2 per degree of freedom for a blackbody fit
NC_FREQ_SCALE = 1.10          # negative control: the frequency axis scaled by this
PC_INT_SCALE = 10.0           # positive control: every intensity multiplied by this


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_file(path, pinned):
    """Return None if path has the pinned SHA-256, else the reason it is refused."""
    path = Path(path)
    if not path.is_file():
        return "missing"
    got = sha256_file(path)
    if got != pinned:
        return "sha256 %s != pinned %s" % (got, pinned)
    return None


def verify_inputs():
    """Return (ok, lines): one line per pinned input."""
    ok = True
    lines = []
    for name, pinned in PINNED.items():
        problem = verify_file(DATA.parent / name, pinned)
        if problem == "missing":
            lines.append("  %-30s MISSING - run fetch_data.py first" % name)
            ok = False
        elif problem:
            lines.append("  %-30s REFUSED: %s" % (name, problem))
            ok = False
        else:
            lines.append("  %-30s sha256 ok" % name)
    return ok, lines


def load_spectrum(path=DATA):
    """The 43 rows: (wavenumber cm^-1, spectrum MJy/sr, residual kJy/sr, error kJy/sr)."""
    rows = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        rows.append(tuple(float(p) for p in parts[:4]))
    return rows


def planck(nu, T):
    """Blackbody spectral radiance B_nu(T) in W m^-2 Hz^-1 sr^-1."""
    return 2.0 * H_PLANCK * nu ** 3 / C_LIGHT ** 2 / math.expm1(H_PLANCK * nu / (K_BOLTZMANN * T))


def planck_slope(nu, T):
    """dB_nu/dT, same units."""
    x = H_PLANCK * nu / (K_BOLTZMANN * T)
    return planck(nu, T) * x / T * math.exp(x) / math.expm1(x)


def profile_chi2(T, nu, I, sigma):
    """Weighted least squares over T with the amplitude A profiled: return (chi2, A)."""
    sb = sbb = sbi = sii = 0.0
    for v, i, s in zip(nu, I, sigma):
        b = planck(v, T)
        w = 1.0 / (s * s)
        sb += w * b
        sbb += w * b * b
        sbi += w * b * i
        sii += w * i * i
    A = sbi / sbb
    return sii - sbi * sbi / sbb, A


def golden_min(f, lo, hi, tol=1e-10):
    """Golden-section minimum of a unimodal function on [lo, hi] (deterministic)."""
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = f(c), f(d)
    while b - a > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = f(d)
    return (a + b) / 2.0


def fit_temperature(nu, I, sigma):
    """Fit A, T. Returns T, sigma_T, A, sigma_A, chi2, dof."""
    # Coarse scan first so the golden section starts in the right basin, then refine.
    grid = [1.0 + 0.01 * k for k in range(901)]
    best = min(grid, key=lambda T: profile_chi2(T, nu, I, sigma)[0])
    lo, hi = max(1.0, best - 0.02), min(10.0, best + 0.02)
    T = golden_min(lambda t: profile_chi2(t, nu, I, sigma)[0], lo, hi)
    chi2, A = profile_chi2(T, nu, I, sigma)
    # 1-sigma from the Fisher matrix of (A, T) at the minimum.
    sbb = sbd = sdd = 0.0
    for v, s in zip(nu, sigma):
        b = planck(v, T)
        d = planck_slope(v, T)
        w = 1.0 / (s * s)
        sbb += w * b * b
        sbd += w * b * d
        sdd += w * d * d
    det = sbb * sdd - sbd * sbd
    sigma_T = math.sqrt(sbb / det)
    sigma_A = math.sqrt(sdd / det)
    return T, sigma_T, A, sigma_A, chi2, len(nu) - 2


def residual_chi2(rows):
    """chi2 of the published residual column against its published 1-sigma errors."""
    return sum((res / sig) ** 2 for _, _, res, sig in rows), len(rows)


def verdict(value, target, tol):
    return abs(value - target) <= tol


def main(argv):
    control = "--control" in argv
    print("FIRAS CMB monopole spectrum check")
    print("Paper: Fixsen et al., ApJ 473, 576 (1996), doi:10.1086/178173")
    print("       Fixsen & Mather, ApJ 581, 817 (2002), doi:10.1086/344402")
    print("Data:  NASA LAMBDA firas_monopole_spec_v1.txt (Table 4), fetched by fetch_data.py")
    print("Inputs (SHA-256 verified):")
    ok, lines = verify_inputs()
    for text in lines:
        print(text)
    if not ok:
        return 1

    rows = load_spectrum()
    nu = [w * CM for w, _, _, _ in rows]          # cm^-1 -> Hz
    I = [v * MJS for _, v, _, _ in rows]           # MJy/sr -> SI
    sigma = [s * KJS for _, _, _, s in rows]      # kJy/sr -> SI

    print("Rule (CLAIMS.md, fixed before this recorded run):")
    print("  C1  fit I = A*B(nu,T) by weighted least squares; PASS iff |T - 2.725| <= 0.005 K")
    print("  C2  chi2/dof of that fit <= 2 (the spectrum is a blackbody within the errors)")
    print("  C3  published residual column (col 3) against its errors (col 4): chi2/dof <= 2")

    T, sT, A, sA, chi2, dof = fit_temperature(nu, I, sigma)
    c1 = verdict(T, T_PAPER, T_TOL)
    c2 = chi2 / dof <= CHI2_MAX
    print("Fits (43 points, 2.27-21.33 cm^-1):")
    print("  C1  T = %.6f K +/- %.6f (1 sigma)  A = %.6g +/- %.3g  |T-2.725| = %.6f  %s"
          % (T, sT, A, sA, abs(T - T_PAPER), "PASS" if c1 else "FAIL"))
    print("  C2  chi2 = %.2f / %d dof = %.3f  %s"
          % (chi2, dof, chi2 / dof, "PASS" if c2 else "FAIL"))
    rchi2, rdof = residual_chi2(rows)
    c3 = rchi2 / rdof <= CHI2_MAX
    print("  C3  residuals: chi2 = %.2f / %d dof = %.3f  %s"
          % (rchi2, rdof, rchi2 / rdof, "PASS" if c3 else "FAIL"))

    # Controls. Both are exact identities of the weighted Planck fit, not luck:
    #   B(a*nu, a*T) = a^3 * B(nu, T)   and   the amplitude A absorbs any scale factor.
    T_pc, _, _, _, chi2_pc, _ = fit_temperature(nu, [PC_INT_SCALE * i for i in I], sigma)
    T_nc, _, _, _, chi2_nc, _ = fit_temperature([NC_FREQ_SCALE * v for v in nu], I, sigma)
    pc = verdict(T_pc, T_PAPER, T_TOL)
    nc = verdict(T_nc, T_PAPER, T_TOL)
    print("Controls (exact identities of the fit):")
    print("  PC-1 every intensity x%.0f: T = %.6f K  %s (T must not move)"
          % (PC_INT_SCALE, T_pc, "PASS" if pc else "FAIL"))
    print("  NC-1 every frequency x%.2f: T = %.6f K  %s (T must scale by %.2f)"
          % (NC_FREQ_SCALE, T_nc, "PASS" if nc else "FAIL", NC_FREQ_SCALE))

    if control:
        flipped = pc and not nc
        print("CONTROL: %s (positive control passes, negative control fails)"
              % ("FLIP OK" if flipped else "FLIP FAILED"))
        return 0 if flipped else 1

    if not (c1 and c2 and c3):
        print("VERDICT: the released spectrum does NOT meet the pre-registered rule: "
              "C1 %s, C2 %s, C3 %s" % tuple("PASS" if c else "FAIL" for c in (c1, c2, c3)))
        return 1
    print("VERDICT: the released FIRAS monopole spectrum is a blackbody at "
          "T = %.6f K, consistent with" % T)
    print("         the paper's 2.725 K (1996: 2.728 +/- 0.004 K, 95%); residuals are "
          "consistent with zero.")
    print("Scope: this checks the released spectrum product (Table 4), not the raw "
          "interferograms; a match is evidence, not proof.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
