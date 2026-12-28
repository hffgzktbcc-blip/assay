import json
from pathlib import Path

REQUIRED = ("id", "script", "targets")


def _validate(path: Path, data: dict) -> None:
    """Refuse values of the wrong type before anything runs."""
    def strings(value):
        return isinstance(value, list) and all(isinstance(v, str) for v in value)

    ok = {"id": isinstance(data["id"], str),
          "script": isinstance(data["script"], str) and bool(data["script"]),
          "targets": isinstance(data["targets"], dict)
                     and all(isinstance(t, dict) for t in data["targets"].values()),
          "args": strings(data["args"]),
          "inputs": strings(data["inputs"]),
          "input_sha256": isinstance(data.get("input_sha256") or {}, dict)}
    for key, good in ok.items():
        if not good:
            raise ValueError(f"check {path} has a bad '{key}'")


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
    _validate(path, data)
    data["_dir"] = str(path.parent)
    return data
