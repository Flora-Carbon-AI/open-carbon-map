#!/usr/bin/env bash
# Build Flora's own boundary tiles (PMTiles) so the map no longer depends on CarbonPlan's copy.
#
# Input: the project boundaries from Karnik et al. (2024), "Nature-based carbon offset project boundaries"
# (Renoster), CC BY 4.0, https://doi.org/10.5281/zenodo.11459391. Download the archive by hand and pass
# the boundary file (GeoJSON or GeoPackage) plus the name of its project ID field.
#
# Needs GDAL (ogr2ogr) and tippecanoe 2.x. Output: one PMTiles file with a "boundaries" layer
# (polygons) and a "centroids" layer (points), both with a project_id property, matching the
# IDs in public/data/projects.geojson (for example VCS1234, ACR1000).
#
# Usage: pipeline/build_boundaries.sh <boundaries file> <id field> [out.pmtiles]
set -euo pipefail

src="$1"
id_field="$2"
out="${3:-project-boundaries.pmtiles}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

ogr2ogr -f GeoJSONSeq "$work/boundaries.geojsonl" "$src" \
  -t_srs EPSG:4326 -makevalid \
  -sql "SELECT \"$id_field\" AS project_id FROM \"$(ogrinfo -ro -q "$src" | awk -F': ' 'NR==1{split($2,a," "); print a[1]}')\""

ogr2ogr -f GeoJSONSeq "$work/centroids.geojsonl" "$work/boundaries.geojsonl" \
  -dialect sqlite -sql "SELECT project_id, ST_PointOnSurface(geometry) AS geometry FROM boundaries"

tippecanoe -o "$out" --force \
  --minimum-zoom=0 --maximum-zoom=14 \
  --no-tile-size-limit --coalesce-densest-as-needed --detect-shared-borders \
  -L boundaries:"$work/boundaries.geojsonl" \
  -L centroids:"$work/centroids.geojsonl"

echo "Wrote $out. Upload it to public object storage (for example Cloudflare R2 with CORS and range requests on)"
echo "and set NEXT_PUBLIC_BOUNDARIES_URL to its URL."
