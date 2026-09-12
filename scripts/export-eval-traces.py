"""Bundle the synthetic traces referenced by measured evaluation reports."""

import json
import re
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
destination = root / "eval/results/traces"
destination.mkdir(exist_ok=True)
exported = set()
for report in (root / "eval/results").glob("*.json"):
    for row in json.loads(report.read_text(encoding="utf-8")).get("results", []):
        trace_id = row.get("trace_id", "")
        if not re.fullmatch(r"[0-9a-f]{32}", trace_id):
            continue
        source = root / "runtime/traces" / f"{trace_id}.json"
        if source.exists():
            shutil.copyfile(source, destination / source.name)
            exported.add(trace_id)
        elif not (destination / f"{trace_id}.json").exists():
            raise FileNotFoundError(f"Missing evaluation trace: {trace_id}")
print(f"Exported {len(exported)} synthetic evaluation traces.")
