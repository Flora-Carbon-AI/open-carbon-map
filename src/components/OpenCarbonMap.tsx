"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  day,
  fmt,
  matches,
  PROJECT_TYPES,
  type Filters,
  type ProjectFeature,
  type ProjectsData,
  type ProjectType,
} from "@/lib/projects";
import type { FlyTarget, MapState, MapTheme, PointCollection } from "./MapView";
import Panel from "./Panel";
import MapIcon from "./MapIcon";

const MapView = dynamic(() => import("./MapView"), { ssr: false });
const THEME_KEY = "open-carbon-map-theme";
const EXTERNAL_REGISTRIES = [
  { name: "Plan Vivo", url: "https://www.planvivo.org/buy-credits/pv-climate-registry", directory: "PV Climate Registry" },
  { name: "International Carbon Registry (ICR)", url: "https://www.carbonregistry.com/explore", directory: "ICR explorer" },
] as const;

const BERKELEY = "https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database";

function Sources({ innerRef, meta }: { innerRef: React.RefObject<HTMLDialogElement | null>; meta?: ProjectsData["metadata"] }) {
  const dates = Object.entries(meta?.registries ?? {}).sort((a, b) => b[1] - a[1]);
  return (
    <dialog ref={innerRef} className="om-sources" aria-labelledby="sources-title">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id="sources-title" className="text-xl font-semibold tracking-tight text-[var(--text)]">Data &amp; sources</h2>
        <form method="dialog"><button className="om-header-button om-btn-ink">Close</button></form>
      </div>
      <p className="mb-4 text-sm leading-relaxed">Records are checked for a newer release every two weeks. Country and state circles count the projects registered there. They are not project locations, and records without a place are still searchable.</p>
      {meta && (
        <section aria-labelledby="freshness" className="mb-4 border-t border-[var(--line)] pt-4">
          <h3 id="freshness" className="font-bold text-[var(--text)]">How fresh each registry is</h3>
          <ul className="om-row-list mt-2 rounded-[18px] bg-[var(--surface)] p-1">
            {dates.map(([registry, n]) => (
              <li key={registry} className="flex flex-wrap items-baseline justify-between gap-x-3 px-3 py-2 text-sm">
                <span className="font-semibold text-[var(--text)]">{registry} <span className="font-normal text-[var(--muted)]">{fmt(n)}</span></span>
                <span className="text-xs">Records to {day(meta.as_of[registry])}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <ul className="space-y-3 border-t border-[var(--line)] pt-4 text-sm leading-relaxed">
        <li><a href={BERKELEY} target="_blank" rel="noreferrer">Voluntary Registry Offsets Database {meta?.release}</a>, Berkeley Carbon Trading Project · CC BY 4.0 <span className="block">Registry records, project details and credits. We added project types, places and links between old and new ids.</span></li>
        <li><a href="https://carbonplan.org/research/offsets-db" target="_blank" rel="noreferrer">CarbonPlan OffsetsDB</a> <span className="block">Cercarbono&apos;s records only, to {day(meta?.as_of.Cercarbono)}.</span></li>
        <li><a href="https://doi.org/10.5281/zenodo.11459391" target="_blank" rel="noreferrer">Karnik et al. 2024 (Renoster)</a> · CC BY 4.0 <span className="block">Mapped boundaries and derived project centres.</span></li>
        <li><a href="https://www.naturalearthdata.com/" target="_blank" rel="noreferrer">Natural Earth</a> · Public domain, and <a href="https://www.geonames.org/" target="_blank" rel="noreferrer">GeoNames</a> · CC BY 4.0 <span className="block">Country, state and district names and centres.</span></li>
        <li><a href="https://openfreemap.org" target="_blank" rel="noreferrer">OpenFreeMap</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a> (ODbL)</li>
      </ul>
      <section aria-labelledby="registry-directory" className="mt-5 border-t border-[var(--line)] pt-4">
        <h3 id="registry-directory" className="font-bold text-[var(--text)]">Additional registries</h3>
        <p className="mt-1 text-xs leading-relaxed text-[var(--muted)]">
          These directories are not part of the map dataset. Their records do not appear in search, filters or project counts.
        </p>
        <ul className="om-row-list mt-3 rounded-[18px] bg-[var(--surface)] p-1">
          {EXTERNAL_REGISTRIES.map(({ name, url, directory }) => (
            <li key={name} className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 px-3 py-2.5 text-sm">
              <span className="font-semibold text-[var(--text)]">{name}</span>
              <a href={url} target="_blank" rel="noopener noreferrer" className="shrink-0 text-xs">
                <span>{directory}</span> <span aria-hidden="true">↗</span>
              </a>
            </li>
          ))}
        </ul>
      </section>
    </dialog>
  );
}

/** A country, or one state of it. */
export interface Area {
  country: string;
  state?: string;
}
export type View = { kind: "browse" } | { kind: "project"; id: string; from?: Area } | ({ kind: "area" } & Area);
/** The states a record names. */
export const statesOf = (p: ProjectFeature["properties"]) => (p.state ? p.state.split(", ") : []);
const short = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1).replace(/\.0$/, "")}k` : String(n));

export default function OpenCarbonMap() {
  const [data, setData] = useState<ProjectsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState<Filters>({
    types: new Set(PROJECT_TYPES),
    registries: new Set<string>(),
    query: "",
  });
  const [view, setView] = useState<View>({ kind: "browse" });
  const [flyTo, setFlyTo] = useState<FlyTarget | null>(null);
  const targetKey = useRef(0);
  const [mapState, setMapState] = useState<MapState>("loading");
  const [mapAttempt, retryMap] = useState(0);
  const [theme, setTheme] = useState<MapTheme>("light");
  const [mode, setMode] = useState<"filters" | "records">("filters");
  const sources = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    let active = true;
    try {
      if (localStorage.getItem(THEME_KEY) === "dark") {
        document.documentElement.dataset.mapTheme = "dark";
        queueMicrotask(() => { if (active) setTheme("dark"); });
      }
    } catch { /* storage may be disabled */ }
    return () => { active = false; };
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.mapTheme = next;
    setTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* storage may be disabled */ }
  };

  useEffect(() => {
    fetch("/data/projects.geojson")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json() as Promise<ProjectsData>;
      })
      .then((d) => {
        setData(d);
        setFilters((f) => ({ ...f, registries: new Set(Object.keys(d.metadata.registries)) }));
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  const byId = useMemo(() => new Map((data?.features ?? []).map((f) => [f.properties.id, f])), [data]);

  const visible = useMemo<ProjectFeature[]>(
    () => (data ? data.features.filter((f) => matches(f.properties, filters)) : []),
    [data, filters],
  );

  const byBoundary = useMemo(
    () => new Map((data?.features ?? []).flatMap((f) => (f.properties.boundary_id ? [[f.properties.boundary_id, f.properties.id] as const] : []))),
    [data],
  );

  const { precise, countries, regions, boundaryTypes, unplaced } = useMemo(() => {
    const precisePts: PointCollection["features"] = [];
    const perCountry = new Map<string, { coords: [number, number]; count: number; rest: number }>();
    const perRegion = new Map<string, { country: string; state: string; coords: [number, number]; count: number }>();
    const bt = new Map<string, ProjectType>();
    let placed = 0;
    for (const f of visible) {
      if (!f.geometry) continue;
      const p = f.properties;
      if (p.precision === "derived_boundary") {
        precisePts.push({ type: "Feature", geometry: f.geometry, properties: { id: p.id, type: p.type, name: p.name } });
        if (p.boundary_id) bt.set(p.boundary_id, p.type);
        placed += 1;
      } else if (p.country) {
        placed += 1;
        const inState = p.precision === "region_text" && p.state;
        const centre = data?.metadata.country_centres[p.country] ?? f.geometry.coordinates;
        const c = perCountry.get(p.country) ?? { coords: centre, count: 0, rest: 0 };
        c.count += 1;
        if (!inState) c.rest += 1;
        perCountry.set(p.country, c);
        if (inState) {
          const key = `${p.country}|${p.state}`;
          const r = perRegion.get(key) ?? { country: p.country, state: p.state!, coords: f.geometry.coordinates, count: 0 };
          r.count += 1;
          // A district's own centre sits off the state's, so the circle settles on the middle of its projects.
          r.coords = [r.coords[0] + (f.geometry.coordinates[0] - r.coords[0]) / r.count, r.coords[1] + (f.geometry.coordinates[1] - r.coords[1]) / r.count];
          perRegion.set(key, r);
        }
      }
    }
    const point = (coordinates: [number, number], properties: Record<string, string | number>) =>
      ({ type: "Feature", geometry: { type: "Point", coordinates }, properties }) as PointCollection["features"][number];
    return {
      precise: { type: "FeatureCollection", features: precisePts } as PointCollection,
      countries: {
        type: "FeatureCollection",
        features: [...perCountry].map(([country, c]) =>
          point(c.coords, { country, count: c.count, rest: c.rest, label: short(c.count), restLabel: short(c.rest) })),
      } as PointCollection,
      regions: {
        type: "FeatureCollection",
        features: [...perRegion.values()].map((r) => point(r.coords, { country: r.country, state: r.state, count: r.count, label: short(r.count) })),
      } as PointCollection,
      boundaryTypes: bt,
      unplaced: visible.length - placed,
    };
  }, [visible, data]);

  const openProject = (id: string) => {
    const f = byId.get(id);
    setView({ kind: "project", id, from: view.kind === "area" ? { country: view.country, state: view.state } : undefined });
    if (f?.geometry && f.properties.precision !== "country_only") {
      setFlyTo({
        center: f.geometry.coordinates,
        zoom: f.properties.precision === "derived_boundary" ? 9 : 5.5,
        key: ++targetKey.current,
      });
    }
  };

  const openArea = (country: string, state?: string) => setView({ kind: "area", country, state });

  const themeLabel = theme === "dark" ? "Use white theme" : "Use dark theme";
  const unavailable = mapState === "unavailable";
  const showRecords = () => {
    setView({ kind: "browse" });
    setMode("records");
  };

  return (
    <main className="om-root">
      <div className="om-mesh" aria-hidden="true"><i /><i /><i /></div>
      <header className="om-header">
        <div className="om-brand">
          <div className="om-brand-mark">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/flora-mark-192.png" alt="Flora Carbon AI" width={32} height={32} />
          </div>
          <div>
            <h1>Open Carbon Map</h1>
            <p className="om-byline">by Flora Carbon AI{data ? ` · records to ${day(data.metadata.data_through)}` : ""}</p>
          </div>
        </div>
        <div className="om-header-tools">
          <button className="om-header-button" aria-label="Data and sources" onClick={() => sources.current?.showModal()}>
            <MapIcon kind="sources" /><span>Data &amp; sources</span>
          </button>
          <button className="om-header-button om-btn-ink" aria-label={themeLabel} title={themeLabel} onClick={toggleTheme}>
            <MapIcon kind="theme" /><span>{theme === "dark" ? "White" : "Dark"}</span>
          </button>
        </div>
      </header>
      <div className="om-workspace">
        <Panel
          data={data}
          error={error}
          filters={filters}
          setFilters={setFilters}
          visible={visible}
          view={view}
          setView={setView}
          byId={byId}
          openProject={openProject}
          mode={mode}
          setMode={setMode}
        />
        <section className="om-map" aria-label="Project map">
          {!unavailable && (
            <MapView
              key={mapAttempt}
              theme={theme}
              onStatus={setMapState}
              precise={precise}
              countries={countries}
              regions={regions}
              boundaryTypes={boundaryTypes}
              selectedId={view.kind === "project" ? view.id : null}
              flyTo={flyTo}
              onPickProject={openProject}
              onPickBoundary={(id) => openProject(byBoundary.get(id) ?? id)}
              onPickCountry={openArea}
              onPickRegion={openArea}
            />
          )}
          {mapState === "loading" && <p role="status" className="om-map-overlay"><span className="om-glass rounded-full px-4 py-2 text-xs font-semibold">Loading map layers…</span></p>}
          {mapState === "ready" && (
            <>
              <div className="om-map-overlay">
                <button
                  className="om-header-button pointer-events-auto"
                  onClick={() => setFlyTo({ center: [20, 12], zoom: 1.55, key: ++targetKey.current })}
                  aria-label="Reset map extent"
                  title="Reset map extent"
                ><MapIcon kind="frame" /><span>World view</span></button>
              </div>
              <div className="om-legend om-glass" aria-label="Map legend">
                <span><i /> Mapped projects</span>
                <span><i className="om-aggregate" /> Country and state totals, not locations</span>
                {unplaced > 0 && (
                  <span><i className="om-unplaced" /> Unplaced records in list</span>
                )}
              </div>
            </>
          )}
          {unavailable && (
            <div className="om-map-empty">
              <div className="om-map-grid" aria-hidden="true" />
              <div className="om-fallback om-card">
                <div className="om-overline mb-1">Map unavailable</div>
                <h2 className="om-section-title">Explore project records</h2>
                <p role="status" className="mt-1 text-xs leading-relaxed text-[var(--text-2)]">
                  The interactive map couldn’t load. Search and filters still work{data ? ` across ${fmt(data.metadata.projects)} records` : ""}.
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button className="om-header-button om-btn-ink" onClick={showRecords}>Browse records</button>
                  <button className="om-header-button" onClick={() => { retryMap(n => n + 1); setMapState("loading"); }}>Retry map</button>
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
      <Sources innerRef={sources} meta={data?.metadata} />
    </main>
  );
}
