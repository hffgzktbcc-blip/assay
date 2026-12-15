"""Two-sided C2 verdict helpers for the 550/v1.x hi-fid cell (stdlib only).

The C2 rule for this cell (CLAIMS.md): our k must lie inside the paper's printed
CI widened by half the last printed digit of the point value, AND the paper's k
must lie inside our satellite-bootstrap 95% CI.

PC-1 multiplies every error by 10 (y + 1 in log10); NC-2 multiplies every error
by dt/1h (y + x). For OLS with an intercept, slope(y + c) = slope(y) and
slope(y + a*x) = slope(y) + a, in every bootstrap resample too. So PC-1 leaves
k and its CI exactly unchanged, and NC-2 moves both by exactly +1. With a
widened window width of 0.10 < 1, a base k inside the window cannot stay inside
after +1: the C2 verdict must flip. See CLAIMS.md v3.
"""
from __future__ import annotations

HALF_DIGIT = 0.005  # half the last printed digit of the paper k (2 decimals)


def in_paper_window(k, lo, hi, half_digit=HALF_DIGIT):
    """True iff k lies in the paper CI [lo, hi] widened by half_digit each side."""
    return (lo - half_digit) <= k <= (hi + half_digit)


def paper_point_in_ci(paper_k, ci):
    """True iff the paper point estimate lies inside our bootstrap CI (lo, hi)."""
    return ci[0] <= paper_k <= ci[1]


def c2_verdict(k, ci, paper_k, lo, hi, half_digit=HALF_DIGIT):
    """Full two-sided C2 verdict for one cell."""
    return in_paper_window(k, lo, hi, half_digit) and paper_point_in_ci(paper_k, ci)
