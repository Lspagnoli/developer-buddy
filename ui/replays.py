import json
from pathlib import Path

REPLAY_DIR = Path(__file__).resolve().parent.parent / "replays"


def list_replays() -> list[Path]:
    files = REPLAY_DIR.glob("*.json") if REPLAY_DIR.exists() else []
    return sorted(files, key=lambda p: ("transcript" not in p.name, p.name))


def replay_label(path: Path) -> str:
    kind = "includes model conversation" if "transcript" in path.name else "earlier format"
    return f"{path.stem.replace('_', ' ')}  ({kind})"


def load_replay(path: Path) -> dict:
    return json.loads(path.read_text())