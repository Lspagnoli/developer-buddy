import json
from pathlib import Path

REPLAY_DIR = Path(__file__).resolve().parent.parent / "replays"
CASE_ORDER = ("calculator", "task_counter", "average")


def _sort_key(path: Path) -> tuple:
    case_rank = next((i for i, case in enumerate(CASE_ORDER) if path.name.startswith(case)), len(CASE_ORDER))
    return ("final" not in path.name, "transcript" not in path.name, case_rank, path.name)


def list_replays() -> list[Path]:
    files = REPLAY_DIR.glob("*.json") if REPLAY_DIR.exists() else []
    return sorted(files, key=_sort_key)


def replay_label(path: Path) -> str:
    kind = "includes model conversation" if "transcript" in path.name else "earlier format"
    return f"{path.stem.replace('_', ' ')}  ({kind})"


def load_replay(path: Path) -> dict:
    return json.loads(path.read_text())