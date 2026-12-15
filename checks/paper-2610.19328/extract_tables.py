#!/usr/bin/env python3
"""Extract Tables 4-6 from the saved arXiv HTML text of 2610.19328 into CSVs.

Usage: python3 extract_tables.py <saved-text-of-https://arxiv.org/html/2610.19328>
The saved page is not stored here; the CSVs it produced are in paper-tables/ and pinned in CLAIMS.md.
"""
import csv
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(__file__).parent / "paper-tables"
OUT.mkdir(exist_ok=True)

lines = [l.strip() for l in SRC.read_text(errors="ignore").splitlines()]
lines = [l for l in lines if l]


def block(start_pat, end_pat):
    s = next(i for i, l in enumerate(lines) if re.match(start_pat, l))
    e = next(i for i in range(s + 1, len(lines)) if re.match(end_pat, lines[i]))
    return lines[s + 1:e]


NUM = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")

# ---- Table 4: planet, t0, e_t0, P, e_P, N, BIC ----
b = block(r"^Table 4: Linear Ephemerides", r"^Note\. ?\u2014")
rows4 = []
i = 0
while i < len(b):
    if not NUM.match(b[i]) and i + 6 < len(b) and all(NUM.match(x) for x in b[i + 1:i + 7]):
        rows4.append([b[i]] + b[i + 1:i + 7])
        i += 7
    else:
        i += 1
with open(OUT / "table4.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["planet", "t0_bjd", "t0_err", "period_d", "period_err", "N", "BIC"])
    w.writerows(rows4)
print("table4 rows:", len(rows4))

# ---- Table 5: quadratic candidates ----
b = block(r"^Table 5: Long-term TTV", r"^Note\. ?\u2014")
rows5 = []
i = 0
while i < len(b):
    # row = planet, [dataset], t0, e_t0, P, e_P, Pdot, e_Pdot, N, BIC, Pdot/sig, dBIC
    if b[i].startswith("HAT") or b[i].startswith("HATS") or (b[i] == "No ground" and rows5):
        if b[i] == "No ground":
            planet = rows5[-1][0]
        else:
            planet = b[i]
        ds = ""
        j = i + 1
        if not NUM.match(b[j]):
            ds = b[j]
            j += 1
        if planet == rows5[-1][0] if rows5 else False:
            ds = "No ground"
        vals = []
        while j < len(b) and NUM.match(b[j]) and len(vals) < 10:
            vals.append(b[j])
            j += 1
        rows5.append([planet, ds] + vals)
        i = j
    else:
        i += 1
with open(OUT / "table5.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["planet", "dataset", "t0", "t0_err", "P", "P_err", "Pdot_ms_yr", "Pdot_err", "N", "BIC", "Pdot_sig", "dBIC"])
    w.writerows(rows5)
print("table5 rows:", len(rows5))

# ---- Table 6: sine candidates ----
b = block(r"^Table 6: Fitting Parameters for Short-term", r"^Note\. ?\u2014")
rows6 = []
i = 0
while i < len(b):
    if b[i].startswith(("HAT", "WASP", "HD")) or (b[i] == "No ground" and rows6):
        if b[i] == "No ground":
            planet = rows6[-1][0]
        else:
            planet = b[i]
        ds = ""
        j = i + 1
        if not NUM.match(b[j]):
            ds = b[j]
            j += 1
        if planet == rows6[-1][0] if rows6 else False:
            ds = "No ground"
        vals = []
        while j < len(b) and NUM.match(b[j]) and len(vals) < 12:
            vals.append(b[j])
            j += 1
        rows6.append([planet, ds] + vals)
        i = j
    else:
        i += 1
with open(OUT / "table6.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["planet", "dataset", "t0", "t0_err", "P", "P_err", "Pttv_epoch", "Pttv_err", "phase", "phase_err", "A_ttv_s", "A_err", "N", "BIC", "A_sig", "dBIC"])
    w.writerows(rows6)
print("table6 rows:", len(rows6))
