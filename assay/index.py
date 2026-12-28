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
# "no verdict" rather than a guess. The rule leans one way on purpose: a
# statement that looks like a failure should not be listed as a match. It reads
# words, not meaning, so "match" is limited to the phrasings listed below.
#
# Only the headline clause is read: the text before the first ";" or the
# first contrast word ("but", "however", ...). A later clause is usually about
# controls or scope ("...; a degree-preserving shuffle does not"), so it does
# not decide the verdict, but a contrast clause means the statement is
# qualified, and a qualified positive is not an overall match.
POSITIVE_ROOTS = ("reproduc", "match", "consistent", "agree")
# A word that is itself a failure: "inconsistent", "mismatch", "disagrees",
# "irreproducible", "unmatched", "discrepancy_found", "contradicts".
NEGATIVE_PREFIXES = ("in", "ir", "un", "dis", "mis", "non")
NEGATIVE_WORDS = ("discrepanc", "contradict", "refut", "fail", "unsuccessful", "impossible")
# A negator turns a positive word into a failure when it stands at most this
# many words before it: "not reproduced", "does not match", "fails to
# reproduce", "cannot be reproduced", "no longer matches".
NEGATORS = {"not", "no", "never", "cannot", "can't", "nor", "neither", "fail", "fails",
            "failed", "failing", "unable", "isn't", "doesn't", "didn't", "don't", "wasn't",
            "aren't", "weren't", "won't", "couldn't", "none", "zero", "nothing"}
NEGATION_WINDOW = 3
# A positive headline that carries one of these is qualified, not a match.
HEDGES = {"partially", "partly", "mostly", "largely", "nearly", "almost", "broadly",
          "roughly", "some", "most", "only"}
# "0 of 5", "0/5": a count of zero is a failure however far off the verb is.
ZERO_COUNT = re.compile(r"(?<![\d.,])0\s*(?:of|out of|/)\s*[1-9]")
CONTRAST = ("but", "however", "although", "though", "except", "yet", "whereas")


def _words(text: str) -> list:
    # "_" splits words, so the schema's "numbers_reproduced" and
    # "discrepancy_found" read like their prose forms.
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text)


def _is_positive(word: str) -> bool:
    return word.startswith(POSITIVE_ROOTS)


def _is_negative(word: str) -> bool:
    if any(word.startswith(stem) for stem in NEGATIVE_WORDS):
        return True
    return any(word.startswith(prefix) and word[len(prefix):].startswith(POSITIVE_ROOTS)
               for prefix in NEGATIVE_PREFIXES)


def _text(path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# "match" is only reported for a phrasing on this list. Spotting failure words
# can never be complete ("hardly", "after correcting by hand"), so an unknown
# positive wording is "no verdict" until it is added here and in the tests.
ACCEPTED_HEADLINES = tuple(re.compile(p) for p in (
    r"match(?:es)?|reproduced|numbers_reproduced|it reproduces the paper",
    r"([1-9]\d*)(?: of |/)\1 (?:values|rows) match",
    r"the printed table(?: \d+)?(?: sdis)? (?:is|are) reproduced"
    r"(?: under the paper's (?:own )?(?:rule|exclusion))?",
))
# Free-form sentences are accepted only whole, exactly as a receipt states
# them: a pattern with a gap in it lets "the value is wrong, ..." through.
ACCEPTED_SENTENCES = (
    "the released firas monopole spectrum is a blackbody at t = 2.725009 k, "
    "consistent with the paper's 2.725 k (1996: 2.728 +/- 0.004 k, 95%)",
    "the paper's algorithm on the released karate club network gives q = 49/117 = "
    "0.418803, which reproduces table i's 0.419 at its printed precision",
    "the algorithm gives q = 0.418803, which reproduces table i",
    "the paper's algorithm gives q = 0.418803, which reproduces table i's 0.419",
)
# What may follow the headline after a ";".
ACCEPTED_CLAUSES = (
    "residuals are consistent with zero",
    "a degree-preserving shuffle does not",
    "the same network relabeled gives the same q, and a degree-preserving shuffle does not",
)
# What may follow a bold headline on the same line.
ACCEPTED_TAILS = ("", "under the")


def _accepted(s: str) -> bool:
    """Whether a lower-cased, single-spaced statement is a listed match."""
    bold = re.match(r"^\*\*(.+?)\*\*(.*)$", s)
    if bold:
        if bold.group(2).strip() not in ACCEPTED_TAILS:
            return False
        s = bold.group(1)
    headline, *clauses = [part.strip().rstrip(".").strip() for part in s.split(";")]
    listed = (headline in ACCEPTED_SENTENCES
              or any(p.fullmatch(headline) for p in ACCEPTED_HEADLINES))
    return listed and all(c in ACCEPTED_CLAUSES for c in clauses)


def _classify(statement: str):
    """The three-word verdict a statement states, or None."""
    s = " ".join(statement.lower().split())
    if "could not check" in s or "could_not_check" in s:
        return "could not check"
    # The headline clause ends at the first ";" or contrast word.
    headline = _words(s.split(";", 1)[0])
    contrast_at = next((i for i, w in enumerate(headline) if w in CONTRAST), None)
    if contrast_at is not None:
        headline = headline[:contrast_at]
    if any(_is_negative(w) for w in headline) or ZERO_COUNT.search(s.split(";", 1)[0]):
        return "not reproduced"
    positives = [i for i, w in enumerate(headline) if _is_positive(w)]
    for i in positives:
        if any(w in NEGATORS for w in headline[max(0, i - NEGATION_WINDOW):i]):
            return "not reproduced"
    if not positives:
        return None
    # A negator elsewhere in the headline, a hedge, or a contrast clause makes
    # the statement mixed: say so instead of guessing.
    if any(w in NEGATORS or w in HEDGES for w in headline) or contrast_at is not None:
        return None
    return "match" if _accepted(s) else None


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
