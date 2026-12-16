"""The checks index: one line per check, with the verdict its receipt records.

A check is a folder under ``checks/`` or ``examples/`` that records something:
a ``check.json`` (a runner check), a ``CLAIMS.md`` (a paper check), a script,
or a receipt. The index reads only files that are already recorded. It never
runs a check, and it never turns prose into a verdict the receipt does not
state: a receipt with no overall verdict is listed as ``no verdict``.

What the columns mean:

- name: the check folder.
- domain: the kind of check the folder records - ``runner`` (it has a
  check.json), ``paper`` (a paper check under checks/) or ``example`` (a
  receipt example under examples/).
- what: the check.json description, or the first heading of CLAIMS.md or
  RECEIPT.md.
- verdict: what the receipt states, in one of ``match``, ``not reproduced``
  or ``could not check``; ``no receipt`` if the folder records none, and
  ``no verdict`` if its receipt states no overall verdict.
- receipt: the path of the receipt the verdict was read from.
"""
import json
import re
from pathlib import Path

# Committed files that record a run, in the order the index prefers them.
# expected-out.txt is the recorded output a rerun is compared with: it is a
# recorded run, not a fresh one.
RECEIPT_FILES = ("RECEIPT.md", "check-output.txt", "expected-out.txt")

# Files that make a folder a check.
CHECK_MARKERS = ("check.json", "check.py", "CLAIMS.md") + RECEIPT_FILES

# A statement is read as a verdict only by these words; anything else is
# "no verdict" rather than a guess. Negations are tried before the positive
# words, so "not reproduced" is never read as "reproduced".
NEGATIVE = ("not reproduced", "does not reproduce", "did not reproduce",
            "not reproduce", "no match", "mismatch", "not consistent with")
POSITIVE = ("reproduce", "match", "consistent with", "agrees with")


def _text(path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _classify(statement: str):
    """The three-word verdict a statement states, or None."""
    s = " ".join(statement.lower().split())
    if "could not check" in s or "could_not_check" in s:
        return "could not check"
    if any(word in s for word in NEGATIVE):
        return "not reproduced"
    if any(word in s for word in POSITIVE):
        return "match"
    return None


def _from_counts(line: str):
    """The verdict a PASS/FAIL summary line states, or None."""
    m = re.match(r"^PASS (\d+), FAIL (\d+)(?:, (?:could_not_check|MISSING) (\d+))? / \d+",
                 line)
    if not m:
        return None
    failed, other = int(m.group(2)), int(m.group(3) or 0)
    if failed:
        return "not reproduced"
    if other:
        return "could not check"
    return "match"


def verdict(text: str):
    """The overall verdict a receipt records, or None.

    Only an explicit verdict statement counts: a ``**Verdict: ...**`` line, a
    ``VERDICT:`` line (with its indented continuation), the first line under a
    ``## Verdict`` heading, or a final ``PASS n, FAIL m[, ...] / total``
    summary. A single PASS row or a MATCH for one target is not an overall
    verdict, so it returns None instead of guessing.
    """
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        m = re.match(r"^\*\*Verdict:\s*(.*)$", s)
        if m:
            return _classify(m.group(1).replace("**", " "))
        if s.startswith("VERDICT:"):
            statement = [s[len("VERDICT:"):]]
            for nxt in lines[i + 1:]:
                if not nxt.strip() or not nxt.startswith((" ", "\t")):
                    break
                statement.append(nxt.strip())
            return _classify(" ".join(statement))
        if s == "## Verdict":
            rest = [later.strip() for later in lines[i + 1:] if later.strip()]
            return _classify(rest[0]) if rest else None
    summary = None
    for line in lines:
        if re.match(r"^PASS \d+, FAIL \d+", line.strip()):
            summary = line.strip()
    if summary:
        return _from_counts(summary)
    return None


def _heading(text: str):
    """The check's own title: the first '# ' heading, without a known prefix."""
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            m = re.match(r"^(?:Claims under check|Receipt(?: v\d+)?|Check):\s*(.+)$", title)
            return m.group(1) if m else title
    return None


def _what(folder: Path, check: dict) -> str:
    if check.get("description"):
        return check["description"]
    for name in ("CLAIMS.md", "RECEIPT.md", "README.md"):
        path = folder / name
        if path.is_file():
            title = _heading(_text(path))
            if title:
                return title
    return folder.name


def _receipt(folder: Path):
    for name in RECEIPT_FILES:
        path = folder / name
        if path.is_file():
            return path
    return None


def _check_json(folder: Path) -> dict:
    path = folder / "check.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(_text(path))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def check_lines(root) -> list:
    """One line per check under ``<root>/checks`` and ``<root>/examples``."""
    root = Path(root)
    lines = []
    for parent, under in ((root / "checks", "checks"), (root / "examples", "examples")):
        if not parent.is_dir():
            continue
        for folder in sorted(p for p in parent.iterdir() if p.is_dir()):
            if not any((folder / name).is_file() for name in CHECK_MARKERS):
                continue
            check = _check_json(folder)
            if under == "examples":
                domain = "example"
            else:
                domain = "runner" if (folder / "check.json").is_file() else "paper"
            receipt = _receipt(folder)
            if receipt:
                stated = verdict(_text(receipt)) or "no verdict"
                try:
                    shown = receipt.relative_to(root).as_posix()
                except ValueError:
                    shown = str(receipt)
                tail = f"{stated} | {shown}"
            else:
                tail = "no receipt"
            what = " ".join(_what(folder, check).split())
            lines.append(f"{folder.name} | {domain} | {what} | {tail}")
    return sorted(lines)
