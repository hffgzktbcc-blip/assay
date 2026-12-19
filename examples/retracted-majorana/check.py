#!/usr/bin/env python3
"""Known retracted-paper check: the printed 2e^2/h plateau of Zhang et al. (2018).

Paper: H. Zhang et al., "Quantized Majorana conductance", Nature 556, 74-79 (2018),
doi:10.1038/nature26142; retracted in Nature 591, E30 (2021), doi:10.1038/s41586-021-03373-x.
Data: Zenodo record 4545577 (doi:10.5281/zenodo.4545577), CC-BY-4.0, fetched by fetch_data.py.

The check reads the authors' own raw Fig_2a data and metadata and rebuilds the zero-bias
conductance two ways, both taken from the authors' own code (recalibrate_data.py):

  original method     G = X/v_ex*12906, then series resistance Rs_orig   (the 2018 paper)
  recalibrated method G = |(X,Y)|/v_ex*12906, lock-in->dc mapping, Rs   (the 2021 recalibration)

Unit: the processed column is dI/dV in units of 2e^2/h, so 1.0 = 2e^2/h (one quantum).
See CLAIMS.md for the evidence and the rule fixed before the recorded run, after
inspecting the data's units and shape.

NumPy only (plus the standard library). Every pinned input is verified by SHA-256 first.

Usage: python3 check.py [--control]
"""
import hashlib
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data' / 'Quantized_Majorana_Conductance'

# SHA-256 of every file check.py reads. fetch_data.py extracts exactly these.
PINNED = {
    'Raw_data/Fig_2a_raw.txt': 'd30166f24474670a5722f9f40078a0258bc277d7418f8837e5555f19874b8ac1',
    'Raw_data/Fig_1b_raw.txt': '39fe92faa54ae5bbaf3d306c4a7866b3fd7f0479a929a3f4e3c3d0d011a23e58',
    'Raw_data/Extended_Data_Fig_4b_raw.txt': 'd4c679baf6f70b00e25095e3565efcc24d0751d8874cdb00e6eb7f2d17e8e176',
    'Raw_data/Unpublished_DeviceA_Tunnel-gate_raw.txt': '3998de12796d82ac606e0c40891654d9271b4aacb916a9a8096cf34aac16c8c5',
    'Raw_data/Note_for_raw_data.xlsx': '7b5334617d5c8884321b1132f56aa7ab07f3c8f5026d05502c204d937e213835',
    'Processed_data/Fig_2a.txt': 'd457b2f51219d5a7938fba6dbcccce704d74361c7bdfcea65648d00a053272b9',
}

# The rule, fixed before the recorded run (CLAIMS.md).
GATE_WINDOW = (-8.1825, -7.6125)   # the tunnel-gate range of the paper's Fig. 2a
BIAS_OFFSET_UV = -58.0             # bias offset used by the authors' recalibrated notebook
PLATEAU_THRESHOLD = 0.95           # the authors' own plateau mark (G0 > 0.95 in red)
TOL = 0.02                        # |P - 1| <= 2 %

# The authors' setup constants (get_setup_parameters, 10M setting).
A_10M = 9.969e6                   # IV-converter gain, V/A
RS_RECAL = 17.152e3                # recalibrated series resistance, ohm
H_OVER_2E2 = 12906.0               # h/(2e^2), ohm

MAPPING_FIDS = ['Fig_1b_raw.txt', 'Fig_2a_raw.txt', 'Extended_Data_Fig_4b_raw.txt',
                'Unpublished_DeviceA_Tunnel-gate_raw.txt']

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def sha256_bytes(blob):
    return hashlib.sha256(blob).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def verify_file(path, pinned):
    """Return None if path has the pinned SHA-256, else the reason it is refused."""
    path = Path(path)
    if not path.is_file():
        return 'missing'
    got = sha256_file(path)
    if got != pinned:
        return 'sha256 %s != pinned %s' % (got, pinned)
    return None


