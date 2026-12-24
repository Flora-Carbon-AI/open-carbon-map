"""Refresh the map's project records. Runs by itself every two weeks (.github/workflows/refresh-data.yml).

  python pipeline/refresh.py                 # look for a newer release, and update public/data if it is sound
  python pipeline/refresh.py --workbook x.xlsx --release v2026-10    # the same from a file already downloaded
  python pipeline/refresh.py --dry-run       # write the report only, never the map's records

What it does, in order:
  1. finds the newest release of Berkeley's Voluntary Registry Offsets Database (CC BY 4.0) and stops if the map has it;
  2. reads it, places each project (mapped boundary, else district or state, else country) and matches it by id;
  3. compares each registry with the records on the map, and holds back a list that looks cut short or damaged;
  4. writes public/data/projects.geojson, public/data/status.json (how fresh each registry is) and data-log/<date>.*

A registry the source does not cover (Cercarbono) keeps its records and its own, older date.
Exit code: 0 done or nothing new, 3 one or more registries were held back, 1 the source could not be used.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from openmap import vrod  # noqa: E402
from openmap.compare import WATCHED, RegistryChange, compare_registry, record_key, report_markdown  # noqa: E402
from openmap.places import DATA, Gazetteer  # noqa: E402
from openmap.types import project_type  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAP_FILE = ROOT / "public/data/projects.geojson"
STATUS_FILE = ROOT / "public/data/status.json"
LOG_DIR = ROOT / "data-log"
VROD_SOURCE = "berkeley-vrod"
OLD_SOURCE = "carbonplan-offsetsdb"
TEXT_LIMIT = 300


def clip(text: str | None) -> str | None:
    return text if not text or len(text) <= TEXT_LIMIT else text[:TEXT_LIMIT - 1].rstrip() + "…"


def to_feature(record: dict, places: Gazetteer, centres: dict[str, tuple[str, list[float]]], as_of: str) -> dict:
    """One project of the workbook as a map feature."""
    kind, _known = project_type(record["source_type"])
    country = places.country(record["country"])
    props = {
        "id": record["id"].removeprefix("ISO") if record["registry"] == "Isometric" else record["id"],
        "name": clip(record["name"]) or record["id"], "registry": record["registry"], "type": kind,
        "source_type": record["source_type"], "methodology": clip(record["methodology"]), "status": record["status"],
        "country": country["name"] if country else record["country"], "iso2": country["iso2"] if country else None,
        "developer": clip(record["developer"]), "issued": record["issued"], "retired": record["retired"],
        "yearly": record.get("yearly"),
        "url": record["url"], "listed": record["listed"], "registered": record["registered"],
    }
    where = places.place(country["iso2"] if country else None, record["state"], record["site"], record["name"],
                         record["description"])
    props["state"] = ", ".join(where.states) or None
    props["district"] = where.district
    props["place_basis"] = where.basis
    centre = centres.get(record_key(props))
    if centre:
        props["boundary_id"], point = centre
        props["precision"] = "derived_boundary"
    elif where.point:
        point, props["precision"] = list(where.point), "region_text"
    elif country:
        point, props["precision"] = [country["lon"], country["lat"]], "country_only"
    else:
        point, props["precision"] = None, "none"
    props["as_of"] = as_of
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": point} if point else None,
            "properties": {k: v for k, v in props.items() if v not in (None, "")}}


def boundary_index(centres: dict[str, list[float]]) -> dict[str, tuple[str, list[float]]]:
    """record key -> (id used in the boundary tiles, centre)."""
    registry = {"VCS": "Verra", "CAR": "Climate Action Reserve", "ACR": "ACR", "CCB": "Cercarbono", "GLD": "Gold Standard"}
    return {record_key({"id": pid, "registry": registry[pid.rstrip("0123456789")]}): (pid, point)
            for pid, point in centres.items() if pid.rstrip("0123456789") in registry}


def carried(feature: dict, as_of: str) -> dict:
    """A record from the old file, kept as it is, with its own date."""
    props = dict(feature["properties"])
    props.setdefault("as_of", as_of)
    if props.get("precision") == "derived_boundary":
        props.setdefault("boundary_id", props["id"])
    return {**feature, "properties": props}


def sort_key(feature: dict):
    p = feature["properties"]
    digits = "".join(ch for ch in p["id"] if ch.isdigit())
    return p["registry"], int(digits[:9] or 0) if p["registry"] != "Isometric" else 0, p["id"]


def build(book: vrod.Workbook, current: dict, places: Gazetteer, centres: dict) -> tuple[list[dict], list[RegistryChange]]:
    old, new = defaultdict(list), defaultdict(list)
    old_meta = current.get("metadata", {})
    old_date = old_meta.get("data_through") or old_meta.get("offsetsdb_date") or "2026-06-01"
    for f in current["features"]:
        old[f["properties"]["registry"]].append(f)
    for r in book.records:
        new[r["registry"]].append(to_feature(r, places, centres, book.data_through))
    same_source = old_meta.get("source") == VROD_SOURCE
    # The first run changes source. The two sources word status and type differently, so those are compared from then on.
    fields = WATCHED if same_source else ("country",)
    features, changes = [], []
    for registry in sorted(set(old) | set(new) | set(vrod.REGISTRIES.values())):
        before = [f["properties"] for f in old[registry]]
        if registry not in vrod.REGISTRIES.values():
            kept = [carried(f, old_date) for f in old[registry]]
            as_of = max((f["properties"]["as_of"] for f in kept), default=None)
            features += kept
            changes.append(RegistryChange(registry, len(kept), len(kept), OLD_SOURCE, as_of, "carried"))
            continue
        change = compare_registry(registry, before, [f["properties"] for f in new[registry]], VROD_SOURCE,
                                  book.data_through, fields)
        if change.decision == "held":
            kept = [carried(f, old_date) for f in old[registry]]
            change.as_of = max((f["properties"]["as_of"] for f in kept), default=None)
            features += kept
        else:
            features += new[registry]
        changes.append(change)
    return sorted(features, key=sort_key), changes


def metadata(features: list[dict], changes: list[RegistryChange], book: vrod.Workbook, places: Gazetteer) -> dict:
    props = [f["properties"] for f in features]
    precision = Counter(p["precision"] for p in props)
    return {
        "source": VROD_SOURCE, "release": book.release, "data_through": book.data_through,
        "citation": vrod.CITATION.format(year=book.release[1:5], release=book.release),
        "projects": len(props), "with_boundary": precision["derived_boundary"], "with_region": precision["region_text"],
        "country_only": precision["country_only"], "unplaced": precision["none"],
        "types": dict(Counter(p["type"] for p in props).most_common()),
        "registries": dict(Counter(p["registry"] for p in props).most_common()),
        "as_of": {c.registry: c.as_of for c in changes},
        "country_centres": country_centres(props, places),
    }


def country_centres(props: list[dict], places: Gazetteer) -> dict[str, list[float]]:
    found = {p["country"]: places.country(p["country"]) for p in props if p.get("country")}
    return {name: [c["lon"], c["lat"]] for name, c in sorted(found.items()) if c}


def write_json(path: Path, data, indent: int | None = None) -> None:
    """Written beside the target and moved over it, so a run that dies half way leaves the old file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text + "\n", encoding="utf-8")
    temp.replace(path)


