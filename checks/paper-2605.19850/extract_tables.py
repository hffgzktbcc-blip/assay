#!/usr/bin/env python3
"""Extract the paper's tables from the manuscript LaTeX fragments into CSVs.

Sources (in <repo>/src/tex/tables): tab_powerlaw.tex, tab_propagator_wins.tex,
tab_cda_sensitivity.tex, tab_maneuver_threshold.tex.
Table 2 (corpus composition) is typed in from the arXiv HTML text (paper.txt)
because it is a hand-made table, not a generated fragment.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
# Pass a checkout of github.com/astro-tools/paper-tle-divergence-atlas at commit
# 9f19e84e0183d34985cdd61e137d878d9444f780 (default: ./repo). It is not stored here.
REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "repo"
TEX = REPO / "src" / "tex" / "tables"
OUT = ROOT / "paper-tables"
OUT.mkdir(exist_ok=True)


def tex_rows(path):
    """Yield the cell lists of the data rows of a booktabs tabular."""
    text = path.read_text()
    body = text.split("\\midrule", 1)[1] if "\\midrule" in text else text
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith(("\\midrule", "\\bottomrule", "\\end", "\\toprule")):
            continue
        line = line.removesuffix("\\\\").strip()
        if not line:
            continue
        cells = [c.strip() for c in line.split("&")]
        yield cells


def clean(cell):
    cell = cell.replace("\\textbf{", "").replace("\\textit{", "")
    cell = re.sub(r"\\textsuperscript\{[^}]*\}", "", cell)
    cell = cell.replace("$<\\!10^{-3}$", "<1e-3").replace("\\%", "%").replace("$", "")
    return cell.strip().rstrip("}").strip()


def num(cell):
    """First number in the cell, or the cleaned string."""
    m = re.search(r"-?\d+(\.\d+)?", cell)
    return m.group(0) if m else cell


# ---- Table 5: power-law fit parameters -------------------------------------
rows = list(tex_rows(TEX / "tab_powerlaw.tex"))
with open(OUT / "table5_powerlaw.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shell", "generation", "sgp4_A", "sgp4_A_lo", "sgp4_A_hi", "sgp4_k",
                "sgp4_k_lo", "sgp4_k_hi", "sgp4_R2", "sgp4_pk1", "sgp4_pk2",
                "hifi_A", "hifi_A_lo", "hifi_A_hi", "hifi_k", "hifi_k_lo", "hifi_k_hi",
                "hifi_R2", "hifi_pk1", "hifi_pk2"])
    for r in rows:
        shell = r[0].split()[0]
        gen = r[1]
        out = [shell, gen]
        for block in ([clean(c) for c in r[2:6]], [clean(c) for c in r[6:10]]):
            a = re.match(r"([\d.]+) \[([\d.]+), ([\d.]+)\]", block[0])
            k = re.match(r"([\d.]+) \[([\d.]+), ([\d.]+)\]", block[1])
            out += [a.group(1), a.group(2), a.group(3), k.group(1), k.group(2), k.group(3)]
            out.append(block[2])
            p1, p2 = block[3].split("/")
            out += [p1.strip(), p2.strip()]
        w.writerow(out)
print("table5 rows:", len(rows))

# ---- Table 2: corpus composition (from the arXiv HTML text) ----------------
with open(OUT / "table2_corpus.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shell", "v1.0", "v1.5", "v2-mini", "total"])
    w.writerow(["540", 52, 7427, 0, 7479])
    w.writerow(["550", 37, 2586, 6908, 9531])
    w.writerow(["560", 65, 4629, 2937, 7631])
    w.writerow(["total", 154, 14642, 9845, 24641])

# ---- Propagator wins ------------------------------------------------------
rows = list(tex_rows(TEX / "tab_propagator_wins.tex"))
with open(OUT / "table_propagator_wins.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shell", "dt", "n_pairs", "hifi_wins_l2_pct", "hifi_wins_l2_lo", "hifi_wins_l2_hi",
                "hifi_wins_along_pct", "hifi_wins_along_lo", "hifi_wins_along_hi"])
    for r in rows:
        cells = [clean(c) for c in r]
        shell = cells[0]
        dt = cells[1]
        n = cells[2].replace(",", "")
        l2 = re.match(r"([\d.]+)% \[([\d.]+), ([\d.]+)\]", cells[3])
        al = re.match(r"([\d.]+)% \[([\d.]+), ([\d.]+)\]", cells[4])
        w.writerow([shell, dt, n] + list(l2.groups()) + list(al.groups()))
print("propagator wins rows:", len(rows))

# ---- CdA sensitivity ------------------------------------------------------
rows = list(tex_rows(TEX / "tab_cda_sensitivity.tex"))
with open(OUT / "table_cda_sensitivity.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shell", "dt", "median_hifi_km", "shift_08_pct", "shift_12_pct"])
    for r in rows:
        cells = [clean(c) for c in r]
        w.writerow([cells[0], cells[1].replace(" ", ""), num(cells[2]), num(cells[3]), num(cells[4])])
print("cda rows:", len(rows))

# ---- Maneuver threshold ---------------------------------------------------
rows = list(tex_rows(TEX / "tab_maneuver_threshold.tex"))
with open(OUT / "table_maneuver_threshold.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shell", "dt", "median_hifi_km", "ci_lo", "ci_hi", "shift_50m_pct", "shift_200m_pct"])
    for r in rows:
        cells = [clean(c) for c in r]
        m = re.match(r"([\d.]+) \[([\d.]+), ([\d.]+)\]", cells[2])
        w.writerow([cells[0], cells[1].replace(" ", ""), m.group(1), m.group(2), m.group(3),
                    num(cells[3]), num(cells[4])])
print("maneuver rows:", len(rows))
