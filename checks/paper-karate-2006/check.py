#!/usr/bin/env python3
"""Paper check: the modularity of the karate club division (Newman 2006).

Paper: M. E. J. Newman, "Modularity and community structure in networks",
PNAS 103, 8577 (2006), doi:10.1073/pnas.0601602103; arXiv:physics/0602124.
Data: karate.gml, Zachary's karate club friendship network (1977), from
Newman's network data page, fetched by fetch_data.py and verified by
SHA-256 before it is read.

The check reimplements the paper's algorithm with its own code: the leading
eigenvector of the modularity matrix splits a community in two, a
Kernighan-Lin style moving step fine-tunes the split, and the procedure is
repeated on each part while the split adds positive modularity. Table I of
the paper prints Q = 0.419 for the karate club. See CLAIMS.md for the claim,
the pre-registered rule and the controls.

Standard library only (no numpy): deterministic on any platform.
Usage: python3 check.py [--control]
"""
import hashlib
import math
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "karate.gml"

# SHA-256 of the file check.py reads; fetch_data.py writes exactly this file.
PINNED = {
    "karate.gml":
        "f05e321c94b00a5cceab44671a65c34632aac7b152479ba619354be149ba8beb",
}

# The rule, fixed before the recorded run (CLAIMS.md).
PAPER_Q = 0.419      # Table I, karate club, "this paper" column (3 decimals)
Q_TOL = 0.0005       # half a unit in the last printed digit
RELABEL_TOL = 1e-12  # PC-1: Q may differ only by floating-point rounding
LCG_A, LCG_C, LCG_M = 1103515245, 12345, 2 ** 31   # NC-1 shuffle, seeded
SHUFFLE_SEED = 1
SWAPS_PER_EDGE = 10
PERM_A, PERM_B = 7, 3   # PC-1 relabel: vertex i -> (7*i + 3) mod n


def plain_sum(values):
    """Sequential addition, the sum() result on Python 3.11 and earlier.

    Python 3.12 switched the built-in sum() to compensated (Neumaier)
    summation for floats. That changes the last digits, and on the shuffled
    network of NC-1 it tipped the vertex-moving step into a different
    grouping: Q = 0.289201 on 3.9-3.11, 0.300049 on 3.12+. Adding in order
    keeps the control's number the same on every version (CLAIMS.md,
    21 Dec 2026 note).
    """
    total = 0
    for value in values:
        total = total + value
    return total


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


def parse_gml(path=DATA):
    """Zachary's network as (vertices, edges); the GML has only id/source/target."""
    nodes, edges, source = [], [], None
    for line in Path(path).read_text().splitlines():
        part = line.split()
        if not part:
            continue
        if part[0] == "id":
            nodes.append(int(part[1]))
        elif part[0] == "source":
            source = int(part[1])
        elif part[0] == "target":
            edges.append((source, int(part[1])))
    return nodes, edges


def adjacency(nodes, edges):
    """Symmetric 0/1 adjacency matrix over range(len(nodes))."""
    index = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    A = [[0] * n for _ in range(n)]
    for a, b in edges:
        A[index[a]][index[b]] = A[index[b]][index[a]] = 1
    return A


def jacobi(A, sweeps=100):
    """Eigen-decomposition of a real symmetric matrix by Jacobi rotations.

    Returns (eigenvalues, eigenvectors) where eigenvectors[i][j] is the i-th
    component of the j-th eigenvector. Deterministic, no external library.
    """
    n = len(A)
    a = [row[:] for row in A]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _ in range(sweeps):
        off = plain_sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j)
        if off < 1e-28:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for i in range(n):
                    aip, aiq = a[i][p], a[i][q]
                    a[i][p], a[i][q] = c * aip - s * aiq, s * aip + c * aiq
                for i in range(n):
                    api, aqi = a[p][i], a[q][i]
                    a[p][i], a[q][i] = c * api - s * aqi, s * api + c * aqi
                for i in range(n):
                    vip, viq = v[i][p], v[i][q]
                    v[i][p], v[i][q] = c * vip - s * viq, s * vip + c * viq
    return [a[i][i] for i in range(n)], v


def modularity_matrix(A, degrees, m, members):
    """The subgraph modularity matrix B^(g) of Eq. (4), as floats."""
    n = len(members)
    dg = sum(degrees[v] for v in members)
    B = []
    for i, u in enumerate(members):
        row = []
        for j, w in enumerate(members):
            value = Fraction(A[u][w]) - Fraction(degrees[u] * degrees[w], 2 * m)
            if i == j:
                k_in = sum(A[u][x] for x in members)
                value -= Fraction(k_in) - Fraction(degrees[u] * dg, 2 * m)
            row.append(float(value))
        B.append(row)
    return B


