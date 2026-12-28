# Claims under check: the modularity of the karate club division (Newman 2006)

Paper: M. E. J. Newman, "Modularity and community structure in networks",
*PNAS* **103**(23), 8577-8582 (2006), [doi:10.1073/pnas.0601602103](https://doi.org/10.1073/pnas.0601602103),
arXiv [physics/0602124](https://arxiv.org/abs/physics/0602124).

Data: `karate.gml`, W. W. Zachary's friendship network of the 34 members of a karate club
(1977), distributed by the author at
[his network data page](http://www-personal.umich.edu/~mejn/netdata/) as `karate.zip`
(970 bytes, SHA-256 `e182d7fabbd44f3c75d307c1cf5259f0c4506954d63c37b9f30e629c78c578f6`);
the GML inside is 4,194 bytes, SHA-256
`f05e321c94b00a5cceab44671a65c34632aac7b152479ba619354be149ba8beb`.
It is not stored in this repository: `fetch_data.py` downloads the zip, verifies both hashes and
writes `data/karate.gml`; `check.py` verifies the GML hash again before reading it.
The network is real observational data (34 vertices, 78 edges).

## What the paper states

The paper defines the modularity of a division of a network,

  Q = (1/4m) sum_ij (A_ij - k_i k_j / 2m) s_i s_j,

(with s_i = +/-1 for the two sides, A the adjacency, k the degrees, m the number of edges),
shows that the leading eigenvector of the modularity matrix B = A - k k^T / 2m gives a good
two-way split, and refines it by moving vertices between the sides (a Kernighan-Lin style
step), repeating the split on each part. Table I compares the modularity found by several
algorithms on six networks; the karate club row is

| network | n | GN | CNM | DA | this paper |
| --- | --- | --- | --- | --- | --- |
| karate | 34 | 0.401 | 0.381 | 0.419 | 0.419 |

## Claims

| id | statement | where | rule (stated here; not pre-registered) | paper value | this check |
| --- | --- | --- | --- | --- | --- |
| C1 | the algorithm of the paper reaches modularity 0.419 on the karate club | Table I, karate row, "this paper" column | run the algorithm as described (leading eigenvector, vertex moving, recursive split); PASS iff `abs(Q - 0.419) <= 0.0005` | 0.419 | Q = 49/117 = 0.418803, `abs(Q - 0.419)` = 0.000197, PASS |

**This rule is not pre-registered.** It arrived in the same commit as the recorded result
(`277e03e`), so git cannot show which came first. It describes the rule the check applies, not a
prediction registered before the data was seen.

The tolerance is half a unit in the last printed digit of the paper's value: it asks only that
our implementation reproduces the printed number, not that it agrees to more digits than the
paper prints. The rule is two-sided on purpose: a division better than 0.4195 would not
reproduce the printed value either. (The globally optimal partition of this network is 0.4198
in the later literature; the paper's 0.419 is the value of its heuristic, and our run is
expected to land on the heuristic's value.)

## Controls (fixed with the rule)

- **PC-1 (positive, must PASS)**: relabel the vertices, i -> (7*i + 3) mod 34, and rerun the
  whole algorithm. Modularity is a sum over unordered vertex pairs, so a relabeling only
  reorders the sum: the exact rational Q must be identical. Recorded: Q = 49/117 before and
  after, delta = 0.
- **NC-1 (negative, must FAIL the rule)**: keep every degree and every edge count, but destroy
  the community structure with 780 degree-preserving double-edge swaps (a seeded LCG, so the
  shuffled network is identical on every platform). On the null network the rule must fail.
  Recorded: Q = 0.289201, outside the window.

`check.py --control` prints `CONTROL: FLIP OK` and exits 0 only if PC-1 passes and NC-1 fails.

## Disclosed choices

- The eigensolver is a dense Jacobi rotation method, not the paper's own iterative scheme;
  it solves the same symmetric eigenproblem deterministically (standard library only).
- The vertex-moving step follows the paper's description: repeatedly take the best sequence
  of single moves and keep the best intermediate state, until a pass does not improve Q.
  Ties are broken by vertex index.
- When the leading eigenvector has a single sign, the sign split is trivial and the subgraph
  is left undivided, as the paper's sign rule says.
- The algorithm's split contributions are summed in floating point; the reported Q is the
  exact rational of the final partition (they agree to 6e-17 here).

## Not checked

The other five networks in Table I, the political-blog counts in the text, Fig. 2's match to
the real factions of the club (the GML carries no faction labels), and the optimality of the
division. A match is evidence, not proof.

## Recorded run

16 Dec 2026, Python 3.9.6, macOS arm64. Full output in `expected-out.txt`:
C1 PASS (Q = 49/117 = 0.418803 against 0.419), PC-1 PASS (delta 0), NC-1 FAIL as required
(Q = 0.289201), so `--control` prints FLIP OK. The final division has four communities of
sizes 5, 6, 11 and 12. The check uses the standard library only, so the same output is
expected on any platform (the test compares numbers with a 1e-9 relative tolerance).

## Note, 21 Dec 2026: the NC-1 number depended on the Python version

The recorded run above (Python 3.9.6) prints NC-1 `Q = 0.289201`. The first CI run of
this check (Python 3.12) printed `Q = 0.300049` for the same script and data. Cause:
from 3.12, the built-in `sum()` uses compensated summation for floats; the last digits
tipped the vertex-moving step into a different grouping on the shuffled network. The
paper's `Q = 49/117 = 0.418803` did not move, and NC-1 still failed the rule on every
version tried. `check.py` now adds in plain order (`plain_sum`) wherever decimals are
summed: `Q = 0.289201` on Python 3.9, 3.10, 3.11, 3.12, 3.13 and 3.14, full output
identical on all six and equal to `expected-out.txt`. No rule, tolerance or expected
output was changed. `check.py`'s SHA-256 is not recorded anywhere, so none needed
updating.