def log_name(folder: Path, today: str) -> str:
    """The day's name, or the day with a number when that day already has a report: a report is never written over."""
    name, n = today, 2
    while (folder / f"{name}.md").exists() or (folder / f"{name}.json").exists():
        name, n = f"{today}-{n}", n + 1
    return name


def run(args: argparse.Namespace) -> int:
    today = args.today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    current = json.loads(args.map_file.read_text(encoding="utf-8"))
    have = current.get("metadata", {}).get("release")
    status = json.loads(args.status_file.read_text(encoding="utf-8")) if args.status_file.exists() else {}
    if args.workbook:
        release = vrod.Release(args.release, "")
    else:
        release = vrod.latest_release()
    if have and release.order <= vrod.Release(have, "").order and not args.force:
        print(f"Nothing new: the map has {have}, and the newest release is {release.name}.")
        if not args.dry_run:
            write_json(args.status_file, {**status, "checked_on": today, "newest_release_seen": release.name}, indent=1)
        return 0
    with tempfile.TemporaryDirectory() as temp:
        path = args.workbook or vrod.download(release, Path(temp) / "vrod.xlsx")
        book = vrod.read_workbook(path, release.name)
    held_date = current.get("metadata", {}).get("data_through")
    if held_date and book.data_through < held_date:
        raise vrod.SourceError(f"the workbook's data ends {book.data_through}, before the map's {held_date}")

    centres = boundary_index(json.loads((DATA / "boundary-centres.json").read_text(encoding="utf-8")))
    places = Gazetteer()
    features, changes = build(book, current, places, centres)
    meta = metadata(features, changes, book, places)
    unknown_types = Counter(r["source_type"] for r in book.records if not project_type(r["source_type"])[1])
    markdown = report_markdown(changes, today, release.name, have)
    if unknown_types:
        markdown += "\nProject types to add to `openmap/types.py`: " + ", ".join(map(str, unknown_types)) + "\n"
    held = [c for c in changes if c.decision == "held"]
    print(markdown[:6000])
    print(json.dumps({k: v for k, v in meta.items() if k != "country_centres"}, indent=1, ensure_ascii=False))
    if args.report:
        args.report.write_text(markdown, encoding="utf-8")
    if args.dry_run:
        return 3 if held else 0

    detail = {"checked_on": today, "release": release.name, "previous": have, "registries": [
        {**c.summary(), "new_projects": [{k: r.get(k) for k in ("id", "name", "state", "country")} for r in c.new],
         "gone_projects": c.gone, "changed_projects": c.changed} for c in changes]}
    name = log_name(args.log_dir, today)
    write_json(args.log_dir / f"{name}.json", detail)
    (args.log_dir / f"{name}.md").write_text(markdown, encoding="utf-8")
    write_json(args.map_file, {"type": "FeatureCollection", "metadata": meta, "features": features})
    write_json(args.status_file, {
        "checked_on": today, "updated_on": today, "release": release.name, "newest_release_seen": release.name,
        "data_through": book.data_through, "projects": meta["projects"], "registries": [c.summary() for c in changes],
    }, indent=1)
    return 3 if held else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workbook", type=Path, help="read this file instead of downloading")
    ap.add_argument("--release", help="release name of --workbook, for example v2026-10")
    ap.add_argument("--dry-run", action="store_true", help="report only; the map's records are not written")
    ap.add_argument("--force", action="store_true", help="rebuild even when the map already has this release")
    ap.add_argument("--report", type=Path, help="also write the report here")
    ap.add_argument("--today", help=argparse.SUPPRESS)
    ap.add_argument("--map-file", type=Path, default=MAP_FILE, help=argparse.SUPPRESS)
    ap.add_argument("--status-file", type=Path, default=STATUS_FILE, help=argparse.SUPPRESS)
    ap.add_argument("--log-dir", type=Path, default=LOG_DIR, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if bool(args.workbook) != bool(args.release):
        ap.error("--workbook and --release go together")
    try:
        return run(args)
    except (vrod.SourceError, OSError) as error:
        print(f"Not updated: {error}. The map keeps the records it has.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
