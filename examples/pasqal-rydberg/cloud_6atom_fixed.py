"""The four fixed-rule 6-atom spacings, run on Pasqal Cloud's free emulator (EMU_FREE).

EMU_FREE is a classical simulator run by Pasqal. No quantum hardware is used.
The pulse, spacings, threshold and predictions are imported from the local check, and the comparison rule is the
one written in CLAIMS.md before the first submission.

Needs pulser-core 1.10.2 and pasqal-cloud 0.25.0. Sign-in comes from the environment and nothing is stored here:
PASQAL_TOKEN_FILE (a JSON file with "access_token") and PASQAL_PROJECT_ID.
Usage: cloud_6atom_fixed.py [--dry-run] [--out results.json]
"""

import argparse
import json
import math
import os

from check_6atom import N_ATOMS, OMEGA, T_US, simulate
from check_6atom_fixed import CASES, free_atom_p_adj

SHOTS = 200
SIGMAS = 4.0


def build(spacing_um):
    """The serialized Pulser sequence: a centred chain under one constant global Rydberg pulse."""
    from pulser import Pulse, Register, Sequence
    from pulser.devices import AnalogDevice

    mid = (N_ATOMS - 1) / 2
    register = Register({f"q{i}": ((i - mid) * spacing_um, 0.0) for i in range(N_ATOMS)})
    sequence = Sequence(register, AnalogDevice)
    sequence.declare_channel("rydberg", "rydberg_global")
    sequence.add(Pulse.ConstantPulse(round(T_US * 1000), OMEGA, 0.0, 0.0), "rydberg")
    return sequence.to_abstract_repr()


def adjacent_excited(counts):
    """Share of shots with at least one pair of neighbouring atoms both excited. Symmetric in bit order."""
    shots = sum(counts.values())
    hit = sum(n for bits, n in counts.items() if "11" in bits)
    return hit / shots, shots


def judge(sampled, shots, computed, threshold, predicted):
    verdict = "PASS" if sampled < threshold else "FAIL"
    allowed = SIGMAS * math.sqrt(computed * (1.0 - computed) / shots)
    return verdict, allowed, verdict == predicted and abs(sampled - computed) <= allowed


def submit(serialized):
    from pasqal_cloud import SDK
    from pasqal_cloud.authentication import TokenProvider
    from pasqal_cloud.device import DeviceTypeName

    class FileToken(TokenProvider):
        def __init__(self):
            with open(os.environ["PASQAL_TOKEN_FILE"]) as f:
                self.token = json.load(f)["access_token"]

        def get_token(self):
            return self.token

    sdk = SDK(token_provider=FileToken(), project_id=os.environ["PASQAL_PROJECT_ID"])
    batch = sdk.create_batch(serialized, [{"runs": SHOTS}], device_type=DeviceTypeName.EMU_FREE, wait=True)
    job = batch.ordered_jobs[0]
    return batch.id, job.status, job.result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="build the sequences and send nothing")
    parser.add_argument("--out", help="write batch ids and counts to this JSON file")
    args = parser.parse_args()

    threshold = 0.5 * free_atom_p_adj()
    held, record = 0, []
    for name, spacing_um, predicted in CASES:
        serialized = build(spacing_um)
        computed = simulate(spacing_um)[0]
        if args.dry_run:
            print(f"{name}: r={spacing_um:.1f}um sequence built ({len(serialized)} bytes), nothing sent")
            continue
        batch_id, status, result = submit(serialized)
        sampled, shots = adjacent_excited(result)
        verdict, allowed, ok = judge(sampled, shots, computed, threshold, predicted)
        held += ok
        record.append({"name": name, "spacing_um": spacing_um, "batch_id": batch_id, "status": str(status),
                       "shots": shots, "counts": result})
        print(f"{name}: r={spacing_um:.1f}um sampled={sampled:.4f} computed={computed:.4f} allowed={allowed:.4f} "
              f"shots={shots} verdict={verdict} predicted={predicted} {'held' if ok else 'not_held'}")
    if not args.dry_run:
        print(f"held={held}/{len(CASES)}")
        if args.out:
            with open(args.out, "w") as f:
                json.dump(record, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
