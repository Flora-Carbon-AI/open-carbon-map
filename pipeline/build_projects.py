"""Build public/data/projects.geojson: every listed carbon project, placed as exactly as open data allows.

Inputs (all downloaded by the caller; see README "Rebuilding the data"):
  --offsetsdb   CarbonPlan OffsetsDB projects.parquet (project list from Verra, Gold Standard, ACR, CAR,
                ART TREES, Cercarbono and Isometric; CarbonPlan claims no copyright in the data).
  --boundaries  A PMTiles file with a "centroids" layer keyed by project_id, built from Karnik et al. (2024)
                nature-based project boundaries (Renoster, CC BY 4.0). Used here only for each project's centre.
  --countries   Natural Earth admin-0 countries GeoJSON (public domain), for country label points.

Every project says how it is placed, with the location labels Flora's Carbon Intel directory uses:
  derived_boundary  the project's boundary is in the open boundary set; the point is its centre
  country_only      only the country is known; drawn as one numbered circle per country
  none              no usable country
Registry KML files and registry exports are never read or republished here.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

import duckdb

# Flora's shared project types (same list as Carbon Intel's directory contract).
PROJECT_TYPES = (
    "afforestation_reforestation", "redd_avoided_deforestation", "improved_forest_management",
    "agroforestry_agriculture", "soil_carbon_grassland", "wetland_blue_carbon", "renewable_energy",
    "energy_efficiency_cookstoves", "waste_methane", "industrial_gases_process", "transport", "biochar",
    "enhanced_weathering", "direct_air_capture_storage", "other",
)

# OffsetsDB project_type -> Flora type. Checked in order; first match wins. Anything unmatched falls back on
# OffsetsDB's category, then "other".
TYPE_RULES: list[tuple[str, str]] = [
    (r"afforestation|reforestation|\barr\b", "afforestation_reforestation"),
    (r"redd|avoided (forest|deforestation)|avoided conversion", "redd_avoided_deforestation"),
    (r"improved forest|\bifm\b|forest management|forest carbon", "improved_forest_management"),
    (r"wetland|mangrove|seagrass|blue carbon|tidal|peat", "wetland_blue_carbon"),
    (r"grassland|soil|rangeland", "soil_carbon_grassland"),
    (r"agroforest|sustainable agriculture|rice|agricultur|fertili[sz]er|nitrogen management", "agroforestry_agriculture"),
    (r"biochar", "biochar"),
    (r"weathering|alkalinity|ocean alkal", "enhanced_weathering"),
    (r"air capture|\bdac\b|direct air", "direct_air_capture_storage"),
    (r"cookstove|clean water|borehole|lighting|energy efficiency|waste heat|brick|efficien", "energy_efficiency_cookstoves"),
    (r"wind|solar|hydro|geothermal|renewable|biomass|tidal energy", "renewable_energy"),
    (r"landfill|biodigester|methane|compost|wastewater|manure|waste|coal mine|mine methane|oil \+ gas", "waste_methane"),
    (r"ozone|hfc|refrigerant|n.?o destruction|nitric|adipic|sf6|pfc|industrial|cement|process", "industrial_gases_process"),
    (r"vehicle|transport|truck|fleet|rail|shipping|fuel switch", "transport"),
]
CATEGORY_FALLBACK = {
    "forest": "other", "renewable-energy": "renewable_energy", "energy-efficiency": "energy_efficiency_cookstoves",
    "ghg-management": "waste_methane", "agriculture": "agroforestry_agriculture", "fuel-switching": "other",
    "biomass-cdr": "biochar", "alkalinity-cdr": "enhanced_weathering", "air-capture": "direct_air_capture_storage",
    "land-use": "soil_carbon_grassland",
}

REGISTRY_LABEL = {
    "verra": "Verra", "gold-standard": "Gold Standard", "climate-action-reserve": "Climate Action Reserve",
    "american-carbon-registry": "ACR", "cercarbono": "Cercarbono", "isometric": "Isometric", "art-trees": "ART TREES",
}

# OffsetsDB country spellings that differ from Natural Earth's ADMIN / NAME / NAME_LONG.
COUNTRY_ALIASES = {
    "united states": "United States of America", "usa": "United States of America", "us": "United States of America",
    "democratic republic of the congo": "Democratic Republic of the Congo", "dr congo": "Democratic Republic of the Congo",
    "congo republic": "Republic of the Congo", "mayotte": "France", "drc": "Democratic Republic of the Congo",
    "congo": "Republic of the Congo", "republic of congo": "Republic of the Congo",
    "cote d'ivoire": "Ivory Coast", "côte d'ivoire": "Ivory Coast", "tanzania": "United Republic of Tanzania",
    "viet nam": "Vietnam", "lao pdr": "Laos", "lao people's democratic republic": "Laos",
    "korea, republic of": "South Korea", "republic of korea": "South Korea", "turkiye": "Turkey", "türkiye": "Turkey",
    "russian federation": "Russia", "eswatini": "eSwatini", "swaziland": "eSwatini", "cabo verde": "Cape Verde",
    "czech republic": "Czechia", "north macedonia": "North Macedonia", "timor-leste": "East Timor",
    "bolivia (plurinational state of)": "Bolivia", "venezuela (bolivarian republic of)": "Venezuela",
    "iran (islamic republic of)": "Iran", "syrian arab republic": "Syria", "serbia": "Republic of Serbia",
    "mainland china": "China", "hong kong": "Hong Kong S.A.R.", "the bahamas": "The Bahamas", "bahamas": "The Bahamas",
    "gambia": "Gambia", "the gambia": "Gambia", "micronesia": "Federated States of Micronesia",
    "guinea-bissau": "Guinea-Bissau", "myanmar (burma)": "Myanmar", "burma": "Myanmar",
}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def flora_type(project_type: str | None, category: str | None) -> str:
    text = norm(project_type or "")
    if text and text != "unknown":
        for pattern, t in TYPE_RULES:
            if re.search(pattern, text):
                return t
    return CATEGORY_FALLBACK.get(category or "", "other")


def load_countries(path: Path) -> dict[str, dict]:
    """Name -> {iso2, iso3, name, lon, lat} using Natural Earth's own label point."""
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for f in data["features"]:
        p = f["properties"]
        iso2 = p.get("ISO_A2_EH") or p.get("ISO_A2")
        iso3 = p.get("ISO_A3_EH") or p.get("ISO_A3")
        rec = {"iso2": iso2 if iso2 and iso2 != "-99" else None, "iso3": iso3 if iso3 and iso3 != "-99" else None,
               "name": p["ADMIN"], "lon": round(p["LABEL_X"], 4), "lat": round(p["LABEL_Y"], 4)}
        for key in ("ADMIN", "NAME", "NAME_LONG", "FORMAL_EN", "NAME_EN", "BRK_NAME"):
            if p.get(key):
                out.setdefault(norm(p[key]), rec)
    return out


