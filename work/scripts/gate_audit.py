"""Operator-side gate audit over the persisted review database.

Runs the same authorization matrix the service uses, for each scenario request,
and records the exact admission/deny reasons. This local maintenance view is
NOT part of the reader-facing responses (which stay VISIBLE_SCOPE_ONLY).
Run: python3 -I work/scripts/gate_audit.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mealhandoff.desk import SearchDesk  # noqa: E402
from mealhandoff.settings import configuration, read, default_sample  # noqa: E402
from mealhandoff.storage import CHANNELS  # noqa: E402
from mealhandoff.station_scope.contracts import Reader  # noqa: E402
from mealhandoff.station_scope.service import restrict  # noqa: E402
from mealhandoff.transfer_context.service import prepare  # noqa: E402

CLOCK = 1790016000  # frozen review clock shared with the dirty-workbook demo
DB = ROOT / "work" / "cli-desk.sqlite3"
REQ_DIR = ROOT / "work" / "inputs" / "requests"
OUT = ROOT / "work" / "out" / "14-gate-audit.json"

config = configuration()
actor = Reader.decode(read(default_sample())["reader"])
desk = SearchDesk(DB, clock=lambda: CLOCK)

with desk.repository.transaction(read=True) as state:
    editions = {channel: state.edition(channel) for channel in CHANNELS}

audit = {"clock": CLOCK, "reader": {"name": actor.name, "roles": list(actor.roles)}, "requests": {}}
for path in sorted(REQ_DIR.glob("turn*.json")):
    raw = json.loads(path.read_text(encoding="utf-8"))
    demand = prepare(dict(raw, at=CLOCK), clock=CLOCK,
                     dictionary=editions["dictionary"].data, settings=config)
    safe_rows = {k: v for k, v in editions["catalog"].data["rows"].items()
                 if k not in set(editions["catalog"].data.get("retired", []))}
    gates = restrict(safe_rows, editions["policy"].data, demand, actor, CLOCK, confidential=True)
    audit["requests"][path.name] = {
        "id": raw["id"],
        "facets": dict(demand.facets),
        "valid_keys": sorted(gates.valid),
        "denied": gates.denied,
        "restriction_summary": gates.review,
    }

OUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(audit, ensure_ascii=False, indent=2))
