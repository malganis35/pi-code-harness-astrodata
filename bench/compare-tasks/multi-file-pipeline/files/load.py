import csv
from pathlib import Path


def read(folder: str, name: str) -> list[dict[str, str]]:
    with (Path(folder) / name).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
