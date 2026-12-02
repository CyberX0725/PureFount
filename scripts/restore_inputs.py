"""Restore candidate inputs from pinned URLs and verify their exact bytes."""

import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / ".source-inputs"


def restore(item):
    name, record = item
    file = (INPUTS / name).resolve()
    if not file.is_relative_to(INPUTS):
        raise ValueError(f"Invalid input path: {name}")
    if file.exists():
        data = file.read_bytes()
        if len(data) == record["bytes"] and sha256(data).hexdigest() == record["sha256"]:
            return
    with urlopen(record["url"], timeout=45) as response:
        data = response.read()
    if record["transfer_encoding"] == "base64":
        data = base64.b64decode(data)
    if len(data) != record["bytes"] or sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Downloaded input does not match lock file: {name}")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)


if __name__ == "__main__":
    records = json.loads((ROOT / "sources.lock.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(restore, records.items()))
    print(f"Verified {len(records)} input files.")