def verify_inputs():
    """Return (ok, lines): one line per pinned input."""
    lines, ok = [], True
    for name, pinned in PINNED.items():
        problem = verify_file(DATA / name, pinned)
        if problem == 'missing':
            lines.append('  %-48s MISSING - run fetch_data.py first' % name)
            ok = False
        elif problem:
            lines.append('  %-48s REFUSED: %s' % (name, problem))
            ok = False
        else:
            lines.append('  %-48s sha256 ok' % name)
    return ok, lines


def read_xlsx_rows(path):
    """Read the first sheet of an .xlsx as a list of {column letter: value}, stdlib only."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            root = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall(NS + 'si'):
                shared.append(''.join(t.text or '' for t in si.iter(NS + 't')))
        sheet = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    rows = []
    for row in sheet.iter(NS + 'row'):
        values = {}
        for cell in row.iter(NS + 'c'):
            ref = cell.get('r') or ''
            col = ''.join(ch for ch in ref if ch.isalpha())
            v = cell.find(NS + 'v')
            if v is None or v.text is None:
                continue
            if cell.get('t') == 's':
                values[col] = shared[int(v.text)]
            else:
                values[col] = float(v.text)
        rows.append(values)
    return rows


def read_meta():
    """Per raw file: lock-in excitation (uV), amplification setting, original Rs (ohm)."""
    rows = read_xlsx_rows(DATA / 'Raw_data/Note_for_raw_data.xlsx')
    meta = {}
    for row in rows[1:]:
        name = row.get('A')
        if not name:
            continue
        meta[name] = {'ex_uv': float(row['H']), 'amp': str(row['J']),
                      'rs_orig': float(row['K']),
                      'gate_label': str(row.get('C') or row.get('B') or '')}
    return meta


def gate_scale(label):
    """The multiplication factor of a column label like 'Tunnel-Gate (15mV)'."""
    inside = label[label.find('(') + 1:label.find(')')]
    digits = ''.join(ch for ch in inside if ch.isdigit())
    prefix = ''.join(ch for ch in inside if ch in 'mun')
    num = float(digits) if digits else 1.0
    return num * {'': 1.0, 'm': 1e-3, 'u': 1e-6, 'n': 1e-9}[prefix]


def load_raw(fid, meta, bias_offset_uv=BIAS_OFFSET_UV):
    """Load a 5-column raw file the way the authors' data class does (reshape, pad with NaN)."""
    raw = np.loadtxt(DATA / 'Raw_data' / fid)
    x_uv, y_raw, I, X, Y = raw.T
    x = (x_uv + bias_offset_uv) * 1e-6 * 1e3          # uV -> mV
    I, X, Y = I / A_10M, X / A_10M, Y / A_10M          # the authors divide by the IV gain
    y = y_raw * gate_scale(meta[fid]['gate_label'])
    xsize = len(np.unique(x))
    ysize = int(np.ceil(len(x) / xsize))
    pad = xsize * ysize - len(x)
    if pad:
        fill = np.full(pad, np.nan)
        x = np.concatenate([x, fill])
        I = np.concatenate([I, fill])
        X = np.concatenate([X, fill])
        Y = np.concatenate([Y, fill])
    return x.reshape(ysize, xsize), y.reshape(ysize, xsize), I.reshape(ysize, xsize), \
        X.reshape(ysize, xsize), Y.reshape(ysize, xsize)


