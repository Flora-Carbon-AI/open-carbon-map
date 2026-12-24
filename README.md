<div align="center">

<a href="https://www.floracarbon.ai"><img src="public/brand/flora-mark-192.png" alt="Flora Carbon AI" width="88" height="88"></a>

# Open Carbon Map

**Every listed carbon project in the world, on one open map.**

Forests, mangroves, cookstoves, biochar, direct air capture: search them, filter them and open each one on its registry.

[![Live map](https://img.shields.io/badge/live-map.floracarbon.ai-1e8576?style=flat-square)](https://map.floracarbon.ai)
[![Licence: MIT](https://img.shields.io/badge/code-MIT-1d3d3e?style=flat-square)](LICENSE)
[![Data: open licences](https://img.shields.io/badge/data-openly%20licensed-2a988a?style=flat-square)](#data-sources)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-0c1b1b?style=flat-square&logo=nextdotjs)](https://nextjs.org)
[![MapLibre GL](https://img.shields.io/badge/MapLibre%20GL-6-2a988a?style=flat-square&logo=maplibre)](https://maplibre.org)

[**Open the map**](https://map.floracarbon.ai) · [Data sources](#data-sources) · [Run it locally](#run-it-locally) · [Contribute](#contributing)

<br>

<a href="https://map.floracarbon.ai"><img src="docs/images/hero-light.jpg" alt="Open Carbon Map showing carbon project records clustered across the world, with the filter panel on the left" width="100%"></a>

</div>

## Why

Carbon project data is spread across a dozen registries, each with its own website, search and spreadsheet. Finding out what's being done in one region, or where a kind of project actually sits, means hours of clicking.

Open Carbon Map puts them in one place. It's free, it's open source, and it only uses data that can be republished, so anyone can build on it.

## At a glance

| 12,249 | 5,355 | 7 | every 2 weeks |
| :---: | :---: | :---: | :---: |
| project records | placed by boundary, district or state | registries | checked for newer records |

Records come from Verra, Gold Standard, Climate Action Reserve, ACR, Cercarbono, Isometric and ART TREES. Mapped projects show their real boundary polygon, not just a pin, and every project links to its registry page and documents. Project types match Flora's Carbon Intel directory.

## Features

- **The whole market on one map.** Projects cluster by region and split apart as you zoom in.
- **Real boundaries.** Where an open boundary exists, you see the project's actual polygon.
- **Fast search.** Find any project or country by name. Press <kbd>/</kbd> to jump to the search box.
- **Filters that count.** Narrow by project type or registry, with live counts beside each one.
- **Project cards.** Registry, ID, country, status, credits issued and retired, and a link to the registry record.
- **Honest precision.** Projects without a known location are counted at their country, never placed on a guess.
- **Light and dark.** A calm turquoise basemap in both, remembered between visits.
- **Works on phones.** The panel folds under the map on small screens.

<table>
  <tr>
    <td width="50%"><img src="docs/images/project-boundary.jpg" alt="The Huron Mountain Club forest carbon project's boundary on the map, with its project card open"></td>
    <td width="50%"><img src="docs/images/hero-dark.jpg" alt="Open Carbon Map in dark mode"></td>
  </tr>
  <tr>
    <td align="center"><sub>A project's boundary and its card</sub></td>
    <td align="center"><sub>Dark mode</sub></td>
  </tr>
</table>

## How projects are placed

| Precision | Shown as | Source |
| --- | --- | --- |
| `derived_boundary` | A point at the boundary's centre, and the boundary polygon from zoom 3 | Karnik et al. 2024 (Renoster) |
| `region_text` | Counted in a circle on its state or province once you zoom in | The state column, place, title or description of the project's own record, matched to Natural Earth's states and GeoNames' districts of India |
| `country_only` | Counted in a circle at the country's centre | The record's country + Natural Earth |
| `none` | Listed in search, not drawn | |

A state is never guessed. Where Verra's own export also gives a state, the state we read from the project's title agrees with it 98 times in 100.

## Data sources

Only openly licensed data is published here. Registry exports, including Verra's and Gold Standard's, are not republished, because their terms don't allow it.

| Data | Version | Licence | Used for |
| --- | --- | --- | --- |
| [Voluntary Registry Offsets Database](https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database), Berkeley Carbon Trading Project, UC Berkeley | v2026-10, records to 31 October 2026 | CC BY 4.0 | Projects of Verra, Gold Standard, Climate Action Reserve, ACR, ART TREES and Isometric |
| [CarbonPlan OffsetsDB](https://carbonplan.org/research/offsets-db) | Export of 1 June 2026 (its updates are paused) | No copyright claimed by CarbonPlan; see its terms of data access | Cercarbono's projects only |
| [Karnik et al. 2024, nature-based project boundaries (Renoster)](https://doi.org/10.5281/zenodo.11459391) | 2024 release | CC BY 4.0 | Boundaries and their centres |
| [Natural Earth admin-0 countries](https://www.naturalearthdata.com/) | 1:50m | Public domain | Country and state names and centres |
| [GeoNames](https://www.geonames.org/) | December 2026 | CC BY 4.0 | Districts of India |
| [OpenFreeMap](https://openfreemap.org) Positron and Dark, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Live tiles | ODbL | Basemap |

Credits and the date each registry's records run to are also shown on the map, under **Data & sources**.

> Quartson, P., Haya, B. K., Bernard, T., Abayo, A., Rong, X., So, I. S., Elias, M. (2026). *Voluntary Registry Offsets Database v2026-10*. Berkeley Carbon Trading Project, University of California, Berkeley.

### How the records stay fresh

Every second Monday a [GitHub Action](.github/workflows/refresh-data.yml) looks for a newer release of Berkeley's database, which appears about every two months. When there is one, it:

1. reads it, places each project and matches it by its registry id, old id styles included;
2. compares every registry with the records on the map: new, changed and no longer listed;
3. holds a registry back when its list looks cut short or damaged (more than 5% of its projects missing, lost countries or developers). The records already on the map stay, and an issue says why;
4. publishes the rest, and writes what changed to [`data-log/`](data-log).

Every record carries the date its source runs to (`as_of`).

## Built with

[Next.js 16](https://nextjs.org) · [React 19](https://react.dev) · [MapLibre GL](https://maplibre.org) · [PMTiles](https://protomaps.com/docs/pmtiles) · [Tailwind CSS 4](https://tailwindcss.com) · [Urbanist](https://fonts.google.com/specimen/Urbanist) · Python for the data pipeline · [Netlify](https://www.netlify.com) for hosting

## Run it locally

You need Node 22 and npm.

```bash
git clone https://github.com/Flora-Carbon-AI/open-carbon-map.git
cd open-carbon-map
npm install
cp .env.example .env.local   # optional: set NEXT_PUBLIC_BOUNDARIES_URL to show boundary polygons
npm run dev
```

Open http://localhost:3000. Without `NEXT_PUBLIC_BOUNDARIES_URL` the map still shows every project; only the boundary polygons are missing.

| Command | What it does |
| --- | --- |
| `npm run dev` | Starts the app with hot reload |
| `npm run build` | Builds for production |
| `npm run lint` | Runs ESLint |
| `npm run typecheck` | Runs the TypeScript compiler without emitting |

### Refresh the data

```bash
pip install -r pipeline/requirements.txt
python -m pytest pipeline/tests -q          # the pipeline's tests
python pipeline/refresh.py --dry-run --force # what a refresh would change; writes nothing
python pipeline/refresh.py                  # look for a newer release and update public/data
```

`pipeline/build_reference.py` rebuilds the place names and boundary centres in `pipeline/data/`. It's only needed when those sources change.

### Boundary tiles

The boundary polygons are a 141 MB PMTiles archive, so they're hosted rather than kept in git. `pipeline/build_boundaries.sh` builds the archive from the Renoster data with [tippecanoe](https://github.com/felt/tippecanoe). Host it on object storage that allows CORS and range requests (Cloudflare R2, for example) and point `NEXT_PUBLIC_BOUNDARIES_URL` at it.

`public/data/outlines.geojson` holds light outlines of 453 of those projects, one shape each, for tools that need to know which project covers a place. They are simplified and not for measuring; `pipeline/build_outlines.py` makes them, and leaves out a project whose light shape would no longer cover about the same area.

Until Flora's own copy is hosted, `.env.example` names CarbonPlan's public copy of the same boundaries.

### Deploy

The repo is ready for Netlify (`netlify.toml` and the Next.js runtime plugin). Set `NEXT_PUBLIC_BOUNDARIES_URL` in the site's environment variables, and every push to `main` deploys.

## Project structure

```
src/
  app/              Next.js app: layout, page and the theme (globals.css)
  components/       Map, side panel and the app shell
  lib/projects.ts   Project types, colours and data shapes
pipeline/
  refresh.py        The two-week refresh: read, place, compare, publish or hold back
  openmap/          Its parts: the source reader, project types, places and the comparison
  data/             Place names and boundary centres it looks up
data-log/           What each refresh changed
public/
  data/             projects.geojson, the project records, and status.json, how fresh they are
  brand/            Flora Carbon AI logo
docs/images/        Screenshots for this README
```

## Contributing

Contributions are welcome, from a typo fix to a new registry.

1. **Open an issue first** for anything bigger than a small fix, so we can agree on the approach.
2. **Fork, branch and make your change.** Keep pull requests small and focused.
3. **Check it builds:** `npm run lint`, `npm run typecheck` and `npm run build` should all pass.
4. **Open a pull request** that says what changed and, for UI changes, includes a screenshot.

**Adding a data source?** Only add data whose licence allows republishing, and add it to the [Data sources](#data-sources) table with its version and licence. Registry exports that forbid redistribution can't be merged, even if they're easy to download.

Found a project in the wrong place, or a broken registry link? [Open an issue](https://github.com/Flora-Carbon-AI/open-carbon-map/issues) with the project ID.

## Roadmap

- [x] Every project of seven registries, searchable and filterable
- [x] Records that refresh themselves every two weeks
- [x] Projects shown by state, from their own records
- [x] Open project boundaries from Karnik et al. 2024
- [x] Light and dark themes
- [ ] More registries with locations, such as Puro, Plan Vivo and ICR, where their terms allow
- [ ] Boundaries from registry KMLs and project documents, where the licence allows
- [ ] Point locations for projects known only by country
- [ ] Flora-hosted boundary tiles

## About Flora Carbon AI

<a href="https://www.floracarbon.ai"><img src="public/brand/flora-mark-192.png" alt="Flora Carbon AI" width="48" align="left" style="margin-right:12px"></a>

Open Carbon Map is built and maintained by [**Flora Carbon AI**](https://www.floracarbon.ai), which builds AI tools for carbon project developers, from site screening to registry documents. We made this map because the carbon market works better when everyone can see it.

<br clear="left">

## Licence

The code is released under the [MIT licence](LICENSE). The data keeps the licences listed under [Data sources](#data-sources).

<div align="center">
<sub>Made with care by <a href="https://www.floracarbon.ai">Flora Carbon AI</a></sub>
</div>
