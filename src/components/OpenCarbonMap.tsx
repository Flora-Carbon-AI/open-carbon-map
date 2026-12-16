"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import {
  matches,
  PROJECT_TYPES,
  type Filters,
  type ProjectFeature,
  type ProjectsData,
  type ProjectType,
} from "@/lib/projects";
import type { FlyTarget, PointCollection } from "./MapView";
import Panel from "./Panel";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

export type View = { kind: "browse" } | { kind: "project"; id: string } | { kind: "country"; country: string };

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

  const { precise, countries, boundaryTypes } = useMemo(() => {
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
    };
  }, [visible]);

  const openProject = (id: string) => {
    const f = byId.get(id);
    setView({ kind: "project", id });
    if (f?.geometry) {
      setFlyTo({
        center: f.geometry.coordinates,
        zoom: f.properties.precision === "derived_boundary" ? 9 : 4,
        key: Date.now(),
      });
    }
  };

  const openCountry = (country: string) => setView({ kind: "country", country });

  return (
    <main className="relative h-dvh w-full overflow-hidden">
      <MapView
        precise={precise}
        countries={countries}
        boundaryTypes={boundaryTypes}
        selectedId={view.kind === "project" ? view.id : null}
        flyTo={flyTo}
        onPickProject={openProject}
        onPickCountry={openCountry}
      />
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
      />
    </main>
  );
}
