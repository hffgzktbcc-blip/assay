import hashlib
import numpy as np

rng = np.random.default_rng(12345)
A = rng.normal(size=(200, 200))
b = rng.normal(size=200)
x = np.linalg.solve(A, b)
w = np.linalg.eigvalsh(A @ A.T)
u, s, vt = np.linalg.svd(A, full_matrices=False)
out = f"{x.sum():.17e} {w.sum():.17e} {s.sum():.17e} {np.abs(A @ x - b).max():.3e}"
print(out)
print(hashlib.sha256(out.encode()).hexdigest())