def mapping_p_mean(meta):
    """The authors' lock-in->dc mapping g_num = a*g_loc^2 + b*g_loc, refitted here.

    Follows lockin_mapping_functions.map_lockin_to_num_deriv with NumPy instead of
    scipy/pandas (nearest interpolation instead of interp1d, no lowpass since the
    window is (0,0)), then find_mean_fit (weighted by 1/mse).
    """
    fits = []
    for fid in MAPPING_FIDS:
        x, y, I, X, Y = load_raw(fid, meta)
        v_ex = meta[fid]['ex_uv'] * 1e-6
        g_loc = ((X ** 2 + Y ** 2) ** 0.5) / v_ex * H_OVER_2E2
        V = x / 1e3                                   # mV -> V
        dV = V[:, 2:] - V[:, :-2]
        dI = I[:, 2:] - I[:, :-2]
        Vnum = V[:, 1:-1] * 1e3                        # back to mV
        g_num = dI / dV * H_OVER_2E2
        # interp_ext(..., xi=x[0, :], method='nearest')
        xi = x[0, :]
        idx = np.clip(np.searchsorted(Vnum[0], xi), 0, Vnum.shape[1] - 1)
        left = np.clip(idx - 1, 0, Vnum.shape[1] - 1)
        take = np.where(np.abs(Vnum[0, left] - xi) <= np.abs(Vnum[0, idx] - xi), left, idx)
        g_num = g_num[:, take]
        crop = np.abs(x[0, :]) > 1.5                   # the voltage source saturates
        g_loc[:, crop] = np.nan
        g_num[:, crop] = np.nan
        gl, gn = g_loc.flatten(), g_num.flatten()
        keep = ~np.isnan(gl) & ~np.isnan(gn)
        gl, gn = gl[keep], gn[keep]
        keep = (gn >= -0.25) & (gn <= 2.5)
        gl, gn = gl[keep], gn[keep]
        bins = np.linspace(np.min(gl), np.max(gl) * 1.01, 51)
        nb = np.digitize(gl, bins)
        pick_l, pick_n = [], []
        for i in range(1, 51):
            bl, bn = gl[nb == i], gn[nb == i]
            if bn.size == 0:
                continue
            mean, std = np.mean(bn), np.std(bn)
            inside = (bn >= mean - 4 * std) & (bn <= mean + 4 * std)
            pick_l.append(bl[inside])
            pick_n.append(bn[inside])
        gl, gn = np.concatenate(pick_l), np.concatenate(pick_n)
        C = np.column_stack([gl ** 2, gl])
        fit, res, *_ = np.linalg.lstsq(C, gn, rcond=None)
        mse = res[0] / (len(gl) - len(fit))
        fits.append((fit, mse))
    ps = np.array([f[0] for f in fits])
    mses = np.array([f[1] for f in fits])
    return np.average(ps, weights=1 / mses, axis=0)


def g_original(X, Y, v_ex, rs_orig):
    """The 2018 method: conductance from the in-phase X only (authors' conductance_original_method)."""
    G = X / v_ex * H_OVER_2E2
    return 1 / (1 / G - rs_orig / H_OVER_2E2)


def g_recalibrated(X, Y, v_ex, p_mean):
    """The 2021 method: magnitude, lock-in->dc mapping, recalibrated Rs (authors' recalibrate())."""
    g = ((X ** 2 + Y ** 2) ** 0.5) / v_ex * H_OVER_2E2
    g_mapped = p_mean[0] * g ** 2 + p_mean[1] * g
    return 1 / ((1 / g_mapped * H_OVER_2E2) - RS_RECAL) * H_OVER_2E2


def plateau(g0, gates, threshold=PLATEAU_THRESHOLD, window=GATE_WINDOW):
    """The rule fixed before the recorded run, after inspecting the data's units and shape:
    mean of G0 over gates with G0 >= threshold, inside the window."""
    inside = (gates >= window[0] - 1e-9) & (gates <= window[1] + 1e-9)
    trace = g0[inside]
    top = trace >= threshold
    if not top.any():
        return {'n': 0, 'mean': None, 'passes': False}
    mean = float(np.mean(trace[top]))
    return {'n': int(top.sum()), 'mean': mean, 'passes': bool(abs(mean - 1.0) <= TOL)}


def line(name, result):
    if result['mean'] is None:
        return '  %-34s plateau gates=  0  P=    n/a  |P-1|=   n/a  FAIL (no gate reaches 0.95)' % name
    verdict = 'PASS' if result['passes'] else 'FAIL'
    return '  %-34s plateau gates=%3d  P=%.4f  |P-1|=%.4f  %s' % (
        name, result['n'], result['mean'], abs(result['mean'] - 1.0), verdict)