def leading_eigenvector(B):
    """The largest eigenvalue of B and its eigenvector."""
    values, vectors = jacobi(B)
    order = sorted(range(len(values)), key=lambda i: -values[i])
    return values[order[0]], [vectors[i][order[0]] for i in range(len(values))]


def q_of(B, s):
    """s^T B s (the paper's Q without the 1/4m factor)."""
    n = len(s)
    return plain_sum(s[i] * B[i][j] * s[j] for i in range(n) for j in range(n))


def refine(B, s, max_pass=100):
    """The paper's vertex-moving step: best sequence of single moves, repeated.

    The gain of flipping vertex i is exactly -4 s_i sum_{j != i} B_ij s_j,
    computed from g = B s and updated in O(n) after each move.
    """
    n = len(s)
    s = s[:]
    best_s = s[:]
    best_q = q_of(B, s)
    for _ in range(max_pass):
        g = [plain_sum(B[i][j] * s[j] for j in range(n)) for i in range(n)]
        moved = [False] * n
        cur = best_q
        local_best, local_best_s = cur, s[:]
        for _ in range(n):
            pick, gain = None, None
            for i in range(n):
                if moved[i]:
                    continue
                dq = -4.0 * s[i] * (g[i] - B[i][i] * s[i])
                if pick is None or dq > gain:
                    pick, gain = i, dq
            moved[pick] = True
            old = s[pick]
            s[pick] = -old
            for j in range(n):
                g[j] -= 2.0 * old * B[pick][j]
            cur += gain
            if cur > local_best:
                local_best, local_best_s = cur, s[:]
        if local_best > best_q + 1e-12:
            best_q, best_s = local_best, local_best_s
            s = best_s[:]
        else:
            break
    return best_s, best_q


def modularity_exact(A, degrees, m, groups):
    """Modularity of a partition as an exact rational.

    Q = sum over communities of  l_c/m - (d_c/2m)^2, with integer l_c, d_c.
    """
    Q = Fraction(0)
    for g in groups:
        group = set(g)
        internal = sum(A[i][j] for i in group for j in group) // 2
        total = sum(degrees[i] for i in group)
        Q += Fraction(internal, m) - Fraction(total * total, 4 * m * m)
    return Q


def algorithm(A, degrees, m):
    """The paper's recursive algorithm. Returns (Q, final groups, step log)."""
    n = len(A)
    Q = 0.0
    queue = [list(range(n))]
    final = []
    steps = []
    while queue:
        members = queue.pop(0)
        if len(members) < 2:
            final.append(members)
            continue
        B = modularity_matrix(A, degrees, m, members)
        beta, u = leading_eigenvector(B)
        if beta <= 1e-12:
            steps.append((len(members), beta, "stop (no positive eigenvalue)"))
            final.append(members)
            continue
        s = [1 if x > 0 else -1 for x in u]
        if all(x > 0 for x in s) or all(x < 0 for x in s):
            steps.append((len(members), beta, "stop (the sign split is trivial)"))
            final.append(members)
            continue
        s, q = refine(B, s)
        g1 = [members[i] for i in range(len(members)) if s[i] > 0]
        g2 = [members[i] for i in range(len(members)) if s[i] < 0]
        qg = q / (4.0 * m)
        if qg > 0 and g1 and g2:
            Q += qg
            steps.append((len(members), beta, "split %d + %d (Qg = %.6f)"
                          % (len(g1), len(g2), qg)))
            queue.extend([g1, g2])
        else:
            steps.append((len(members), beta, "stop (best split Qg = %.6f)" % qg))
            final.append(members)
    return Q, final, steps


def run(A):
    """Full algorithm on one adjacency matrix: (Q exact, Q hierarchical, groups)."""
    degrees = [sum(row) for row in A]
    m = sum(degrees) // 2
    q_hier, groups, steps = algorithm(A, degrees, m)
    return modularity_exact(A, degrees, m, groups), q_hier, groups, steps


def relabel(A):
    """Vertex i -> (PERM_A*i + PERM_B) mod n; a permutation when gcd(a, n) = 1."""
    n = len(A)
    perm = [(PERM_A * i + PERM_B) % n for i in range(n)]
    assert sorted(perm) == list(range(n))
    return [[A[perm[i]][perm[j]] for j in range(n)] for i in range(n)]


def make_lcg(seed):
    """A tiny linear congruential generator, so the shuffle is identical everywhere."""
    state = [seed]

    def rand():
        state[0] = (LCG_A * state[0] + LCG_C) % LCG_M
        return state[0]
    return rand


