"""6-atom Rydberg chain on new spacings, with a pass rule fixed before the run.

Classical simulation (NumPy state-vector evolution). No quantum hardware is used.
The pulse, constants and simulator are those of check_6atom.py. Only the spacings
and the rule differ. The rule is written out in CLAIMS.md.

Rule: a spacing is PASS (blockaded) iff P(any_11) < 0.5 * P_free, where P_free is
P(any_11) for non-interacting atoms under the same pulse (closed form below).
Predicted: PASS inside the blockade radius, FAIL outside it.
"""

import numpy as np

from check_6atom import C6_ANALOG, N_ATOMS, OMEGA, T_US, simulate

R_BLOCKADE_UM = (C6_ANALOG / OMEGA) ** (1.0 / 6.0)

CASES = [  # (name, spacing_um, predicted verdict)
    ("inside_6p0", 6.0, "PASS"),
    ("inside_6p5", 6.5, "PASS"),
    ("outside_8p0", 8.0, "FAIL"),
    ("outside_9p0", 9.0, "FAIL"),
]


def free_atom_p_adj():
    """P(any_11) at zero interaction for a 6-site chain, in closed form."""
    assert N_ATOMS == 6
    p = float(np.sin(0.5 * OMEGA * T_US) ** 2)
    q = 1.0 - p
    # A 6-site path has 1, 6, 10, 4 ways to excite 0, 1, 2, 3 non-adjacent atoms.
    p_none = q**6 + 6 * p * q**5 + 10 * p**2 * q**4 + 4 * p**3 * q**3
    return 1.0 - p_none


def main():
    p_free = free_atom_p_adj()
    threshold = 0.5 * p_free
    print(f"r_blockade={R_BLOCKADE_UM:.3f}um P_free={p_free:.4f} threshold={threshold:.4f}")

    held = 0
    for name, spacing_um, predicted in CASES:
        p_adj_11, top4 = simulate(spacing_um)
        verdict = "PASS" if p_adj_11 < threshold else "FAIL"
        held += verdict == predicted
        outcome = "held" if verdict == predicted else "not_held"
        v_over_omega = (R_BLOCKADE_UM / spacing_um) ** 6
        top_str = " ".join(f"{lbl}={p:.4f}" for lbl, p in top4)
        print(
            f"{name}: r={spacing_um:.1f}um V/Omega={v_over_omega:.3f} "
            f"P(any_11)={p_adj_11:.4f} verdict={verdict} predicted={predicted} "
            f"prediction={outcome} top4=[{top_str}]"
        )
    print(f"predictions_held={held}/{len(CASES)}")


if __name__ == "__main__":
    main()
