"""Database utilities: load, save, backup, atomic write."""
import os
import json
import shutil
from datetime import datetime
from typing import Dict

DEFAULT_DB: Dict = {
    "python": {
        "category": "Technology",
        "title": "Python (Programming Language)",
        "content": (
            "Python is a high-level, general-purpose programming language. Its design "
            "philosophy emphasises code readability with the use of significant indentation. "
            "Python is dynamically typed and garbage-collected.\n\n"
            "Key Concepts:\n"
            "  •  Variables & Data Types\n"
            "  •  Control Flow (if/else, loops)\n"
            "  •  Object-Oriented Programming\n"
            "  •  Extensive Standard Library"
        ),
    },
}


def load_db(path: str) -> Dict:
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            backup = path + ".corrupt_" + datetime.now().strftime("%Y%m%d%H%M%S")
            try:
                shutil.copy2(path, backup)
            except Exception:
                pass
    data = dict(DEFAULT_DB)
    save_db(path, data)
    return data


def save_db(path: str, data: Dict):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    os.replace(temp, path)


def backup_db(path: str, dest: str = None) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    dest = dest or (path + ".backup_" + datetime.now().strftime("%Y%m%d%H%M%S"))
    shutil.copy2(path, dest)
    return dest
