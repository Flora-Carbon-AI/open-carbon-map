# Open Carbon Map

An open-source map of carbon projects worldwide, across every registry and sector, by Flora Carbon AI.

The first version shows **11,659 projects** from Verra, Gold Standard, Climate Action Reserve, ACR, Cercarbono, Isometric and ART TREES. **532** of them have a mapped project boundary. The rest are placed at their country's centre, because the registry data that can be republished doesn't give a location.

Every project links back to its registry page, which holds the full record and documents.

## What's on the map

| Precision | Shown as | Source |
| --- | --- | --- |
| `derived_boundary` | Coloured point at the boundary's centre, and the boundary polygon from zoom 3 | Karnik et al. 2024 (Renoster) |
| `country_only` | Counted in a white circle at the country's centre | OffsetsDB country field + Natural Earth |
| `none` | Listed in search, not drawn | OffsetsDB |

Project types follow Flora's Carbon Intel project directory (15 types, from afforestation and REDD+ to biochar and direct air capture), so the two tools use the same categories.

## Data and licences

Only openly licensed data is published here. Registry exports (Verra, Gold Standard and others) are not republished, because their terms don't allow it.

| Data | Licence | Use |
| --- | --- | --- |
| [CarbonPlan OffsetsDB](https://carbonplan.org/research/offsets-db) | No copyright claimed by CarbonPlan; see its terms of data access | Project list, registry, type, status, country, credits |
| [Karnik et al. 2024, nature-based project boundaries (Renoster)](https://doi.org/10.5281/zenodo.11459391) | CC BY 4.0 | Boundaries and their centres |
| [Natural Earth admin-0 countries](https://www.naturalearthdata.com/) | Public domain | Country centres |
| [OpenFreeMap](https://openfreemap.org) Positron basemap, © OpenStreetMap contributors | ODbL | Basemap |

## Run it

```bash
npm install
cp .env.example .env.local   # optional: set NEXT_PUBLIC_BOUNDARIES_URL to show boundary polygons
npm run dev
```

Without `NEXT_PUBLIC_BOUNDARIES_URL` the map still shows every project; only the boundary polygons are missing.

## Rebuild the data

```bash
python -m venv pipeline/.venv && source pipeline/.venv/bin/activate
pip install -r pipeline/requirements.txt
python pipeline/build_projects.py \
  --offsetsdb projects.parquet \
  --boundaries project-boundaries.pmtiles \
  --countries ne_50m_admin_0_countries.geojson \
  --offsetsdb-date 2026-06-01
```

- `projects.parquet` comes from the latest OffsetsDB export on CarbonPlan's site.
- `project-boundaries.pmtiles` is the boundary archive (see below).
- `ne_50m_admin_0_countries.geojson` is Natural Earth's 1:50m countries.

The script writes `public/data/projects.geojson`.

## Boundary tiles

The boundary polygons are a 141 MB PMTiles archive, so they're hosted, not kept in git. `pipeline/build_boundaries.sh` builds the archive from the Renoster data with tippecanoe. Host it on object storage that allows CORS and range requests (for example Cloudflare R2) and point `NEXT_PUBLIC_BOUNDARIES_URL` at it.

While Flora's own copy isn't hosted yet, `.env.example` names CarbonPlan's public copy of the same boundaries as a stopgap.

## Deploy

The repo is set up for Netlify (`netlify.toml`, Next.js runtime plugin). Set `NEXT_PUBLIC_BOUNDARIES_URL` in the site's environment variables.

## Next steps

- More registries with locations: Puro, Plan Vivo, ICR and others, where their terms allow republishing.
- Boundaries from registry KMLs and project documents, where the licence allows.
- Point locations from project documents for projects known only by country.

## Licence

Code: MIT. Data keeps the licences above.
