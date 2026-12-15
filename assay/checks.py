import json
from pathlib import Path

REQUIRED = ("id", "script", "targets")


def load_check(path) -> dict:
    """Load and validate a check definition."""
    path = Path(path)
    data = json.loads(path.read_text())
    for key in REQUIRED:
        if key not in data:
            raise ValueError(f"check {path} is missing '{key}'")
    data.setdefault("args", [])
    data.setdefault("inputs", [])
    data.setdefault("fetch", None)  # script that downloads inputs kept out of git
    data["_dir"] = str(path.parent)
    return data
