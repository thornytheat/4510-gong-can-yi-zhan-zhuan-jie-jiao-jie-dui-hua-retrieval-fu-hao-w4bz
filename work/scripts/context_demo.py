"""Demonstrate balanced cross-turn context handling on a fresh register.

Turn A: send-station opening with temperature/language conditions (receipt kept
current — no rule change between turns).
Turn B: a continuation ("那么接收站这边呢") that restates NO filters. The
service must inherit desk continuity from the prior receipt context, re-derive
duty=receive from the new wording (never reuse the prior send duty), append
only bounded prior terms, and keep the send-station memo H-27 out via the
current duty gate.

Run: python3 -I work/scripts/context_demo.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mealhandoff.desk import SearchDesk  # noqa: E402
from mealhandoff.settings import read, default_sample  # noqa: E402
from mealhandoff.station_scope.contracts import Reader  # noqa: E402

CLOCK = 1790016000
DB = ROOT / "work" / "context-demo.sqlite3"
for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()

desk = SearchDesk(DB, clock=lambda: CLOCK)
fixture = read(default_sample())
actor = Reader.decode(fixture["reader"])
desk.seed()

opening = json.loads((ROOT / "work" / "inputs" / "requests" / "turn1-send.json").read_text(encoding="utf-8"))
opening["id"] = "ctx-send-base"
first = desk.query(opening, actor)

followup = {
    "id": "ctx-receive-cont",
    "text": "那么接收站这边呢",
    "at": 1790005800,
    "start": 1790016000,
    "stop": 1790019200,
    "limit": 4,
    "prior": "ctx-send-base",
}
second = desk.query(followup, actor)


def cite_brief(d):
    return [{"key": c.get("source_id") or c.get("key"), "edition": c.get("edition"),
             "section": c.get("section"), "desk": c.get("desk"), "duty": c.get("duty"),
             "span": c.get("span"), "quote": c.get("quote")} for c in d["citations"]]


bundle = {
    "clock": CLOCK,
    "opening": {"id": first["id"], "context": first.get("context"),
                "citation_keys": [c.get("source_id") or c.get("key") for c in first["citations"]],
                "answer": first.get("answer")},
    "followup": {"id": second["id"], "text": followup["text"],
                 "query_context_status": second["query"]["context"],
                 "normalized": second["query"]["normalized"],
                 "inherited_facets": second.get("context"),
                 "carried_terms_tail": second["query"]["terms"][:12],
                 "decision": second["decision"],
                 "answer": second.get("answer"),
                 "citations": cite_brief(second),
                 "coverage": second["coverage"]},
    "checks": {
        "prior_context_was_current": second["query"]["context"] == "current",
        "duty_switched_to_receive": second.get("context", {}).get("duty") == "receive",
        "desk_continuity_maple": second.get("context", {}).get("desk") == "maple",
        "send_memo_H27_absent": all((c.get("source_id") or c.get("key")) != "H-27" for c in second["citations"]),
        "pine_memo_H21_absent": all((c.get("source_id") or c.get("key")) != "H-21" for c in second["citations"]),
    },
}
out = ROOT / "work" / "out" / "19-context-inheritance.json"
out.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(bundle["checks"], ensure_ascii=False, indent=2))
print("followup facets:", bundle["followup"]["inherited_facets"])
print("followup answer:\n" + bundle["followup"]["answer"])
for c in bundle["followup"]["citations"]:
    print("CITE", c["key"], "ed", c["edition"], "§", c["section"], c["desk"], c["duty"], c["span"], repr(c["quote"]))
print("wrote", out.relative_to(ROOT))
