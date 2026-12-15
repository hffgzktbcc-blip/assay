"""Pure-NumPy 6-atom 1D Rydberg chain check (64-state exact evolution).

Runs identically on native Python and inside ounce-core (ARM64 guest Linux).
"""

import numpy as np

N_ATOMS = 6
C6_ANALOG = 865723.02  # pulser.AnalogDevice.interaction_coeff (rad / us * um^6)
OMEGA = 2.0 * np.pi * 1.0  # 1.0 MHz Rabi frequency (rad / us)
T_US = 0.400  # 400 ns constant pulse (4 ns AnalogDevice clock grid)


def build_hamiltonian(spacing_um):
    dim = 1 << N_ATOMS
    coords = np.arange(N_ATOMS, dtype=np.float64) * spacing_um

    h = np.zeros((dim, dim), dtype=np.complex128)
    for bit in range(N_ATOMS):
        flip = 1 << (N_ATOMS - 1 - bit)
        for state in range(dim):
            h[state, state ^ flip] += 0.5 * OMEGA

    for state in range(dim):
        occ = [(state >> (N_ATOMS - 1 - i)) & 1 for i in range(N_ATOMS)]
        v_diag = 0.0
        for i in range(N_ATOMS):
            if not occ[i]:
                continue
            for j in range(i + 1, N_ATOMS):
                if occ[j]:
                    v_diag += C6_ANALOG / ((coords[j] - coords[i]) ** 6)
        h[state, state] += v_diag
    return h


def simulate(spacing_um):
    h = build_hamiltonian(spacing_um)
    vals, vecs = np.linalg.eigh(h)
    psi0 = np.zeros(1 << N_ATOMS, dtype=np.complex128)
    psi0[0] = 1.0
    psi = vecs @ (np.exp(-1j * vals * T_US) * (vecs.conj().T @ psi0))
    probs = np.abs(psi) ** 2

    labels = [format(s, f"0{N_ATOMS}b") for s in range(1 << N_ATOMS)]
    p_adj_11 = sum(float(probs[s]) for s, lbl in enumerate(labels) if "11" in lbl)
    top4 = sorted(zip(labels, probs), key=lambda kv: (-round(float(kv[1]), 12), kv[0]))[:4]
    return p_adj_11, top4


def main():
    for name, spacing_um in [("chain_blockade", 5.5), ("control_far", 15.0)]:
        p_adj_11, top4 = simulate(spacing_um)
        verdict = "PASS" if p_adj_11 < 0.05 else "FAIL"
        top_str = " ".join(f"{lbl}={p:.4f}" for lbl, p in top4)
        print(f"{name}: r={spacing_um:.1f}um P(any_11)={p_adj_11:.4f} verdict={verdict} top4=[{top_str}]")


if __name__ == "__main__":
    main()
