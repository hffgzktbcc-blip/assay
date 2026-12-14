# Checks

Both checks ask one question: does the same script print the same bytes on two targets? Neither
tests a number from a paper.

| check | what runs | targets |
|---|---|---|
| `numpy-linalg` | numpy solve, eigvalsh and SVD on a seeded 200x200 matrix | Docker arm64, ounce-core Tier-4 |
| `scipy-opt` | scipy least squares on the Rosenbrock function | Docker arm64, ounce-core Tier-4 |

## Before you run one

`check.json` holds placeholders. Set `binary` to your ounce-core build and `rootfs` to an arm64
rootfs that has `/usr/bin/python3.12`, numpy and scipy (last run: numpy 1.26.4, scipy 1.11.4). The Docker target needs a local image named
`machine-check:latest` with the same packages; neither the image nor the rootfs is in this repository.

## Last run

14 Dec 2026, ounce-core Tier-4 (an ounce-core 1.0.1 build), run with this runner: both exited 0.

| check | stdout SHA-256 on ounce-core | Docker arm64 |
|---|---|---|
| `numpy-linalg` | `0c3dcb4a658020ce158ec28f4454bf3cea798e2f0df1d3c396bd82a16a94725b` | same hash in the 12 Dec receipt; not rerun on 14 Dec |
| `scipy-opt` | `6a52707fad53bef96e139932fde8611c8113a0812dff909ef9d0ce109de950b2` | same hash in the 12 Dec receipt; not rerun on 14 Dec |

Another rootfs or package version can print different bytes. A match is evidence, not proof.
