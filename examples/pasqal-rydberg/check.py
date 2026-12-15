"""Pure-NumPy 2-atom Fresnel Rydberg blockade check with negative control.

Runs identically on native Python and inside ounce-core (ARM64 guest Linux).
"""

import numpy as np

C6_ANALOG = 865723.02  # pulser.AnalogDevice.interaction_coeff (rad / us * um^6)
OMEGA = 2.0 * np.pi * 1.0  # 1.0 MHz Rabi frequency (rad / us)
T_US = 0.352  # 352 ns blockade pi-pulse (4 ns AnalogDevice clock grid)


def simulate(spacing_um):
    v_int = C6_ANALOG / (spacing_um ** 6)
    sigma_x = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.complex128)
    ident = np.eye(2, dtype=np.complex128)
    h_laser = 0.5 * OMEGA * (np.kron(sigma_x, ident) + np.kron(ident, sigma_x))
    h_int = np.diag([0.0, 0.0, 0.0, v_int]).astype(np.complex128)
    hamiltonian = h_laser + h_int

    vals, vecs = np.linalg.eigh(hamiltonian)
    psi0 = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.complex128)
    psi = vecs @ (np.exp(-1j * vals * T_US) * (vecs.conj().T @ psi0))
    return np.abs(psi) ** 2, v_int / (2.0 * np.pi)


def main():
    for label, spacing_um in [("blockade", 5.0), ("control_far", 15.0)]:
        probs, v_mhz = simulate(spacing_um)
        verdict = "PASS" if (probs[3] < 0.02 and (probs[1] + probs[2]) > 0.95) else "FAIL"
        print(
            f"{label}: r={spacing_um:.1f}um V={v_mhz:.3f}MHz "
            f"00={probs[0]:.4f} 01={probs[1]:.4f} 10={probs[2]:.4f} 11={probs[3]:.4f} "
            f"verdict={verdict}"
        )


if __name__ == "__main__":
    main()
