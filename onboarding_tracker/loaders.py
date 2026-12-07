from __future__ import annotations

import csv
import json
from pathlib import Path


def load_rules(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def rules_from_gs(path: Path) -> dict:
    """Parse the RULES_JSON string inside apps_script/Rules.gs so tests can confirm it matches config/rules.json."""
    text = path.read_text(encoding="utf-8")
    marker = "var RULES_JSON = "
    start = text.index(marker) + len(marker)
    end = text.index(";", start)
    literal = text[start:end].strip()
    return json.loads(json.loads(literal))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            {k: (v or "").strip() for k, v in row.items()}
            for row in csv.DictReader(handle)
            if any((v or "").strip() for v in row.values())
        ]
