"""Build pipeline/data/*.json: the place names and boundary centres the refresh looks up. Run by hand, rarely.

The refresh itself needs none of these downloads, because their results are kept in the repository:

  places.json            countries and states (Natural Earth, public domain) and India's districts (GeoNames, CC BY 4.0)
  boundary-centres.json  centre of each open project boundary (Karnik et al. 2024, CC BY 4.0)

  python pipeline/build_reference.py --countries ne_50m_admin_0_countries.geojson \
      --states ne_10m_admin_1_states_provinces.geojson --india IN.txt --boundaries project-boundaries.pmtiles
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

OUT = Path(__file__).parent / "data"


def clean(value):
    return value if value not in (None, "", "-99", -99) else None


def countries(path: Path) -> list[dict]:
    out = []
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        p = f["properties"]
        if p["ADMIN"] in ("Ashmore and Cartier Islands", "Indian Ocean Territories"):
            continue                    # Natural Earth gives them Australia's code
        names = {p.get(k) for k in ("ADMIN", "NAME", "NAME_LONG", "FORMAL_EN", "NAME_EN", "BRK_NAME")}
        out.append({
            "iso2": clean(p.get("ISO_A2_EH")) or clean(p.get("ISO_A2")), "name": p["ADMIN"],
            "names": sorted(n for n in names if n), "lon": round(p["LABEL_X"], 4), "lat": round(p["LABEL_Y"], 4),
        })
    return sorted(out, key=lambda c: c["name"])


def states(path: Path) -> list[dict]:
    out = []
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        p = {k.lower(): v for k, v in f["properties"].items()}
        name = clean(p.get("name_en")) or clean(p.get("name"))
        iso2 = clean(p.get("iso_a2"))
        if not name or not iso2 or p.get("longitude") is None:
            continue
        names = {p.get("name"), p.get("name_en"), p.get("woe_name"), p.get("gn_name")}
        names |= {part.strip() for part in (p.get("name_alt") or "").split("|")}
        out.append({
            "iso2": iso2, "code": clean(p.get("iso_3166_2")), "postal": clean(p.get("postal")), "name": name,
            "names": sorted(n for n in names if n and len(n) > 1),
            "lon": round(p["longitude"], 4), "lat": round(p["latitude"], 4),
        })
    return sorted(out, key=lambda s: (s["iso2"], s["name"]))


def india_districts(path: Path) -> list[dict]:
    """ADM2 rows of GeoNames' India file, with the name of the state each one is in."""
    state_of, rows = {}, []
    with open(path, encoding="utf-8") as handle:
        for r in csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r[7] == "ADM1":
                state_of[r[10]] = r[1]
            elif r[7] == "ADM2":
                rows.append(r)
    out = []
    for r in rows:
        state = state_of.get(r[10])
        if state:
            alt = [a for a in r[3].split(",") if a and a.isascii() and len(a) > 3]
            out.append({"name": r[1], "names": sorted({r[1], r[2], *alt}), "state": state,
                        "lon": round(float(r[5]), 4), "lat": round(float(r[4]), 4)})
    return sorted(out, key=lambda d: (d["state"], d["name"]))


def boundary_centres(path: Path, zoom: int = 6) -> dict[str, list[float]]:
    """project id -> [lon, lat] from the boundary tiles' "centroids" layer, read at one zoom level."""
    import gzip

    import mapbox_vector_tile
    from pmtiles.reader import MmapSource, Reader, all_tiles

    out: dict[str, list[float]] = {}
    with open(path, "rb") as f:
        for (z, x, y), data in all_tiles(Reader(MmapSource(f)).get_bytes):
            if z != zoom:
                continue
            try:
                data = gzip.decompress(data)
            except OSError:
                pass
            layer = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get("centroids")
            if not layer:
                continue
            extent, n = layer.get("extent", 4096), 2 ** z
            for feat in layer["features"]:
                pid, geom = feat["properties"].get("project_id"), feat["geometry"]
                if not pid or geom["type"] != "Point":
                    continue
                px, py = geom["coordinates"]
                lon = (x + px / extent) / n * 360.0 - 180.0
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / extent) / n))))
                out.setdefault(pid, [round(lon, 5), round(lat, 5)])
    return dict(sorted(out.items()))


def write(name: str, data) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("countries", "states", "india", "boundaries"):
        ap.add_argument(f"--{name}", required=True, type=Path)
    a = ap.parse_args()
    places = {"countries": countries(a.countries), "states": states(a.states), "india_districts": india_districts(a.india)}
    write("places.json", places)
    centres = boundary_centres(a.boundaries)
    write("boundary-centres.json", centres)
    print({k: len(v) for k, v in places.items()}, "boundary centres:", len(centres))


if __name__ == "__main__":
    main()
