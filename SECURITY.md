# Security policy

Please report a security problem privately through GitHub's "Report a vulnerability" option on
this repository's Security tab, not in a public issue. Say which file or check, what you saw, and
how to reproduce it. You should get an acknowledgement within a week.

In scope: a file that holds a secret, a script that reaches the network or writes files beyond what
its check says, a `fetch_*.py` that accepts a download without checking its pinned sha256 or
commit, or a way for a check to run something other than its own script. A receipt with a wrong
verdict is a normal bug: use the issue tracker.

## If you are asked to test Assay

The README section
[Is this safe to run? Check it yourself](README.md#is-this-safe-to-run-check-it-yourself) says
what each command touches, which scripts use the network, and gives the commands to rerun the
secret, malware and dependency scans and to run the tests with no network.

## What the automated scans cover, and what they do not

On every push and pull request, and weekly, gitleaks scans the whole git history for committed
secrets, ClamAV scans every file for known malware signatures, pip-audit checks the Python package
the tests install, and CodeQL checks the Python code. These find known problems. They cannot show
that code has no bugs or no new kind of harmful behaviour. If anything looks wrong to you, please
report it privately as described above, even if you are not sure it is a real problem.
