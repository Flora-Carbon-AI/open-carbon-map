"""Old records against new ones: what is new, what changed, what is gone, and whether the new list can be trusted.

The decision is made registry by registry. A list that looks cut short or damaged is held back, the records already on
the map stay exactly as they are, and the report says why.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# A real registry list does not lose more than this share of its projects between two refreshes.
MAX_GONE = 0.05
MIN_WITH_COUNTRY = 0.97
MIN_WITH_NAME = 0.99
MIN_WITH_DEVELOPER_KEPT = 0.90      # the share of filled developer names may not fall below this part of the old share

# Fields whose change a reader cares about. Credits move all the time, so they are counted apart.
WATCHED = ("name", "status", "type", "country", "developer")
CREDITS = ("issued", "retired")


def record_key(props: dict) -> str:
    """One key per project however a source writes its id: GLD13193 = GS13193, ACR0425 = ACR425, ISOF5X7 = its prj_ id."""
    prj = re.search(r"prj_[0-9A-Za-z]+", f"{props.get('id', '')} {props.get('url', '')}")
    if props.get("registry") == "Isometric" and prj:
        return "isometric:" + prj.group(0).lower()
    pid = str(props["id"]).strip().upper()
    match = re.fullmatch(r"([A-Z]+?)[\s\-]*0*(\d+)", pid)
    if match:
        prefix = {"GLD": "GS", "CDC": "CCB"}.get(match.group(1), match.group(1))
        pid = f"{prefix}{int(match.group(2))}"
    return f"{props.get('registry', '').lower()}:{pid}"


@dataclass
class RegistryChange:
    registry: str
    before: int
    after: int
    source: str | None = None
    as_of: str | None = None
    decision: str = "updated"                  # updated | unchanged | held | carried
    reasons: list[str] = field(default_factory=list)
    new: list[dict] = field(default_factory=list)
    gone: list[dict] = field(default_factory=list)
    changed: list[dict] = field(default_factory=list)
    credits_changed: int = 0

    def summary(self) -> dict:
        return {"registry": self.registry, "decision": self.decision, "source": self.source, "as_of": self.as_of,
                "before": self.before, "after": self.after, "new": len(self.new), "changed": len(self.changed),
                "gone": len(self.gone), "credits_changed": self.credits_changed, "reasons": self.reasons}


def _share(rows: list[dict], name: str) -> float:
    return sum(1 for r in rows if r.get(name)) / len(rows) if rows else 0.0


def problems(old: list[dict], new: list[dict], gone: int) -> list[str]:
    """Why a registry's new list should not replace the old one. Empty = it may."""
    found = []
    if not new:
        return ["the new list has no projects"]
    keys = Counter(record_key(r) for r in new)
    twice = [k for k, n in keys.items() if n > 1]
    if twice:
        found.append(f"{len(twice)} projects are listed twice, for example {twice[0]}")
    if old and gone > max(MAX_GONE * len(old), 3):
        found.append(f"{gone:,} of {len(old):,} projects are missing from it, which looks like a cut-off file")
    if _share(new, "name") < MIN_WITH_NAME:
        found.append("many projects have no name")
    if _share(new, "country") < MIN_WITH_COUNTRY and _share(new, "country") < _share(old, "country"):
        found.append("many projects have lost their country")
    if old and _share(new, "developer") < MIN_WITH_DEVELOPER_KEPT * _share(old, "developer"):
        found.append("many projects have lost their developer")
    if old and len({r.get("status") for r in new}) == 1 and len({r.get("status") for r in old}) > 3:
        found.append("every project has the same status")
    return found


def compare_registry(registry: str, old: list[dict], new: list[dict], source: str, as_of: str,
                     compare_fields: tuple[str, ...] = WATCHED) -> RegistryChange:
    """``compare_fields`` leaves out fields two different sources word differently (used once, when a source changes)."""
    before, after = {record_key(r): r for r in old}, {record_key(r): r for r in new}
    change = RegistryChange(registry, len(old), len(new), source, as_of)
    change.new = [after[k] for k in after if k not in before]
    change.gone = [before[k] for k in before if k not in after]
    for key in after.keys() & before.keys():
        a, b = before[key], after[key]
        fields = {f: [a.get(f), b.get(f)] for f in compare_fields if (a.get(f) or None) != (b.get(f) or None)}
        if fields:
            change.changed.append({"id": b["id"], "name": b.get("name"), "fields": fields})
        change.credits_changed += any((a.get(f) or 0) != (b.get(f) or 0) for f in CREDITS)
    change.changed.sort(key=lambda c: c["id"])
    change.reasons = problems(old, new, len(change.gone))
    if change.reasons:
        change.decision = "held"
    elif not (change.new or change.gone or change.changed or change.credits_changed):
        change.decision = "unchanged"
    return change


def report_markdown(changes: list[RegistryChange], checked_on: str, release: str, previous: str | None) -> str:
    held = [c for c in changes if c.decision == "held"]
    lines = [f"# Data refresh, {checked_on}", ""]
    if held:
        lines += ["**Held back:** " + "; ".join(f"{c.registry} ({', '.join(c.reasons)})" for c in held)
                  + ". The records already on the map were kept.", ""]
    lines += [f"Source: Berkeley {release}" + (f" (the map had {previous})" if previous and previous != release else ""), "",
              "| Registry | Result | Records to | Before | Now | New | Changed | Gone |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for c in changes:
        now = c.before if c.decision == "held" else c.after
        lines.append(f"| {c.registry} | {c.decision} | {c.as_of or ''} | {c.before:,} | {now:,} | {len(c.new):,} | "
                     f"{len(c.changed):,} | {len(c.gone):,} |")
    for title, pick in (("New projects", "new"), ("No longer listed", "gone")):
        rows = [(c.registry, r) for c in changes if c.decision == "updated" for r in getattr(c, pick)]
        if rows:
            lines += ["", f"## {title} ({len(rows):,})", ""]
            lines += [f"- {r['id']}: {r.get('name')} ({', '.join(filter(None, (registry, r.get('state'), r.get('country'))))})"
                      for registry, r in rows[:200]]
            if len(rows) > 200:
                lines.append(f"- ... and {len(rows) - 200:,} more in the JSON file beside this one")
    statuses = [(ch["id"], ch["name"], *ch["fields"]["status"]) for c in changes if c.decision == "updated"
                for ch in c.changed if "status" in ch["fields"]]
    if statuses:
        lines += ["", f"## Status changes ({len(statuses):,})", ""]
        lines += [f"- {i}: {name}: {a or 'none'} → {b or 'none'}" for i, name, a, b in statuses[:200]]
        if len(statuses) > 200:
            lines.append(f"- ... and {len(statuses) - 200:,} more in the JSON file beside this one")
    return "\n".join(lines) + "\n"