def main(argv):
    control = '--control' in argv
    print('Retracted Majorana conductance check')
    print('Paper: Zhang et al., Nature 556, 74-79 (2018), doi:10.1038/nature26142;')
    print('       retracted Nature 591, E30 (2021), doi:10.1038/s41586-021-03373-x')
    print('Data:  Zenodo 4545577 (doi:10.5281/zenodo.4545577), CC-BY-4.0, fetched by fetch_data.py')
    print('Inputs (SHA-256 verified):')
    ok, lines = verify_inputs()
    for text in lines:
        print(text)
    if not ok:
        return 1

    meta = read_meta()
    p_mean = mapping_p_mean(meta)
    x, y, I, X, Y = load_raw('Fig_2a_raw.txt', meta)
    v_ex = meta['Fig_2a_raw.txt']['ex_uv'] * 1e-6
    rs_orig = meta['Fig_2a_raw.txt']['rs_orig']
    gates = y[:, 0]
    i0 = int(np.argmin(np.abs(x[0, :])))
    g0_orig = g_original(X, Y, v_ex, rs_orig)[:, i0]
    g0_recal = g_recalibrated(X, Y, v_ex, p_mean)[:, i0]

    proc = np.loadtxt(DATA / 'Processed_data/Fig_2a.txt', skiprows=1)[:, 2]
    print('Unit: column dI/dV(2e^2/h): 1.0 = 2e^2/h (one quantum).')
    print('  Processed_data/Fig_2a.txt spans %.4f..%.4f, never reaching 2.0: 1.0 is the 2e^2/h plateau.'
          % (np.nanmin(proc), np.nanmax(proc)))
    print('  v_ex=%.3f uV  Rs_orig=%.0f ohm  zero-bias grid point V=%.3f mV'
          % (v_ex * 1e6, rs_orig, x[0, i0]))
    print('Rule (CLAIMS.md, fixed before this recorded run):')
    print('  G0 = zero-bias conductance per tunnel gate; plateau P = mean of G0 over gates')
    print('  with G0 >= 0.95 inside [-8.1825, -7.6125] V; reproduce iff |P-1| <= 0.02.')
    print('Lock-in mapping refit from the authors\' four datasets: a=%.6f b=%.6f'
          % (p_mean[0], p_mean[1]))

    res_orig = plateau(g0_orig, gates)
    res_neg = plateau(g_original(0.5 * X, 0.5 * Y, v_ex, rs_orig)[:, i0], gates)
    res_recal = plateau(g0_recal, gates)

    print('Positive control (paper\'s original calibration):')
    print(line('original method, Rs_orig', res_orig))
    print('Negative control (X and Y scaled by 0.5, original method):')
    print(line('half signal', res_neg))
    print('Retracted-claim check (authors\' own recalibrated method, same unchanged rule):')
    print(line('recalibrated method, Rs=17152', res_recal))

    if control:
        flipped = res_orig['passes'] and not res_neg['passes']
        print('CONTROL: %s (the rule passes the original and fails the half signal)'
              % ('FLIP OK' if flipped else 'FLIP FAILED'))
        return 0 if flipped else 1

    if not res_orig['passes']:
        print('VERDICT: could_not_check - the original calibration does not pass the rule')
        return 1
    if res_neg['passes']:
        print('VERDICT: could_not_check - the rule cannot flip (half signal still passes)')
        return 1
    if res_recal['passes']:
        print('VERDICT: the printed 2e^2/h plateau is reproduced by the authors\' recalibration')
    else:
        print('VERDICT: the printed 2e^2/h plateau is NOT reproduced by the authors\' own')
        print('         recalibration: P=%.4f, %.1f%% above 2e^2/h (rule allows 2%%).'
              % (res_recal['mean'], 100 * (res_recal['mean'] - 1.0)))
    print('Scope: this is about the printed conductance plateau only, not about the authors.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
