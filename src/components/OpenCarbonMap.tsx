"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useRef, useState } from "react";
import {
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

function Sources({ innerRef, date }: { innerRef: React.RefObject<HTMLDialogElement | null>; date?: string }) {
  return (
    <dialog ref={innerRef} className="om-sources" aria-labelledby="sources-title">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id="sources-title" className="text-xl font-semibold tracking-tight text-[var(--text)]">Data &amp; sources</h2>
        <form method="dialog"><button className="om-header-button om-btn-ink">Close</button></form>
      </div>
      <p className="mb-4 text-sm leading-relaxed">Country counts show where records are registered by country, not a project location or footprint. Records without a placement are still searchable.</p>
      <ul className="space-y-3 border-t border-[var(--line)] pt-4 text-sm leading-relaxed">
        <li><a href="https://carbonplan.org/research/offsets-db" target="_blank" rel="noreferrer">CarbonPlan OffsetsDB</a>{date ? ` · Snapshot ${date}` : ""} <span className="block">Registry records, project metadata and credits.</span></li>
        <li><a href="https://doi.org/10.5281/zenodo.11459391" target="_blank" rel="noreferrer">Karnik et al. 2024 (Renoster)</a> · CC BY 4.0 <span className="block">Mapped boundaries and derived project centres.</span></li>
        <li><a href="https://www.naturalearthdata.com/" target="_blank" rel="noreferrer">Natural Earth</a> · Public domain <span className="block">Country aggregate anchors.</span></li>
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

export type View = { kind: "browse" } | { kind: "project"; id: string; fromCountry?: string } | { kind: "country"; country: string };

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

  const { precise, countries, boundaryTypes, unplaced } = useMemo(() => {
    const precisePts: PointCollection["features"] = [];
    const perCountry = new Map<string, { coords: [number, number]; count: number }>();
    const bt = new Map<string, ProjectType>();
    for (const f of visible) {
      if (!f.geometry) continue;
      const p = f.properties;
      if (p.precision === "derived_boundary") {
        precisePts.push({
          type: "Feature",
          geometry: f.geometry,
          properties: { id: p.id, type: p.type, name: p.name },
        });
        bt.set(p.id, p.type);
      } else if (p.country) {
        const c = perCountry.get(p.country);
        if (c) c.count += 1;
        else perCountry.set(p.country, { coords: f.geometry.coordinates, count: 1 });
      }
    }
    const countryPts: PointCollection["features"] = [...perCountry].map(([country, c]) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: c.coords },
      properties: {
        country,
        count: c.count,
        label: c.count >= 1000 ? `${(c.count / 1000).toFixed(1).replace(/\.0$/, "")}k` : String(c.count),
      },
    }));
    return {
      precise: { type: "FeatureCollection", features: precisePts } as PointCollection,
      countries: { type: "FeatureCollection", features: countryPts } as PointCollection,
      boundaryTypes: bt,
      unplaced: visible.length - precisePts.length - countryPts.reduce((n, f) => n + Number(f.properties?.count ?? 0), 0),
    };
  }, [visible]);

  const openProject = (id: string) => {
    const f = byId.get(id);
    setView({ kind: "project", id, fromCountry: view.kind === "country" ? view.country : undefined });
    if (f?.geometry && f.properties.precision === "derived_boundary") {
      setFlyTo({
        center: f.geometry.coordinates,
        zoom: 9,
        key: ++targetKey.current,
      });
    }
  };

  const openCountry = (country: string) => setView({ kind: "country", country });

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
            <p className="om-byline">by Flora Carbon AI</p>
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
              boundaryTypes={boundaryTypes}
              selectedId={view.kind === "project" ? view.id : null}
              flyTo={flyTo}
              onPickProject={openProject}
              onPickCountry={openCountry}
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
                <span><i className="om-aggregate" /> Country totals, not locations</span>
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
      <Sources innerRef={sources} date={data?.metadata.offsetsdb_date} />
    </main>
  );
}
