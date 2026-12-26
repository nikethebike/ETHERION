import os
from pathlib import Path


def data_directory() -> Path:
    override = os.getenv("ETHERION_DATA_DIR")
    if override:
        path = Path(override).expanduser()
        if not path.is_absolute():
            raise ValueError("ETHERION_DATA_DIR must be an absolute path")
        return path
    # Keep existing Windows installations working on the project's drive.
    legacy = Path(Path(__file__).resolve().anchor) / "ETHERION-DATA"
    if os.name == "nt" and legacy.is_dir():
        return legacy
    return Path.home() / "ETHERION-DATA"


DATA_DIR = data_directory()