def match_country(name: str | None, countries: dict[str, dict]) -> dict | None:
    if not name:
        return None
    n = norm(name)
    if n in countries:
        return countries[n]
    alias = COUNTRY_ALIASES.get(n)
    return countries.get(norm(alias)) if alias else None


def load_centroids(path: Path, zoom: int) -> dict[str, tuple[float, float]]:
    """project_id -> (lon, lat) from the boundary tiles' "centroids" layer, read at one zoom level."""
    import gzip

    import mapbox_vector_tile
    from pmtiles.reader import MmapSource, Reader, all_tiles

    out: dict[str, tuple[float, float]] = {}
    with open(path, "rb") as f:
        reader = Reader(MmapSource(f))
        for (z, x, y), data in all_tiles(reader.get_bytes):
            if z != zoom:
                continue
            try:
                data = gzip.decompress(data)
            except OSError:
                pass
            tile = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True})
            layer = tile.get("centroids")
            if not layer:
                continue
            extent = layer.get("extent", 4096)
            n = 2 ** z
            for feat in layer["features"]:
                pid = feat["properties"].get("project_id")
                geom = feat["geometry"]
                if not pid or geom["type"] != "Point":
                    continue
                px, py = geom["coordinates"]
                lon = (x + px / extent) / n * 360.0 - 180.0
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / extent) / n))))
                out.setdefault(pid, (round(lon, 5), round(lat, 5)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offsetsdb", required=True, type=Path)
    ap.add_argument("--boundaries", required=True, type=Path)
    ap.add_argument("--countries", required=True, type=Path)
    ap.add_argument("--offsetsdb-date", required=True, help="Snapshot date of the OffsetsDB file, YYYY-MM-DD")
    ap.add_argument("--centroid-zoom", type=int, default=6)
    ap.add_argument("--out", type=Path, default=Path("public/data/projects.geojson"))
    args = ap.parse_args()

    countries = load_countries(args.countries)
    centroids = load_centroids(args.boundaries, args.centroid_zoom)
    rows = duckdb.connect().execute(
        "SELECT project_id, name, registry, project_type, category, status, country, proponent, issued, retired, "
        "project_url, listed_at FROM read_parquet(?) ORDER BY project_id",
        [str(args.offsetsdb)],
    ).fetchall()

    features, unmatched = [], Counter()
    for (pid, name, registry, ptype, category, status, country, proponent, issued, retired, url, listed_at) in rows:
        c = match_country(country, countries)
        if country and not c:
            unmatched[country] += 1
        if pid in centroids:
            lon, lat = centroids[pid]
            precision = "derived_boundary"
        elif c:
            lon, lat = c["lon"], c["lat"]
            precision = "country_only"
        else:
            lon = lat = None
            precision = "none"
        props = {
            "id": pid,
            "name": (name or "").strip() or pid,
            "registry": REGISTRY_LABEL.get(registry, registry),
            "type": flora_type(ptype, category),
            "source_type": ptype if ptype and ptype != "Unknown" else None,
            "status": status if status and status != "unknown" else None,
            "country": c["name"] if c else country,
            "iso2": c["iso2"] if c else None,
            "developer": proponent,
            "issued": int(issued) if issued else 0,
            "retired": int(retired) if retired else 0,
            "url": url,
            "listed": listed_at.date().isoformat() if listed_at else None,
            "precision": precision,
        }
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]} if lon is not None else None,
            "properties": {k: v for k, v in props.items() if v not in (None, "")},
        })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "offsetsdb_date": args.offsetsdb_date,
        "projects": len(features),
        "with_boundary": sum(1 for f in features if f["properties"]["precision"] == "derived_boundary"),
        "country_only": sum(1 for f in features if f["properties"]["precision"] == "country_only"),
        "unplaced": sum(1 for f in features if f["properties"]["precision"] == "none"),
        "types": dict(Counter(f["properties"]["type"] for f in features).most_common()),
        "registries": dict(Counter(f["properties"]["registry"] for f in features).most_common()),
    }
    args.out.write_text(json.dumps({"type": "FeatureCollection", "metadata": meta, "features": features},
                                   separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    print(f"boundary centres read: {len(centroids)}")
    if unmatched:
        print("countries not matched:", unmatched.most_common())


if __name__ == "__main__":
    main()
