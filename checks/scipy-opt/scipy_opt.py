import hashlib
import numpy as np
from scipy.optimize import least_squares


def rosen(p):
    return np.array([10 * (p[1] - p[0] ** 2), 1 - p[0]])


r = least_squares(rosen, [-1.2, 1.0], xtol=1e-14, ftol=1e-14)
out = f"x={r.x[0]:.17e} y={r.x[1]:.17e} cost={r.cost:.17e} nfev={r.nfev}"
print(out)
print(hashlib.sha256(out.encode()).hexdigest())
