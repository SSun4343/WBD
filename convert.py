"""Preserve the last good world snapshot when CSV download or validation fails."""
import csv
import io
import json
import os
import re
from pathlib import Path


# Live worlds dereference these DataTokens directly, even on a player's first game.
# Keep these strings until every consuming world uses TryGetValue.
LEGACY_STATS = ("AB", "H", "HR", "SB", "AVG", "OBP", "SLG", "wRC+",
                "ERA", "IP", "K", "WHIP", "ERA+")


def compact_player(row):
    # The world treats an absent PFP key as an old snapshot where all
    # profiles have images. Explicitly retain the "no image" state.
    result = {key: value for key, value in row.items() if key.strip() and value.strip()}
    if "PFP" in row and "PFP" not in result:
        result["PFP"] = "N"
    if all(key in row for key in LEGACY_STATS):
        for key in (*LEGACY_STATS, "Rank"):
            result.setdefault(key, "")
    return result


def parse_players(source, *, require_world=False):
    reader = csv.DictReader(io.StringIO(source.lstrip("\ufeff")))
    if not reader.fieldnames or not {"Name", "Index", "Team"}.issubset(reader.fieldnames):
        raise ValueError("Missing player headers")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Duplicate player header")
    if require_world and not {"PFP", "Bat Song", "Pitch Song", *LEGACY_STATS}.issubset(reader.fieldnames):
        raise ValueError("Incomplete world player headers")
    rows = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed player row")
        if not row["Name"].strip():
            if any(value.strip() for value in row.values()):
                raise ValueError("Player identity missing")
            continue
        for key in ("Index", "Team"):
            value = row[key].strip()
            if value and (not re.fullmatch(r"[0-9]+", value) or int(value) > 2147483647):
                raise ValueError("Invalid player number")
        if any(value.strip() for key, value in row.items() if key not in {"Name", "L"}):
            rows.append(compact_player(row))
    if not rows:
        raise ValueError("Empty player snapshot")
    return rows


def convert(source=Path("data.csv"), target=Path("data.json"), *, require_world=False):
    rows = parse_players(source.read_text(encoding="utf-8"), require_world=require_world)
    temporary = target.with_name(target.name + ".tmp")
    try:
        temporary.write_text(
            json.dumps(rows, separators=(",", ":"), ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    convert(require_world=True)
