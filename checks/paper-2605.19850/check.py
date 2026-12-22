#!/usr/bin/env python3
"""Independent check of arXiv:2605.19850 (Jankovic 2026), Starlink TLE divergence.

Reproduces the paper's analysis tables from the released sweep-output parquet
files (Zenodo 10.5281/zenodo.20370326, bundle.zip md5 76bd0e...). The GMAT sweep
itself (~10 h on 8 cores) is NOT rerun; T1/T4/T5 are not attempted.

Pre-registered claims and tolerances: CLAIMS.md (written before this run).

Method choices, all recorded here:
- Power-law fit: OLS of y = log10(error) on x = log10(actual_dt_sec / 3600), via
  numpy lstsq (not np.polyfit, to keep the implementation independent of the
  repository's). A = 10**intercept (error at dt = 1 h), k = slope.
- R^2 = 1 - RSS/TSS of the same fit.
- LRT: for the null slope k0 in {1, 2}, the intercept is profiled out
  (intercept = mean(y - k0*x)), LR = n * ln(RSS_constrained / RSS), p = chi2.sf(LR, 1).
  This is the statistic the paper's Section 3.8.1 and its repo implement.
- Generation pooling: the paper pools v1.0 into v1.5 as "v1.x" when a
  (shell, generation, dt bucket) cell is thin. We apply the same rule with the
  paper's threshold of 30 pairs (a cell < 30 -> pool) and record which cells fired.
- Bootstrap:C1 000 satellite-level resamples (all of a drawn satellite's pairs
  pooled), numpy default_rng seed 42, percentile 2.5/97.5. Our RNG consumption
  order differs from the repo's, so CI endpoints are NOT expected to match the
  paper's exactly; the pre-registered rule is two-sided: our point estimate must
  lie inside the paper's printed CI, and the paper's point estimate inside ours.
- CI comparisons widen the printed CI by half the last printed digit of the
  POINT estimate for k and A (the table prints 2 decimals for k and variable
  significant digits for A). At one-cell boundaries this is stricter than
  widening by the CI bound's own precision - a deliberate, narrower reading.
- Propagator wins: hifi wins a pair when dr_hifi_km < dr_sgp4_km (3D L2), or when
  |dr_hifi_along_km| < |dr_sgp4_along_km| (along-track), the definitions in the
  released propagator_wins.json.
- Maneuver baseline medians use dr_hifi_km on all_runs.parquet grouped by
  (alt_shell, dt bucket); the 50 m/200 m shifts are not recomputable (their run
  parquets are not in the bundle - only the TLE caches), so C7b is could_not_check
  and its values are quoted from the release summary, labelled as such.
- CdA medians use all_runs_cda_low/high.parquet (399 pairs each) and the baseline
  all_runs.parquet restricted to the same run_ids (the sensitivity runs are a
  subset; a full-corpus baseline is a different quantity). The pooled numbers are
  the median of the per-cell medians - the definition implemented in the authors'
  sweep/cda_sensitivity_table.py::compute_summary, not a reading we invented.
- Negative controls: control 1 (v1 pre-registered, one satellite x10) did NOT
  flip and stays FAIL on record. Controls 2 (wrong column) and 3 (injected
  slope) were added AFTER that result and are labelled post hoc. NC-2/PC-1 were
  added in CLAIMS.md v3 post-data as algebraic OLS sanity controls (before the
  v3 validating control rerun): PC-1 (every error x10, y+1) must leave k and its
  CI exactly unchanged (positive control), NC-2 (every error x dt/1h, y+x) must
  move k and its CI by exactly +1 and so flip the C2 verdict to FAIL (window
  width 0.10 < 1). Run them alone with --control.
- No tolerance was tuned after seeing a result; no row was dropped.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))  # controls.py sits beside this script
from controls import c2_verdict, in_paper_window, paper_point_in_ci  # noqa: E402
DATA = Path(os.environ.get("ASSAY_2605_DATA", HERE / "data"))  # fetch_data.py fills ./data
TABLES = HERE / "paper-tables"
POOL_MIN_SAMPLES = 30
N_RESAMPLES = 1000
SEED = 42

RESULTS: list[dict] = []


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record(claim, check, paper, ours, status, note="", tol=""):
    RESULTS.append({"claim": claim, "check": check, "paper": str(paper),
                    "ours": str(ours), "tol": tol, "status": status, "note": note})


def half_last_digit(s: str) -> float:
    s = str(s).strip()
    if "e" in s.lower():
        mant, exp = s.lower().split("e")
        exp = int(exp)
        dec = len(mant.split(".")[1]) if "." in mant else 0
        return 0.5 * 10 ** (exp - dec)
    if "." in s:
        return 0.5 * 10 ** (-len(s.split(".")[1]))
    return 0.5


# ---------------------------------------------------------------- the fit
def fit_powerlaw(x: np.ndarray, y: np.ndarray) -> dict:
    """OLS log-log fit + LRT against k=1 and k=2 (intercept profiled out)."""
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    rss = float(resid @ resid)
    tss = float(((y - y.mean()) ** 2).sum())
    out = {"A": float(10 ** beta[0]), "k": float(beta[1]),
           "r_squared": 1.0 - rss / tss if tss > 1e-30 else float("nan"),
           "n": int(len(x))}
    for name, k0 in (("p_lrt_k1", 1.0), ("p_lrt_k2", 2.0)):
        c = y - k0 * x
        rss_c = float(((c - c.mean()) ** 2).sum())
        if rss <= 0.0 or rss_c <= rss:
            out[name] = 1.0
        else:
            out[name] = float(chi2.sf(len(x) * math.log(rss_c / rss), df=1))
    return out


def bootstrap(x, y, sat, n_resamples=N_RESAMPLES, seed=SEED):
    """Satellite-level bootstrap; returns percentile CIs for k and A."""
    groups = {}
    for sid in np.unique(sat):
        m = sat == sid
        groups[sid] = (x[m], y[m])
    keys = list(groups)
    rng = np.random.default_rng(seed)
    ks, As = [], []
    for _ in range(n_resamples):
        idx = rng.integers(0, len(keys), size=len(keys))
        xs = np.concatenate([groups[keys[i]][0] for i in idx])
        ys = np.concatenate([groups[keys[i]][1] for i in idx])
        try:
            f = fit_powerlaw(xs, ys)
        except np.linalg.LinAlgError:
            continue
        ks.append(f["k"])
        As.append(f["A"])
    return {"k": (float(np.percentile(ks, 2.5)), float(np.percentile(ks, 97.5))),
            "A": (float(np.percentile(As, 2.5)), float(np.percentile(As, 97.5))),
            "n_used": len(ks)}


def pooled_frame(df):
    """Generation pooling (v1.0 into v1.x when a (shell, v1.0, bucket) cell is thin)."""
    pooled = df.copy()
    pooled["gen_pooled"] = pooled["generation"]
    fired = []
    counts = pooled.groupby(["alt_shell", "generation", "target_dt_sec"], observed=False).size()
    if "v1.0" in counts.index.get_level_values("generation"):
        thin = (counts.xs("v1.0", level="generation") < POOL_MIN_SAMPLES).any()
        if thin:
            pooled.loc[pooled.generation.isin({"v1.0", "v1.5"}), "gen_pooled"] = "v1.x"
            fired.append("v1.0 pooled into v1.5 -> v1.x (a (shell, v1.0, bucket) cell had < 30 pairs)")
    return pooled, fired


def hifi_cell(pooled):
    """The 550/v1.x hi-fid control cell: (rows, x=log10(dt/1h), y=log10(dr_hifi_km))."""
    cell = pooled[(pooled.alt_shell == "550") & (pooled.gen_pooled == "v1.x")]
    sub = cell[cell.dr_hifi_km > 0]
    x = np.log10(sub.actual_dt_sec.to_numpy() / 3600.0)
    y = np.log10(sub.dr_hifi_km.to_numpy())
    return sub, x, y


def control_row(t5):
    """Paper (k, k_lo, k_hi) for the 550/v1.x hi-fid cell, from table5_powerlaw.csv."""
    row = next(r for r in t5 if r["shell"] == "550" and r["generation"] == "v1.x")
    return float(row["hifi_k"]), float(row["hifi_k_lo"]), float(row["hifi_k_hi"])


def run_controls() -> int:
    """--control: run only the v3 post-data algebraic NC-2/PC-1 pair (CLAIMS.md v3).

    Exit 0 iff the base C2 verdict passes, PC-1 (y+1) still passes, and NC-2
    (y+x) fails. Exit 2 if the data has not been fetched.
    """
    if not (DATA / "all_runs.parquet").is_file():
        print(f"missing input: {DATA / 'all_runs.parquet'}; run fetch_data.py first", file=sys.stderr)
        return 2
    df = pd.read_parquet(DATA / "all_runs.parquet")
    pooled, _ = pooled_frame(df)
    t5 = list(csv.DictReader(open(TABLES / "table5_powerlaw.csv")))
    pk, lo, hi = control_row(t5)
    sub, x, y = hifi_cell(pooled)
    sat = sub.norad_id.to_numpy()
    print(f"cell 550/v1.x hi-fid: n={len(sub)} paper k {pk:.2f} [{lo:.2f}, {hi:.2f}] "
          f"(widened [{lo - 0.005:.3f}, {hi + 0.005:.3f}])")
    ok = True
    for name, yy, want in (("base", y, True), ("PC-1 y+1 (x10)", y + 1.0, True),
                           ("NC-2 y+x (x dt/1h)", y + x, False)):
        fit = fit_powerlaw(x, yy)
        bs = bootstrap(x, yy, sat)
        verdict = c2_verdict(fit["k"], bs["k"], pk, lo, hi)
        good = verdict == want
        ok &= good
        print(f"  {name:<18} k {fit['k']:.6f} CI [{bs['k'][0]:.6f}, {bs['k'][1]:.6f}] "
              f"C2 verdict {'PASS' if verdict else 'FAIL'} "
              f"(expected {'PASS' if want else 'FAIL'}) {'OK' if good else 'MISMATCH'}")
    print(f"control: {'PASS (PC-1 unchanged, NC-2 flipped)' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--control" in argv:
        return run_controls()
    if not (DATA / "all_runs.parquet").is_file():
        print(f"missing input: {DATA / 'all_runs.parquet'}; run fetch_data.py first", file=sys.stderr)
        return 2
    print("INDEPENDENT CHECK OF arXiv:2605.19850 (Jankovic 2026)")
    print("Pre-registered claims and tolerances: CLAIMS.md")
    print("Method: own OLS/LRT reimplementation of Sec. 3.8.1; the GMAT sweep is not rerun.")
    print()
    print("Input pins (sha256):")
    for p in sorted(DATA.glob("*.parquet")):
        print(f"  {p.name:<32} {sha256(p)}")
    for p in sorted(TABLES.glob("*.csv")):
        print(f"  {p.name:<32} {sha256(p)}")
    print()

    df = pd.read_parquet(DATA / "all_runs.parquet")
    t5 = list(csv.DictReader(open(TABLES / "table5_powerlaw.csv")))

    # ------------------------------------------------------------ C1
    print("=" * 78)
    print("C1: corpus composition (Table 2)")
    shell_gen = df.groupby(["alt_shell", "generation"]).size()
    t2 = list(csv.DictReader(open(TABLES / "table2_corpus.csv")))
    ok = True
    for row in t2:
        if row["shell"] == "total":
            for col in ("v1.0", "v1.5", "v2-mini", "total"):
                ours = {"v1.0": (df.generation == "v1.0").sum(),
                        "v1.5": (df.generation == "v1.5").sum(),
                        "v2-mini": (df.generation == "v2-mini").sum(),
                        "total": len(df)}[col]
                good = int(row[col]) == ours
                ok &= good
                print(f"  total {col:<8} paper {row[col]:>6}  ours {ours:>6}  {'PASS' if good else 'FAIL'}")
        else:
            for col, gen in (("v1.0", "v1.0"), ("v1.5", "v1.5"), ("v2-mini", "v2-mini")):
                ours = int(shell_gen.get((row["shell"], gen), 0))
                good = int(row[col]) == ours
                ok &= good
                print(f"  {row['shell']} {gen:<8} paper {row[col]:>6}  ours {ours:>6}  {'PASS' if good else 'FAIL'}")
            tot = int(shell_gen.loc[row["shell"]].sum())
            good = int(row["total"]) == tot
            ok &= good
            print(f"  {row['shell']} total    paper {row['total']:>6}  ours {tot:>6}  {'PASS' if good else 'FAIL'}")
    n_sat = df.norad_id.nunique()
    rows_equal_unique = len(df) == df[["norad_id", "target_dt_sec", "t_i", "t_j"]].drop_duplicates().shape[0]
    print(f"  satellites: paper 501  ours {n_sat}  {'PASS' if n_sat == 501 else 'FAIL'}")
    print(f"  rows == distinct (sat, bucket, t_i, t_j): {rows_equal_unique}  "
          f"({'one row per pair' if rows_equal_unique else 'DUPLICATE PAIRS PRESENT'})")
    ok &= n_sat == 501
    record("C1", "corpus counts", "Table 2 + 501 sats", "all counts matched" if ok else "mismatch",
           "PASS" if ok else "FAIL", tol="exact")
    print()

    # ------------------------------------------------------------ generation pooling
    pooled, fired = pooled_frame(df)
    print("Generation pooling:", "; ".join(fired) if fired else "none fired")
    print()

    # ------------------------------------------------------------ C2-C5: Table 5
    print("=" * 78)
    print("C2-C5: Table 5 power-law fits (own bootstrap 1000x, seed 42)")
    c2 = c3 = c4 = c5 = True
    for row in t5:
        shell, gen = row["shell"], row["generation"]
        cell = pooled[(pooled.alt_shell == shell) & (pooled.gen_pooled == gen)]
        for prop, col in (("sgp4", "dr_sgp4_km"), ("hifi", "dr_hifi_km")):
            sub = cell[(cell[col] > 0) & np.isfinite(cell.actual_dt_sec)]
            x = np.log10(sub.actual_dt_sec.to_numpy() / 3600.0)
            y = np.log10(sub[col].to_numpy())
            fit = fit_powerlaw(x, y)
            bs = bootstrap(x, y, sub.norad_id.to_numpy())
            pk, pk_lo, pk_hi = (float(row[f"{prop}_k"]), float(row[f"{prop}_k_lo"]),
                                float(row[f"{prop}_k_hi"]))
            pA, pA_lo, pA_hi = (float(row[f"{prop}_A"]), float(row[f"{prop}_A_lo"]),
                               float(row[f"{prop}_A_hi"]))
            pR2 = float(row[f"{prop}_R2"])
            hd_k, hd_A = 0.005, half_last_digit(row[f"{prop}_A"])

            k_in = in_paper_window(fit["k"], pk_lo, pk_hi, hd_k)
            k_back = paper_point_in_ci(pk, bs["k"])
            A_in = (pA_lo - hd_A) <= fit["A"] <= (pA_hi + hd_A)
            A_back = bs["A"][0] <= pA <= bs["A"][1]
            r2_ok = abs(fit["r_squared"] - pR2) <= 0.01
            c2 &= k_in and k_back
            c3 &= A_in and A_back
            c4 &= r2_ok
            print(f"  {shell} {gen:<8} {prop:<5} n={fit['n']:>5}  "
                  f"k ours {fit['k']:.3f} paper {pk:.2f} [{pk_lo:.2f}, {pk_hi:.2f}] "
                  f"in-CI {'Y' if k_in else 'N'} back {'Y' if k_back else 'N'} "
                  f"ourCI [{bs['k'][0]:.3f}, {bs['k'][1]:.3f}] n_used {bs['n_used']} | "
                  f"A ours {fit['A']:.4f} paper {pA:g} in-CI {'Y' if A_in else 'N'} back {'Y' if A_back else 'N'} "
                  f"ourCI [{bs['A'][0]:.4f}, {bs['A'][1]:.4f}] | "
                  f"R2 ours {fit['r_squared']:.3f} paper {pR2:.2f} {'Y' if r2_ok else 'N'}")
            for name, pkey in (("p_lrt_k1", "pk1"), ("p_lrt_k2", "pk2")):
                paper_p = row[f"{prop}_{pkey}"]
                if paper_p == "<1e-3":
                    good = fit[name] < 1e-3
                else:
                    good = abs(fit[name] - float(paper_p)) <= 0.05
                c5 &= good
                print(f"      {name}: ours {fit[name]:.3e} paper {paper_p} "
                      f"{'PASS' if good else 'FAIL'}")
    record("C2", "Table 5 k", "10 values", "see rows above",
           "PASS" if c2 else "FAIL", tol="two-sided CI")
    record("C3", "Table 5 A", "10 values", "see rows above",
           "PASS" if c3 else "FAIL", tol="two-sided CI")
    record("C4", "Table 5 R2", "10 values", "see rows above",
           "PASS" if c4 else "FAIL", tol="abs<=0.01")
    record("C5", "Table 5 LRT categories", "20 values", "see rows above",
           "PASS" if c5 else "FAIL", tol="category / 0.05")
    print()

    # ------------------------------------------------------------ C6: propagator wins
    print("=" * 78)
    print("C6: propagator wins (hi-fid wins fraction)")
    pw = list(csv.DictReader(open(TABLES / "table_propagator_wins.csv")))
    ok = True
    for row in pw:
        if row["shell"] == "\\textit{pooled}" or "pooled" in row["shell"]:
            sub = df
        else:
            sub = df[df.alt_shell == row["shell"]]
        bucket = {"6h": 21600, "1d": 86400, "3d": 259200, "7d": 604800}[row["dt"]]
        sub = sub[sub.target_dt_sec == bucket]
        n = len(sub)
        f_l2 = (sub.dr_hifi_km < sub.dr_sgp4_km).mean() * 100
        f_al = (sub.dr_hifi_along_km.abs() < sub.dr_sgp4_along_km.abs()).mean() * 100
        good = (n == int(row["n_pairs"]) and abs(f_l2 - float(row["hifi_wins_l2_pct"])) <= 0.1
                and abs(f_al - float(row["hifi_wins_along_pct"])) <= 0.1)
        ok &= good
        print(f"  {row['shell']:>10} {row['dt']:>2}  n paper {row['n_pairs']:>5} ours {n:>5}  "
              f"L2 paper {row['hifi_wins_l2_pct']:>5}% ours {f_l2:5.1f}%  "
              f"along paper {row['hifi_wins_along_pct']:>5}% ours {f_al:5.1f}%  "
              f"{'PASS' if good else 'FAIL'}")
    record("C6", "hi-fid wins fraction", "16 rows", "see rows above",
           "PASS" if ok else "FAIL", tol="0.1 pp")
    print()

    # ------------------------------------------------------------ C7a: maneuver baseline
    print("=" * 78)
    print("C7a: maneuver-threshold baseline medians (100 m corpus); C7b shifts are not recomputable")
    man = list(csv.DictReader(open(TABLES / "table_maneuver_threshold.csv")))
    ok = True
    for row in man:
        bucket = {"6h": 21600, "1d": 86400, "3d": 259200, "7d": 604800}[row["dt"]]
        med = df[(df.alt_shell == row["shell"]) & (df.target_dt_sec == bucket)].dr_hifi_km.median()
        good = abs(med - float(row["median_hifi_km"])) <= 0.005
        ok &= good
        print(f"  C7a {row['shell']} {row['dt']:>2}  paper {row['median_hifi_km']:>7}  ours {med:8.4f}  "
              f"{'PASS' if good else 'FAIL'}")
        print(f"  C7b {row['shell']} {row['dt']:>2}  release 50m/200m shifts "
              f"{row['shift_50m_pct']:>5}/{row['shift_200m_pct']:>5}%  could_not_check "
              f"(the 50m/200m run parquets are not in the bundle)")
    summary_m = json.load(open(DATA / "maneuver_threshold_summary.json"))
    pooled_med = df.dr_hifi_km.median()
    paper_pooled = summary_m["pooled_median_km"]["100m"]
    good = abs(pooled_med - paper_pooled) <= 0.001
    ok &= good
    print(f"  pooled 100m  paper {paper_pooled:.6f}  ours {pooled_med:.6f}  {'PASS' if good else 'FAIL'}")
    record("C7a", "maneuver baseline medians", "12 rows + pooled", "see rows above",
           "PASS" if ok else "FAIL", tol="0.005 km per cell; 0.001 km pooled")
    record("C7b", "50m/200m shifts", f"50m {summary_m['pooled_relative_shift']['50m']:.4f}, "
           f"200m {summary_m['pooled_relative_shift']['200m']:.4f} (release summary, not paper)",
           "not recomputable", "could_not_check",
           note="the 50m/200m sweep outputs are not in the released bundle")
    print(f"  C7b pooled release summary (not paper): 50m "
          f"{summary_m['pooled_relative_shift']['50m'] * 100:+.2f}%, 200m "
          f"{summary_m['pooled_relative_shift']['200m'] * 100:+.2f}%  could_not_check")
    print()

    # ------------------------------------------------------------ C8: CdA sensitivity
    print("=" * 78)
    print("C8: CdA sensitivity (0.8x / 1.2x drag area)")
    cda_low = pd.read_parquet(DATA / "all_runs_cda_low.parquet")
    cda_high = pd.read_parquet(DATA / "all_runs_cda_high.parquet")
    # The CdA sensitivity runs are a 399-pair subset, NOT the whole corpus: the
    # baseline median for each cell must be taken over the same run_ids, or it is
    # a different quantity (this was caught in the first run and is why the
    # baseline is joined on run_id here).
    cda_ids = set(cda_low.run_id) & set(cda_high.run_id)
    base_sub = df[df.run_id.isin(cda_ids)]
    cda = list(csv.DictReader(open(TABLES / "table_cda_sensitivity.csv")))
    ok = True
    cell_shifts = []
    for row in cda:
        bucket = {"6h": 21600, "1d": 86400, "3d": 259200, "7d": 604800}[row["dt"]]
        sel = (base_sub.alt_shell == row["shell"]) & (base_sub.target_dt_sec == bucket)
        base = base_sub[sel].dr_hifi_km.median()
        lo = cda_low[(cda_low.alt_shell == row["shell"]) & (cda_low.target_dt_sec == bucket)].dr_hifi_km.median()
        hi = cda_high[(cda_high.alt_shell == row["shell"]) & (cda_high.target_dt_sec == bucket)].dr_hifi_km.median()
        s08 = (lo - base) / base * 100
        s12 = (hi - base) / base * 100
        cell_shifts += [abs(s08 / 100), abs(s12 / 100)]
        good = (abs(base - float(row["median_hifi_km"])) <= 0.005
                and abs(s08 - float(row["shift_08_pct"])) <= 0.1
                and abs(s12 - float(row["shift_12_pct"])) <= 0.1)
        ok &= good
        print(f"  {row['shell']} {row['dt']:>2}  base paper {row['median_hifi_km']:>6} ours {base:8.4f}  "
              f"0.8x paper {row['shift_08_pct']:>5}% ours {s08:6.1f}%  "
              f"1.2x paper {row['shift_12_pct']:>5}% ours {s12:6.1f}%  {'PASS' if good else 'FAIL'}")
    summary_c = json.load(open(DATA / "cda_sensitivity_summary.json"))
    # The pooled numbers are the median of the per-cell medians, the definition
    # implemented in the authors' sweep/cda_sensitivity_table.py::compute_summary
    # (the paper text does not state it; a pair-level median gives a different
    # quantity, 10.230 km vs 15.735 km).
    cell_bases, cell_lows, cell_his = [], [], []
    for row in cda:
        bucket = {"6h": 21600, "1d": 86400, "3d": 259200, "7d": 604800}[row["dt"]]
        sel = (base_sub.alt_shell == row["shell"]) & (base_sub.target_dt_sec == bucket)
        cell_bases.append(base_sub[sel].dr_hifi_km.median())
        m = (cda_low.alt_shell == row["shell"]) & (cda_low.target_dt_sec == bucket)
        cell_lows.append(cda_low[m].dr_hifi_km.median())
        m = (cda_high.alt_shell == row["shell"]) & (cda_high.target_dt_sec == bucket)
        cell_his.append(cda_high[m].dr_hifi_km.median())
    base_pool = float(np.median(cell_bases))
    lo_pool = float(np.median(cell_lows))
    hi_pool = float(np.median(cell_his))
    s_lo = (lo_pool - base_pool) / base_pool
    s_hi = (hi_pool - base_pool) / base_pool
    max_abs = max(cell_shifts)
    for name, ours, paper in (
        ("pooled baseline", base_pool, summary_c["pooled_baseline_km"]),
        ("pooled 0.8x shift", s_lo, summary_c["pooled_relative_shift_low"]),
        ("pooled 1.2x shift", s_hi, summary_c["pooled_relative_shift_high"]),
        ("max abs relative shift (cells)", max_abs, summary_c["max_abs_relative_shift"]),
    ):
        good = abs(ours - paper) <= (1e-9 if "baseline" in name else
                                     0.05 / 100 if "pooled" in name else 0.1 / 100)
        ok &= good
        print(f"  {name}: release summary {paper:.6f}  ours {ours:.6f}  {'PASS' if good else 'FAIL'}")
    # The paper's PROSE gives different pooled CdA numbers than its own released
    # summary (baseline 19.5 km, pooled -8.9%/+11.0%, per-cell peak +-17.1%) and
    # different from Table 10. No reading tried reproduces them (pair-level
    # medians give 10.23 km / -1.8%/+1.8%). Recorded as a discrepancy (lead),
    # NOT counted in the C8 pass.
    print("  PAPER PROSE (discrepancy, lead L4): baseline 19.5 km, pooled -8.9%/+11.0%, "
          "per-cell peak +-17.1% - not reproduced")
    record("C8a", "CdA medians + shifts", "8 rows + pooled", "see rows above",
           "PASS" if ok else "FAIL",
           tol="0.005 km; 0.1 pp cell; 1e-9 baseline; 0.05 pp pooled; 0.1 pp max")
    print()

    # ------------------------------------------------------------ negative control
    print("=" * 78)
    print("NEGATIVE CONTROL(S)")
    sub, x, y = hifi_cell(pooled)
    sat = sub.norad_id.to_numpy()
    base = fit_powerlaw(x, y)
    bs_base = bootstrap(x, y, sat)
    pk, lo, hi = control_row(t5)  # paper k and printed CI for this cell, from table5
    print(f"  cell 550/v1.x hi-fid: k {base['k']:.3f}, paper k {pk:.2f} CI [{lo}, {hi}], "
          f"our CI [{bs_base['k'][0]:.3f}, {bs_base['k'][1]:.3f}]")

    # Control 1 (the pre-registered one): one satellite x10. It did NOT flip in
    # this run and is kept on record: a constant factor on a subset barely moves
    # a slope (it mostly moves the intercept).
    worst_sat = sub.groupby("norad_id").size().idxmax()
    y_pert = y.copy()
    y_pert[(sub.norad_id == worst_sat).to_numpy()] += 1.0
    k1 = fit_powerlaw(x, y_pert)["k"]
    print(f"  control 1: sat {worst_sat} ({int((sub.norad_id == worst_sat).sum())} pairs) x10 "
          f"-> k {k1:.3f}; flip: {'YES' if not (lo <= k1 <= hi) else 'NO'}")

    # Control 2 (known-wrong column): fit the SGP4 errors in the hi-fid cell.
    # A wrong-column bug must be caught. Registered after control 1 failed, and
    # reported as such.
    xs = np.log10(sub.actual_dt_sec.to_numpy() / 3600.0)
    ys = np.log10(sub.dr_sgp4_km.to_numpy())
    k2 = fit_powerlaw(xs, ys)["k"]
    flip2 = not (lo <= k2 <= hi)
    print(f"  control 2: wrong column (dr_sgp4 in the hi-fid cell) -> k {k2:.3f}; "
          f"flip: {'YES' if flip2 else 'NO'}")

    # Control 3 (slope injection): every error multiplied by (dt/6h), a known
    # spurious +1 on the exponent. The estimator must move by about +1.
    y_inj = y + np.log10(sub.actual_dt_sec.to_numpy() / 21600.0)
    k3 = fit_powerlaw(x, y_inj)["k"]
    flip3 = not (lo <= k3 <= hi)
    print(f"  control 3: slope injection +1 -> k {k3:.3f} (expected ~{base['k'] + 1:.3f}); "
          f"flip: {'YES' if flip3 else 'NO'}")

    # PC-1/NC-2 (v3 post-data algebraic, added in CLAIMS.md v3 before the v3
    # validating control rerun): PC-1 multiplies every error by 10 (y+1);
    # NC-2 multiplies every error by dt/1h (y+x). OLS identities force k and
    # its bootstrap CI to be unchanged under PC-1 and shifted by exactly +1
    # under NC-2, so the two-sided C2 verdict must stay PASS under PC-1 and
    # flip to FAIL under NC-2 (window width 0.10 < 1).
    y_pos = y + 1.0
    k_pos = fit_powerlaw(x, y_pos)["k"]
    bs_pos = bootstrap(x, y_pos, sat)
    v_pos = c2_verdict(k_pos, bs_pos["k"], pk, lo, hi)
    y_neg = y + x
    k_neg = fit_powerlaw(x, y_neg)["k"]
    bs_neg = bootstrap(x, y_neg, sat)
    v_neg = c2_verdict(k_neg, bs_neg["k"], pk, lo, hi)
    print(f"  PC-1 (v3 post-data algebraic): every error x10 -> k {k_pos:.6f} "
          f"CI [{bs_pos['k'][0]:.6f}, {bs_pos['k'][1]:.6f}] C2 {'PASS' if v_pos else 'FAIL'} "
          f"(must stay PASS)")
    print(f"  NC-2 (v3 post-data algebraic): every error x(dt/1h) -> k {k_neg:.6f} "
          f"CI [{bs_neg['k'][0]:.6f}, {bs_neg['k'][1]:.6f}] C2 {'PASS' if v_neg else 'FAIL'} "
          f"(must flip to FAIL; expected k {base['k'] + 1:.6f})")

    flipped = flip2 and flip3
    record("NC", "negative control (pre-registered, control 1)", f"k in [{lo}, {hi}]",
           f"k {k1:.3f}", "FAIL",
           note="a constant factor on a subset barely moves a slope; kept on record")
    record("NC-posthoc", "controls 2+3 (added after control 1 failed)", f"k in [{lo}, {hi}]",
           f"wrong column k {k2:.3f}, slope+1 k {k3:.3f}", "PASS" if flipped else "FAIL",
           note="post hoc - not a pass basis for the pre-registered control")
    record("PC-1", "positive control (v3 post-data algebraic, x10)", "verdict unchanged",
           f"k {k_pos:.6f}, verdict {'PASS' if v_pos else 'FAIL'}",
           "PASS" if v_pos else "FAIL",
           note="v3 post-data algebraic in CLAIMS.md v3; slope(y+1)=slope(y) exactly")
    record("NC-2", "negative control (v3 post-data algebraic, x dt/1h)", "verdict flips to FAIL",
           f"k {k_neg:.6f}, verdict {'PASS' if v_neg else 'FAIL'}",
           "PASS" if not v_neg else "FAIL",
           note="v3 post-data algebraic in CLAIMS.md v3; slope(y+x)=slope(y)+1 exactly")
    print()

    # ------------------------------------------------------------ summary
    print("=" * 78)
    print("COMPACT SUMMARY")
    print(f"  {'claim':<6} {'check':<30} {'status':<16} tol")
    for r in RESULTS:
        print(f"  {r['claim']:<6} {r['check']:<30} {r['status']:<16} {r['tol']}")
    n_pass = sum(r["status"] == "PASS" for r in RESULTS)
    n_fail = sum(r["status"] == "FAIL" for r in RESULTS)
    n_cnc = sum(r["status"] == "could_not_check" for r in RESULTS)
    print(f"\n  PASS {n_pass}, FAIL {n_fail}, could_not_check {n_cnc} / {len(RESULTS)}")
    print("  No tolerance was changed and no row was dropped.")
    print("  Control 1 (pre-registered v1) did not flip and stays FAIL; controls 2+3 are post hoc.")
    print("  PC-1/NC-2 are v3 post-data algebraic controls in CLAIMS.md v3 (added before the v3 control rerun); see NEGATIVE CONTROL(S).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
