"""Simplified outlines of the mapped projects, one small polygon each, for readers that need a shape and not a tile.

Input: the GeoPackages of Karnik et al. (2024), "A global database of nature-based carbon offset project boundaries"
(Renoster), CC BY 4.0, https://doi.org/10.5281/zenodo.11459391. The data set does not change, so this runs once.

  pip install geopandas pyogrio shapely
  python pipeline/build_outlines.py <folder of .gpkg files> public/data/outlines.geojson

Each project is one MultiPolygon, simplified to about 100 m (coarser when that leaves too many corners), without holes or specks
under about 1 hectare. Only the projects on the map (pipeline/data/boundary-centres.json) are written, and only when the
light shape still covers about the same area as the drawn one: a project of thousands of tiny plots, or one that is mostly
hole, gets no outline here rather than a wrong one. The map's own tiles still show it as drawn.
"""
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas
import numpy as np
import shapely
from shapely.geometry import mapping

ID = re.compile(r"(?:VCS|ACR|CAR|GLD|GS|CCB)\d+$")
STEP, SPECK = 0.001, 1e-6                             # degrees (about 100 m), square degrees (about 1 ha)
MAX_POINTS, MOST = 2500, 15000                        # corners aimed at per project, and never more than
LEAST, WIDEST = 0.7, 1.5                              # area of the light shape against the drawn one
MAX_PARTS = 4000                                      # separate pieces read per project


def largest(shape):
    """The biggest pieces that fit in MOST corners; only a project of thousands of plots loses its smallest ones."""
    pieces = sorted(shapely.get_parts(shape), key=lambda p: -p.area)
    kept, corners = [], 0
    for piece in pieces:
        corners += shapely.get_num_coordinates(piece)
        if kept and corners > MOST:
            break
        kept.append(piece)
    return shapely.multipolygons(kept)


def outline(shapes):
    """One light shape from everything drawn for a project. The sources hold up to millions of corners, so specks go
    first and corners are thinned before anything is joined. A plot too small for the step becomes a plain rectangle."""
    parts = shapely.get_parts(shapely.get_parts(np.array([s for s in shapes if s is not None and not s.is_empty])))
    parts = parts[shapely.get_type_id(parts) == 3]
    if not len(parts):
        return shapely.MultiPolygon()
    size = shapely.area(parts)
    parts = parts[size > SPECK] if (size > SPECK).any() else parts[[size.argmax()]]
    parts = parts[np.argsort(-shapely.area(parts))][:MAX_PARTS]
    step = STEP
    while True:
        rings = shapely.polygons(shapely.get_exterior_ring(parts))
        thin = shapely.simplify(rings, step, preserve_topology=False)
        lost = shapely.is_empty(thin) | ~(shapely.area(thin) > 0.7 * shapely.area(rings))     # a small plot flattened
        thin[lost] = shapely.minimum_rotated_rectangle(rings[lost])
        whole = shapely.union_all(shapely.buffer(thin, 0), grid_size=0.0001)
        kept = shapely.get_parts(whole)
        kept = kept[shapely.get_type_id(kept) == 3]
        solid = shapely.polygons(shapely.get_exterior_ring(kept))
        large = shapely.area(solid) > SPECK
        # Joined, never "made valid": a filled outline around a smaller one must swallow it, not turn it into a hole.
        shape = shapely.union_all(solid[large] if large.any() else solid, grid_size=0.0001)
        shape = shapely.multipolygons([p for p in shapely.get_parts(shape) if p.geom_type == "Polygon"])
        if shapely.get_num_coordinates(shape) <= MAX_POINTS or step > 0.05:
            return largest(shape)
        step *= 1.7


def rounded(geometry):
    walk = lambda c: [walk(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]  # noqa: E731
    return {"type": geometry["type"], "coordinates": walk(geometry["coordinates"])}


def tidy(shape):
    """The shape as it will be written; rounding can make a corner cross its neighbour."""
    written = shapely.geometry.shape(rounded(mapping(shape)))
    return written if written.is_valid else shapely.multipolygons(
        [p for p in shapely.get_parts(shapely.buffer(written, 0)) if p.geom_type == "Polygon"])


def one(item):
    pid, shapes = item
    began = time.time()
    shape = outline(shapes)
    corners = int(sum(shapely.get_num_coordinates(s) for s in shapes if s is not None))
    drawn = abs(sum(s.area for s in shapes if s is not None))           # some files draw their corners the other way round
    return pid, shape, corners, time.time() - began, shape.area / drawn if drawn else 1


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
    with ProcessPoolExecutor() as pool:
        done = list(pool.map(one, sorted(found.items())))
    for pid, _, corners, seconds, _ in sorted(done, key=lambda d: -d[3])[:5]:
        print(f"slowest: {pid} {corners:,} corners, {seconds:.0f} s")
    for pid, shape, corners, _, share in sorted(done, key=lambda d: d[4])[:15]:
        print(f"smallest share of the drawn area kept: {pid} {share:.0%} ({corners:,} corners, now {shapely.get_num_coordinates(shape):,})")
    for pid, shape, _, _, share in done:
        if shape.is_empty or not LEAST <= share <= WIDEST:
            print(f"left out: {pid}, {share:.0%} of the drawn area")
            continue
        features.append({"type": "Feature", "properties": {"id": pid}, "geometry": rounded(mapping(tidy(shape)))})
    text = json.dumps({"type": "FeatureCollection", "metadata": {
        "source": "Karnik et al. 2024 (Renoster), CC BY 4.0, https://doi.org/10.5281/zenodo.11459391",
        "note": "Simplified to about 100 m or coarser. For looking up which project covers a place, not for measuring."},
        "features": features}, separators=(",", ":"))
    Path(out).write_text(text + "\n")
    print(f"{len(features)} outlines of {len(wanted)} wanted, {len(text):,} characters; missing: {sorted(wanted - set(found))[:20]}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