def shuffle_edges(A, swaps, seed):
    """Degree-preserving double-edge swaps (the standard null model)."""
    n = len(A)
    A = [row[:] for row in A]
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if A[i][j]]
    rand = make_lcg(seed)
    done = 0
    while done < swaps:
        a, b = edges[rand() % len(edges)]
        c, d = edges[rand() % len(edges)]
        if len({a, b, c, d}) < 4 or A[a][c] or A[b][d]:
            continue
        A[a][b] = A[b][a] = 0
        A[c][d] = A[d][c] = 0
        A[a][c] = A[c][a] = 1
        A[b][d] = A[d][b] = 1
        edges.remove((a, b))
        edges.remove((c, d))
        edges.append((min(a, c), max(a, c)))
        edges.append((min(b, d), max(b, d)))
        done += 1
    return A


def in_rule(Q):
    return abs(float(Q) - PAPER_Q) <= Q_TOL


def main(argv):
    control = "--control" in argv
    print("Karate club modularity check (Newman 2006, Table I)")
    print("Paper: M. E. J. Newman, PNAS 103, 8577 (2006), doi:10.1073/pnas.0601602103")
    print("       \"Modularity and community structure in networks\", arXiv:physics/0602124")
    print("Data:  karate.gml, Zachary's karate club friendship network (1977),")
    print("       from M. E. J. Newman's network data page, fetched by fetch_data.py")
    print("Inputs (SHA-256 verified):")
    ok, lines = verify_inputs()
    for text in lines:
        print(text)
    if not ok:
        return 1

    nodes, edges = parse_gml()
    A = adjacency(nodes, edges)
    m = sum(sum(row) for row in A) // 2
    print("Network: %d vertices, %d edges" % (len(A), m))
    print("Rule (CLAIMS.md, fixed before this recorded run):")
    print("  C1  run the paper's algorithm (leading modularity eigenvector + vertex")
    print("      moving, recursively); PASS iff |Q - 0.419| <= 0.0005 (Table I prints 0.419)")

    Q, q_hier, groups, steps = run(A)
    print("Algorithm:")
    for size, beta, what in steps:
        print("  %-6s beta1 = %+9.6f  %s" % ("%d:" % size, beta, what))
    print("Final division: %d communities, sizes %s"
          % (len(groups), ", ".join(str(len(g)) for g in sorted(groups, key=lambda g: (len(g), g)))))
    for g in sorted(groups, key=lambda g: (len(g), g)):
        print("  %s" % sorted(g))
    print("Q exact (final partition)  = %s = %.12f" % (Q, float(Q)))
    print("Q hierarchical (algorithm) = %.12f  (difference %.1e)"
          % (q_hier, q_hier - float(Q)))
    print("Paper Table I (karate)     = %.3f" % PAPER_Q)
    c1 = in_rule(Q)
    print("|Q - 0.419| = %.6f <= %.4f  C1 %s"
          % (abs(float(Q) - PAPER_Q), Q_TOL, "PASS" if c1 else "FAIL"))

    # PC-1: modularity is a sum over unordered pairs, so relabeling the
    # vertices only reorders the sum. The exact Q is an identity.
    Q_rel, _, groups_rel, _ = run(relabel(A))
    pc = abs(float(Q_rel - Q)) <= RELABEL_TOL
    print("Controls:")
    print("  PC-1 relabel vertices, i -> (%d*i + %d) mod %d: Q = %s  delta = %.1e  %s "
          "(Q must not move)" % (PERM_A, PERM_B, len(A), Q_rel, float(Q_rel - Q),
                                "PASS" if pc else "FAIL"))
    # NC-1: the same degrees, no community structure. The rule must fail.
    A_null = shuffle_edges(A, SWAPS_PER_EDGE * m, SHUFFLE_SEED)
    assert [sum(row) for row in A_null] == [sum(row) for row in A]
    Q_null, _, groups_null, _ = run(A_null)
    nc_ok = not in_rule(Q_null)
    print("  NC-1 degree-preserving double-edge swaps (%d, LCG seed %d): Q = %.6f  %s "
          "(must leave the window)" % (SWAPS_PER_EDGE * m, SHUFFLE_SEED, float(Q_null),
                                       "FAIL, as required" if nc_ok else "PASS, control dead"))

    if control:
        flipped = pc and nc_ok
        print("CONTROL: %s (positive control passes, negative control fails)"
              % ("FLIP OK" if flipped else "FLIP FAILED"))
        return 0 if flipped else 1

    if not c1:
        print("VERDICT: the algorithm's modularity does NOT meet the pre-registered rule "
              "(Q = %.6f, paper 0.419)" % float(Q))
        return 1
    print("VERDICT: the paper's algorithm on the released karate club network gives")
    print("         Q = %s = %.6f, which reproduces Table I's 0.419 at its printed"
          % (Q, float(Q)))
    print("         precision; the same network relabeled gives the same Q, and a")
    print("         degree-preserving shuffle does not.")
    print("Scope: this checks one table entry of the paper's heuristic, not its other")
    print("       networks; the global optimum is 0.4198 in the later literature, so")
    print("       the paper's 0.419 is the value of this heuristic, not the maximum.")
    print("       A match is evidence, not proof.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
