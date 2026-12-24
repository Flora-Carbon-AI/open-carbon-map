"""Simplified outlines of the mapped projects, one small polygon each, for readers that need a shape and not a tile.

Input: the GeoPackages of Karnik et al. (2024), "A global database of nature-based carbon offset project boundaries"
(Renoster), CC BY 4.0, https://doi.org/10.5281/zenodo.11459391. The data set does not change, so this runs once.

  pip install geopandas pyogrio shapely
  python pipeline/build_outlines.py <folder of .gpkg files> public/data/outlines.geojson

Each project is one MultiPolygon, simplified to about 100 m, holes and specks under about 1 hectare left out. Only the
projects on the map (pipeline/data/boundary-centres.json) are written.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import geopandas
import shapely
from shapely.geometry import mapping
from shapely.ops import unary_union

ID = re.compile(r"(?:VCS|ACR|CAR|GLD|GS|CCB)\d+$")
STEP, SPECK, MAX_POINTS = 0.001, 1e-6, 2500           # degrees, square degrees (about 1 ha), corners per project


def polygons(shape):
    parts = getattr(shape, "geoms", [shape])
    return [p for part in parts for p in (polygons(part) if hasattr(part, "geoms") else [part]) if p.geom_type == "Polygon"]


def outline(shapes):
    pieces = [shapely.make_valid(s).simplify(STEP / 4) for s in shapes if s is not None and not s.is_empty]
    whole = unary_union([shapely.make_valid(p) for p in pieces])
    step = STEP
    while True:
        kept = [shapely.Polygon(p.exterior, [h for h in p.interiors if shapely.Polygon(h).area > SPECK * 25])
                for p in polygons(shapely.make_valid(whole.simplify(step)))]
        large = sorted((p for p in kept if p.area > SPECK), key=lambda p: -p.area) or sorted(kept, key=lambda p: -p.area)[:1]
        shape = shapely.make_valid(shapely.set_precision(shapely.MultiPolygon(large), 0.0001))
        if shapely.get_num_coordinates(shape) <= MAX_POINTS or step > 0.05:
            return shapely.MultiPolygon(polygons(shape))
        step *= 1.6


def main(folder: str, out: str) -> None:
    wanted = set(json.loads((Path(__file__).parent / "data/boundary-centres.json").read_text()))
    found = defaultdict(list)
    for path in sorted(Path(folder).glob("*.gpkg")):
        for layer in geopandas.list_layers(path)["name"]:
            frame = geopandas.read_file(path, layer=layer).to_crs(4326)
            column = max((c for c in frame.columns if c != frame.geometry.name),
                         key=lambda c: frame[c].astype(str).str.fullmatch(ID).mean())
            print(path.name, layer, len(frame), "id column:", column, "others:", list(frame.columns)[:12], flush=True)
            for pid, shape in zip(frame[column].astype(str), frame.geometry):
                if pid in wanted:
                    found[pid].append(shape)
    features = []
    for pid in sorted(found):
        shape = outline(found[pid])
        if shape.is_empty:
            print("no area:", pid)
            continue
        features.append({"type": "Feature", "properties": {"id": pid}, "geometry": json.loads(json.dumps(mapping(shape)))})
    text = json.dumps({"type": "FeatureCollection", "metadata": {
        "source": "Karnik et al. 2024 (Renoster), CC BY 4.0, https://doi.org/10.5281/zenodo.11459391",
        "note": "Simplified to about 100 m or coarser. For looking up which project covers a place, not for measuring."},
        "features": features}, separators=(",", ":"))
    Path(out).write_text(text + "\n")
    print(f"{len(features)} outlines of {len(wanted)} wanted, {len(text):,} characters; missing: {sorted(wanted - set(found))[:20]}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
